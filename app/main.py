from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.routers import approval, businesses, sync

settings = get_settings()

app = FastAPI(
    title="Business Listing Service",
    description=(
        "Backend for the SMB online presence sync platform. Syncs canonical "
        "business data (info, hours, social URLs, payment methods, languages) "
        "to Google Business Profile, Meta, and Bing — gated behind an agent "
        "approval workflow."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(businesses.router)
app.include_router(approval.router)
app.include_router(sync.router)


@app.get("/health", tags=["meta"])
async def health_check():
    return {"status": "ok", "environment": settings.environment}
