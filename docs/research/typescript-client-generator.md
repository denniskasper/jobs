# Which generator makes the TypeScript client from the API's schema?

Research for [issue #46](https://github.com/denniskasper/jobs/issues/46), part of the map in
[issue #42](https://github.com/denniskasper/jobs/issues/42). Everything here was looked up on
2026-12-20 in each tool's own documentation, repository and npm registry entry. Where a claim comes
from running the tool rather than reading about it, it says "spike" and the setup is described under
[The spike](#the-spike).

## Answer in short

**Orval**, with its `react-query` client over `fetch`, generated code checked in, and
`orval --outdated` in CI.

The reason is less about features than about who is still shipping. Of the three usual candidates,
one has ended and one has stalled:

- **openapi-typescript / openapi-fetch / openapi-react-query** went into maintenance mode on
  2026-09-19: no more updates, security patches included, and no hand-over.
- **Hey API (`@hey-api/openapi-ts`)**, the one FastAPI's documentation names, has had no stable
  release since 2026-06-22 and no commit on `main` since 2026-09-30, and its latest release crashes
  on start with the current TypeScript (7.1).
- **Orval** released 8.54.0 three days before this note and has released roughly weekly all year.

## The landscape today

### openapi-typescript with openapi-fetch and openapi-react-query: ended

- The maintainer's announcement: "openapi-typescript is in maintenance mode and won't be getting any
  more updates. Please migrate to another project." Asked whether that includes security patches:
  "Yes—no updates." Asked whether it can be passed on: "No."
  ([issue #2874](https://github.com/openapi-ts/openapi-typescript/issues/2874), 2026-09-19)
- The README and the documentation site carry the notice since 2026-11-29
  ([PR #2888](https://github.com/openapi-ts/openapi-typescript/pull/2888)).
- Last releases: `openapi-typescript` 7.13.0, `openapi-fetch` 0.17.0 and `openapi-react-query` 0.5.4,
  all on 2026-02-11; two stable releases of `openapi-typescript` in the last twelve months
  ([npm](https://www.npmjs.com/package/openapi-typescript?activeTab=versions),
  [releases](https://github.com/openapi-ts/openapi-typescript/releases)). 210 issues are open.

What it was, for the record, since its design is the reference the others are measured against:

- It generates types only; `openapi-fetch` is a small runtime that reads those types, so there is no
  generated client code ([openapi-fetch](https://openapi-ts.dev/openapi-fetch/)).
- TanStack Query through `openapi-react-query`, a runtime wrapper called by method and path:
  `$api.useQuery("get", "/users/{user_id}", …)`, with "`data` and `error` are fully typed"
  ([use-query](https://openapi-ts.dev/openapi-react-query/use-query)).
- Calls resolve to `{ data, error }`; `parseAs` takes `"json"`, `"text"`, `"arrayBuffer"`, `"blob"` or
  `"stream"`, and `"stream"` "skips parsing altogether and returns the raw stream". Nothing for
  Server-Sent Events ([API](https://openapi-ts.dev/openapi-fetch/api)).
- `--check` to "Check that the generated types are up-to-date" ([CLI](https://openapi-ts.dev/cli)).

A drop-in successor named in that issue's comments,
[openapi-typesafe](https://github.com/openapi-typesafe/openapi-typesafe), was created on 2026-11-03
and has 30 stars. Too young to build on.

### Hey API (`@hey-api/openapi-ts`): stalled

- FastAPI's documentation recommends it: "For TypeScript clients, Hey API is a purpose-built
  solution", with `npx @hey-api/openapi-ts -i http://localhost:8000/openapi.json -o src/client`
  ([Generating SDKs](https://fastapi.tiangolo.com/advanced/generate-clients/)). The same page names
  OpenAPI Generator as the many-language option, which needs a Java 11 runtime
  ([README](https://github.com/OpenAPITools/openapi-generator#readme)).
- Latest stable release 0.99.0 on 2026-06-22; 37 stable releases in the last twelve months, all of
  them before that date. The last `next` build is from 2026-09-30
  ([npm](https://www.npmjs.com/package/@hey-api/openapi-ts?activeTab=versions)).
- The last commit on `main` is from 2026-09-30
  ([commits](https://github.com/hey-api/hey-api/commits/main); the repository was renamed from
  `hey-api/openapi-ts`). 583 issues are open.
- A user asked on 2026-12-14 whether the project is still maintained; the maintainer answered that
  he will fix the regressions named there "using a different approach". Outside contributors report
  that pull requests are limited to collaborators
  ([issue #4525](https://github.com/hey-api/hey-api/issues/4525)).
- TypeScript 7.1 is not supported ([issue #4507](https://github.com/hey-api/hey-api/issues/4507)).
  Spike: with `typescript@7.1.2`, npm's current `latest`, `openapi-ts` 0.99.0 stops at start with
  `TypeError: Cannot read properties of undefined (reading 'AnyKeyword')`. With `typescript@6.0.3` it
  generates, and the output typechecks.
- It is still before 1.0, and its migration page lists breaking changes release by release
  ([Migrating](https://heyapi.dev/openapi-ts/migrating)).

What it does when it runs:

- TanStack Query: a plugin that generates options factories, not hooks. `getPetByIdOptions()` goes
  into `useQuery`, `addPetMutation()` into `useMutation`, with query key functions beside them
  ([TanStack Query plugin](https://heyapi.dev/openapi-ts/plugins/tanstack-query)).
- Errors: an SDK function resolves to `{ data, error }` unless `throwOnError` is set; the generated
  query and mutation options set `throwOnError: true`, and carry the operation's error type as
  TanStack's `TError`
  ([query-options.ts](https://github.com/hey-api/hey-api/blob/main/packages/openapi-ts/src/plugins/@tanstack/query-core/v5/query-options.ts);
  seen in the spike).
- Downloads: `parseAs` takes `arrayBuffer`, `auto`, `blob`, `formData`, `json`, `stream` or `text`
  ([types.ts](https://github.com/hey-api/hey-api/blob/main/packages/openapi-ts/src/plugins/@hey-api/client-fetch/bundle/types.ts)).
  Spike: the PDF route's response is typed `Blob | File`.
- Streams: since 0.81.0 a `text/event-stream` operation is generated as a stream, read with
  `for await (const event of stream)` ([Migrating](https://heyapi.dev/openapi-ts/migrating)). Spike:
  with the schema FastAPI writes for such a route, the event is typed `unknown`.
- Output: the fetch client is bundled into the generated folder (`@hey-api/client-fetch` on npm is
  deprecated: "Starting with v0.73.0, this package is bundled directly inside @hey-api/openapi-ts").
  The folder is "emptied on every run"
  ([Output](https://heyapi.dev/openapi-ts/configuration/output)). Its documentation describes no
  check mode; CI would regenerate and fail on `git diff --exit-code`.

### Orval: active

- Latest release 8.54.0 on 2026-12-17; 75 stable releases in the last twelve months, the last twelve
  between 2026-10-14 and 2026-12-17 ([releases](https://github.com/orval-labs/orval/releases),
  [npm](https://www.npmjs.com/package/orval?activeTab=versions)). The repository moved to the
  `orval-labs` organisation. 13 issues and 5 pull requests are open, and the last hundred commits
  come from more than thirty authors ([commits](https://github.com/orval-labs/orval/commits/master)).
- It builds on TypeScript 7.1.2 itself
  ([package.json](https://github.com/orval-labs/orval/blob/master/package.json)). Spike: 8.54.0 runs
  with `typescript@7.1.2` installed and its output typechecks under `strict`.

**TanStack Query.** `client: 'react-query'` generates, per operation, a request function, a query
key function, a query options function and a hook ("one custom hook per path"); mutations get a
mutation options function and a hook
([React Query guide](https://orval.dev/docs/guides/react-query)). Opt-in extras under
`override.query`: `useSuspenseQuery`, `usePrefetch`, `useInvalidate`, and `mutationInvalidates`,
which declares in the config which queries a mutation invalidates on success
([Output](https://orval.dev/docs/reference/configuration/output)). `fetch` is the default transport
for the query clients ([Fetch Client](https://orval.dev/docs/guides/fetch-client)).

**Errors.** By default the request function does not throw on a failed status: it resolves to a
union of `{ data, status }` per declared response, to be narrowed by `status`
([Fetch Client](https://orval.dev/docs/guides/fetch-client)). TanStack Query only sees an error when
the query function throws, so the setting that matters is `override.fetch.forceSuccessResponse`:
"Throw on error responses instead of returning them"
([Output](https://orval.dev/docs/reference/configuration/output)). Spike, with that setting: a failed
response throws an `Error` carrying `status` and `info`, and the hook's `TError` is
`Error & { info?: Problem | HTTPValidationError; status?: number }`, the union of the error bodies
the route declares. FastAPI adds its `422` validation body to every route with parameters, so it is
in every such union.

**File downloads.** Spike: a route declaring `application/pdf` with `format: binary` gets a request
function that reads `res.blob()` and types `data` as `Blob`. Orval also generates a URL function per
operation (`getLetterPdf…Url(id)`), which is all a plain download link needs.
`override.mutatorForOperation` can route downloads to a transport of one's own
([Output](https://orval.dev/docs/reference/configuration/output)).

**Streams.** "When an operation's only success content type is `text/event-stream`, the Fetch client
generates a function that streams the typed events", read with `for await`, with reconnects,
`Last-Event-ID`, and `onOpen` / `onDisconnect` callbacks. Added in the releases of early December
2026 ([PR #4689](https://github.com/orval-labs/orval/pull/4689)). Two limits, both from the guide:
"SSE streaming is only supported with the Fetch client", and the query clients "don't wrap streaming
operations in a query hook. Call the plain function from an effect instead"
([Stream Server-Sent Events](https://orval.dev/docs/guides/stream-sse)). A newline-delimited JSON
stream has its own guide ([Stream NDJSON](https://orval.dev/docs/guides/stream-ndjson)).

Two findings from the spike about FastAPI's own Server-Sent Events (`fastapi.sse`, "Added in FastAPI
0.135.0", [tutorial](https://fastapi.tiangolo.com/tutorial/server-sent-events/)):

- FastAPI writes `itemSchema`, an OpenAPI 3.2 keyword, into a document it labels `3.1.0`
  ([openapi/utils.py](https://github.com/fastapi/fastapi/blob/master/fastapi/openapi/utils.py)).
  Orval 8.54.0 refuses it: "OpenAPI spec validation failed: Property itemSchema is not expected to
  be here". It generates once the version is rewritten to `3.2.0`, which `input.override.transformer`
  can do before validation, or with `unsafeDisableValidation`, which Orval warns against
  ([Input](https://orval.dev/docs/reference/configuration/input)). Reported before as
  [issue #3072](https://github.com/orval-labs/orval/issues/3072).
- The event is then typed as FastAPI's envelope, `{ data: string; event?; id?; retry? }`, not as the
  model the route yields, while Orval's guide says the stream yields each event's parsed `data`. The
  types and the values may disagree here; whoever uses SSE checks this first.

**Checked in or built, and CI.** Orval writes plain TypeScript files with no runtime package of its
own behind them. `clean` wipes the target folders before a run, so they hold generated code only
([Output](https://orval.dev/docs/reference/configuration/output)). For CI there is `orval --outdated`:
"Compare what Orval would generate with the files already on disk, without writing anything … the
process exits with code 1 when any is found, so CI can catch a specification or configuration change
that was not followed by a regeneration" ([CLI](https://orval.dev/docs/reference/cli)). Spike: exit 0
on fresh output, exit 1 after one generated file was edited. That is the checked-in model with a
guard; the built model (ignore the folder, generate before `vite build` and before typechecking)
works with the same command and no guard.

**Costs.**

- Names. FastAPI's default operation ids give `useReadLetterLettersLetterIdGet` (spike). FastAPI
  documents the cure, a `generate_unique_id_function` that builds the id from tag and function name
  ([Generating SDKs](https://fastapi.tiangolo.com/advanced/generate-clients/)). It has to be in place
  before the first hook is used, since it renames all of them.
- Volume. The request function, its types and its hooks are spelled out per operation: 455 lines
  for three routes in the spike, and the SSE runtime adds about 600 lines once per file that streams.
- Many options. The output reference is one page of over five thousand lines; the wanted behaviour
  is a handful of settings, but they have to be found.
- Install size. A competitor's README counts 89 packages for Orval against 51 for Hey API
  ([orqc README](https://github.com/7nohe/openapi-react-query-codegen#how-it-compares), measured
  2026-11-13). A development dependency only.

### Also seen

- **openapi-react-query-codegen (`@7nohe/orqc`)** 4.0.0, 2026-12-07: React and TanStack Query v5
  only, hooks plus `queryOptions` factories, its own client since v4 (earlier versions built on
  Hey API), `--check` for CI. 433 stars and in effect one maintainer; 4.0.0 is two weeks old
  ([README](https://github.com/7nohe/openapi-react-query-codegen#readme)). The closest fit in shape,
  the weakest in standing. The fallback if Orval disappoints.
- **Kubb** (`@kubb/plugin-react-query` 5.14.12, 2026-12-11): active, plugin-based, more to assemble
  ([repository](https://github.com/kubb-labs/kubb)). Not examined further.
- **openapi-typescript-codegen**: its README has told users to move to Hey API since 2024
  ([README](https://github.com/ferdikoomen/openapi-typescript-codegen#readme)).

## Comparison

| | Orval | Hey API | openapi-typescript + openapi-fetch |
|---|---|---|---|
| Latest stable release | 8.54.0, 2026-12-17 | 0.99.0, 2026-06-22 | 7.13.0 / 0.17.0, 2026-02-11 |
| Stable releases, last 12 months | 75 | 37, none after June | 2 |
| State | active | no commit on `main` since 2026-09-30 | maintenance mode, no updates |
| Runs with TypeScript 7.1 | yes (spike) | no, crashes at start (spike) | not updated for it |
| TanStack Query | hooks, query options and keys per operation | options factories and keys, no hooks | runtime wrapper by method and path |
| Invalidation after a mutation | declared in config (`mutationInvalidates`) | by hand, with generated keys | by hand |
| Errors | returned as a status union by default; thrown and typed as `TError` with `forceSuccessResponse` | `{ data, error }`; thrown and typed inside generated options | `{ data, error }`, typed |
| File download | `Blob`, plus a URL function per operation | `Blob \| File` via `parseAs` | `parseAs: "blob"` |
| Server-Sent Events | typed async iterable with reconnect; no hook | async iterable; no hook | raw stream only |
| FastAPI's SSE schema | needs the version rewritten to 3.2.0; event typed as the envelope | event typed `unknown` | not applicable |
| Generated output | plain files, no runtime package | plain files, client bundled in | types only, plus two runtime packages |
| Stale output in CI | `orval --outdated` | regenerate and `git diff --exit-code` | `--check` |
| Named by FastAPI's docs | no | yes | no |

## What fits this app

The app has about forty routes: pages, form posts that answer with a redirect, a PDF download, two
file routes, and pages that follow work under way (an answer about a Letter, a Registration, a
poll). One developer, one user, and a repository that has no Node toolchain yet.

- **A maintained tool matters more than the best design.** The client sits between every page and
  the API. A generator that cannot run on the current TypeScript, or will never be patched, is a
  debt taken on the first day. That rules out two of three before features are compared.
- **Hooks per route suit forty routes.** Orval's output is what would otherwise be written by hand
  forty times: a query hook per read, a mutation hook per form post, keys to invalidate with.
  `mutationInvalidates` puts "after this post, reload that page's data" in one config file, which
  is the single-page equivalent of today's redirect after a post.
- **Errors need one setting.** With `forceSuccessResponse`, a `404`, a `422` or a `503` arrives in
  TanStack Query's error state with its status and typed body. Without it they arrive as data, which
  is the wrong default for this use. The routes must declare their error bodies (`responses=`) for
  the types to say anything; today's handlers answer errors in plain text.
- **The PDF needs no client.** A link to the generated URL function downloads it; the `Blob` path
  exists if the page ever has to hold the bytes.
- **Work under way does not depend on the generator.** If the page asks, it is a generated query
  hook with TanStack Query's `refetchInterval`
  ([useQuery](https://tanstack.com/query/latest/docs/framework/react/reference/useQuery)). If the
  server pushes, Orval has the most complete SSE reader of the three, but no hook around it, and
  FastAPI's SSE schema needs the two workarounds above. That question stays open on the map; the
  generator does not decide it, and polling is the path with no rough edge.
- **Check the client in.** One developer, an agent-driven workflow and reviews by diff all gain from
  seeing what a change to a route does to the client. CI then runs two steps: write the schema from
  the Python app without starting a server (`app.openapi()`,
  [Extending OpenAPI](https://fastapi.tiangolo.com/how-to/extending-openapi/)), and
  `orval --outdated`. A change to a route that was not followed by a regeneration fails the build.

## Recommendation

Use **Orval** (`client: 'react-query'`, `httpClient: 'fetch'`), pinned to an exact version, with:

- `override.fetch.forceSuccessResponse: true`, so failures are thrown and typed;
- `clean: true` and a target folder that holds nothing else;
- a `generate_unique_id_function` in the FastAPI app from the first route on;
- the generated folder committed, and `orval --outdated` in CI after the schema is written from the
  app.

Reason: it is the only one of the three established generators still being released, it runs on the
current TypeScript, and its output (a hook per route, typed errors, a guard against stale code) is
the shape forty routes and one developer want. Hey API would have been the default on FastAPI's
word; it is worth a second look only if it starts releasing again.

## The spike

A FastAPI 0.168.3 app with four routes, invented for the purpose: a read with a declared `404`, a
post, a PDF route declaring `application/pdf`, and a `fastapi.sse` route. Its schema was written with
`app.openapi()` and given to Orval 8.54.0 (`react-query`, `tags-split`, `forceSuccessResponse`) and
to `@hey-api/openapi-ts` 0.99.0 (`@hey-api/client-fetch`, `@tanstack/react-query`), on Node 24 with
`@tanstack/react-query` 5 and `typescript` 7.1.2, then 6.0.3 for Hey API. The output was typechecked
with `tsc --strict`. Nothing was run in a browser: what the generated code does at run time, the SSE
reader above all, is read from the code and the documentation, not observed.
