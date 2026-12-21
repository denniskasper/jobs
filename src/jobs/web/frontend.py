"""The built single-page app, served beside the API that feeds it."""

import re
from pathlib import Path

from starlette.datastructures import Headers
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse, Response
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Receive, Scope, Send

# Addresses that are never one of the app's pages, so that one which is not there says so.
_NOT_PAGES = re.compile(r"(api|assets|static)(/|$)")

# What a browser says of a request another site made it send.
_FROM_ELSEWHERE = ("cross-site", "same-site")

_READING = ("GET", "HEAD", "OPTIONS")


class Frontend(StaticFiles):
    """The files Vite built. Every address that is no file is a page of the app, which reads the
    address itself, so the one document is served for it. What Vite names after its content is kept
    by the browser for good, and everything else is asked for again."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        if scope["method"] not in _READING and _NOT_PAGES.match(path):
            raise HTTPException(404)
        if path == "favicon.ico":
            # Browsers and tools ask for this path whatever icon a page links.
            path = "static/favicon.svg"
        try:
            response = await super().get_response("index.html" if path == "." else path, scope)
        except HTTPException as error:
            if error.status_code != 404 or _NOT_PAGES.match(path):
                raise
            response = await super().get_response("index.html", scope)
        response.headers["Cache-Control"] = (
            "public, max-age=31536000, immutable" if path.startswith("assets/") else "no-cache"
        )
        return response


class SameOriginOnly:
    """Refuses a change another site's page asks for. Nobody signs in to this service, so whatever
    reaches it is obeyed, and a page anywhere can make the applicant's browser reach it. Browsers
    say where a request comes from; what is no browser says nothing and is let through."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] == "http"
            and scope["method"] not in _READING
            and Headers(scope=scope).get("sec-fetch-site") in _FROM_ELSEWHERE
        ):
            refused = JSONResponse({"detail": "Asked for by another site."}, status_code=403)
            await refused(scope, receive, send)
            return
        await self.app(scope, receive, send)


def is_built(directory: Path) -> bool:
    return (directory / "index.html").is_file()
