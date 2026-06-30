from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import engine
from app.middleware.auth import JWTAuthMiddleware
from app.routers import auth, catalog, progress, users


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await engine.dispose()


app = FastAPI(title="Lang Practice", version="1.0.0", lifespan=lifespan)

# CORSMiddleware phải add trước JWTAuthMiddleware (Starlette apply theo thứ tự ngược)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(JWTAuthMiddleware)

app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(users.router, prefix="/users", tags=["users"])
app.include_router(catalog.router, prefix="/catalog", tags=["catalog"])
app.include_router(progress.router, prefix="/progress", tags=["progress"])


@app.get("/health", tags=["health"])
async def health():
    return {"status": "ok"}
