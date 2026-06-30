import httpx
from fastapi import Request, Response
from fastapi.responses import JSONResponse

from app.config import settings
from app.grpc.client import auth_client

# Routes không cần JWT
PUBLIC_ROUTES = {
    ("POST", "/auth/register"),
    ("POST", "/auth/login"),
    ("POST", "/auth/refresh"),
}

SERVICE_MAP = {
    "/auth":     settings.AUTH_SERVICE_URL,
    "/users":    settings.USER_SERVICE_URL,
    "/catalog":  settings.CATALOG_SERVICE_URL,
    "/progress": settings.PROGRESS_SERVICE_URL,
    "/audio":    settings.AUDIO_SERVICE_URL,
}

# Timeout dài hơn cho audio upload (file tới 10MB)
_http_client = httpx.AsyncClient(timeout=httpx.Timeout(10.0, read=30.0))


def _resolve_target(path: str) -> str | None:
    for prefix, base_url in SERVICE_MAP.items():
        if path.startswith(prefix):
            stripped = path[len(prefix):] or "/"
            return base_url + stripped
    return None


async def handle(request: Request) -> Response:
    path = request.url.path
    method = request.method

    # Xác định service target
    target_url = _resolve_target(path)
    if not target_url:
        return JSONResponse({"detail": "Route không tồn tại"}, status_code=404)

    # Build forward headers — bỏ host để tránh conflict
    forward_headers = {
        k: v for k, v in request.headers.items()
        if k.lower() not in ("host", "content-length")
    }

    # Public routes — forward thẳng, không cần JWT
    if (method, path) not in PUBLIC_ROUTES:
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return JSONResponse({"detail": "Thiếu token xác thực"}, status_code=401)

        try:
            result = await auth_client.verify_token(auth_header[7:])
        except Exception:
            return JSONResponse({"detail": "Auth service không khả dụng"}, status_code=503)

        if not result.is_valid:
            return JSONResponse({"detail": "Token không hợp lệ hoặc đã hết hạn"}, status_code=401)

        # Gắn user info vào header — downstream services tin tưởng các header này
        forward_headers["X-User-Id"] = result.user_id
        forward_headers["X-Username"] = result.username
        # Bỏ Authorization — downstream không cần và không nên tự verify
        forward_headers.pop("authorization", None)

    try:
        upstream = await _http_client.request(
            method=method,
            url=target_url,
            headers=forward_headers,
            content=await request.body(),
            params=dict(request.query_params),
        )
    except httpx.ConnectError:
        return JSONResponse({"detail": "Service không khả dụng"}, status_code=503)

    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        media_type=upstream.headers.get("content-type"),
    )
