import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .database import Base, engine
from .routers import router

Base.metadata.create_all(bind=engine)
app = FastAPI(title="NusukCode API", version="0.1.0")
origins = [v.strip() for v in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if v.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True, allow_methods=["GET", "POST"], allow_headers=["*"])
app.include_router(router)

@app.get("/")
def root():
    return {"app": "NusukCode API", "status": "ok", "version": "0.1.0"}

@app.get("/health")
def health():
    return {"status": "healthy"}
