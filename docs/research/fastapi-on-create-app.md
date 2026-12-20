# Does FastAPI sit on the `create_app` seam as it is?

Research for [#45](https://github.com/denniskasper/jobs/issues/45), part of the map
[#42](https://github.com/denniskasper/jobs/issues/42). Looked up on 2026-12-20.

**Short answer: yes.** `FastAPI` is a subclass of `Starlette`, so a factory that closes over its
collaborators and returns the app keeps its signature, its `app.state` handles, its lifespan and its
test client. Nothing in the engine, `__main__.py` or the fixtures' way of building the app has to
change. What changes is inside the factory, and four details listed at the end.

## How this was checked

- The documentation and source of FastAPI at commit
  [`48f3584`](https://github.com/fastapi/fastapi/tree/48f3584d8bf2326e26b5ccd4fc26156a49e6937b)
  (release 0.168.3) and of Starlette at commit
  [`a82d635`](https://github.com/Kludex/starlette/tree/a82d6354056b4a4e6454d95868677077b7fbb60d)
  (release 1.11.2), and the JSON metadata PyPI serves for each package.
- A throwaway spike, not committed: a `create_app(*, clock, ...)` factory on FastAPI 0.168.3,
  Starlette 1.11.2, Pydantic 2.14.4 and httpx2 2.18.1 under CPython 3.14.4, driven through
  `TestClient`. Statements marked **(spike)** were observed there and are not only read from docs.

## 1. Collaborators handed to a factory, and replaced in a test

**The factory pattern carries over as it is.**

- `class FastAPI(Starlette)`
  ([source](https://github.com/fastapi/fastapi/blob/48f3584d8bf2326e26b5ccd4fc26156a49e6937b/fastapi/applications.py#L54)).
  Everything the seam uses from Starlette is inherited: `app.state`, `Mount`, middleware, the
  `{name:path}` and `{name:int}` path convertors.
- FastAPI's `TestClient` is Starlette's, re-exported
  ([source](https://github.com/fastapi/fastapi/blob/48f3584d8bf2326e26b5ccd4fc26156a49e6937b/fastapi/testclient.py)).
  So `TestClient(create_app(...))` in `tests/conftest.py` and
  `cast(Starlette, dashboard.app).state.registrations` keep working unchanged.
- Path operations can be declared inside the factory with `@app.get(...)` and close over `clock`,
  `poller`, `letters` and the rest, exactly as today's handlers do. **(spike)**: a path operation
  returned the injected clock's time, `app.state` held a handle, and `mypy --strict` passed on the
  factory without the Pydantic plugin.
- An existing lifespan handler is passed as `FastAPI(lifespan=...)`: "FastAPI also supports
  Starlette's lower-level lifespan interface. If you already have a lifespan handler ... you can
  pass that function directly"
  ([Lifespan](https://fastapi.tiangolo.com/advanced/lifespan/#use-a-lifespan-context-manager)).
  It runs when the test client is used as a context manager
  ([Testing lifespan](https://fastapi.tiangolo.com/advanced/testing-lifespan/)). **(spike)**:
  startup and shutdown both ran under `with TestClient(app)`.
- A path operation written with plain `def` "is run in an external threadpool that is then awaited"
  ([Concurrency and async / await](https://fastapi.tiangolo.com/async/#path-operation-functions)),
  which is what the handlers do today by hand with `run_in_threadpool`.

**FastAPI's own way is different, and is not needed.** Its documented mechanism is `Depends()` plus
`app.dependency_overrides`, "a simple `dict`" keyed by the original dependency function, which a
test fills and empties
([Testing dependencies with overrides](https://fastapi.tiangolo.com/advanced/testing-dependencies/)).
That solves the problem of a module-level `app` whose collaborators cannot otherwise be reached.
This repo has no module-level app: every test builds its own through the factory, so the
replacement happens at construction. Adopting `Depends` for the collaborators would add a second
seam beside `create_app`, not replace it.

## 2. An OpenAPI schema complete enough for a typed client, errors included

FastAPI "automatically generates OpenAPI 3.1 specifications, so any tool you use must support this
version" ([Generating SDKs](https://fastapi.tiangolo.com/advanced/generate-clients/)).
What it takes for that schema to be complete:

- **Success bodies**: a return type annotation or `response_model=` with a Pydantic model
  ([Response model](https://fastapi.tiangolo.com/tutorial/response-model/)). Models land in
  `components/schemas` and are referenced by `$ref`. An endpoint returning a bare `dict` or a
  `Response` gives the client nothing to type.
- **Errors are not inferred.** Raising `HTTPException` in a handler adds nothing to the schema.
  **(spike)**: a path operation that only raises `HTTPException(404)` lists `['200']` as its
  responses. Each error has to be declared with `responses={404: {"model": Problem}}` on the path
  operation ([Additional responses](https://fastapi.tiangolo.com/advanced/additional-responses/)),
  or once for all of them: `FastAPI(responses={...})` and `APIRouter(responses={...})` take the
  same dictionary. **(spike)**: an app-level `409` and a per-route `404` both appeared on the
  operation with `$ref` to the model.
- **`422` is the one error added automatically**, with `HTTPValidationError`, on every operation
  that has parameters or a body, unless the operation already declares `422`, `4XX` or `default`
  ([source](https://github.com/fastapi/fastapi/blob/48f3584d8bf2326e26b5ccd4fc26156a49e6937b/fastapi/openapi/utils.py#L509-L520)).
- **Engine refusals map through exception handlers.** `@app.exception_handler(SomeError)` turns a
  domain exception into a JSON response
  ([Handling errors](https://fastapi.tiangolo.com/tutorial/handling-errors/#install-custom-exception-handlers)).
  The handler is invisible to the schema too, so its status and model are declared with
  `responses=` as above. Today's `_status_code(Refused | NotCommitted)` becomes such a handler plus
  one shared declaration.
- **Method names in the client** come from `operationId`, which by default is built from function
  name, path and method. The docs recommend tags plus a `generate_unique_id_function`, or an
  explicit `operation_id=`
  ([Custom operation IDs](https://fastapi.tiangolo.com/advanced/generate-clients/#custom-operation-ids-and-better-method-names)).
- **Input and output schemas are split by default.** A model with default values can get two
  schemas, one for input and one for output; `FastAPI(separate_input_output_schemas=False)` turns that off
  ([Separate OpenAPI schemas](https://fastapi.tiangolo.com/how-to/separate-openapi-schemas/)).
- **Path convertors survive.** **(spike)**: `/api/applications/{folder:path}` matched
  `2026/acme` and is published as `/api/applications/{folder}` with a string parameter. The
  schema cannot say that the value may contain slashes; a generated client will percent-encode
  them unless told otherwise, which the client-generator ticket should check.
- Files and PDFs returned as a `Response` need `response_class=` and a `responses=` entry with the
  media type, or they are documented as JSON
  ([Additional media types](https://fastapi.tiangolo.com/advanced/additional-responses/#additional-media-types-for-the-main-response)).
- Uploads and forms need `python-multipart`, which is already a dependency here
  ([Request files](https://fastapi.tiangolo.com/tutorial/request-files/)).

## 3. Streaming a long-running answer, and what a test can assert

**Server-sent events are built in** since FastAPI 0.135.0 (2026-03-01); no third-party package
is needed ([Server-Sent Events](https://fastapi.tiangolo.com/tutorial/server-sent-events/),
[release notes](https://fastapi.tiangolo.com/release-notes/#01350-2026-03-01)).

- A path operation with `response_class=EventSourceResponse` that uses `yield` streams
  `text/event-stream`. Annotated `AsyncIterable[Item]` (or `Iterable[Item]` for a plain `def`,
  which is kept off the event loop), each item is validated, serialised to JSON and sent as one
  `data:` field. `ServerSentEvent(data=, event=, id=, retry=)` sets the other fields;
  `raw_data=` sends text without JSON encoding.
- It sends a keep-alive comment every 15 seconds and sets `Cache-Control: no-cache` and
  `X-Accel-Buffering: no` (same page, "Technical Details"). **(spike)**: both headers observed.
- It is in the schema: the `200` response has `text/event-stream` with an `itemSchema` whose
  `data` carries `contentSchema: {$ref: Step}` **(spike)**. That is the OpenAPI 3.2 shape for
  event streams
  ([source](https://github.com/fastapi/fastapi/blob/48f3584d8bf2326e26b5ccd4fc26156a49e6937b/fastapi/sse.py))
  inside a document that declares `3.1.0`; whether the chosen client generator reads `itemSchema`
  is a question for that ticket. With `ServerSentEvent` as the yielded type the payload is typed
  only as a string.
- `GZipMiddleware`, which the app uses today, leaves `text/event-stream` alone by default
  ([source](https://github.com/Kludex/starlette/blob/a82d6354056b4a4e6454d95868677077b7fbb60d/starlette/middleware/gzip.py#L13-L27)).

**What the test client can assert.** Since Starlette 1.9.0 (2026-10-18) the client streams
response bodies: "`client.stream()` returns before the application finishes. Closing an unfinished
streamed response now cancels the application"
([changelog](https://github.com/Kludex/starlette/blob/a82d6354056b4a4e6454d95868677077b7fbb60d/CHANGELOG.md),
[#3491](https://github.com/Kludex/starlette/pull/3491)). **(spike)**, on Starlette 1.11.2:

- A finite stream read with `client.get(...)` gives status, `content-type` and the whole body as
  text, e.g. `data: {"text":"one"}\n\ndata: {"text":"two"}\n\n`.
- `with client.stream("GET", url) as response:` and `response.iter_lines()` give the events one at
  a time. A test read the first event of a stream, then released a `threading.Event` the endpoint
  was waiting on, then read the next event: so a test decides when the work finishes, which is how
  the fixtures already treat a Registration and an answer about a Letter.
- Leaving the `with` block on an endless stream cancelled the generator; its `finally` ran.
- Limits, from Starlette's own docs: the test transport "does not emulate HTTP/2 framing or
  concurrent request and response streaming. Use a real server and client to verify those
  transport behaviors" ([Test client](https://www.starlette.dev/testclient/)). Reconnection by
  `EventSource` and proxy buffering are browser and deployment behaviour, not assertable here. The
  15-second keep-alive is wall-clock time; a test should not wait for it.

Whether the page is pushed to at all, or asks, is the map's open question and is not answered
here: both are available.

## 4. The built front end and a catch-all, from the same app

**Built in** since FastAPI 0.138.0 (2026-06-20): `app.frontend("/", directory="dist")`
([Frontend](https://fastapi.tiangolo.com/tutorial/frontend/),
[release notes](https://fastapi.tiangolo.com/release-notes/#01380-2026-06-20)). The page names
"React with Vite" as the intended case.

- "FastAPI checks path operations first. The frontend files are checked only if no normal route
  matched", wherever `app.frontend()` is called.
- With `fallback="index.html"`, or the default `"auto"` when the directory holds an `index.html`
  and no `404.html`, a missing path serves `index.html` "only for `GET` and `HEAD` requests that
  explicitly accept HTML". Missing scripts, styles and images still return `404`, and so does any
  other method.
- `check_dir="auto"` raises at app creation when the directory is missing, unless `FASTAPI_ENV`
  is `development`. A test that builds the app without a built front end needs `check_dir=False`
  or a directory handed in.
- HTTP middleware applies to these responses.

**(spike)** against a directory with `index.html` and `assets/app.js`:

| Request | Result |
| --- | --- |
| `GET /`, `Accept: text/html` | 200, `index.html` |
| `GET /applications/2026/acme`, `Accept: text/html` | 200, `index.html` |
| `GET /assets/app.js` | 200, `text/javascript` |
| `GET /assets/nope.js` | 404, JSON |
| `GET /applications/x`, no HTML in `Accept` | 404, JSON |
| `GET /api/nope`, `Accept: application/json` | 404, JSON |
| `GET /api/nope`, `Accept: text/html` | 200, `index.html` |
| `POST /x` | 404 |

Two things follow from the table and the source:

- An unknown address under the API's prefix, opened in a browser tab, shows the app's shell and
  not a 404. A `fetch` from the page, which does not ask for HTML, gets the JSON 404. If that
  matters, a catch-all path operation under the API prefix returns the 404 first.
- **No caching headers are set.** Files come with `ETag` and `Last-Modified` but no
  `Cache-Control` **(spike)**. Today's `_Static` marks versioned files `immutable` and everything
  else `no-cache`; to keep that for Vite's hashed `assets/` and for `index.html`, a small
  middleware sets the header, or `assets/` is mounted with the existing `StaticFiles` subclass
  ([Static files](https://fastapi.tiangolo.com/tutorial/static-files/)), which still works since
  mounts are path operations' peers and are matched before the frontend.

The Starlette-only route, `StaticFiles(directory=, html=True)`, serves `index.html` for
directories and `404.html` for misses, but has no fallback to `index.html` for client-side routes
([Static files](https://www.starlette.dev/staticfiles/)); `app.frontend()` is what adds it.

## 5. Versions that support Python 3.14

All released, none a pre-release, all installable today on CPython 3.14 **(spike: installed and
ran on 3.14.4)**. From PyPI's metadata on 2026-12-20:

| Package | Latest | Released | `requires-python` | 3.14 classifier | 3.14 supported since |
| --- | --- | --- | --- | --- | --- |
| [fastapi](https://pypi.org/project/fastapi/) | 0.168.3 | 2026-12-17 | >=3.11 | yes | 0.118.3, 2025-10-10 ([notes](https://fastapi.tiangolo.com/release-notes/#01183-2025-10-10)) |
| [starlette](https://pypi.org/project/starlette/) | 1.11.2 | 2026-12-19 | >=3.11 | yes | 0.48.0, 2025-09-13 ([changelog](https://github.com/Kludex/starlette/blob/a82d6354056b4a4e6454d95868677077b7fbb60d/CHANGELOG.md)) |
| [pydantic](https://pypi.org/project/pydantic/) | 2.14.4 | 2026-11-19 | >=3.10 | yes | 2.12.0, 2025-10-07 ([history](https://github.com/pydantic/pydantic/blob/main/HISTORY.md)) |
| [pydantic-core](https://pypi.org/project/pydantic-core/) | 2.50.5 | 2026-11-19 | >=3.10 | yes | ships `cp314` wheels |
| [uvicorn](https://pypi.org/project/uvicorn/) | 0.58.0 | 2026-12-16 | >=3.11 | yes | |
| [httpx2](https://pypi.org/project/httpx2/) | 2.18.1 | 2026-12-07 | >=3.11 | yes | |

- Both FastAPI and Starlette run their test suites on 3.14 in CI
  ([FastAPI](https://github.com/fastapi/fastapi/blob/48f3584d8bf2326e26b5ccd4fc26156a49e6937b/.github/workflows/test.yml),
  [Starlette](https://github.com/Kludex/starlette/blob/a82d6354056b4a4e6454d95868677077b7fbb60d/.github/workflows/main.yml)).
- FastAPI 0.168.3 requires `starlette>=1.6.0` and `pydantic>=2.9.0`, and now also
  `opentelemetry-api>=1.44.0` as a plain dependency (PyPI metadata). Exporter setup is opt-in
  ([release notes](https://fastapi.tiangolo.com/release-notes/)), so nothing is sent anywhere
  unless configured, but the package is installed.
- Pydantic v1 does not work on 3.14 ([history, v2.12.0](https://github.com/pydantic/pydantic/blob/main/HISTORY.md));
  irrelevant here, since nothing in the repo uses it.
- **"Stable" needs a qualifier for FastAPI.** Starlette reached 1.0.0 on 2026-03-22 (changelog
  above) and Pydantic is at 2.x, but FastAPI is still `0.x`: "each version could potentially have
  breaking changes", and "any PATCH version change is for bug fixes and non-breaking changes".
  Its docs tell you to pin `fastapi` (for example `>=0.168.0,<0.169.0`) and *not* to pin
  `starlette` ([About FastAPI versions](https://fastapi.tiangolo.com/deployment/versions/)). Six
  releases came out between 2026-12-09 and 2026-12-17 (release notes).
- The test client needs `httpx2`; plain `httpx` still works but is deprecated there
  ([source](https://github.com/Kludex/starlette/blob/a82d6354056b4a4e6454d95868677077b7fbb60d/starlette/testclient.py#L25-L44)).
  The repo's dev dependencies already name `httpx2`.

## What this means for the migration

**The seam survives unchanged.** `create_app(*, data_dir, clock, network, committer, model,
prose_model, printer, sleep, schedule, runner, development)` keeps its parameters. `__main__.py`
keeps handing the result to `uvicorn.run`. The fixtures keep building it and wrapping it in
`TestClient`, and `run_next_registration` and `fetch_next_answer` keep reaching the engine through
`app.state`. The lifespan that runs the schedule moves over as it is.

What has to change, all of it inside the web module or `pyproject.toml`:

1. **The return type** becomes `FastAPI` (it may stay annotated `Starlette`; it is one), and the
   handlers become path operations declared inside the factory, closing over the collaborators as
   now. `Depends` and `dependency_overrides` are not needed for the collaborators.
2. **Every response gets a Pydantic model and every error a declaration.** This is the real work:
   the schema only knows what is declared. Declare the engine's refusals once, app-wide, beside
   the exception handler that produces them, and set operation IDs deliberately, before the client
   is generated from them.
3. **Dependencies**: add `fastapi`, pinned to a minor range as its docs ask; require
   `starlette>=1.9` if tests are to read a stream event by event (FastAPI itself accepts 1.6, and
   the streaming test client arrived in 1.9.0); drop `jinja2` when the templates go.
   `python-multipart`, `uvicorn` and `httpx2` stay.
4. **Static files**: `app.frontend("/", directory=...)` replaces the `/static` mount and gives the
   catch-all. The factory needs to be told where the built front end is, or to pass
   `check_dir=False`, so that a test without a build can still create the app; that is one new
   optional parameter on the seam at most, and it is an addition, not a change. The cache headers
   `_Static` sets today have to be put back by hand.
5. **The tests' assertions**, not their seam: they assert on rendered HTML today and will assert
   on JSON, which is the migration itself and outside this question.

Nothing found here argues against the stack as chosen.
