"""The web surface: a JSON API over the files on disk, and the single-page app that reads it.

The API answers under `/api/`, a page's worth at a time, so that a page is one request. Reading is
a GET and changes nothing. A change is a POST that answers with the page it was asked for from, as
it stands afterwards. What was not done answers with a Refusal: its status says what kind, and its
`detail` says why in words for the user.
"""

import asyncio
import contextlib
import sys
import time
from collections.abc import AsyncIterator, Callable
from pathlib import Path

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import JSONResponse, PlainTextResponse, Response

from jobs import __version__
from jobs.clock import Clock
from jobs.commits import Committer
from jobs.fetching import Network
from jobs.letters import Letters
from jobs.models import Model
from jobs.polling import Poller, Schedule
from jobs.printing import Printer
from jobs.proposals import Proposals
from jobs.records import AlreadyExists, NotCommitted, NotFound, Refused
from jobs.registrations import Registrations, Runner
from jobs.web import applications, documents, proposals, sources
from jobs.web.answers import Refusal, Shell, SourcesMarker
from jobs.web.frontend import Frontend, SameOriginOnly
from jobs.web.service import Service

_REFUSED = 422

_REFUSAL_STATUS_CODES: dict[type[Exception], int] = {
    NotFound: 404,
    AlreadyExists: 409,
    NotCommitted: 500,
}


def create_app(
    *,
    data_dir: Path,
    clock: Clock,
    network: Network,
    committer: Committer,
    model: Model,
    prose_model: Model | None = None,
    printer: Printer | None = None,
    sleep: Callable[[float], None] = time.sleep,
    schedule: Schedule | None = None,
    runner: Runner | None = None,
    development: bool = False,
    frontend: Path | None = None,
) -> FastAPI:
    """Build the service around its injected boundaries. Without a `prose_model` Letters are
    written by `model`, which registration asks. Without a `printer` no PDF of a Letter
    can be built, and the page says so. `sleep` is how the time between two
    requests to one host is waited out. Without a `schedule` a poll only runs when asked for.
    Without a `runner` a Registration waits until `app.state.registrations` is told to run the
    next one, and an answer about a Letter until `app.state.letters` is told to fetch it.
    `development` puts a banner on every page, so a dev server is never taken for the real one.
    `frontend` is the directory the single-page app was built into; without one only the API
    answers."""
    service = Service(
        data_dir=data_dir,
        clock=clock,
        network=network,
        committer=committer,
        model=model,
        printer=printer,
        sleep=sleep,
        poller=Poller(data_dir, committer, network, clock, sleep),
        proposals=Proposals(data_dir, committer, clock),
        registrations=Registrations(data_dir, committer, network, model, clock, sleep, runner),
        letters=Letters(data_dir, committer, prose_model or model, runner),
    )

    async def keep_polling(schedule: Schedule) -> None:
        while True:
            try:
                await run_in_threadpool(service.poller.poll_due, schedule.every)
            except Exception as error:
                # Deliberately everything: the schedule has to outlive any one run.
                print(f"jobs: a scheduled poll failed: {error}", file=sys.stderr)
            await asyncio.sleep(schedule.check_every)

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        polling = asyncio.create_task(keep_polling(schedule)) if schedule else None
        try:
            yield
        finally:
            if polling:
                polling.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await polling

    app = FastAPI(
        title="Job search",
        version=__version__,
        lifespan=lifespan,
        openapi_url="/api/openapi.json",
        # Both load their script from somebody else's host.
        docs_url=None,
        redoc_url=None,
        # The client's functions are named after the handlers.
        generate_unique_id_function=_named_after_the_handler,
        separate_input_output_schemas=False,
        # What the app is made of is text, and a phone on the move fetches a fifth of it.
        middleware=[Middleware(GZipMiddleware), Middleware(SameOriginOnly)],
        exception_handlers={
            Refused: _refuse,
            NotCommitted: _refuse,
            RequestValidationError: _refuse_malformed,
        },
    )
    api = APIRouter(
        prefix="/api",
        responses={
            status: {"model": Refusal, "description": "Not done"}
            for status in (_REFUSED, *_REFUSAL_STATUS_CODES.values())
        },
    )

    @api.get("/shell", tags=["shell"])
    def shell() -> Shell:
        shown = service.registrations.look()
        return Shell(
            today=clock().date(),
            version=__version__,
            development=development,
            not_pushed=committer.not_pushed(),
            proposals_new=service.proposals.look().new,
            sources_marker=SourcesMarker(to_be_read=any(each.to_be_cleared for each in shown))
            if shown
            else None,
        )

    for area in (applications, proposals, sources, documents):
        api.include_router(area.router(service))
    app.include_router(api)

    @app.api_route("/health", methods=["GET", "HEAD"], include_in_schema=False)
    def health() -> Response:
        # What the container's health check asks. A volume that failed to mount is the one
        # thing a running process cannot see from the inside any other way.
        if not data_dir.is_dir():
            return PlainTextResponse("no data directory", status_code=503)
        return PlainTextResponse("ok")

    if frontend is not None:
        app.mount("/", Frontend(directory=frontend), name="frontend")

    app.state.registrations = service.registrations
    app.state.letters = service.letters
    return app


def _named_after_the_handler(route: APIRoute) -> str:
    return route.name


async def _refuse(request: Request, refusal: Exception) -> Response:
    status = _REFUSAL_STATUS_CODES.get(type(refusal), _REFUSED)
    return JSONResponse({"detail": str(refusal)}, status_code=status)


async def _refuse_malformed(request: Request, error: Exception) -> Response:
    """A body or an address the schema does not allow. No page sends one, so the words are for
    whoever writes a client."""
    assert isinstance(error, RequestValidationError)
    wrong = "; ".join(
        f"{'.'.join(str(part) for part in each['loc'])}: {each['msg']}" for each in error.errors()
    )
    return JSONResponse({"detail": f"The request could not be read: {wrong}."}, status_code=422)
