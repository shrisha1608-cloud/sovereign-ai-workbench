from starlette.responses import JSONResponse

from app.core.config import settings

DRAIN_LIMIT = 100 * 1024 * 1024

class BodySizeLimitMiddleware:
    """Refuse oversized requests before the body is parsed or written to disk.

    The server never reads more than Content-Length, so checking the header is enough.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = dict(scope["headers"])
            error = None
            if b"transfer-encoding" in headers:
                error = (411, "Send a Content-Length header")
            # 1 MB of headroom for the multipart wrapper around the file
            elif int(headers.get(b"content-length", 0)) > (settings.MAX_UPLOAD_MB + 1) * 1024 * 1024:
                error = (413, f"The file is larger than the {settings.MAX_UPLOAD_MB} MB limit")
            if error:
                # Closing mid-upload shows up as a connection error instead of this answer,
                # so first read and discard bodies of a size the frontend can pass on.
                if error[0] == 413 and int(headers[b"content-length"]) <= DRAIN_LIMIT:
                    while (await receive()).get("more_body"):
                        pass
                response = JSONResponse({"detail": error[1]}, status_code=error[0], headers={"Connection": "close"})
                return await response(scope, receive, send)
        await self.app(scope, receive, send)
