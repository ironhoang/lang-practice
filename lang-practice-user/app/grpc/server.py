import uuid

import grpc
import user_pb2
import user_pb2_grpc

from app.database import AsyncSessionLocal
from app.models.user import UserProfile


class UserServicer(user_pb2_grpc.UserServiceServicer):
    async def CreateProfile(self, request: user_pb2.CreateProfileRequest, context):
        async with AsyncSessionLocal() as db:
            profile = UserProfile(
                id=uuid.UUID(request.user_id),
                username=request.username,
                display_name=request.display_name,
            )
            db.add(profile)
            try:
                await db.commit()
            except Exception:
                await db.rollback()
                context.set_code(grpc.StatusCode.ALREADY_EXISTS)
                context.set_details("Profile đã tồn tại")
                return user_pb2.CreateProfileResponse(user_id=request.user_id, success=False)

        return user_pb2.CreateProfileResponse(user_id=request.user_id, success=True)


async def start_grpc_server() -> grpc.aio.Server:
    server = grpc.aio.server()
    user_pb2_grpc.add_UserServiceServicer_to_server(UserServicer(), server)
    server.add_insecure_port("[::]:50052")
    await server.start()
    return server
