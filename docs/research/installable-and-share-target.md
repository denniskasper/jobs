# What an installable app and a share target need from a single-page app

Research for [#48](https://github.com/denniskasper/jobs/issues/48), part of the map
[#42](https://github.com/denniskasper/jobs/issues/42). Sources were fetched on 2026-12-20; where a
page states when it was last updated, that date is given, because installability criteria have
changed over time.

## Short answer

- Nothing here needs a service worker. Chrome dropped it from its installability criteria (108 on
  mobile, 112 on desktop), and a share target that uses GET is an ordinary navigation to an
  address of the app.
- Three things stay answered by the server: the manifest at the address it has today, the icons at
  stable addresses, and the app's HTML for the address a share or the bookmark button opens
  (`/applications/new?...`), like for any deep link.
- A share target that POSTs cannot be received by the single-page app alone: a page's script never
  sees the body of the request that loaded it. It needs either a route on the server or a service
  worker. Today's share target uses GET, so this does not arise unless it is changed.

## How it works today

- `src/jobs/web/__init__.py` serves `/manifest.webmanifest` as `application/manifest+json`: name,
  short name, `start_url` (the dashboard), `display: standalone`, colours read from the
  stylesheet, 192 and 512 px PNG icons each as `any` and `maskable`, and a `share_target` with
  `method: GET`, `action` the page that creates an Application, and `params` mapping `title`,
  `text`, `url` to `title`, `text`, `link`. Every address in it is absolute, built from the
  request.
- `templates/base.html` links the manifest from every page and declares `theme-color`.
- The receiving route, `/applications/new`, reads the query, guesses the fields, and either shows
  the form filled in or leads to the Application that already holds that link. Nothing is created
  until the form is posted.
- `src/jobs/web/bookmark.py` builds a `javascript:` address that navigates to the same page with
  the same query parameters (plus `cut=1` when the selection was cut to keep the address within
  8000 characters). The app's own absolute address is written into it by the server.
- There is no service worker, and `tests/test_installable.py` asserts that no page mentions one.
  That was decided in [#14](https://github.com/denniskasper/jobs/issues/14); the bookmark button
  in [#13](https://github.com/denniskasper/jobs/issues/13).

## Installability today

### Chromium (Chrome, Edge, Samsung Internet)

Chrome's current criteria (web.dev, last updated 2024-09-19): the app is not already installed;
the user has clicked or tapped the page at least once and spent at least 30 seconds on it; it is
served over HTTPS; and its manifest has `short_name` or `name`, `icons` with a 192 px and a 512 px
icon, `start_url`, `display` one of `fullscreen`, `standalone`, `minimal-ui` or
`window-controls-overlay`, and no `prefer_related_applications: true`. A service worker is not in
the list. <https://web.dev/articles/install-criteria>

The service worker was removed deliberately. Chrome's announcement (last updated 2023-12-05): "we
have removed the requirement to have a service worker that implements the `fetch()` method for
installation from the menu", "since version 108 on mobile and 112 on Desktop". The reason given is
that sites added service workers with empty fetch handlers only to pass the check. The same post
said that "for now the algorithm that displays the install prompt still requires the presence of a
`fetch()` handler"; the later criteria page no longer lists one. Installing from the browser's
menu is what this app relies on, and that needs none either way.
<https://developer.chrome.com/blog/update-install-criteria>

MDN states the same list for "Chromium-based browsers, including Google Chrome, Samsung Internet,
and Microsoft Edge", requires `https` (or `localhost`), and says of service workers: "While not a
requirement for a PWA to be installable, many PWAs use service workers to provide an offline
experience."
<https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable>

The manifest specification itself sets no criteria: "Any website is an installable web
application", and offering installation is left to the user agent (W3C Working Draft of
2026-12-04, section 4). <https://www.w3.org/TR/appmanifest/>

### Android

"The only browsers that install PWAs as WebAPKs are Chrome on devices with Google Mobile Services
(GMS), and Samsung Internet on Samsung devices. This gives them a real entry in the app launcher
and switcher, and in the system settings." Firefox, Edge, Opera, and Chrome without GMS "instead
add a browser-badged homescreen shortcut that opens the site in the browser".
<https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable>

Chrome generates the WebAPK from the manifest, and a manifest change means the APK is generated
again. <https://web.dev/articles/webapks>

### Desktop

- Chromium browsers install an app that has a manifest on every desktop system they support.
- Safari on macOS Sonoma (Safari 17) and later has Add to Dock "for any web app with or without a
  manifest file".
- "Firefox does not support installing PWAs using a manifest file."
- On iOS 16.4 and later an app can be installed from the Share menu of Safari, Chrome, Edge and
  Firefox.

<https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable>

### How the manifest is found and resolved

- It is linked with `<link rel="manifest">` in the document's `<head>`, and "the manifest is
  fetched and processed on every page load" (manifest spec, section 1.17.6). In a single-page app
  that is one link in the one `index.html`. <https://www.w3.org/TR/appmanifest/>
- The response should be `Content-Type: application/manifest+json`; browsers generally accept
  `.json` with `application/json` too. "If the manifest requires credentials to fetch, the
  `crossorigin` attribute must be set to `use-credentials`, even if the manifest file is in the
  same origin as the current page." That matters only if the app ever sits behind a cookie login.
  <https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Manifest>
- `start_url` is parsed "using manifest URL as the base URL", so a manifest may use relative
  addresses and need not be generated per request. The default `scope` is the start URL "with its
  filename, query, and fragment removed", and the default `id` is the `start_url`.
  <https://www.w3.org/TR/appmanifest/>
- For an app that is already installed, Chrome warns: "Don't change the name or location of your
  web app manifest file", and on desktop "Changes to the `start_url` require the manifest `id` to
  be set". Chrome looks for manifest changes when the app is launched, at most once in 24 hours;
  on Android a change to `web_share_target` is among those that trigger a new WebAPK, applied once
  the app's windows are closed and the device is charging on WiFi, "within a day or two".
  <https://web.dev/articles/manifest-updates>

## The share target

### Status and support

- Web Share Target is not part of the Web App Manifest specification. It is its own document,
  which calls itself "an early draft of the Web Share Target spec", and adds the `share_target`
  member to the manifest. <https://wicg.github.io/web-share-target/> MDN marks it experimental and
  not Baseline.
  <https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Manifest/Reference/share_target>
- Support, from MDN's compatibility data: Chrome for Android 76, Chrome desktop 89, Edge and
  Samsung Internet following Chrome, Opera. Firefox: no; Firefox for Android: "The property
  parses, but has no effect." Safari, macOS and iOS: no.
  <https://github.com/mdn/browser-compat-data/blob/main/manifests/webapp/share_target.json>
- WebKit's position on the specification is "neutral", with concerns named as security and
  integration. <https://github.com/WebKit/standards-positions/issues/11> Mozilla's is positive,
  but nothing is implemented. <https://github.com/mozilla/standards-positions/issues/176>
- "On all platforms, your web app has to be installed before it will show up as a potential target
  for receiving shared data." (Chrome's guide, last updated 2019-11-08.)
  <https://developer.chrome.com/docs/capabilities/web-apis/web-share-target>

So the share target exists only in an installed app on a Chromium browser; on Android that means
the app was installed as a WebAPK.

### What the browser does on a share

The specification's steps: `method` defaults to `GET` and `enctype` to
`application/x-www-form-urlencoded`; the `action` must be within the manifest's scope; the user
agent creates a new top-level browsing context and navigates it to the `action`, with the shared
fields as the query for GET or as the request body for POST. `enctype` "is ignored when method is
GET". <https://wicg.github.io/web-share-target/>

That is a plain navigation, exactly like opening a link to the app.

### GET

"If the user selects your application, and your `method` is `GET` (the default), the browser opens
a new window at the `action` URL."
<https://developer.chrome.com/docs/capabilities/web-apis/web-share-target>

For a single-page app this is a deep link: the server answers the `action` path with the app's
HTML, and the script reads `title`, `text` and `link` from the address. No service worker and no
dedicated server route are involved. GET carries text only, and the whole share has to fit in an
address.

One detail of Android that today's code already lives with: "on Android, the `url` field will be
empty", and the address usually arrives in `text`, sometimes in `title`. (Same guide.) The
specification allows the user agent to move it into `url` by heuristics but does not require it.

### POST

The guidance is to use POST "if the share target performs a side-effect without any user
interaction" (specification), and POST with `multipart/form-data` is required to receive files
(Chrome's guide, MDN).

Who can read a POST: "You can either handle `POST` share data using server-side code, or, to
provide a better experience for offline users, a `fetch` event listener can be used to intercept
the HTTP request which allows you to access the data in a service worker." The reply is "ideally"
a 303 redirect, so that a reload does not post again.
<https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Manifest/Reference/share_target>

Chrome's guide adds: "The foreground page cannot process this data directly."
<https://developer.chrome.com/docs/capabilities/web-apis/web-share-target>

So a POST share can be received without a service worker, but only by a route on the server: the
server reads the body and redirects to an address of the app. A single-page app whose server only
hands out a static `index.html` cannot receive one; it would then need a service worker to catch
the request.

## The bookmark button

It is a `javascript:` address that sets `location.href` to the app's page with a query: the same
GET navigation as a share, from any browser, installed or not. Nothing in the manifest or a
service worker bears on it. It needs two things: the app's absolute address inside the script,
which a single-page app can take from its own `location.origin` instead of having the server write
it; and the server answering the target address with the app's HTML. The limit of 8000 characters
is the server's limit on a request line and stays a property of whatever serves that address.

## What a service worker would add, and risk

What it adds:

- It "functions like a proxy server" between the app and the network and can answer from a cache
  "even when offline".
  <https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API/Using_Service_Workers>
- It is what push messages and background sync wake up. <https://web.dev/learn/pwa/service-workers>
- It can receive a POST share in the browser, without the network (see above).

None of this is something the app does today. With every piece of data on the server, an offline
shell would show an app that can load nothing and save nothing.

What it risks:

- A second, slower release cycle. A new worker "waits while the old version is still controlling
  clients", and "Refreshing a page or reopening the PWA won't make the new service worker take
  control"; the user "must close or navigate away from all tabs and windows using the current
  service worker". `skipWaiting()` and `Clients.claim()` shorten this at the price of a page
  running under a worker it did not start with. For an installed app that is rarely closed, a
  cached shell can stay behind the API it talks to.
  <https://web.dev/learn/pwa/service-workers>
  <https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API/Using_Service_Workers>
- Caches that outlive a deploy: "The contents of the cache are kept until you clear them."
  (MDN, same page.)
- web.dev's own advice: "We recommend treating your service worker as optional and not requiring
  it for core features." <https://web.dev/learn/pwa/service-workers>

## What this means for the migration

Routes and files the server keeps answering:

1. **`/manifest.webmanifest`**, at that exact address, as `application/manifest+json`, linked from
   the one `index.html`. It may become a static file: relative addresses resolve against the
   manifest's own, and the colours can be written at build time. If it becomes static, it must not
   get a hashed filename; Vite's `public` directory is for files that "must retain the exact same
   file name (without hashing)" and serves them at the root. <https://vite.dev/guide/assets>
   Keep `start_url` resolving to the same address as today, since it is also the default `id` of
   the app already installed.
2. **The icons**, 192 and 512 px, at stable addresses the manifest names. Same remark about hashed
   filenames.
3. **The app's HTML for `/applications/new`** with any query, as part of the general rule that
   every address of the app answers with `index.html`. This is what a share and the bookmark
   button open. The `action` can stay as it is, with `method: GET` and the same `params`; if the
   address of that page changed, an installed app on Android would keep sharing to the old one
   until its WebAPK is regenerated, a day or two later.
4. **`theme-color`** moves into `index.html` as it stands in `base.html`.

What moves into the browser:

- Reading `title`, `text`, `link` and `cut` from the address and filling the form.
- Building the bookmark button's address, from `location.origin`.

What the receiving route does today on the server, and so becomes a call to the API: guessing the
fields from what came in, and finding out that the link already belongs to an Application and
leading there. Parity needs both; neither needs anything from the platform.

Service worker: **not needed, and better left out.** Installability does not require one, a GET
share target does not use one, and the app has no offline case. The test that no page registers
one can carry over. It would become necessary only if the share target had to accept files or a
POST *and* the server were not to receive it; with a FastAPI server on the same origin, a POST
share can be a route that redirects with 303, still without a worker.

Not verifiable from documentation: whether installing and sharing work on a real phone after the
cutover. #14 left that as a check by hand; it should be repeated once, on the installed app,
after the migration.
