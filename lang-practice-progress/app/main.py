from fastapi import FastAPI

from app.routers.progress import router

app = FastAPI(title="Progress Service", version="1.0.0")

app.include_router(router)
