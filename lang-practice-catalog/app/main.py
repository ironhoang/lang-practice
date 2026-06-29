from fastapi import FastAPI

from app.routers.catalog import router

app = FastAPI(title="Catalog Service", version="1.0.0")

app.include_router(router)
