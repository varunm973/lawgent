"""
Self-Hosted AI Engine
=====================

Enterprise AI pipeline using self-hosted models:
- No data leaves your infrastructure
- Llama 3.1 405B via vLLM
- Custom fine-tuned models for Indian law
- Local embedding generation

NO THIRD-PARTY API CALLS - Complete data sovereignty.
"""

import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, AsyncIterator, Dict, List, Optional, Union

import httpx
import structlog
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import AIProvider, settings

logger = structlog.get_logger(__name__)


class ModelCapability(str, Enum):
    """Model capabilities."""
    CHAT = "chat"
    COMPLETION = "completion"
    EMBEDDING = "embedding"
    CODE = "code"
    ANALYSIS = "analysis"


@dataclass
class Message:
    """Chat message."""
    role: str  # system, user, assistant
    content: str
    name: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class GenerationConfig:
    """Generation parameters."""
    max_tokens: int = 4096
    temperature: float = 0.1  # Low for accuracy
    top_p: float = 0.9
    top_k: int = 50
    frequency_penalty: float = 0.0
    presence_penalty: float = 0.0
    stop_sequences: List[str] = field(default_factory=list)
    stream: bool = False


@dataclass
class GenerationResult:
    """Result from generation."""
    text: str
    model: str
    finish_reason: str
    usage: Dict[str, int]
    latency_ms: float
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class EmbeddingResult:
    """Result from embedding generation."""
    embeddings: List[List[float]]
    model: str
    dimension: int
    usage: Dict[str, int]


class BaseLLMProvider(ABC):
    """Base class for LLM providers."""
    
    @abstractmethod
    async def generate(
        self,
        messages: List[Message],
        config: Optional[GenerationConfig] = None,
        system_prompt: Optional[str] = None
    ) -> GenerationResult:
        """Generate completion."""
        pass
    
    @abstractmethod
    async def generate_stream(
        self,
        messages: List[Message],
        config: Optional[GenerationConfig] = None,
        system_prompt: Optional[str] = None
    ) -> AsyncIterator[str]:
        """Generate completion with streaming."""
        pass
    
    @abstractmethod
    async def embed(
        self,
        texts: List[str]
    ) -> EmbeddingResult:
        """Generate embeddings."""
        pass
    
    @abstractmethod
    async def health_check(self) -> Dict[str, Any]:
        """Check provider health."""
        pass


class VLLMProvider(BaseLLMProvider):
    """
    vLLM Provider for self-hosted Llama 3.1 405B.
    
    vLLM provides:
    - Continuous batching for high throughput
    - PagedAttention for efficient memory
    - OpenAI-compatible API
    """
    
    def __init__(self):
        self.base_url = settings.VLLM_API_URL
        self.model_name = settings.LLAMA_MODEL_NAME
        self.http_client = httpx.AsyncClient(
            timeout=120.0,  # Longer timeout for large models
            limits=httpx.Limits(max_keepalive_connections=10, max_connections=20)
        )
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.http_client.aclose()
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10)
    )
    async def generate(
        self,
        messages: List[Message],
        config: Optional[GenerationConfig] = None,
        system_prompt: Optional[str] = None
    ) -> GenerationResult:
        """Generate completion using vLLM OpenAI-compatible API."""
        import time
        
        config = config or GenerationConfig()
        start_time = time.time()
        
        # Build messages list
        formatted_messages = []
        
        if system_prompt:
            formatted_messages.append({
                "role": "system",
                "content": system_prompt
            })
        
        for msg in messages:
            formatted_messages.append({
                "role": msg.role,
                "content": msg.content
            })
        
        payload = {
            "model": self.model_name,
            "messages": formatted_messages,
            "max_tokens": config.max_tokens,
            "temperature": config.temperature,
            "top_p": config.top_p,
            "frequency_penalty": config.frequency_penalty,
            "presence_penalty": config.presence_penalty,
            "stream": False
        }
        
        if config.stop_sequences:
            payload["stop"] = config.stop_sequences
        
        try:
            response = await self.http_client.post(
                f"{self.base_url}/chat/completions",
                json=payload
            )
            response.raise_for_status()
            data = response.json()
            
            latency_ms = (time.time() - start_time) * 1000
            
            return GenerationResult(
                text=data["choices"][0]["message"]["content"],
                model=data.get("model", self.model_name),
                finish_reason=data["choices"][0].get("finish_reason", "unknown"),
                usage=data.get("usage", {}),
                latency_ms=latency_ms
            )
            
        except httpx.HTTPError as e:
            logger.error("vllm_generation_error", error=str(e))
            raise
    
    async def generate_stream(
        self,
        messages: List[Message],
        config: Optional[GenerationConfig] = None,
        system_prompt: Optional[str] = None
    ) -> AsyncIterator[str]:
        """Stream completion tokens."""
        config = config or GenerationConfig()
        
        formatted_messages = []
        if system_prompt:
            formatted_messages.append({"role": "system", "content": system_prompt})
        
        for msg in messages:
            formatted_messages.append({"role": msg.role, "content": msg.content})
        
        payload = {
            "model": self.model_name,
            "messages": formatted_messages,
            "max_tokens": config.max_tokens,
            "temperature": config.temperature,
            "top_p": config.top_p,
            "stream": True
        }
        
        try:
            async with self.http_client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                json=payload
            ) as response:
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str == "[DONE]":
                            break
                        
                        import json
                        try:
                            data = json.loads(data_str)
                            if "choices" in data and data["choices"]:
                                delta = data["choices"][0].get("delta", {})
                                if "content" in delta:
                                    yield delta["content"]
                        except json.JSONDecodeError:
                            continue
                            
        except Exception as e:
            logger.error("vllm_stream_error", error=str(e))
            raise
    
    async def embed(self, texts: List[str]) -> EmbeddingResult:
        """Generate embeddings - vLLM doesn't support embeddings, use separate service."""
        raise NotImplementedError("Use EmbeddingProvider for embeddings")
    
    async def health_check(self) -> Dict[str, Any]:
        """Check vLLM server health."""
        try:
            response = await self.http_client.get(f"{self.base_url}/health")
            return {
                "status": "healthy" if response.status_code == 200 else "unhealthy",
                "provider": "vllm",
                "model": self.model_name
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "provider": "vllm",
                "error": str(e)
            }


class OllamaProvider(BaseLLMProvider):
    """
    Ollama Provider for local development and smaller deployments.
    
    Supports various quantized models:
    - llama3.1:70b
    - mistral:7b
    - mixtral:8x7b
    """
    
    def __init__(self, model_name: Optional[str] = None):
        self.base_url = settings.OLLAMA_API_URL
        self.model_name = model_name or settings.OLLAMA_MODEL
        self.http_client = httpx.AsyncClient(
            timeout=300.0,  # Longer timeout for CPU inference
            limits=httpx.Limits(max_keepalive_connections=5, max_connections=10)
        )
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.http_client.aclose()
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10)
    )
    async def generate(
        self,
        messages: List[Message],
        config: Optional[GenerationConfig] = None,
        system_prompt: Optional[str] = None
    ) -> GenerationResult:
        """Generate completion using Ollama API."""
        import time
        
        config = config or GenerationConfig()
        start_time = time.time()
        
        # Build prompt
        formatted_messages = []
        if system_prompt:
            formatted_messages.append({"role": "system", "content": system_prompt})
        
        for msg in messages:
            formatted_messages.append({"role": msg.role, "content": msg.content})
        
        payload = {
            "model": self.model_name,
            "messages": formatted_messages,
            "options": {
                "temperature": config.temperature,
                "top_p": config.top_p,
                "top_k": config.top_k,
                "num_predict": config.max_tokens,
            },
            "stream": False
        }
        
        try:
            response = await self.http_client.post(
                f"{self.base_url}/api/chat",
                json=payload
            )
            response.raise_for_status()
            data = response.json()
            
            latency_ms = (time.time() - start_time) * 1000
            
            return GenerationResult(
                text=data["message"]["content"],
                model=data.get("model", self.model_name),
                finish_reason=data.get("done_reason", "stop"),
                usage={
                    "prompt_tokens": data.get("prompt_eval_count", 0),
                    "completion_tokens": data.get("eval_count", 0),
                    "total_tokens": data.get("prompt_eval_count", 0) + data.get("eval_count", 0)
                },
                latency_ms=latency_ms
            )
            
        except httpx.HTTPError as e:
            logger.error("ollama_generation_error", error=str(e))
            raise
    
    async def generate_stream(
        self,
        messages: List[Message],
        config: Optional[GenerationConfig] = None,
        system_prompt: Optional[str] = None
    ) -> AsyncIterator[str]:
        """Stream completion tokens."""
        config = config or GenerationConfig()
        
        formatted_messages = []
        if system_prompt:
            formatted_messages.append({"role": "system", "content": system_prompt})
        
        for msg in messages:
            formatted_messages.append({"role": msg.role, "content": msg.content})
        
        payload = {
            "model": self.model_name,
            "messages": formatted_messages,
            "options": {
                "temperature": config.temperature,
                "num_predict": config.max_tokens,
            },
            "stream": True
        }
        
        try:
            async with self.http_client.stream(
                "POST",
                f"{self.base_url}/api/chat",
                json=payload
            ) as response:
                import json
                async for line in response.aiter_lines():
                    if line:
                        try:
                            data = json.loads(line)
                            if "message" in data and "content" in data["message"]:
                                yield data["message"]["content"]
                            if data.get("done", False):
                                break
                        except json.JSONDecodeError:
                            continue
                            
        except Exception as e:
            logger.error("ollama_stream_error", error=str(e))
            raise
    
    async def embed(self, texts: List[str]) -> EmbeddingResult:
        """Generate embeddings using Ollama."""
        embeddings = []
        
        for text in texts:
            try:
                response = await self.http_client.post(
                    f"{self.base_url}/api/embeddings",
                    json={"model": "nomic-embed-text", "prompt": text}
                )
                response.raise_for_status()
                data = response.json()
                embeddings.append(data["embedding"])
            except Exception as e:
                logger.error("ollama_embedding_error", error=str(e))
                embeddings.append([0.0] * 768)  # Fallback
        
        return EmbeddingResult(
            embeddings=embeddings,
            model="nomic-embed-text",
            dimension=768,
            usage={"total_tokens": sum(len(t.split()) for t in texts)}
        )
    
    async def health_check(self) -> Dict[str, Any]:
        """Check Ollama server health."""
        try:
            response = await self.http_client.get(f"{self.base_url}/api/tags")
            return {
                "status": "healthy" if response.status_code == 200 else "unhealthy",
                "provider": "ollama",
                "model": self.model_name
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "provider": "ollama",
                "error": str(e)
            }


class EmbeddingProvider:
    """
    Self-hosted embedding generation using BAAI/bge-large-en-v1.5.
    
    Runs locally via sentence-transformers or TEI (Text Embedding Inference).
    """
    
    def __init__(self):
        self.model_name = settings.EMBEDDING_MODEL_NAME
        self.dimension = settings.EMBEDDING_DIMENSION
        self._model = None
    
    def _load_model(self):
        """Lazy load embedding model."""
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
                self._model = SentenceTransformer(self.model_name)
                logger.info("embedding_model_loaded", model=self.model_name)
            except Exception as e:
                logger.error("embedding_model_load_error", error=str(e))
                raise
        return self._model
    
    async def embed(
        self,
        texts: List[str],
        batch_size: int = 32
    ) -> EmbeddingResult:
        """
        Generate embeddings for texts.
        
        Args:
            texts: List of texts to embed
            batch_size: Batch size for processing
            
        Returns:
            EmbeddingResult with embeddings
        """
        model = self._load_model()
        
        # Run in thread pool to not block async loop
        import asyncio
        loop = asyncio.get_event_loop()
        
        embeddings = await loop.run_in_executor(
            None,
            lambda: model.encode(
                texts,
                batch_size=batch_size,
                normalize_embeddings=True,
                show_progress_bar=False
            ).tolist()
        )
        
        return EmbeddingResult(
            embeddings=embeddings,
            model=self.model_name,
            dimension=self.dimension,
            usage={"total_tokens": sum(len(t.split()) for t in texts)}
        )
    
    async def embed_single(self, text: str) -> List[float]:
        """Embed single text."""
        result = await self.embed([text])
        return result.embeddings[0]


# ==================== AI Engine Factory ====================
class AIEngine:
    """
    Main AI Engine factory and interface.
    
    Automatically selects appropriate provider based on configuration.
    """
    
    def __init__(self):
        self._llm_provider: Optional[BaseLLMProvider] = None
        self._embedding_provider: Optional[EmbeddingProvider] = None
    
    def _get_llm_provider(self) -> BaseLLMProvider:
        """Get or create LLM provider based on config."""
        if self._llm_provider is None:
            if settings.AI_PROVIDER == AIProvider.VLLM:
                self._llm_provider = VLLMProvider()
            elif settings.AI_PROVIDER == AIProvider.OLLAMA:
                self._llm_provider = OllamaProvider()
            elif settings.AI_PROVIDER == AIProvider.SELF_HOSTED_LLAMA:
                self._llm_provider = VLLMProvider()  # Default to vLLM for Llama
            else:
                self._llm_provider = OllamaProvider()  # Fallback
        
        return self._llm_provider
    
    def _get_embedding_provider(self) -> EmbeddingProvider:
        """Get or create embedding provider."""
        if self._embedding_provider is None:
            self._embedding_provider = EmbeddingProvider()
        return self._embedding_provider
    
    async def generate(
        self,
        messages: List[Message],
        config: Optional[GenerationConfig] = None,
        system_prompt: Optional[str] = None
    ) -> GenerationResult:
        """Generate completion."""
        provider = self._get_llm_provider()
        return await provider.generate(messages, config, system_prompt)
    
    async def generate_stream(
        self,
        messages: List[Message],
        config: Optional[GenerationConfig] = None,
        system_prompt: Optional[str] = None
    ) -> AsyncIterator[str]:
        """Stream completion."""
        provider = self._get_llm_provider()
        async for token in provider.generate_stream(messages, config, system_prompt):
            yield token
    
    async def embed(self, texts: List[str]) -> EmbeddingResult:
        """Generate embeddings."""
        provider = self._get_embedding_provider()
        return await provider.embed(texts)
    
    async def embed_single(self, text: str) -> List[float]:
        """Embed single text."""
        provider = self._get_embedding_provider()
        return await provider.embed_single(text)
    
    async def health_check(self) -> Dict[str, Any]:
        """Check all AI services health."""
        provider = self._get_llm_provider()
        llm_health = await provider.health_check()
        
        return {
            "llm": llm_health,
            "provider": settings.AI_PROVIDER.value,
            "embedding_model": settings.EMBEDDING_MODEL_NAME
        }


# Global AI engine instance
ai_engine = AIEngine()
