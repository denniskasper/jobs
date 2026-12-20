# What of T3 Code's architecture carries over to this app?

Research for [#55](https://github.com/denniskasper/jobs/issues/55), part of the map
[#42](https://github.com/denniskasper/jobs/issues/42). Looked up on 2026-12-20.

**Short answer: its conventions carry over, its machinery does not.** T3 Code is a control plane for
coding agents with three kinds of client, several machines and live token streams; almost everything
that is distinctive about its architecture (shared TypeScript contracts, WebSocket RPC, an
event-sourced server, a client runtime that owns reconnection) exists to serve that, and assumes a
TypeScript server. What does carry over is smaller and cheaper: one origin in development and in
production, the contract as the one place a wire change is made, generated code checked in CI,
primitives that own their look, Tailwind configured in CSS with tokens as custom properties, the
phone handled by the same web app, a test pyramid that keeps the browser for what needs one, and
the rule that the server, not the client, says whether work is still under way.

## How this was checked

- The source of [pingdotgg/t3code](https://github.com/pingdotgg/t3code) at commit
  [`eb54453`](https://github.com/pingdotgg/t3code/tree/eb54453b89f3068230f8195d07a68334fdbbe8a6)
  (2026-12-20), read from a shallow clone. Nothing in it was run or installed. Paths below are in
  that repository at that commit unless they start with `src/jobs`, `tests/` or `docs/`.
- Its own documentation: `README.md`, `AGENTS.md`, and `docs/internals/` (`01_architecture.md`,
  `02_effect-services.md`, `09_connection-runtime.md`, `10_web-ui.md`, `11_mobile-layout.md`,
  `12_mobile-navigation.md`, `15_testing.md`, `16_performance-regressions.md`, `17_scripts.md`),
  `docs/operations/00_development.md`.
- This app's side: `src/jobs/web/__init__.py`, the templates and their inline scripts,
  `CONTEXT.md`, `docs/decisions.md` (27, 36, 52), `docs/adr/0002-files-as-database.md`,
  `tests/conftest.py`.
- Where a reason is given below it is the source's own, quoted or cited. Where the source gives
  none, the text says **the source does not say why** and anything further is inference.

The two apps, side by side, because every judgement below follows from it:

|                    | T3 Code                                                         | This app                                             |
| ------------------ | --------------------------------------------------------------- | ---------------------------------------------------- |
| Server             | Node, TypeScript, Effect; SQLite event store                    | Python engine; files in git (ADR 0002)               |
| Clients            | Web, desktop (Electron), two mobile apps, independently versioned | One web app, shipped with its server                |
| Users, machines    | Many users; a client connects to several servers at once        | One user, one server                                 |
| Live work          | Token streams, terminals, many threads at once                  | An answer about a Letter, a Registration, a poll     |
| Wire               | 281 RPC methods over a WebSocket, plus an HTTP API              | About forty routes                                   |

(281 is the count of `Rpc.make` in `packages/contracts/src/rpc.ts`.)

## 1. Repository layout

**What it is.** A pnpm workspace (`pnpm-workspace.yaml`: `apps/*`, `packages/*`, and a few more).
`apps/` holds what is shipped: `server`, `web`, `desktop`, `mobile`, `mobile-nitro`, `marketing`,
`docs`. `packages/` holds what more than one app imports: `contracts` (the wire), `client-runtime`
(connection and domain state for every client), `shared` (runtime utilities, "subpath exports, no
barrel"), and some thirty more, mostly adapters for providers, forges and issue trackers. `AGENTS.md`, "Where code
lives", is the map.

**Why.** `docs/internals/01_architecture.md`, "Ownership boundaries": the server owns execution and
durable state; the client runtime "owns shared connection management and domain state across web,
desktop, and mobile so reconnect and multi-environment behavior do not diverge"; contracts are "the
typed wire boundary between independently versioned clients and servers". The split into packages is
there because several clients must behave alike.

**Verdict: carries over in part.** One repository holding the server and the front end, with the
front end in a directory of its own, yes. The workspace, the `apps`/`packages` split and the three
shared packages, no: this app has one client and a Python server, so there is nobody to share a
TypeScript package with. A single front-end directory with one `package.json` is the whole of it.
Cost: none beyond what [#54](https://github.com/denniskasper/jobs/issues/54) decides anyway.

## 2. The contract between server and client

**What it is.** `packages/contracts` is TypeScript source and nothing else: schemas written with
Effect's `Schema`, RPC definitions (`src/rpc.ts`, `Rpc.make(method, { payload, success, error })`
grouped with `RpcGroup`, streaming methods marked `stream: true`), and an HTTP API
(`src/environmentHttp.ts`, `HttpApiEndpoint.get/post` in `HttpApiGroup`s). Its `package.json` exports
point at `./src/*.ts`, so server and clients import the same source files and there is no build or
generation step between them. Each method declares its failure type as well as its result, so an
error is part of the contract. `AGENTS.md`: "Wire changes go in `packages/contracts` so server, web,
mobile, and desktop follow", and the package holds "no heavy runtime logic".

Because clients and servers are released separately, the schemas carry forward-compatibility
machinery: `ForwardCompatibleOptional`, `ForwardCompatibleArray`, `ForwardCompatibleUnion` in
`src/baseSchemas.ts` decode what an older peer does not understand into "absent" instead of failing.

T3 Code does generate code, but only from schemas it does not own: `packages/effect-acp/scripts/generate.ts`
writes `src/_generated/*.gen.ts` from a published protocol schema, and the GitHub and Linear packages
generate GraphQL operations. The generated files are committed, and CI fails when they are stale
(`.github/workflows/ci.yml`, the `generate --check` steps of the Lint job).

**Verdict.**

- **Sharing the schema as source: does not carry over.** It assumes a TypeScript server. Here the
  schema's home is the Python side (the models FastAPI builds its OpenAPI document from), and the
  TypeScript side is generated from it, as the map has settled.
- **One place for a wire change, and nothing but shapes in it: carries over.** The equivalent here is
  one Python module (or package) of response and request models that route handlers use and the
  engine does not import. Cost: discipline, no code.
- **Failures as part of the contract: carries over.** Today a refusal is a page rendered with a
  status code (`_status_code` and `REFUSAL_STATUS_CODES` in `src/jobs/web/__init__.py`). Declared as
  response models per route, the generated client gets typed refusals instead of a bare status.
  Cost: a model per kind of refusal, in [#51](https://github.com/denniskasper/jobs/issues/51).
- **Generated code committed and checked in CI: carries over, and is the piece of this section most
  worth taking.** A check that regenerates the client and fails on a difference makes a forgotten
  regeneration a red build. Cost: one script and one CI step, once
  [#46](https://github.com/denniskasper/jobs/issues/46) has picked the generator.
- **Forward-compatible schemas: do not carry over.** Client and server here are built from one
  commit and served from one process. The one leftover of the problem is a tab that stays open
  across a deploy, for which T3 Code has a small answer worth copying:
  `apps/web/src/lib/chunkReloadGuard.ts` reloads the page once, keyed by build, when a lazily loaded
  chunk no longer exists. Cost: about forty lines, and only if the front end splits its code by route.

## 3. Keeping the client in step with the server

**What it is.** Three layers.

1. *Server.* Event-sourced orchestration. `docs/internals/01_architecture.md`, "Durable intent and
   side effects": an orchestrator "serializes commands and decides events without doing I/O"; an
   event sink commits events, projections, command receipts and outbox effects in one database
   transaction and then notifies subscribers; a worker runs side effects after the commit. "A command
   acknowledgement therefore means intent committed, not that provider, checkpoint, or follow-up
   work finished."
2. *Wire.* An authenticated WebSocket carries RPC. Reads that stay live are streaming subscriptions
   (`orchestration.subscribeShell`, `orchestration.subscribeThread`; 35 methods in
   `packages/contracts/src/rpc.ts` are marked `stream: true`): a snapshot, then deltas, each with a sequence number, and a
   resume from `afterSequence` (`packages/contracts/src/orchestrationV2.ts`). There are two levels:
   the *shell* (the rows the navigation needs, deliberately partial) and the *thread* (one
   conversation in full, in bounded pages). Beside the socket there are plain HTTP routes for the
   same snapshots (`/api/orchestration/shell`, `/api/orchestration/threads/:threadId/bounded` in
   `src/environmentHttp.ts`), used for cold loads, for large payloads, and for loading a thread
   nobody is looking at.
3. *Client.* `packages/client-runtime` owns it for every client.
   `docs/internals/09_connection-runtime.md`: one supervisor is "the sole owner of transport
   retries", with jittered, capped backoff; a wake-up probes the existing session before replacing
   the socket; "transport health and data freshness are separate"; mounted consumers "share one live
   stream (stopping when the last unmounts), while a short-lived cache retains state and its replay
   cursor for fast back navigation"; and "Reconnection never auto-replays mutations—retry and
   idempotency belong to each operation". State is held in Effect atoms built by helpers such as
   `createEnvironmentRpcQueryAtomFamily` (with `staleTimeMs` and optional persistence) and
   `createEnvironmentRpcCommand` in `packages/client-runtime/src/state/runtime.ts`.

**Why.** The reasons are stated: several clients must show the same threads (`README.md`), a remote
client "must never substitute its own filesystem, provider credentials, or machine state for the
environment's" (`01_architecture.md`), performance is audited for "sending too much data over
websockets" (`AGENTS.md`), and wire sizes have budgets enforced in CI
(`16_performance-regressions.md`).

**What this app does today.** A page that follows work asks for itself again: the Application page's
`keeps-up` script fetches its own address every three seconds while an answer is under way, takes
over two parts of the page, never while a field is focused, and stops when the fresh page no longer
carries the script (`src/jobs/web/templates/application.html`). The Sources page loads itself
again on the same interval while a Registration is waiting (`reloads-itself` in `sources.html`).
So the server already decides whether there is anything to follow.

**Verdict.**

- **Event sourcing, projections, command receipts, the outbox: do not carry over.** The store is
  files in git and stays so; none of this fits it, and nothing here needs replay or several writers.
- **WebSocket RPC, sequence cursors, the connection supervisor, the registry: do not carry over.**
  They pay for token streams, several devices and several servers. This app has at most a handful of
  slow things in flight for one person. Asking again while something is under way, over plain HTTP,
  does the job; server-sent events are the next step up if the measurement
  ([#43](https://github.com/denniskasper/jobs/issues/43)) shows the interval is felt; a socket is
  not warranted. Note that even T3 Code fetches snapshots over HTTP and keeps the socket for deltas.
- **"Accepted" is not "finished": carries over, and the engine already works this way.** A command
  returns once the intent is recorded; the resource then says what is under way (`ANSWER_UNDER_WAY`,
  a Registration's `State`). The API should keep that shape: a mutation answers with the new state
  of the resource, not with the eventual result. Cost: none, it is a constraint on #51.
- **The server owns "is it still going": carries over.** `01_architecture.md`: "Clients render
  persisted settlement state rather than deriving it from local clocks". Here: each resource that
  can have work under way says so in its JSON, and the client asks again only while it does, and
  only while the page is mounted and visible. This replaces the "is the script still in the page"
  trick with a field. Cost: one boolean (or state) per such resource.
- **Subscribe only to what is on screen: carries over as a rule.** T3 Code stops a stream when its
  last reader unmounts and loads unread threads without subscribing. The polling equivalent is free
  with any query library that ties a refetch interval to a mounted component.
- **Never retry a mutation automatically: carries over.** A second `POST` here may write a second
  commit. Whatever the data layer is, mutations do not retry by themselves.
- **Shell apart from detail: carries over in part.** Today every page is rendered with the same
  extras (`not_pushed`, the Sources marker, the count of new Proposals: the `page` helper in
  `src/jobs/web/__init__.py`). T3 Code's split suggests one small resource for that chrome, fetched
  and refreshed on its own, so that page resources hold only their page. Cost: one endpoint; it also
  keeps parallel tickets from each adding the same fields.
- **Server state apart from what is being typed: carries over, and removes code.** T3 Code keeps
  drafts in client stores (`apps/web/src/composerDraftStore.ts`) and server data in atoms, so new
  server data cannot touch a draft. In React the same separation makes today's `typing()` guard
  unnecessary: a refetch replaces data, not the content of an input.
- **The client runtime as a package: does not carry over.** It exists so that web, desktop and
  mobile "do not diverge". One client has nothing to diverge from.

## 4. How the client is structured

**Routing.** TanStack Router with file-based routes: `apps/web/src/routes/*.tsx`, a generated
`routeTree.gen.ts`, the Vite plugin with `autoCodeSplitting: true` (`apps/web/vite.config.ts`), and
`defaultPreload: "intent"` in `apps/web/src/router.ts`. A layout route (`_chat.tsx`) holds the shell
and its children are the pages. The source does not say why this router was chosen.
**Carries over.** About forty routes map onto a dozen route files; a flat file per page is also what
lets tickets built in parallel stay out of each other's files. Cost: the plugin, and a generated
file that either is committed or is not (decide once, in #54).

**Data and state.** Two kinds, kept apart. Server state lives in Effect atoms
(`@effect/atom-react`, imported in about 300 files of `apps/web/src`), created in
`packages/client-runtime` and bound to the app in thin files such as `apps/web/src/state/git.ts`.
Client-only state (drafts, panel layout, what was closed) lives in Zustand stores, persisted to
browser storage where it should survive a reload (`persist(` in `composerDraftStore.ts`,
`rightPanelStore.ts` and others). `AGENTS.md`, "Taste": "Complexity belongs at the adapter boundary.
Orchestration stays pure, UI stays dumb", and "React effects are only for synchronizing with
external systems. Derive in render and act in handlers".
**Carries over in part.** The split and the two rules carry over. The libraries do not: Effect atoms
come with an Effect RPC client, which this app will not have; a generated HTTP client with an
ordinary query cache takes that place ([#47](https://github.com/denniskasper/jobs/issues/47)). A
store library is likely not needed at all: what this app keeps on the client is the address, a few
inputs, and a counter of answers already seen (`marks-new` in `application.html`), which browser
storage and component state cover.

**Components.** `apps/web/src/components/ui/` holds the primitives (button, dialog, sheet, select,
toast, some sixty files), built on Base UI with `class-variance-authority` and `tailwind-merge`, in
the shadcn manner (`apps/web/components.json`). The rule, from `docs/internals/10_web-ui.md`: those
exports "own their look. Pick a `variant` or `size`; do not restyle one with `className`", layout
classes "belong on the parent", a look that belongs to one feature stays in that feature, and a lint
rule (`shadcn/no-restyle`) fails on violations. Composite pieces are built as an object of small
slots (`ComposerBanner.tsx` is named as the reference).
**Carries over, and matters for the slicing.** A small set of primitives that own their look, landed
with the foundation, is what lets pages be built in parallel and still look like one app. The lint
rule depends on their linter and is not needed: a sentence in `AGENTS.md` does it at this size. Which
primitives, and whether an unstyled library sits under them, is for
[#52](https://github.com/denniskasper/jobs/issues/52): this app needs few (a button, fields, the
tabs, a sheet or dialog, a badge), far short of sixty.

**Styling.** Tailwind 4 through `@tailwindcss/vite` (`apps/web/vite/tailwind.ts`), configured in CSS:
there is no `tailwind.config`; `apps/web/src/index.css` holds `@theme` blocks for tokens,
`@custom-variant` for `dark`, `light` and a hover variant that skips touch screens, and `@utility`
for the few things classes cannot say, among them `pt-safe`/`pb-safe` for the safe-area insets.
`10_web-ui.md`, "Styles": classes in the component that renders the element; global CSS only for
what classes cannot express; no inline styles for static values.
**Carries over.** Today's look is already a set of custom properties in one stylesheet (the app
even reads its theme colour for the manifest out of that file: `_custom_property` in
`src/jobs/web/__init__.py`), so the colours and the two typefaces move into `@theme` nearly as they
are. Cost: part of the look ticket, nothing extra. One caution from the same file: it has grown to
2,900 lines. The rule that global CSS is the exception is worth adopting on day one.

**Theming.** A `dark` class on the root element, toggled in `apps/web/src/hooks/useTheme.ts`, and a
long inline script in `apps/web/index.html` that applies the stored theme before React mounts so
there is no flash; colours are CSS variables that custom themes overwrite at run time.
**Carries over in part.** Tokens as variables, yes. The class, the boot script and custom themes
only if the app gets a theme switch. If dark mode simply follows the system (still open on the map),
Tailwind's default media-query `dark:` variant needs none of it.

**React Compiler.** On (`react({ compiler: true })` in `apps/web/vite.config.ts`), and enforced: lint
bans `useMemo` and `useCallback`, and a test compiles every file and fails on any the compiler
skipped (`apps/web/src/reactCompilerCoverage.test.ts`, explained in `10_web-ui.md`).
**Carries over in part.** Turning it on is one option. The enforcement around it answers problems of
very large, long-lived components and is not worth having here.

Not relevant here: translations, pop-out windows, keybindings, the command palette.

## 5. On a phone

**What it is.** Two answers at once.

- *Native apps.* `apps/mobile` is React Native on Expo, styled with a Tailwind port, reusing
  `@t3tools/client-runtime` and `@t3tools/contracts`; `apps/mobile-nitro` is a trial of a second
  native renderer. `docs/internals/11_mobile-layout.md` gives the layout rule: five layers (router,
  workspace shell, feature screens, design system, native), "each layer below makes one decision,
  and no layer makes another's. A feature screen never asks which platform or window width it is
  on." The shell alone decides between columns, a sheet and a pushed page, from a width class.
- *The web app on a small screen.* `apps/web/index.html` sets
  `viewport-fit=cover, interactive-widget=resizes-content` and links a web manifest
  (`apps/web/public/manifest.webmanifest`, `display: standalone`). Controls are sized for the phone
  first and shrink from `sm:` up (`h-9 … sm:h-8` in `components/ui/button.tsx`), and on a coarse
  pointer a button gets an invisible hit area of at least 44 px (`pointer-coarse:after:min-h-11`).
  The sidebar becomes a sheet below a breakpoint (`components/ui/sidebar.tsx`, through
  `hooks/useMediaQuery.ts`), and there is a hook for the on-screen keyboard.

**Why.** For the native apps: notifications, widgets and native navigation, as the user docs show;
the source does not argue the choice against a web app. For the layering: the doc says it exists to
prevent screens choosing "a route, a component, header options or an inset by width or platform".

**Verdict.**

- **A native app: does not carry over.** This app is installed from the browser, which
  [#48](https://github.com/denniskasper/jobs/issues/48) has already looked into.
- **The web techniques: carry over as they are,** and agree with decision 52 (phone first, columns
  only from a wider screen on): phone sizes as the base with `sm:` scaling down, hit areas for
  coarse pointers in the primitive and not per page, safe-area utilities for the tab bar along the
  bottom edge, hover styles that touch screens skip, `interactive-widget=resizes-content` so the
  keyboard does not cover the field being typed in. Cost: a few lines in the foundation.
- **One layer decides placement: carries over.** The shell owns "tabs along the bottom, or columns";
  a page never asks how wide the window is. This is cheap, and it is the second thing (after the
  primitives) that keeps parallel page tickets from each solving the phone on their own.

## 6. Testing

**What it is.** `docs/internals/15_testing.md` is the policy.

- *What to keep.* "Proof is not a permanent test": a fix needs proof in the pull request, and a test
  is committed only if it catches a realistic regression that types, schemas, lint and existing
  tests miss, and users would hit it or it guards a high-consequence area. "Extend before you add."
- *Layers.* Unit tests beside the source (`*.test.ts`); logic pulled out of components into
  `*.logic.test.ts`; browser tests (`*.browser.test.tsx`) in real Chromium through Vitest's browser
  mode and Playwright, with one shared `render` helper (`apps/web/test/render.tsx`) that gives every
  test a router. DOM emulators are banned by a lint rule
  (`oxlint-plugin-t3code/rules/no-dom-test-environment.ts`); the source does not say why, beyond
  "Web DOM tests belong in `*.browser.test`". "Browser tests are expensive", so they are for what
  needs a real browser. Of about 610 test files under `apps/web/src`, about 240 are browser tests.
- *Server.* Domain behaviour as "stories" (`apps/server/stories/*.story.ts`, a small DSL in
  `apps/server/testkit/story/`), recorded provider replays, and wire budgets.
- *Waiting.* "Never wait on sleeps or polling. A test that needs a timeout to pass is wrong": tests
  run on a test clock and drain the worker; lint rules enforce it.
- *Scenarios.* End-to-end tests (`scripts/scenarios/*.e2e.ts`, about 400) that start the real server
  and drive the real web app or an iOS simulator, against a free replay agent instead of a real
  model, with `scenarios:prove` checking that a test fails on the base and passes on the head.

**Verdict.**

- **No sleeps, drain the work: already here.** `clock=`, `sleep=`, `runner=`,
  `run_next_registration` and `fetch_next_answer` in `tests/conftest.py` are this app's version of
  the test clock and the drained worker. Nothing to take; the new API tests keep using them.
- **The real app against fakes: carries over, and the fakes exist.** T3 Code's scenarios run the
  whole product against a replay provider. This app's scripted model, remembered commits and canned
  network are the same idea, and the suite already starts Chromium for a few tests. So the built
  front end served by `create_app(...)` with the fixtures, driven by Playwright from pytest, is a
  parity check that needs no new seam. Cost: the front end has to be built before those tests run;
  a handful of journeys, not hundreds. For [#50](https://github.com/denniskasper/jobs/issues/50).
- **Logic out of components, tested without a browser: carries over.** It is free and keeps most
  front-end tests in milliseconds.
- **Real browser instead of an emulated DOM for component tests: carries over in part.** It is the
  more honest test and the costlier one. With few components, either a small number of browser-mode
  tests or none beyond the Playwright journeys is defensible; #50 decides.
- **The keep bar: carries over in part.** Its second half (do not test what types and schemas
  already guarantee) fits well once a generated client makes the wire typed. Its first half does
  not fit the migration itself, where parity is the definition of done and the tests are the proof.
- **Stories, replays, wire budgets, `scenarios:prove`: do not carry over.** They answer to scale.

## 7. Build and tooling

**What it is.**

- pnpm workspaces with a version `catalog:`; Node pinned in `package.json`.
- [Vite+](https://viteplus.dev/guide/) (`vp`, `vite-plus` 1.9.0 in `pnpm-workspace.yaml`) as the
  one tool: dev server and bundler, test runner, Oxlint, the formatter, and type-aware checks. The
  configuration is in the root `vite.config.ts` (`lint`, `fmt`, `staged` sections).
  `docs/operations/00_development.md`: "`vp run check` is the one static check: format, lint, type
  errors". A project lint plugin (`oxlint-plugin-t3code/`, 31 rules) and `knip` for
  unused code run in CI.
- A strict `tsconfig.base.json`: `strict`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`,
  `verbatimModuleSyntax`, `erasableSyntaxOnly`.
- **One origin.** `AGENTS.md`, "Baking in origins": "Dev is single-origin and Vite proxies `/api`,
  `/ws`, `/oauth`, and `/.well-known`", and setting an API address at build time "bakes localhost
  into the bundle and silently breaks every remote browser". The proxied prefixes are one shared
  constant (`packages/shared/src/devProxy.ts`) so that the proxy and the server's fallback cannot
  drift. In production the server serves the built front end itself and marks the files named in
  Vite's manifest as immutable (`apps/server/src/http.ts`).
- CI (`.github/workflows/ci.yml`): Lint, Build and Test jobs, a check of the size of the web app's
  startup chunks, and a boot of the built web client in Chromium.

**Verdict.**

- **One origin, in development and in production: carries over, and is the first thing to take.**
  The front end calls relative addresses only; in development Vite proxies the API's prefix to the
  Python server; in production the Python app serves the built files and falls back to `index.html`
  for the client's routes. No address is ever baked into a bundle, there is no CORS, and the open
  question of what protects a mutation is not made harder by a second origin. It also suits a dev server reached
  from a phone. Cost: a proxy entry, a mount with a fallback, and all API routes under one prefix so
  the two cannot be confused (a constraint on #51).
- **Hashed files served as immutable: carries over, and replaces code.** Vite names built files by
  their content, so the hand-made version query and the `_Static` rule in
  `src/jobs/web/__init__.py` reduce to "everything under the assets directory is immutable,
  `index.html` is never cached".
- **One command that checks everything: carries over.** `AGENTS.md` here lists the checks one by one;
  the front end adds its own (types, lint, format, tests) and should come as one command. Cost: a
  script entry.
- **The strict compiler options: carry over, free.** `noUncheckedIndexedAccess` in particular is the
  TypeScript counterpart of `mypy --strict`.
- **Booting the built client in CI: carries over in part.** The Playwright journeys of section 6 do
  this by the way.
- **Vite+ itself: undecided here, and not needed.** It is one way to get the pieces; plain Vite,
  Vitest and a linter give the same result for one package.
  [#47](https://github.com/denniskasper/jobs/issues/47) owns the choice.
- **The workspace catalog, the custom lint plugin, `knip`, chunk budgets, scripts written with
  Effect: do not carry over.** Each is a cost of a large team and codebase.

## Worth taking

Ranked by what it buys against what it costs.

1. **One origin: Vite's proxy in development, the Python app serving the build in production, API
   under one prefix.** Cost: a few lines of configuration and one mount; saves CORS, a second
   deployment, and a class of "works on my machine" bugs.
2. **The server says what is under way; the client asks again only while it does and only for what
   is on screen; a mutation returns the new state, is never retried automatically.** Cost: a state
   field per resource that can have work in flight. No socket, no event stream to begin with.
3. **Primitives that own their look, and a shell that alone decides placement by width.** Cost: a
   foundation ticket that lands them first, and two sentences in `AGENTS.md`. This is what makes
   parallel page tickets safe.
4. **The generated client committed and checked for staleness in CI.** Cost: one script, one CI
   step.
5. **Tailwind 4 configured in CSS, tokens as custom properties, global CSS as the exception.** Cost:
   none beyond the look ticket; today's custom properties move over.
6. **Phone conventions in the primitives:** phone sizes first, 44 px hit areas on coarse pointers,
   safe-area utilities, `interactive-widget=resizes-content`. Cost: a few lines.
7. **The real built front end against `create_app` with the existing fakes, driven by Playwright
   from pytest, for a handful of journeys; logic out of components and unit-tested.** Cost: a build
   before those tests; the fakes are there.
8. **File-based routes, one file per page, with a layout route for the shell.** Cost: the router's
   plugin.
9. **A small resource for the chrome every page shares** (not pushed, markers on the tabs, version).
   Cost: one endpoint.
10. **Refusals as typed responses in the schema.** Cost: a model per kind of refusal.
11. **The strict TypeScript options, and one `check` command.** Cost: none.
12. **A reload-once guard for a tab left open across a deploy**, if routes are split into chunks.
    Cost: about forty lines.

## Not worth taking

- **Contracts as a shared TypeScript package.** Assumes a TypeScript server. The Python models and a
  generated client are this app's contract.
- **Effect, on either side** (schemas, RPC, atoms, services, scripts). It is the spine of T3 Code and
  a whole ecosystem to learn; nothing here needs it, and half of it presumes a TypeScript server.
- **WebSocket RPC, streaming subscriptions, sequence cursors, the connection supervisor.** Built for
  token streams, several devices and several servers. Three slow jobs for one person do not need
  them.
- **Event sourcing, projections, command receipts, an outbox.** The store is files in git
  (ADR 0002) and is out of scope to change.
- **A client-runtime package.** One client.
- **A pnpm workspace with `apps/` and `packages/`.** One front-end package.
- **Native mobile apps.** The installable web app is the phone app.
- **Forward-compatible schemas.** Client and server ship together.
- **Zustand, or any store library, up front.** Nothing to put in it yet.
- **Sixty primitives, a theme engine with custom themes, a boot script against theme flash.** A
  handful of primitives; the boot script only if a theme switch is ever wanted.
- **The lint plugin, `knip`, wire and chunk budgets, React Compiler enforcement, the scenario
  prover, server stories.** Guard rails for hundreds of contributors and agents on a large codebase.
- **Vite+ as a requirement.** Possibly fine, but a choice for #47 on its own merits, not something to
  inherit.

## What this bears on

- **The shape of the API ([#51](https://github.com/denniskasper/jobs/issues/51)).** All API routes
  under one prefix (worth taking 1). Mutations answer with the resource's new state; resources that
  can have work under way carry a state field the client reads to decide whether to ask again (2).
  One small resource for the shared chrome (9). Refusals declared as response models (10). T3 Code
  gives no reason to push from the server at this scale; it fetches snapshots over HTTP itself.
- **Where the front end lives and how it is built ([#54](https://github.com/denniskasper/jobs/issues/54)).**
  One directory, one `package.json`, no workspace (section 1). Vite proxy in development; the Python
  app serves the build with an `index.html` fallback and immutable hashed assets, which retires the
  hand-made stylesheet version (section 7). The manifest's theme colour is today read out of the
  stylesheet by the server, a coupling the build has to keep or replace.
- **The test seam ([#50](https://github.com/denniskasper/jobs/issues/50)).** The seam itself stays
  (`create_app` and its fakes already do what T3 Code's test clock, drained worker and replay
  provider do). Parity journeys: Playwright from pytest against the built front end. Front-end
  logic in plain modules with unit tests. Whether component tests run in a real browser or an
  emulated DOM is open; T3 Code forbids the emulator and pays for it.
- **The look ([#52](https://github.com/denniskasper/jobs/issues/52)).** Tokens in `@theme` from
  today's custom properties; primitives with variants that pages may not restyle; phone sizes as the
  base; hit areas and safe areas solved once in the primitives and the shell; dark mode by media
  query unless a switch is wanted.
- **The toolchain ([#47](https://github.com/denniskasper/jobs/issues/47)).** T3 Code runs React 19
  with the React Compiler, TanStack Router with file-based routes and automatic code splitting,
  Tailwind 4 through its Vite plugin with no config file, and Vitest with a Playwright-driven
  browser mode, all behind Vite+. It does **not** use a query-cache library: Effect atoms fill that
  role, so there is no data-layer precedent to borrow from it.
- **The client generator ([#46](https://github.com/denniskasper/jobs/issues/46)).** T3 Code does not
  generate its own client; it shares source. Where it does generate (from foreign schemas), the
  output is committed under a `_generated` directory, named `*.gen.ts`, and CI regenerates and
  fails on a difference. Those three habits are the part to copy.
