import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from app.database import AsyncSessionLocal
from app.routers.submissions import router as submissions_router
from app.services.storage import ensure_bucket


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with AsyncSessionLocal() as session:
        await session.execute(text("SELECT 1"))
    await asyncio.to_thread(ensure_bucket)
    yield


app = FastAPI(title="Audio Service", version="1.0.0", lifespan=lifespan)

app.include_router(submissions_router)


@app.get("/health")
async def health():
    return {"status": "ok"}
