from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.grpc.server import start_grpc_server
from app.routers.users import router as users_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # gRPC server vẫn chạy để auth-service gọi CreateProfile
    grpc_server = await start_grpc_server()
    yield
    await grpc_server.stop(grace=5)


app = FastAPI(title="User Service", version="1.0.0", lifespan=lifespan)

app.include_router(users_router)
