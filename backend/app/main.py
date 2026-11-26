from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.api.v1.router import api_router
from app.db.base import Base, engine
from app.core.config import get_settings
from app.storage.local_storage import UPLOAD_DIR

# Register all SQLAlchemy models (Module 1 + Module 2)
import app.models.user  # noqa: F401
import app.models.document  # noqa: F401
import app.models.legal_models  # noqa: F401

settings = get_settings()

# Create tables
Base.metadata.create_all(bind=engine)

# Ensure uploads directory exists
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="AI Legal Assistant", version="1.0.0")


@app.on_event("startup")
def ensure_upload_dir() -> None:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve uploaded files (for dev/debug — in production, use nginx)
app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")

app.include_router(api_router, prefix="/api/v1")

@app.get("/health")
def health():
    return {"status": "ok"}