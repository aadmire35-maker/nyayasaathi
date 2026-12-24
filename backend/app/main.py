from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import CORS_ORIGINS, LLM_API_KEY, LLM_MODEL, LLM_PROVIDER
from .database import Base, SessionLocal, engine
from .routers import advocates_govt_admin, auth_dashboard, cases_student_laws, documents_ai, land_gps
from .seed import seed_database
from .services.ocr_service import get_ocr_capabilities

FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="NyayaSaathi API",
    description="AI-Powered Legal Assistance, Case Intelligence & Karnataka Land Verification Platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/v1/info")
def root_info():
    return {
        "service": "NyayaSaathi API",
        "status": "ok",
        "api_docs": "/docs",
        "health": "/api/v1/health",
        "system_status": "/api/v1/system/status",
    }


@app.get("/health")
@app.get("/api/v1/health")
def health():
    return {
        "status": "ok",
        "service": "NyayaSaathi API",
        "version": "1.0.0",
        "scope": "Karnataka, India",
    }


@app.get("/api/v1/system/status")
def system_status():
    ocr = get_ocr_capabilities()
    llm_ok = LLM_PROVIDER in ("gemini", "openai", "groq") and bool(LLM_API_KEY)
    return {
        "backend_api": "online",
        "database": "connected",
        "ocr": ocr,
        "llm": {
            "provider": LLM_PROVIDER if llm_ok else "local_rag_only",
            "model": LLM_MODEL or ("gemini-2.5-flash" if LLM_PROVIDER == "gemini" else "default"),
            "external_llm_enabled": llm_ok,
        },
        "official_govt_apis": {
            "bhoomi": "manual_guided_upload",
            "dishaank": "manual_guided_upload",
            "kaveri": "manual_guided_upload",
            "ecourts": "manual_guided_upload",
            "gda": "manual_guided_upload",
        },
        "env_hint": "To enable Gemini/OpenAI/Groq chat & Gemini Vision OCR, copy .env.example to backend/.env, set LLM_PROVIDER and LLM_API_KEY, and restart uvicorn.",
    }


app.include_router(auth_dashboard.router, prefix="/api/v1")
app.include_router(documents_ai.router, prefix="/api/v1")
app.include_router(land_gps.router, prefix="/api/v1")
app.include_router(cases_student_laws.router, prefix="/api/v1")
app.include_router(advocates_govt_admin.router, prefix="/api/v1")

# --- Single-Link Production / Tunnel Hosting: serve built React SPA if present ---
if FRONTEND_DIST.exists() and (FRONTEND_DIST / "index.html").exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path in ("docs", "redoc", "openapi.json", "health"):
            raise HTTPException(status_code=404, detail="Not Found")
        candidate = (FRONTEND_DIST / full_path).resolve()
        if full_path and candidate.is_file() and FRONTEND_DIST.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
