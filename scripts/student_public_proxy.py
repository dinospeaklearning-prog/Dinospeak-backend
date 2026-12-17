"""Restricted Student-Only Reverse Proxy for DinoSpeak Public Cloudflare Tunnel.

Strictly allowlists Student web pages, static Student bundle assets, and Student backend APIs.
Blocks all Admin routes (/admin, /api/v1/admin/*), API docs (/docs, /openapi.json), source maps,
dotfiles, private storage/backup paths, and path-traversal attempts with HTTP 403 Forbidden.
"""

from __future__ import annotations

import asyncio
import http.client
import mimetypes
import os
from pathlib import Path
from urllib.parse import unquote

from fastapi import FastAPI, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
import websockets

ROOT_DIR = Path(__file__).resolve().parents[2]
WEB_DIST_DIR = (ROOT_DIR / "frontend" / "web" / "dist").resolve()

BACKEND_HOST = os.environ.get("DINOSPEAK_PROXY_BACKEND_HOST", "127.0.0.1")
BACKEND_PORT = int(os.environ.get("DINOSPEAK_PROXY_BACKEND_PORT", "8000"))

ALLOWED_STUDENT_PAGES = {
    "/",
    "/index.html",
    "/login",
    "/register",
    "/learn",
    "/notes",
    "/games",
    "/speak",
}

ALLOWED_API_PREFIXES = (
    "/api/v1/health",
    "/api/v1/students/",
    "/api/v1/student/",
    "/api/v1/academy/media/",
    "/api/v1/academy/assets/",
)

FORBIDDEN_SUBSTRINGS = (
    "..",
    "\x00",
    "/.env",
    "/.git",
    "/.expo",
    "/backend",
    "/storage",
    "/backups",
    "/alembic",
    "requirements.txt",
    ".sql",
    ".py",
    ".pyc",
    ".map",
    "/docs",
    "/redoc",
    "/openapi.json",
    "/_sitemap",
    "/sitemap",
)

HOP_BY_HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
    "content-length",
    "content-encoding",
}

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "SAMEORIGIN",
    "Referrer-Policy": "same-origin",
    "Permissions-Policy": "microphone=(self), camera=(self)",
}


def _normalize_decoded_path(raw_path: str) -> str:
    cur = raw_path.replace("\\", "/")
    for _ in range(3):
        nxt = unquote(cur).replace("\\", "/")
        if nxt == cur:
            break
        cur = nxt
    return cur


def _is_explicitly_blocked(raw_path: str) -> bool:
    norm = _normalize_decoded_path(raw_path).lower()
    if any(tok in norm for tok in FORBIDDEN_SUBSTRINGS):
        return True
    segments = [seg for seg in norm.split("/") if seg]
    if "admin" in segments:
        return True
    if norm.startswith("/api/v1/admin") or norm == "/admin" or norm.startswith("/admin/"):
        return True
    return False


def _is_allowed_api_path(path: str) -> bool:
    norm = _normalize_decoded_path(path)
    return any(norm == pref or norm.startswith(pref) for pref in ALLOWED_API_PREFIXES)


def _forbidden_response(detail: str = "Forbidden: restricted endpoint") -> JSONResponse:
    return JSONResponse(
        status_code=403,
        content={"error": {"code": 403, "message": detail}},
        headers={**SECURITY_HEADERS, "Cache-Control": "no-store"},
    )


def _resolve_safe_static_file(rel_path: str) -> Path | None:
    clean = rel_path.lstrip("/")
    if not clean or ".." in clean or clean.endswith(".map"):
        return None
    if not (clean.startswith("_expo/static/") or clean.startswith("assets/") or clean == "favicon.ico"):
        return None
    candidate = (WEB_DIST_DIR / clean).resolve()
    if not str(candidate).startswith(str(WEB_DIST_DIR)) or not candidate.is_file():
        return None
    return candidate


def _forward_http_sync(
    method: str,
    full_target: str,
    fwd_headers: dict[str, str],
    body: bytes,
) -> tuple[int, dict[str, str], bytes]:
    conn = http.client.HTTPConnection(BACKEND_HOST, BACKEND_PORT, timeout=60)
    try:
        conn.request(method, full_target, body=body if body else None, headers=fwd_headers)
        resp = conn.getresponse()
        raw_body = resp.read()
        out_headers: dict[str, str] = {}
        for k, v in resp.getheaders():
            lk = k.lower()
            if lk in HOP_BY_HOP_HEADERS:
                continue
            out_headers[k] = v
        return resp.status, out_headers, raw_body
    finally:
        conn.close()


proxy_app = FastAPI(
    title="DinoSpeak Student Public Gateway",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


@proxy_app.websocket("/api/v1/academy/ws/live/{class_id}")
async def proxy_live_ws(websocket: WebSocket, class_id: int) -> None:
    query = websocket.url.query
    qs = f"?{query}" if query else ""
    upstream_url = f"ws://{BACKEND_HOST}:{BACKEND_PORT}/api/v1/academy/ws/live/{class_id}{qs}"
    await websocket.accept()
    try:
        async with websockets.connect(upstream_url) as upstream:
            async def client_to_upstream() -> None:
                try:
                    while True:
                        data = await websocket.receive_text()
                        await upstream.send(data)
                except WebSocketDisconnect:
                    pass

            async def upstream_to_client() -> None:
                try:
                    async for msg in upstream:
                        if isinstance(msg, bytes):
                            await websocket.send_bytes(msg)
                        else:
                            await websocket.send_text(msg)
                except Exception:
                    pass

            await asyncio.gather(client_to_upstream(), upstream_to_client(), return_exceptions=True)
    except Exception:
        try:
            await websocket.close(code=1011)
        except Exception:
            pass


@proxy_app.api_route("/{full_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"])
async def student_gateway(request: Request, full_path: str = "") -> Response:
    raw_path = request.url.path or "/"
    if _is_explicitly_blocked(raw_path) or _is_explicitly_blocked(request.url.query or ""):
        return _forbidden_response("Access denied: this route is not publicly exposed.")

    norm_path = _normalize_decoded_path(raw_path)

    # 1. Restricted Student Backend API Pass-Through
    if norm_path.startswith("/api/"):
        if not _is_allowed_api_path(norm_path):
            return _forbidden_response("Access denied: API endpoint restricted to internal admin access.")

        target = norm_path
        if request.url.query:
            target = f"{norm_path}?{request.url.query}"

        fwd_headers: dict[str, str] = {}
        for h_name in ("authorization", "content-type", "accept", "range", "if-range", "cookie"):
            if h_name in request.headers:
                fwd_headers[h_name] = request.headers[h_name]
        fwd_headers["host"] = f"{BACKEND_HOST}:{BACKEND_PORT}"
        body = await request.body()

        try:
            status_code, resp_headers, resp_bytes = await asyncio.to_thread(
                _forward_http_sync,
                request.method,
                target,
                fwd_headers,
                body,
            )
        except Exception:
            return JSONResponse(
                status_code=502,
                content={"error": {"code": 502, "message": "Student backend service unavailable."}},
                headers=SECURITY_HEADERS,
            )

        merged_headers = {**resp_headers, **SECURITY_HEADERS}
        return Response(content=resp_bytes, status_code=status_code, headers=merged_headers)

    # Only GET/HEAD for frontend routes and static assets
    if request.method not in ("GET", "HEAD"):
        return _forbidden_response("Method not allowed on public frontend route.")

    # 2. Static Student Frontend Bundle & Images from dist/
    static_file = _resolve_safe_static_file(norm_path)
    if static_file is not None:
        media_type, _ = mimetypes.guess_type(str(static_file))
        return FileResponse(
            static_file,
            media_type=media_type or "application/octet-stream",
            headers={**SECURITY_HEADERS, "Cache-Control": "public, max-age=3600"},
        )

    # 3. Allowlisted Student SPA Pages (serve index.html cleanly)
    clean_route = "/" if norm_path == "/" else norm_path.rstrip("/")
    if clean_route in ALLOWED_STUDENT_PAGES:
        index_file = WEB_DIST_DIR / "index.html"
        if not index_file.is_file():
            return JSONResponse(status_code=503, content={"detail": "Frontend build unavailable."})
        return FileResponse(
            index_file,
            media_type="text/html; charset=utf-8",
            headers={**SECURITY_HEADERS, "Cache-Control": "no-store"},
        )

    # Reject any non-allowlisted public path cleanly with 403
    return _forbidden_response("Access denied: path not exposed on DinoSpeak Student Public Gateway.")
