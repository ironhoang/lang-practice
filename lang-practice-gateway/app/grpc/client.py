import grpc
import auth_pb2
import auth_pb2_grpc

from app.config import settings


class AuthServiceClient:
    def __init__(self):
        self.channel = grpc.aio.insecure_channel(settings.AUTH_GRPC_ADDRESS)
        self.stub = auth_pb2_grpc.AuthServiceStub(self.channel)

    async def verify_token(self, token: str) -> auth_pb2.VerifyTokenResponse:
        return await self.stub.VerifyToken(auth_pb2.VerifyTokenRequest(token=token))

    async def close(self):
        await self.channel.close()


auth_client = AuthServiceClient()
