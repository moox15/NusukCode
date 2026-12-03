import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .routers import router
from .admin import router as admin_router
from .rate_limit import RateLimitMiddleware, close_redis_client
app = FastAPI(title="NusukCode API", version="0.3.0", description="Community NG code platform API")
app.add_middleware(RateLimitMiddleware)
origins = [v.strip() for v in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if v.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["*"],
)
app.include_router(router)
app.include_router(admin_router)

@app.get("/")
def root():
    return {"app": "NusukCode API", "status": "ok", "version": "0.3.0"}

@app.get("/health")
def health():
    return {"status": "healthy"}


@app.on_event("shutdown")
async def shutdown_resources():
    await close_redis_client()
