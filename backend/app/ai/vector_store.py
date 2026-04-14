"""
Vector Store Integration
========================

Self-hosted vector database for semantic search:
- Weaviate Enterprise (primary)
- Qdrant (alternative)
- ChromaDB (development)

Stores embeddings for:
- Legal judgments
- Statute sections
- Documents
"""

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

import structlog

from app.ai.engine import EmbeddingProvider, EmbeddingResult
from app.core.config import VectorDBProvider, settings

logger = structlog.get_logger(__name__)


@dataclass
class SearchResult:
    """Vector search result."""
    id: str
    content: str
    metadata: Dict[str, Any]
    score: float
    distance: float


@dataclass
class DocumentChunk:
    """Document chunk for indexing."""
    id: str
    content: str
    metadata: Dict[str, Any]
    embedding: Optional[List[float]] = None


class BaseVectorStore(ABC):
    """Base class for vector stores."""
    
    @abstractmethod
    async def create_collection(
        self,
        name: str,
        dimension: int,
        metadata_config: Optional[Dict] = None
    ) -> bool:
        """Create a collection/index."""
        pass
    
    @abstractmethod
    async def delete_collection(self, name: str) -> bool:
        """Delete a collection."""
        pass
    
    @abstractmethod
    async def insert(
        self,
        collection: str,
        chunks: List[DocumentChunk]
    ) -> List[str]:
        """Insert documents with embeddings."""
        pass
    
    @abstractmethod
    async def search(
        self,
        collection: str,
        query_embedding: List[float],
        limit: int = 10,
        filters: Optional[Dict] = None
    ) -> List[SearchResult]:
        """Search by vector similarity."""
        pass
    
    @abstractmethod
    async def delete(
        self,
        collection: str,
        ids: List[str]
    ) -> bool:
        """Delete documents by ID."""
        pass
    
    @abstractmethod
    async def health_check(self) -> Dict[str, Any]:
        """Check vector store health."""
        pass


class WeaviateStore(BaseVectorStore):
    """
    Weaviate Enterprise vector store.
    
    Production-grade with:
    - HNSW indexing
    - Multi-tenancy
    - Hybrid search (vector + keyword)
    """
    
    def __init__(self):
        self.url = settings.WEAVIATE_URL
        self._client = None
    
    async def _get_client(self):
        """Get or create Weaviate client."""
        if self._client is None:
            import weaviate
            from weaviate.auth import AuthApiKey
            
            auth = None
            if settings.WEAVIATE_API_KEY:
                auth = AuthApiKey(settings.WEAVIATE_API_KEY.get_secret_value())
            
            self._client = weaviate.connect_to_local(
                host=settings.WEAVIATE_HOST,
                port=settings.WEAVIATE_PORT,
                grpc_port=settings.WEAVIATE_GRPC_PORT,
                auth_credentials=auth
            )
        return self._client
    
    async def create_collection(
        self,
        name: str,
        dimension: int,
        metadata_config: Optional[Dict] = None
    ) -> bool:
        """Create Weaviate collection with schema."""
        try:
            client = await self._get_client()
            
            # Define properties based on collection type
            properties = []
            
            if name == "judgments":
                properties = [
                    {"name": "citation", "dataType": ["text"]},
                    {"name": "case_title", "dataType": ["text"]},
                    {"name": "court", "dataType": ["text"]},
                    {"name": "judgment_date", "dataType": ["date"]},
                    {"name": "content", "dataType": ["text"]},
                    {"name": "headnotes", "dataType": ["text"]},
                    {"name": "subjects", "dataType": ["text[]"]},
                ]
            elif name == "statutes":
                properties = [
                    {"name": "act_title", "dataType": ["text"]},
                    {"name": "section_number", "dataType": ["text"]},
                    {"name": "section_title", "dataType": ["text"]},
                    {"name": "content", "dataType": ["text"]},
                    {"name": "jurisdiction", "dataType": ["text"]},
                ]
            elif name == "documents":
                properties = [
                    {"name": "document_id", "dataType": ["text"]},
                    {"name": "name", "dataType": ["text"]},
                    {"name": "content", "dataType": ["text"]},
                    {"name": "document_type", "dataType": ["text"]},
                    {"name": "organization_id", "dataType": ["text"]},
                ]
            
            # Create class
            client.collections.create(
                name=name.capitalize(),
                properties=properties,
                vectorizer_config=None,  # We provide our own vectors
            )
            
            logger.info("weaviate_collection_created", name=name)
            return True
            
        except Exception as e:
            logger.error("weaviate_create_collection_error", name=name, error=str(e))
            return False
    
    async def delete_collection(self, name: str) -> bool:
        """Delete Weaviate collection."""
        try:
            client = await self._get_client()
            client.collections.delete(name.capitalize())
            return True
        except Exception as e:
            logger.error("weaviate_delete_collection_error", error=str(e))
            return False
    
    async def insert(
        self,
        collection: str,
        chunks: List[DocumentChunk]
    ) -> List[str]:
        """Insert documents with embeddings."""
        try:
            client = await self._get_client()
            collection_obj = client.collections.get(collection.capitalize())
            
            ids = []
            
            with collection_obj.batch.dynamic() as batch:
                for chunk in chunks:
                    obj_id = chunk.id or str(uuid.uuid4())
                    
                    batch.add_object(
                        properties=chunk.metadata,
                        vector=chunk.embedding,
                        uuid=obj_id
                    )
                    ids.append(obj_id)
            
            logger.info("weaviate_insert_complete", collection=collection, count=len(ids))
            return ids
            
        except Exception as e:
            logger.error("weaviate_insert_error", collection=collection, error=str(e))
            raise
    
    async def search(
        self,
        collection: str,
        query_embedding: List[float],
        limit: int = 10,
        filters: Optional[Dict] = None
    ) -> List[SearchResult]:
        """Perform vector similarity search."""
        try:
            client = await self._get_client()
            collection_obj = client.collections.get(collection.capitalize())
            
            # Build filters if provided
            weaviate_filters = None
            if filters:
                from weaviate.classes.query import Filter
                filter_conditions = []
                for key, value in filters.items():
                    filter_conditions.append(
                        Filter.by_property(key).equal(value)
                    )
                if filter_conditions:
                    weaviate_filters = filter_conditions[0]
                    for f in filter_conditions[1:]:
                        weaviate_filters = weaviate_filters & f
            
            response = collection_obj.query.near_vector(
                near_vector=query_embedding,
                limit=limit,
                filters=weaviate_filters,
                return_metadata=["distance", "certainty"]
            )
            
            results = []
            for obj in response.objects:
                results.append(SearchResult(
                    id=str(obj.uuid),
                    content=obj.properties.get("content", ""),
                    metadata=obj.properties,
                    score=obj.metadata.certainty if obj.metadata else 0.0,
                    distance=obj.metadata.distance if obj.metadata else 1.0
                ))
            
            return results
            
        except Exception as e:
            logger.error("weaviate_search_error", collection=collection, error=str(e))
            return []
    
    async def hybrid_search(
        self,
        collection: str,
        query: str,
        query_embedding: List[float],
        limit: int = 10,
        alpha: float = 0.5,  # Balance between vector and keyword
        filters: Optional[Dict] = None
    ) -> List[SearchResult]:
        """
        Perform hybrid search combining vector and BM25 keyword search.
        
        Args:
            query: Text query for keyword matching
            query_embedding: Vector embedding for semantic matching
            alpha: 0 = pure keyword, 1 = pure vector
        """
        try:
            client = await self._get_client()
            collection_obj = client.collections.get(collection.capitalize())
            
            response = collection_obj.query.hybrid(
                query=query,
                vector=query_embedding,
                alpha=alpha,
                limit=limit
            )
            
            results = []
            for obj in response.objects:
                results.append(SearchResult(
                    id=str(obj.uuid),
                    content=obj.properties.get("content", ""),
                    metadata=obj.properties,
                    score=obj.metadata.score if obj.metadata else 0.0,
                    distance=0.0
                ))
            
            return results
            
        except Exception as e:
            logger.error("weaviate_hybrid_search_error", error=str(e))
            return []
    
    async def delete(
        self,
        collection: str,
        ids: List[str]
    ) -> bool:
        """Delete documents by ID."""
        try:
            client = await self._get_client()
            collection_obj = client.collections.get(collection.capitalize())
            
            for doc_id in ids:
                collection_obj.data.delete_by_id(doc_id)
            
            return True
        except Exception as e:
            logger.error("weaviate_delete_error", error=str(e))
            return False
    
    async def health_check(self) -> Dict[str, Any]:
        """Check Weaviate health."""
        try:
            client = await self._get_client()
            is_ready = client.is_ready()
            
            return {
                "status": "healthy" if is_ready else "unhealthy",
                "provider": "weaviate",
                "url": self.url
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "provider": "weaviate",
                "error": str(e)
            }


class QdrantStore(BaseVectorStore):
    """
    Qdrant vector store.
    
    Alternative self-hosted option with:
    - Efficient filtering
    - Payload storage
    - Horizontal scaling
    """
    
    def __init__(self):
        self.host = settings.QDRANT_HOST
        self.port = settings.QDRANT_PORT
        self._client = None
    
    async def _get_client(self):
        """Get or create Qdrant client."""
        if self._client is None:
            from qdrant_client import QdrantClient
            from qdrant_client.http import models
            
            api_key = None
            if settings.QDRANT_API_KEY:
                api_key = settings.QDRANT_API_KEY.get_secret_value()
            
            self._client = QdrantClient(
                host=self.host,
                port=self.port,
                api_key=api_key
            )
        return self._client
    
    async def create_collection(
        self,
        name: str,
        dimension: int,
        metadata_config: Optional[Dict] = None
    ) -> bool:
        """Create Qdrant collection."""
        try:
            from qdrant_client.http import models
            
            client = await self._get_client()
            
            client.create_collection(
                collection_name=name,
                vectors_config=models.VectorParams(
                    size=dimension,
                    distance=models.Distance.COSINE
                )
            )
            
            logger.info("qdrant_collection_created", name=name, dimension=dimension)
            return True
            
        except Exception as e:
            logger.error("qdrant_create_collection_error", name=name, error=str(e))
            return False
    
    async def delete_collection(self, name: str) -> bool:
        """Delete Qdrant collection."""
        try:
            client = await self._get_client()
            client.delete_collection(name)
            return True
        except Exception as e:
            logger.error("qdrant_delete_collection_error", error=str(e))
            return False
    
    async def insert(
        self,
        collection: str,
        chunks: List[DocumentChunk]
    ) -> List[str]:
        """Insert documents with embeddings."""
        try:
            from qdrant_client.http import models
            
            client = await self._get_client()
            
            points = []
            ids = []
            
            for chunk in chunks:
                point_id = chunk.id or str(uuid.uuid4())
                ids.append(point_id)
                
                points.append(models.PointStruct(
                    id=point_id,
                    vector=chunk.embedding,
                    payload={
                        "content": chunk.content,
                        **chunk.metadata
                    }
                ))
            
            client.upsert(
                collection_name=collection,
                points=points
            )
            
            logger.info("qdrant_insert_complete", collection=collection, count=len(ids))
            return ids
            
        except Exception as e:
            logger.error("qdrant_insert_error", collection=collection, error=str(e))
            raise
    
    async def search(
        self,
        collection: str,
        query_embedding: List[float],
        limit: int = 10,
        filters: Optional[Dict] = None
    ) -> List[SearchResult]:
        """Perform vector search."""
        try:
            from qdrant_client.http import models
            
            client = await self._get_client()
            
            # Build filter
            qdrant_filter = None
            if filters:
                conditions = []
                for key, value in filters.items():
                    conditions.append(
                        models.FieldCondition(
                            key=key,
                            match=models.MatchValue(value=value)
                        )
                    )
                qdrant_filter = models.Filter(must=conditions)
            
            response = client.search(
                collection_name=collection,
                query_vector=query_embedding,
                limit=limit,
                query_filter=qdrant_filter
            )
            
            results = []
            for point in response:
                results.append(SearchResult(
                    id=str(point.id),
                    content=point.payload.get("content", ""),
                    metadata=point.payload,
                    score=point.score,
                    distance=1 - point.score  # Convert similarity to distance
                ))
            
            return results
            
        except Exception as e:
            logger.error("qdrant_search_error", collection=collection, error=str(e))
            return []
    
    async def delete(
        self,
        collection: str,
        ids: List[str]
    ) -> bool:
        """Delete documents by ID."""
        try:
            from qdrant_client.http import models
            
            client = await self._get_client()
            
            client.delete(
                collection_name=collection,
                points_selector=models.PointIdsList(points=ids)
            )
            
            return True
        except Exception as e:
            logger.error("qdrant_delete_error", error=str(e))
            return False
    
    async def health_check(self) -> Dict[str, Any]:
        """Check Qdrant health."""
        try:
            client = await self._get_client()
            info = client.get_collections()
            
            return {
                "status": "healthy",
                "provider": "qdrant",
                "collections": len(info.collections)
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "provider": "qdrant",
                "error": str(e)
            }


# ==================== Vector Store Factory ====================
def get_vector_store() -> BaseVectorStore:
    """Get configured vector store instance."""
    if settings.VECTOR_DB_PROVIDER == VectorDBProvider.WEAVIATE:
        return WeaviateStore()
    elif settings.VECTOR_DB_PROVIDER == VectorDBProvider.QDRANT:
        return QdrantStore()
    else:
        return WeaviateStore()  # Default


# ==================== Semantic Search Service ====================
class SemanticSearchService:
    """
    High-level semantic search service.
    
    Combines embedding generation with vector search.
    """
    
    def __init__(
        self,
        vector_store: Optional[BaseVectorStore] = None,
        embedding_provider: Optional[EmbeddingProvider] = None
    ):
        self.vector_store = vector_store or get_vector_store()
        self.embedding_provider = embedding_provider or EmbeddingProvider()
    
    async def index_documents(
        self,
        collection: str,
        documents: List[Dict[str, Any]],
        content_field: str = "content"
    ) -> List[str]:
        """
        Index documents with automatic embedding generation.
        
        Args:
            collection: Collection name
            documents: List of documents with content
            content_field: Field containing text to embed
            
        Returns:
            List of inserted document IDs
        """
        # Extract content for embedding
        contents = [doc.get(content_field, "") for doc in documents]
        
        # Generate embeddings
        embedding_result = await self.embedding_provider.embed(contents)
        
        # Prepare chunks
        chunks = []
        for i, doc in enumerate(documents):
            chunks.append(DocumentChunk(
                id=doc.get("id", str(uuid.uuid4())),
                content=contents[i],
                metadata={k: v for k, v in doc.items() if k != content_field},
                embedding=embedding_result.embeddings[i]
            ))
        
        # Insert
        return await self.vector_store.insert(collection, chunks)
    
    async def search(
        self,
        collection: str,
        query: str,
        limit: int = 10,
        filters: Optional[Dict] = None
    ) -> List[SearchResult]:
        """
        Search by natural language query.
        
        Args:
            collection: Collection to search
            query: Natural language query
            limit: Max results
            filters: Metadata filters
            
        Returns:
            Ranked search results
        """
        # Generate query embedding
        query_embedding = await self.embedding_provider.embed_single(query)
        
        # Search
        return await self.vector_store.search(
            collection=collection,
            query_embedding=query_embedding,
            limit=limit,
            filters=filters
        )
    
    async def search_judgments(
        self,
        query: str,
        court: Optional[str] = None,
        limit: int = 10
    ) -> List[SearchResult]:
        """Search legal judgments."""
        filters = {}
        if court:
            filters["court"] = court
        
        return await self.search(
            collection="judgments",
            query=query,
            limit=limit,
            filters=filters if filters else None
        )
    
    async def search_statutes(
        self,
        query: str,
        act_title: Optional[str] = None,
        limit: int = 10
    ) -> List[SearchResult]:
        """Search statute sections."""
        filters = {}
        if act_title:
            filters["act_title"] = act_title
        
        return await self.search(
            collection="statutes",
            query=query,
            limit=limit,
            filters=filters if filters else None
        )


# Global service instance
semantic_search = SemanticSearchService()
