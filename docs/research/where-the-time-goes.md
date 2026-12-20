# Where the time goes in today's app

Measured on 2026-12-20 for [Where does the time go in today's app?](https://github.com/denniskasper/jobs/issues/43),
at version 664404a. Numbers and route names only; nothing here comes out of the store.

## How it was measured

- **Server**: `create_app` driven in process on a throwaway copy of the dev store, with the real
  `GitCommitter` and the real `ChromiumPrinter`. Every request is split into git, Jinja, Chromium
  and the rest. `where-the-time-goes/bench.py`.
- **Growth**: the same copy with its Applications and its kept Postings multiplied.
  `where-the-time-goes/scale.py`.
- **Browser**: headless Chromium against the dev server, over loopback and through the tailnet
  address, as fast as the box and with a phone emulated (150 ms latency, 1.6 Mbit/s, CPU four times
  slower). `where-the-time-goes/browser.py`.

The dev store is small: 3 Applications, 1 Source, 1 kept Posting. The box is the server itself, so
no number here holds the real distance between a phone and the server; the emulated phone stands
in for it.

Not measured: the deployed store, whose size nobody looked at; a push to the real data repository;
a poll, a Registration and bringing in a Posting, which wait on other people's hosts.

## The server, on the dev store

Median of 15 requests, in milliseconds.

| Route | Total | Of which |
| --- | ---: | --- |
| `GET /health` | 1 | |
| `GET /static/dashboard.css` | 3 | |
| `GET /` | 15 | Jinja 1, the rest reading the store |
| `GET /applications/new` | 10 | Jinja 1 |
| `GET /applications/{folder}` | 42 | Jinja 5 |
| `GET /proposals` | 18 | Jinja 1 |
| `GET /proposals/left-out` | 18 | Jinja 1 |
| `GET /documents` | 10 | Jinja 1 |
| `GET /sources` | 13 | Jinja 1 |
| `GET /sources/{name}` | 20 | Jinja 1 |
| `GET /applications/{folder}/letter.pdf` | 670 | Chromium 655 |
| `POST /applications/{folder}/status` | 19 | git add 3, git commit 9 |
| `POST /applications/{folder}` (notes) | 20 | git add 3, git commit 7 |
| `POST /sources/{name}/enabled` | 17 | git add 3, git commit 7 |
| the same three with a data repository on the same disk | 40 to 50 | plus git push 23 to 26 |

Rendering a template is 1 to 5 ms. A commit is about 10 ms. What is left is reading the store, and
a profile says what that is: 85 to 90 percent of a page's time is spent parsing YAML, with PyYAML's
loader written in Python. The one written in C is installed and not used.

A push to the real data repository was not measured. One exchange with GitHub from this box takes
0.42 s (`git ls-remote`, three times); a push makes at least that one and usually two, and it runs
inside the request, before the redirect is sent.

The shortest possible answer from the model, through the `claude` command as the service calls it,
takes 2.3 to 3.0 s. A real answer takes as long as the model writes. It runs outside the request,
and the page asks again every 3 seconds.

## The server, as the store grows

Every page asks how many Proposals are new, for the tab bar, and that reads every kept Posting of
every Source. The dashboard also reads every Application. Median of 7, in milliseconds, with the
loader in use today and with the one in C:

| Applications | Kept Postings | Loader | `GET /` | `GET /documents` | `GET /proposals` | `GET /sources` | `GET /applications/{folder}` |
| ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 3 | 1 | Python | 20 | 13 | 23 | 15 | 40 |
| 3 | 1 | C | 6 | 4 | 5 | 6 | 17 |
| 30 | 100 | Python | 836 | 792 | 1569 | 745 | 797 |
| 30 | 100 | C | 62 | 46 | 97 | 45 | 53 |
| 100 | 500 | Python | 3999 | 3860 | 7809 | 3915 | 3885 |
| 100 | 500 | C | 260 | 190 | 417 | 211 | 216 |

About 8 ms for each kept Posting, on every page, whatever the page shows. The multiplied Postings
are copies of the one the dev store holds, 12.7 kB with its description; shorter ones cost less.

## The browser, on top

Median of 5 loads (3 with the phone emulated), milliseconds from the start of the navigation. A
cold load has nothing cached, a warm one has the stylesheet and the fonts. Loopback and the tailnet
address differ by 10 to 20 ms on a cold load and not at all on a warm one, so one table:

| Page | | First paint | Load | Requests | kB on the wire |
| --- | --- | ---: | ---: | ---: | ---: |
| `/` | cold | 80 | 92 | 5 | 80 |
| `/` | warm | 56 | 39 | 5 | 2.5 |
| `/applications/{folder}` | cold | 148 | 790 | 6 | 112 |
| `/applications/{folder}` | warm | 84 | 750 | 6 | 11 |
| `/sources` | cold | 72 | 72 | 5 | 80 |
| `/documents` | cold | 64 | 64 | 5 | 80 |

With the phone emulated:

| Page | | First paint | Load |
| --- | --- | ---: | ---: |
| `/` | cold | 490 | 1000 |
| `/` | warm | 240 | 225 |
| `/applications/{folder}` | cold | 530 | 1190 |
| `/applications/{folder}` | warm | 280 | 900 |
| `/sources` | warm | 240 | 235 |
| `/documents` | warm | 220 | 217 |

| Moving about, warm | As fast as the box | Phone emulated |
| --- | ---: | ---: |
| A tab link, `/` to `/sources`, until loaded | 100 | 350 |
| `POST /applications/{folder}/status`, until the dashboard is loaded again | 65 | 430 |

- The first visit fetches 80 kB, of which the three or four fonts are about 70. After that a page
  is its own markup, 2 to 11 kB compressed. The stylesheet and the fonts are kept for good.
- The scripts are a few inline lines. Nothing waits on them.
- The Application page with a Letter takes 0.7 s longer to finish loading than any other: the
  frame that shows the PDF has Chromium started on the server every time the page is asked for.
  The text is on screen long before.
- An action is two exchanges, the POST and the page it redirects to, and the whole page is parsed
  and laid out again.

## What a new front end can remove, and what sits in the engine

Measured on the dev store, today's app is not slow: every page is on screen within 150 ms on the
box and within about half a second on an emulated phone's first visit.

**A new front end can remove** the reload of the whole page on every move: the 100 ms of a tab
change on the box, 350 ms on the phone, and the second exchange of every action, about 150 to
200 ms on the phone. It can show what it already holds while it asks, which the pages cannot. That
is the clumsy part. It is a few hundred milliseconds for each move, and it does not grow.

**The engine holds everything that grows or is long:**

1. Reading the store. Every page reads every kept Posting, with the slow loader: about 0.8 s a page
   at 100 kept Postings, 4 s at 500. An API in front of the engine as it is inherits this in every
   answer that reads the store. A single-page app softens it only by asking for the tab bar's
   counts once instead of on every page.
2. The push, inside every action that commits: at least 0.4 s, likely about a second, against
   10 ms for the commit itself.
3. Chromium, started for each PDF: 0.65 s, once for each look at an Application with a Letter.
4. The model: seconds to minutes, and up to 3 s more until the page asks again.

Which of the two the user felt depends on the size of the deployed store, which was not looked at.
Counting its kept Postings and Applications and reading the table above answers it.
