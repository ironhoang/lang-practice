import grpc
import auth_pb2
import auth_pb2_grpc

from app.core.security import decode_token


class AuthServicer(auth_pb2_grpc.AuthServiceServicer):
    async def VerifyToken(self, request: auth_pb2.VerifyTokenRequest, context):
        payload = decode_token(request.token)
        if not payload or payload.get("type") != "access":
            return auth_pb2.VerifyTokenResponse(user_id="", username="", is_valid=False)
        return auth_pb2.VerifyTokenResponse(
            user_id=payload["sub"],
            username=payload["username"],
            is_valid=True,
        )


async def start_grpc_server() -> grpc.aio.Server:
    server = grpc.aio.server()
    auth_pb2_grpc.add_AuthServiceServicer_to_server(AuthServicer(), server)
    server.add_insecure_port("[::]:50051")
    await server.start()
    return server
