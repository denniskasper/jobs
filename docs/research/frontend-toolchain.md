# The front-end toolchain as it stands

Research for [#47](https://github.com/denniskasper/jobs/issues/47), part of the map
[#42](https://github.com/denniskasper/jobs/issues/42). The stack is chosen (React and TypeScript
built with Vite, TanStack Router and Query, Tailwind, FastAPI behind it); this note records its
state, not an argument for it.

Everything here was looked up on **2026-12-20** from each project's own documentation, its release
notes, its GitHub releases and the npm registry. A claim carries the URL it came from. Where
something was tried rather than read, it says so: the version set at the end was installed, built,
typechecked and unit-tested once in a throwaway project on Node 24.22, outside this repository.

## Versions

Checked 2026-12-20. "Latest" is the npm `latest` dist-tag
(`https://registry.npmjs.org/<package>`); engines and peers are that version's `engines` and
`peerDependencies`.

| Package | Latest | Published | Node (`engines`) | Peers that matter |
| --- | --- | --- | --- | --- |
| `vite` | 8.4.4 | 2026-12-15 | `^20.19.0 \|\| >=22.12.0` | — |
| `@vitejs/plugin-react` | 6.3.1 | 2026-12-02 | `^20.19.0 \|\| >=22.12.0` | `vite ^8.0.0` |
| `react`, `react-dom` | 19.3.1 | 2026-10-14 | — | `react-dom` wants `react ^19.3.1` |
| `@types/react` / `@types/react-dom` | 19.3.4 / 19.3.0 | 2026-12-14 / 2026-09-09 | — | — |
| `@tanstack/react-router` | 1.171.0 | 2026-12-05 | `>=20.19` | `react`, `react-dom` `>=18` |
| `@tanstack/router-plugin` | 1.170.1 | 2026-12-05 | `^20.19.0 \|\| >=22.12.0` | `vite >=6.0.0`, `@tanstack/react-router ^1.171.0` |
| `@tanstack/react-query` | 5.108.9 | 2026-12-18 | — | `react ^18 \|\| ^19` |
| `tailwindcss` | 4.3.5 | 2026-11-06 | — | — |
| `@tailwindcss/vite` | 4.3.5 | 2026-11-06 | — | `vite ^5.2.0 \|\| ^6 \|\| ^7 \|\| ^8` |
| `typescript` | 7.1.2 | 2026-12-17 | `>=16.20.0` | — |
| `vitest` | 5.1.2 | 2026-11-25 | `^22.12.0 \|\| ^24.0.0 \|\| >=26.0.0` | `vite ^6.4.0 \|\| ^7.0.0 \|\| ^8.0.0` |
| `@vitest/browser-playwright` | 5.1.2 | 2026-11-25 | — | `vitest 5.1.2` (exact), `playwright *` |
| `vitest-browser-react` | 2.3.0 | 2026-09-04 | — | `vitest ^4 \|\| ^5`, `react ^18 \|\| ^19` |
| `playwright`, `@playwright/test` | 1.66.1 | 2026-12-17 | `>=20` | — |
| `jsdom` | 31.3.0 | 2026-12-13 | `^22.22.2 \|\| ^24.15.0 \|\| >=26.0.0` | — |
| `@testing-library/react` | 16.3.3 | 2026-08-27 | `>=18` | `react ^18 \|\| ^19`, `@testing-library/dom ^10` |
| `@testing-library/jest-dom` | 8.0.0 | 2026-11-19 | `>=22` | `vitest >=5 <6` |
| `msw` | 3.0.12 | 2026-12-19 | `>=22.12.0` | `typescript >=5.9.x`, `vite >=6` |
| `@base-ui/react` | 1.10.0 | 2026-12-18 | — | `react ^17 \|\| ^18 \|\| ^19` |
| `radix-ui` | 1.9.1 | 2026-12-17 | — | `react ^16.8` … `^19.0` |
| `react-aria-components` | 1.23.0 | 2026-12-02 | — | `react ^16.8` … `^19` |
| `@headlessui/react` | 2.2.10 | 2026-04-07 | `>=10` | `react ^18 \|\| ^19` |

Node itself: the LTS lines are 24 ("Krypton", 24.24.0) and 26 ("Lithium", 26.15.1)
(<https://nodejs.org/dist/index.json>).

Majors, in one line each:

- **Vite 8**, released 2026-03-12. Rolldown is its "single, unified, Rust-based bundler", with Oxc
  as the compiler; Node 20.19+ or 22.12+; ESM only
  (<https://vite.dev/blog/announcing-vite8>). The supported lines are 8.4 (regular patches), 8.3
  and 7.3 (important fixes), 8.2 and 6.4 (security only); majors come about once a year
  (<https://vite.dev/releases>).
- **React 19**, latest minor 19.3 (19.3.0 on 2026-09-09) (<https://react.dev/versions>). There is
  no React 20 on npm; `next` and `canary` are still 19.3 builds.
- **TanStack Router 1.x**. Wants React 18 or later and recommends TypeScript 5.3 or later; calls
  file-based routing "the recommended option for most projects"
  (<https://tanstack.com/router/latest/docs/framework/react/quick-start>).
- **TanStack Query 5.x**. "Compatible with React v18+"; its browser floor is Chrome 91, Firefox 90,
  Safari and iOS 15 (<https://tanstack.com/query/latest/docs/framework/react/installation>).
- **Tailwind CSS 4** (docs at v4.3). Its floor is higher than anything else here: Chrome 111,
  Safari 16.4, Firefox 128 (<https://tailwindcss.com/docs/compatibility>).
- **TypeScript 7**, the native port written in Go: 7.0 on 2026-07-08, 7.1 on 2026-12-17
  (<https://devblogs.microsoft.com/typescript/announcing-typescript-7-0/>,
  <https://devblogs.microsoft.com/typescript/announcing-typescript-7-1/>). See the surprises below.

React's own guide for an app without a framework names this stack: a build tool "like `vite`,
`parcel`, or `rsbuild`", TanStack Router as one of two suggested routers, TanStack Query as one of
three suggested for REST-style backends
(<https://react.dev/learn/build-a-react-app-from-scratch>).

## What each requires of the others

- **Vite and its React plugin.** `@vitejs/plugin-react` 6 needs Vite 8. It "uses Oxc for React
  Refresh transform" and "Babel is no longer a dependency". The React Compiler is opt-in, through a
  `reactCompilerPreset` helper and `@rolldown/plugin-babel`
  (<https://vite.dev/blog/announcing-vite8>).
- **Vite and TypeScript.** Vite "only performs transpilation on `.ts` files and does NOT perform
  type checking", with Oxc; `isolatedModules: true` is required, and the types for asset imports
  come from `vite/client` in `compilerOptions.types`. Typechecking is a separate `tsc` run
  (<https://vite.dev/guide/features.html>). The `react-ts` template's build script is
  `tsc -b && vite build`.
- **TanStack Router and Vite.** File-based routing needs `@tanstack/router-plugin`, and "please make
  sure that '@tanstack/router-plugin' is passed before '@vitejs/plugin-react'". It writes
  `routeTree.gen.ts`, which linters and formatters must be told to ignore
  (<https://tanstack.com/router/latest/docs/framework/react/installation/with-vite>).
- **TanStack Router and Query.** No package joins them in a client-only app. The `QueryClient` is
  put in the router's `context`, a route's `loader` asks it for the data before render, and the
  component reads the same query with `useSuspenseQuery`
  (<https://tanstack.com/router/latest/docs/framework/react/guide/external-data-loading>). The
  hydration half of that page is for server rendering and does not apply here.
- **Tailwind and Vite.** Two packages and no config file: `npm install tailwindcss
  @tailwindcss/vite`, `tailwindcss()` in `plugins`, and `@import "tailwindcss";` in one CSS file
  (<https://tailwindcss.com/docs/installation/using-vite>). Tailwind 4 "is not designed to be used
  with CSS preprocessors like Sass, Less, or Stylus", and recommends against CSS modules beside it
  (<https://tailwindcss.com/docs/compatibility>).
- **Vitest and Vite.** "Vitest requires Vite >=v6.4.0 and Node >=v22.12.0" and "reads your
  `vite.config.*` by default" (<https://vitest.dev/guide/>). Its browser packages pin the exact
  Vitest version, so they are upgraded together.

Node is set by the strictest of these: Vitest and jsdom. Node 24 from 24.15 or Node 26 satisfies
every `engines` field in the table; Node 20 does not.

## Tailwind and what the app already has

What is carried over, from `src/jobs/web/static/dashboard.css`:

- A palette of ten custom properties on `:root` (`--ground`, `--sheet`, `--ink`, `--ink-2`,
  `--ink-3`, `--hair`, `--hair-soft`, `--accent`, `--accent-soft`, `--strike`), five status colours
  (`--st-*`), a shadow (`--lift`) and four font stacks (`--label`, `--text`, `--letter`, `--code`).
- A dark scheme already exists: `html[data-theme="dark"]` redefines the same properties and sets
  `color-scheme: dark`. An inline script in `templates/base.html` sets `data-theme` from
  `prefers-color-scheme` before first paint. Two `theme-color` metas follow the same media query.
- The type scale is not in custom properties. It is literal pixel sizes on the rules: 12 to 17, 20
  and 22, and one `clamp()` for the largest heading. Breakpoints are 860, 1000 and 1400 pixels.
- Sixteen `@font-face` rules for three self-hosted families (Barlow, Barlow Semi Condensed,
  Vollkorn), each split into `latin` and `latin-ext` by `unicode-range`, as `woff2` files under
  `static/fonts/` with their licences beside them.

### Taking the palette

Tailwind 4 is configured in CSS. A variable declared inside `@theme` in a known namespace becomes
utilities: `--color-*` gives `bg-*`, `text-*`, `border-*`; `--font-*` gives `font-*`; `--text-*`
gives font sizes; `--breakpoint-*` gives the responsive variants; `--shadow-*`, `--radius-*`,
`--spacing-*` likewise (<https://tailwindcss.com/docs/theme>).

The documented way to keep an existing palette that changes with a `data-theme` attribute is to
leave the variables where they are and point the theme at them with `@theme inline`. This is the
docs' own example (<https://tailwindcss.com/docs/colors>):

```css
:root { --acme-canvas-color: oklch(0.967 0.003 264.542); }
[data-theme="dark"] { --acme-canvas-color: oklch(0.21 0.034 264.665); }
@theme inline { --color-canvas: var(--acme-canvas-color); }
```

`inline` matters: without it the utility refers to the theme variable, which was resolved where it
was defined, and a redefinition lower in the tree is not seen (<https://tailwindcss.com/docs/theme>).
For this app that means the `:root` and `html[data-theme="dark"]` blocks move over unchanged and one
`@theme inline` block names them: `--color-ground: var(--ground);`, `--color-ink: var(--ink);`,
`--font-label: var(--label);`, `--shadow-lift: var(--lift);` and so on.

Three more things the same page gives:

- A namespace is emptied with `initial`: `--color-*: initial;` removes Tailwind's default colours so
  that only the app's exist, and `--*: initial;` removes the whole default theme
  (<https://tailwindcss.com/docs/theme>).
- A font size can bring its line height: `--text-body: 16px;` with
  `--text-body--line-height: 1.5;`. Since today's scale is literals, the migration has to name its
  steps; nothing can be mapped one to one.
- The opacity modifier works on such colours (`bg-accent/10`), and in hand-written CSS
  `--alpha(var(--color-x) / 10%)` does the same (<https://tailwindcss.com/docs/colors>).

Tried in the throwaway project: with `--color-*: initial`, `--text-*: initial` and
`--breakpoint-*: initial` and the app's names put in their place, the build emitted
`.bg-accent\/10` as `color-mix(in oklab, var(--accent) 10%, transparent)`, `.text-body` with its
line height, a `(width >= 860px)` media query for a breakpoint named `wide`, and no default colour.
The dark block came through as written.

### Dark mode

The `dark:` variant "by default uses the `prefers-color-scheme` CSS media feature". It is pointed
at the attribute the app already sets with one line
(<https://tailwindcss.com/docs/dark-mode>):

```css
@custom-variant dark (&:where([data-theme=dark], [data-theme=dark] *));
```

With the palette swapped by variables, most components need no `dark:` at all: `bg-ground` is
already the right colour in both schemes. The variant is for the few places where dark differs by
more than a colour. The inline script that sets `data-theme` before paint has to live in the
single-page app's `index.html`; Tailwind's docs show the same pattern and say to put it "inline in
`head` to avoid FOUC".

### Fonts and the base layer

- `@font-face` rules are plain CSS and stay as they are; the family is named in the theme with
  `--font-*` (<https://tailwindcss.com/docs/font-family>).
- Vite gives a file referenced by `url()` in CSS a hashed name, and inlines it as base64 below
  `assetsInlineLimit`. Files in `public/` are "copied to the root of the dist directory as-is" and
  not hashed (<https://vite.dev/guide/assets.html>). The font files already carry a hash in their
  names, so either works; under `src/` they would be hashed a second time.
- Preflight, which comes with `@import "tailwindcss"`, resets more than the current stylesheet
  does: margins and padding to zero on everything, headings to `font-size: inherit; font-weight:
  inherit`, lists to `list-style: none`, images to `display: block`, borders to `0 solid`
  (<https://tailwindcss.com/docs/preflight>). The app's own base rules (body font, `a`, 
  `:focus-visible`) go in `@layer base`.

## Unstyled component primitives

All four candidates accept React 19 in their peer ranges (table above), and all are styled by
passing `className`, which is all Tailwind needs. They differ in activity:

| Library | Package | Activity (npm and GitHub releases) | How state reaches Tailwind |
| --- | --- | --- | --- |
| Base UI | `@base-ui/react` | 1.10.0 on 2026-12-18; a minor roughly every one to two months (1.7 in August, 1.8 in September, 1.9 in October) | data attributes, e.g. `data-highlighted:bg-…`; `className` may be a function of state; CSS variables such as `--available-height` |
| Radix Primitives | `radix-ui` | 1.9.1 on 2026-12-17; six releases since October | `data-state` attributes |
| React Aria Components | `react-aria-components` | 1.23.0 on 2026-12-02; 1.22.0 on 2026-10-09 | data attributes or a render-prop `className`; a plugin shortens them |
| Headless UI | `@headlessui/react` | 2.2.10 on 2026-04-07; the one before it 2025-09-25 | built for Tailwind |

- **Base UI** documents Tailwind directly: "Apply Tailwind CSS classes to each part via the
  `className` prop" (<https://base-ui.com/react/handbook/styling>). It needs two things at setup:
  the app's root element gets `isolation: isolate` so that portalled popups stack above the page,
  and for iOS 26 Safari, `body { position: relative; }`
  (<https://base-ui.com/react/overview/quick-start>). The package was renamed: the old
  `@base-ui-components/react` stops at `1.0.0-rc.0` and is marked deprecated on npm.
- **Radix** "Primitives are unstyled—and compatible with any styling solution"; every part takes
  `className` and exposes `data-state` (<https://www.radix-ui.com/primitives/docs/guides/styling>).
  Imports now come from the one `radix-ui` package. Its docs' release page ends at 2026-07-20
  while npm has releases up to 2026-12-17
  (<https://www.radix-ui.com/primitives/docs/overview/releases>).
- **React Aria Components** has a first-party Tailwind plugin, `tailwindcss-react-aria-components`
  (2.2.0, peer `tailwindcss ^4.0.0`), loaded with `@plugin "tailwindcss-react-aria-components";`,
  which turns `data-[selected]:` into `selected:` (<https://react-aria.adobe.com/styling>).
- **Headless UI** is from Tailwind Labs, "designed to integrate beautifully with Tailwind CSS", and
  has the smallest set: sixteen components, no toast, no tooltip (<https://headlessui.com/>). It
  works, but it has had one release in the last fifteen months and no push to its repository since
  April 2026 (<https://github.com/tailwindlabs/headlessui/releases>).

Base UI, Radix and React Aria Components are all actively released; Headless UI is quiet. Choosing
among the three is a matter for the look, not for this note. In the throwaway project all three
installed side by side without a peer warning, and a Base UI dialog styled with Tailwind built.

## A Vite dev server in front of a Python API

Vite's dev server proxies by path prefix (<https://vite.dev/config/server-options.html>):

```ts
export default defineConfig({
  server: {
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
```

- "Any requests whose request path starts with that key will be proxied to the specified target",
  and "the request won't be transformed by Vite". A key starting with `^` is a regular expression.
  The options extend `http-proxy-3`; `rewrite` strips a prefix, `changeOrigin` rewrites the `Host`
  header, `ws: true` proxies WebSockets.
- The browser then sees one origin in development, as it will in production when the Python
  process serves the built files itself. No CORS configuration is needed on the API for this, and
  cookies behave the same in both.
- Everything the API serves that is not under the prefix needs its own key: the OpenAPI schema and
  docs pages, a PDF download, a manifest. Putting every server route under `/api` keeps the list to
  one line.
- "Vite does not check the origin of WebSocket requests before proxying", and `rewriteWsOrigin`
  defeats the target's own check. That matters if the page is ever pushed to over a WebSocket.
- A dev server reached under a name other than `localhost` needs two settings: `server.host` to
  listen beyond the loopback interface, and `server.allowedHosts` to list the name, since only
  `localhost`, `.localhost` and IP addresses are allowed by default. Setting `allowedHosts` to
  `true` is warned against (DNS rebinding).
- Behind a reverse proxy, hot reload needs the proxy to pass WebSockets; otherwise the client
  "will fall back to connecting the WebSocket directly to the Vite HMR server", for which
  `server.strictPort` is set.

Vite also documents the opposite arrangement, "backend integration": the backend renders the HTML
and includes Vite's scripts, in development from the dev server and in production from
`build.manifest` (<https://vite.dev/guide/backend-integration.html>). That is for server-rendered
pages with islands of script. For a single-page app whose `index.html` Vite owns, the proxy is the
fit, and production needs no manifest: the API serves `dist/` and falls back to `index.html` for
paths it does not know. How FastAPI does that fallback is the cutover's question; its
static-files tutorial shows only a plain mount (<https://fastapi.tiangolo.com/tutorial/static-files/>).

The proxy was read, not run: no dev server was started for this note.

## Test tools the projects recommend

- **Unit and component tests: Vitest.** TanStack Router's testing guide installs Vitest, React
  Testing Library, `@testing-library/jest-dom`, `@testing-library/user-event` and jsdom, and gives
  Jest only as the alternative
  (<https://tanstack.com/router/latest/docs/framework/react/how-to/setup-testing>). File-based
  routes are tested by importing `routeTree.gen`, building a router on `createMemoryHistory` at a
  chosen URL and rendering `RouterProvider`; the Vitest config must include the router plugin so
  the tree exists
  (<https://tanstack.com/router/latest/docs/framework/react/how-to/test-file-based-routing>).
- **Hooks that fetch: React Testing Library**, with a fresh `QueryClient` per test and
  `retry: false`, since the default is three retries with backoff. The page mocks the network with
  `nock` and points to Mock Service Worker as the alternative
  (<https://tanstack.com/query/latest/docs/framework/react/guides/testing>).
- **Components in a real browser: Vitest Browser Mode.** Vitest says it "is the recommended
  approach for component testing because it provides the most accurate testing environment", with
  `vitest-browser-react` for rendering and "for API requests, we recommend MSW"
  (<https://vitest.dev/guide/browser/component-testing>). The provider to start with is Playwright,
  `@vitest/browser-playwright`; the `preview` provider is not for CI
  (<https://vitest.dev/guide/browser/>). Simulated DOMs "only simulate a browser environment and
  not an actual browser"; browser mode costs a slower start and does not replace an end-to-end
  runner (<https://vitest.dev/guide/browser/why>).
- **The whole app in a browser: Playwright.** It is what TanStack Router's guide uses for
  end-to-end tests. `webServer` takes a list, so one config can start the Python API and the
  front end and wait for each `url` (<https://playwright.dev/docs/test-webserver>). It needs Node
  22, 24 or 26 (<https://playwright.dev/docs/intro>).

Vitest's two recommendations pull apart: TanStack's guides use jsdom, Vitest's own prefer a real
browser. Both run from one Vitest install, as separate projects. React's own documentation
recommends no test tool; its from-scratch guide does not mention testing
(<https://react.dev/learn/build-a-react-app-from-scratch>).

This repository already installs Chromium through Playwright's Python package for its PDF tests.
The npm `playwright` package downloads its own browser builds, matched to its own version, so the
two do not share one by default.

## What this means for the migration

A set that fits together, as of 2026-12-20, on Node 24 (24.15 or later) or Node 26:

```
vite 8.4            @vitejs/plugin-react 6.3
react 19.3          react-dom 19.3          @types/react 19.3    @types/react-dom 19.3
@tanstack/react-router 1.171                @tanstack/router-plugin 1.170
@tanstack/react-query 5.108
tailwindcss 4.3     @tailwindcss/vite 4.3
typescript 7.0 or 7.1
vitest 5.1          jsdom 31                @testing-library/react 16.3
@testing-library/dom 10.4                   @testing-library/jest-dom 8
@testing-library/user-event 14.6            msw 3
@vitest/browser-playwright 5.1              vitest-browser-react 2.3
playwright 1.66
one of: @base-ui/react 1.10, radix-ui 1.9, react-aria-components 1.23
```

Installed together with npm on Node 24.22, this resolved without a peer conflict. A project with
file-based routes, a query, a Base UI dialog and the Tailwind theme described above passed
`vite build`, `tsc -b` under TypeScript 7.0.2, and a jsdom test under Vitest. Not tried: the dev
proxy, Vitest's browser mode, Playwright.

What would surprise someone setting it up:

1. **`npm create vite@latest -- --template react-ts` now gives TypeScript 7 and oxlint.** The
   template pins `typescript ~7.0.2` and its lint script is `oxlint`, not ESLint. TypeScript 7 is
   the Go port: `strict` is on by default, `types` defaults to `[]`, and `baseUrl`,
   `moduleResolution: node` and `target: es5` are gone. 7.0 "does not ship with an API"; 7.1,
   three days old, ships "a new API" that is organised differently. Anything that calls the
   compiler from JavaScript has to say which it supports. This touches the generated client:
   `openapi-typescript` 7.13.0 declares `typescript ^5.x` as its peer, while
   `@hey-api/openapi-ts` 0.99.0 declares `>=5.5.3` and needs Node 22.18. The announcement's way to
   keep both is an alias, `typescript@npm:@typescript/typescript6`. Neither generator was run here.
2. **There is no Babel.** Vite 8 bundles with Rolldown and compiles with Oxc, and the React plugin
   no longer depends on Babel. A Babel plugin, the React Compiler included, has to be added through
   `@rolldown/plugin-babel`. Guides written for Vite 5 to 7 that mention esbuild or
   `rollupOptions` still work through a compatibility layer but describe the old names.
3. **There is no `tailwind.config.js`.** Tailwind 4 is configured in the stylesheet with `@theme`,
   `@custom-variant` and `@plugin`. Most material found by searching still describes version 3.
   Its browser floor (Safari 16.4, Chrome 111, Firefox 128) becomes the app's.
4. **`@theme inline`, not `@theme`,** for a palette that points at variables which change under
   `data-theme`. Without `inline`, dark mode silently keeps the light values in some places.
5. **Preflight removes default margins, heading sizes and list markers.** Markup carried over from
   the templates will look wrong until it has utilities; nothing inherits the old stylesheet's
   assumptions. The type scale is literal pixel values today and has to be named before it can be
   a theme.
6. **Node is new to this repository, and the floor is Node 22.12, in practice 24.** The image is
   `python:3.14-slim` with no Node in it, so the front end needs a build stage of its own, and
   CI and the Sandcastle image need Node too. Vitest 5 and jsdom 31 refuse Node 20.
7. **The router plugin goes before the React plugin,** and generates `src/routeTree.gen.ts`. That
   file has to be excluded from the linter and formatter. The plugin writes it when Vite runs, so
   it is either committed or generated before `tsc` runs; the template's `tsc -b && vite build`
   has them the other way round. In the throwaway project the build ran first; whether `tsc`
   fails on a fresh checkout without the file was not tried.
8. **The dev server rejects unknown host names.** Reaching it under any name but `localhost`
   needs `server.host` and that name in `server.allowedHosts`, and hot reload needs WebSockets
   passed through whatever sits in front.
9. **Base UI changed its package name** to `@base-ui/react`; the older name still installs a
   deprecated release candidate. **Headless UI is the quiet one** of the four.
10. **Test packages move as a block.** `@vitest/browser-playwright` pins Vitest exactly,
    `@testing-library/jest-dom` 8 accepts only Vitest 5, and the npm Playwright brings its own
    browsers apart from the ones the Python tests use.
