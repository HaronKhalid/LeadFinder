import sys
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.config import settings
from app.database import init_db
from app.api.api import api_router

# Ensure Scraper directory is available in sys.path
scraper_path = str(settings.SCRAPER_DIR.resolve())
if scraper_path not in sys.path and Path(scraper_path).exists():
    sys.path.insert(0, scraper_path)

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


# No CORS middleware on purpose: the dashboard is served from the same origin, and
# allowing other origins would let any website call this local API.
app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.PROJECT_VERSION,
    description="LeadFinder — Local-business discovery, enrichment, and lead intelligence platform",
    lifespan=lifespan,
)

# Mount API routes
app.include_router(api_router, prefix=settings.API_V1_STR)

# Healthcheck
@app.get("/api/health")
def healthcheck():
    return {
        "status": "healthy",
        "platform": "LeadFinder",
        "version": settings.PROJECT_VERSION,
        "default_provider": settings.DEFAULT_PROVIDER,
    }

# Mount Frontend directory
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/")
    def serve_index():
        index_file = FRONTEND_DIR / "index.html"
        if index_file.exists():
            return FileResponse(index_file)
        return {"message": "LeadFinder API Running. Frontend index.html not found."}
