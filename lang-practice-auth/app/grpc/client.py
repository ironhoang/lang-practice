import grpc
import user_pb2
import user_pb2_grpc

from app.config import settings


class UserServiceClient:
    def __init__(self):
        self.channel = grpc.aio.insecure_channel(settings.USER_GRPC_ADDRESS)
        self.stub = user_pb2_grpc.UserServiceStub(self.channel)

    async def create_profile(self, user_id: str, username: str, display_name: str) -> bool:
        response = await self.stub.CreateProfile(
            user_pb2.CreateProfileRequest(
                user_id=user_id,
                username=username,
                display_name=display_name,
            )
        )
        return response.success

    async def close(self):
        await self.channel.close()


user_service_client = UserServiceClient()
