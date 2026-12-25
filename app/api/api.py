from fastapi import APIRouter
from app.api.routes.searches import router as searches_router
from app.api.routes.businesses import router as businesses_router
from app.api.routes.leads import router as leads_router
from app.api.routes.exports import router as exports_router
from app.api.routes.stats import router as stats_router

api_router = APIRouter()

api_router.include_router(searches_router)
api_router.include_router(businesses_router)
api_router.include_router(leads_router)
api_router.include_router(exports_router)
api_router.include_router(stats_router)
