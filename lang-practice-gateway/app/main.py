from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.core.proxy import handle, _http_client
from app.grpc.client import auth_client


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await auth_client.close()
    await _http_client.aclose()


app = FastAPI(title="API Gateway", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5001",
                   "http://localhost:5173", "http://localhost:5174",
                   "http://localhost:5175", "http://localhost:5176",
                   "http://localhost:5177"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
async def gateway(request: Request):
    return await handle(request)
