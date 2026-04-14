"""
LawGent Startup Script
======================

One-click setup for the entire LawGent system.
Handles:
- Environment verification
- Database setup
- AI engine health check
- Initial data seeding
"""

import asyncio
import os
import sys
import subprocess
from pathlib import Path
from datetime import datetime

# Colors for terminal output
class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    END = '\033[0m'
    BOLD = '\033[1m'


def print_header(text: str):
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*60}{Colors.END}")
    print(f"{Colors.HEADER}{Colors.BOLD}  {text}{Colors.END}")
    print(f"{Colors.HEADER}{Colors.BOLD}{'='*60}{Colors.END}\n")


def print_step(step: int, text: str):
    print(f"{Colors.BLUE}[{step}]{Colors.END} {text}")


def print_success(text: str):
    print(f"  {Colors.GREEN}✓{Colors.END} {text}")


def print_error(text: str):
    print(f"  {Colors.RED}✗{Colors.END} {text}")


def print_warning(text: str):
    print(f"  {Colors.YELLOW}⚠{Colors.END} {text}")


def check_python_version():
    """Check Python version is 3.10+"""
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 10):
        print_error(f"Python 3.10+ required, found {version.major}.{version.minor}")
        return False
    print_success(f"Python {version.major}.{version.minor}.{version.micro}")
    return True


def check_env_file():
    """Check if .env file exists"""
    env_path = Path(__file__).parent.parent / ".env"
    if not env_path.exists():
        print_warning(".env file not found, creating from template...")
        
        env_content = """# LawGent Environment Configuration
# Generated on {date}

# Environment
ENVIRONMENT=development
DEBUG=true

# Security
SECRET_KEY=your-super-secret-key-change-in-production-{random}
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Database (PostgreSQL)
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/lawgent

# Or MySQL
# DATABASE_URL=mysql+aiomysql://root:password@localhost:3306/lawgent

# AI Engine (Ollama - Development)
AI_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1:8b

# AI Engine (vLLM - Production)
# AI_PROVIDER=vllm
# VLLM_API_URL=http://localhost:8000
# LLAMA_MODEL_NAME=meta-llama/Llama-3.1-405B-Instruct

# Vector Store (Weaviate)
WEAVIATE_URL=http://localhost:8080
WEAVIATE_CLASS_PREFIX=LawGent

# CORS
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000

# File Storage
UPLOAD_DIR=./uploads
MAX_UPLOAD_SIZE=104857600
""".format(
            date=datetime.now().isoformat(),
            random=os.urandom(16).hex()
        )
        
        with open(env_path, 'w') as f:
            f.write(env_content)
        
        print_success(f".env file created at {env_path}")
        print_warning("Please update the .env file with your actual configuration")
        return False
    
    print_success(".env file found")
    return True


def check_ollama():
    """Check if Ollama is installed and running"""
    try:
        import httpx
        response = httpx.get("http://localhost:11434/api/tags", timeout=5)
        if response.status_code == 200:
            models = response.json().get("models", [])
            model_names = [m.get("name", "") for m in models]
            
            # Check for required model
            required_model = "llama3.1:8b"
            if any(required_model in m for m in model_names):
                print_success(f"Ollama running with {required_model}")
                return True
            else:
                print_warning(f"Ollama running but {required_model} not found")
                print(f"    Available models: {', '.join(model_names[:5])}")
                print(f"    Run: ollama pull {required_model}")
                return False
        else:
            print_warning("Ollama not responding")
            return False
    except Exception as e:
        print_warning(f"Ollama not available: {str(e)[:50]}")
        print("    Install Ollama: https://ollama.ai/download")
        return False


def check_database():
    """Check database connection"""
    try:
        from dotenv import load_dotenv
        load_dotenv()
        
        import asyncio
        from sqlalchemy.ext.asyncio import create_async_engine
        from sqlalchemy import text
        
        db_url = os.getenv("DATABASE_URL", "")
        
        async def test_connection():
            engine = create_async_engine(db_url)
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            await engine.dispose()
            return True
        
        asyncio.run(test_connection())
        print_success("Database connection successful")
        return True
        
    except Exception as e:
        print_error(f"Database connection failed: {str(e)[:50]}")
        return False


def check_weaviate():
    """Check Weaviate vector store"""
    try:
        import httpx
        response = httpx.get("http://localhost:8080/v1/.well-known/ready", timeout=5)
        if response.status_code == 200:
            print_success("Weaviate vector store running")
            return True
        else:
            print_warning("Weaviate not ready")
            return False
    except Exception as e:
        print_warning(f"Weaviate not available: {str(e)[:50]}")
        print("    Run: docker-compose up weaviate")
        return False


async def run_migrations():
    """Run database migrations"""
    print_step(5, "Running database migrations...")
    
    try:
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from scripts.migrate_db import create_tables
        await create_tables()
        print_success("Database migrations complete")
        return True
    except Exception as e:
        print_error(f"Migration failed: {e}")
        return False


def install_dependencies():
    """Install Python dependencies"""
    print_step(2, "Installing dependencies...")
    
    try:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "-r", "requirements.txt", "-q"],
            check=True,
            cwd=Path(__file__).parent.parent
        )
        print_success("Dependencies installed")
        return True
    except subprocess.CalledProcessError as e:
        print_error(f"Failed to install dependencies: {e}")
        return False


def main():
    print_header("LawGent System Startup")
    
    print(f"Starting at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Working directory: {os.getcwd()}")
    
    all_checks_passed = True
    
    # Step 1: Python version
    print_step(1, "Checking Python version...")
    if not check_python_version():
        all_checks_passed = False
    
    # Step 2: Install dependencies (optional)
    # Uncomment if you want auto-install
    # install_dependencies()
    
    # Step 3: Environment file
    print_step(3, "Checking environment configuration...")
    if not check_env_file():
        all_checks_passed = False
    
    # Load environment
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        print_warning("python-dotenv not installed")
    
    # Step 4: Database
    print_step(4, "Checking database connection...")
    if not check_database():
        all_checks_passed = False
    
    # Step 5: Migrations
    asyncio.run(run_migrations())
    
    # Step 6: Ollama AI
    print_step(6, "Checking AI engine (Ollama)...")
    check_ollama()
    
    # Step 7: Vector store
    print_step(7, "Checking vector store (Weaviate)...")
    check_weaviate()
    
    # Final summary
    print_header("Startup Complete")
    
    if all_checks_passed:
        print(f"{Colors.GREEN}All core checks passed!{Colors.END}")
        print("\nTo start the backend:")
        print(f"  {Colors.BLUE}cd backend && uvicorn app.main:app --reload{Colors.END}")
        print("\nTo start the frontend:")
        print(f"  {Colors.BLUE}cd frontend && npm run dev{Colors.END}")
        print("\nAPI Documentation:")
        print(f"  {Colors.BLUE}http://localhost:8000/docs{Colors.END}")
        print("\nFrontend:")
        print(f"  {Colors.BLUE}http://localhost:3000{Colors.END}")
    else:
        print(f"{Colors.YELLOW}Some checks failed. Please fix the issues above.{Colors.END}")
    
    print()


if __name__ == "__main__":
    main()
