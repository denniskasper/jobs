# The web layer as it stands: routes, pages, scripts, tests

Read off `main` at `664404a`, for
[the map of the move to a JSON API and a single-page app](https://github.com/denniskasper/jobs/issues/42).
Nothing here is a decision. It is the list the tickets about the API's shape, the test seam, the
cutover and the slicing read.

Sources: `src/jobs/web/__init__.py` (1167 lines, the whole web module but for the bookmark
button), `src/jobs/web/templates/` (13 templates, 1434 lines), `src/jobs/web/static/dashboard.css`
(1066 lines), `tests/` (47 files, 855 collected tests).

## In short

- **44 routes**: 9 show a page, 28 change something, 4 serve a file built or kept in the store,
  3 are infrastructure (health, favicon, manifest), plus the static mount.
- **9 pages** in 4 tabs. One of them, the Application's page, is where 14 of the 28
  changing routes lead back to, and it holds 4 of the 7 inline scripts.
- **Nothing streams.** No server-sent events, no socket. The two places that keep up with work
  under way ask for their own HTML page again every 3 seconds.
- **Every change is a form post** answered by `303` to a page, or, refused, by the page itself
  rendered at the post's address with a status of 404, 409, 422 or 500 and what was entered kept.
- **Two GETs write**: showing Proposals commits what was shown for the first time, and showing
  Sources marks ended Registrations as seen.
- **Every page reads more than its own data**: the tab bar's two markers, the not-pushed note,
  today's date, the version, the development banner.
- **Nothing in the web module protects a mutation**: no token, no check of origin, no
  authentication; the only middleware is gzip.
- **Tests**: 41 of 47 files drive the app over HTTP, with about 570 test functions; about a
  quarter of those assert on markup, about half only on words in the page, the rest on status,
  files and commits alone. 18 tests in 9 files need the real Chromium, 14 of them for behaviour of
  the inline scripts or the layout.

## Pages

| Page | Template | Address | Tab |
| --- | --- | --- | --- |
| Dashboard | `dashboard.html` | `/` | Applications |
| New Application | `new_application.html` | `/applications/new` | Applications |
| Application | `application.html` (558 lines) | `/applications/{folder}` | Applications |
| Delete an Application | `delete_application.html` | `/applications/{folder}/delete` | Applications |
| Proposals | `proposals.html` | `/proposals` | Proposals |
| Left out | `left_out.html` | `/proposals/left-out` | Proposals |
| Sources | `sources.html` | `/sources` | Sources |
| Source | `source.html` | `/sources/{name}` | Sources |
| Documents | `documents.html` | `/documents` | Documents |

Shared pieces: `base.html` (head, rail with today's date, footer with the version, development
banner, the busy script), `tabs.html`, `notes.html` (the refusal and the not-pushed note),
`proposal_problems.html`.

`{folder}` is a path parameter that may hold slashes (`{folder:path}`), so the order of the routes
decides which one matches. `{name}` of a Source and `{source}/{name}` of a Posting are single
segments.

### What every page is given

`page()` adds to every template, whatever the page:

| Value | From | Cost |
| --- | --- | --- |
| `refusal` | the handler | |
| `not_pushed` | `committer.not_pushed()` | asks git |
| `today` | the clock | |
| `sources_marker` | `registrations.look()` | in memory |
| `proposals_new` | `proposing.look().new` | reads every kept Posting of every Source |
| `version`, `development`, `stylesheet` (hash) | set once at start | |

An API has to carry these somewhere: in each answer, or in one answer about the shell.

### The Application's page, by section

Section ids are addresses: redirects land on `#documents`, `#packet`, `#submissions`, and the
keeping-up script swaps `#letter` and `#conversation` whole.

| Section (`id`) | Shows | Changes it offers |
| --- | --- | --- |
| `posting` | the Posting, or why it cannot be read | give its text later |
| (written fields) | `notes`, `address` | save |
| `documents` | Documents held, shared ones that can be added | add shared, upload own, remove, move up or down |
| `packet` | the built Packet's files, the shapes | build; mark sent (channel, where) |
| `submissions` | Submissions with their kept files | none |
| `letter` | the Letter as PDF in an `iframe` or as text, a waiting Revision as difference or preview (`?view=preview`) | ask for a first, accept, reject, edit by hand |
| `conversation` | the messages, an answer under way | say, send again |
| `danger` | | link to the deletion page |

Its context is 28 values, read by 7 separate calls into the engine (`read_application`,
`posting_of`, `letters.look`, `documents_of`, `list_shared`, `packets.built`, `submissions_of`),
four of which may fail as `Malformed` and then do not refuse the page: three are shown as a problem beside their section, and the
shared Documents that could be added are left empty.

## Routes

Handler names are those in `create_app`; they are also the names `url_for` uses in the templates.

### Showing a page (GET)

| Route | Handler | Query it reads | Notes |
| --- | --- | --- | --- |
| `/` | `dashboard` | `deleted`, `at` | the notice after a Deletion |
| `/applications/new` | `new_application` | `company`, `role`, `link`, `deadline`, `text`, `title`, `cut` | target of the share sheet and the bookmark button; guesses fields from `title`; if `link` is already held, redirects `303` to that Application with `?again=1`, or renders that Application's page **at this address** when a text came along |
| `/applications/{folder}` | `application` | `view=preview`, `again` | unknown folder: the dashboard with a refusal, 404 |
| `/applications/{folder}/delete` | `deletion` | | shows what goes, deletes nothing; refused (sent, or an answer under way) it renders the Application's page |
| `/proposals` | `proposals` | | **writes**: `proposing.show()` commits and pushes what is shown for the first time |
| `/proposals/left-out` | `left_out` | | |
| `/sources` | `sources` | `url`, `label`, `rule`, `by-itself` | **writes**: marks Registrations seen unless the page asked for itself; "Try again" comes here with the three fields |
| `/sources/{name}` | `source` | | unknown name: the Sources page with a refusal |
| `/documents` | `documents` | | |

### Changing something (POST, form-encoded unless said)

All answer `303` to the page named when done. Refused, they render the page named at the post's
own address.

| Route | Handler | Fields | Done: to | Refused: renders | Waits on |
| --- | --- | --- | --- | --- | --- |
| `/applications` | `create` | `company`, `role`, `link`, `deadline`, `text` | Application | New Application, entered kept; already brought in: that Application | push |
| `/applications/{folder}` | `save_application` | `notes`, `address` (only those present) | Application | Application | push |
| `/applications/{folder}/status` | `set_status` | `status` | **Dashboard** | Dashboard | push |
| `/applications/{folder}/delete` | `delete` | | Dashboard `?deleted=&at=` | Application, or Dashboard when it is gone | push |
| `/applications/{folder}/posting/text` | `give_posting_text` | `text` | Application | Application, text kept | push |
| `/applications/{folder}/documents/add` | `add_held_document` | `name` | Application `#documents` | Application, "Not added." | push |
| `/applications/{folder}/documents/upload` | `upload_held_document` | `file` (multipart) | Application `#documents` | Application, "Not added." | push |
| `/applications/{folder}/documents/remove` | `remove_held_document` | `name` | Application `#documents` | Application, "Not removed." | push |
| `/applications/{folder}/documents/move` | `move_held_document` | `name`, `direction` | Application `#documents` | Application, "Not moved." | push |
| `/applications/{folder}/packet` | `build_packet` | `shape` | Application `#packet` | Application, "Not built." | Chromium, push |
| `/applications/{folder}/sent` | `mark_sent` | `channel`, `where` | Application `#submissions` | Application, "Not marked sent.", entered kept | push |
| `/applications/{folder}/letter/ask` | `ask_for_letter` | | Application | Application | nothing: the model is asked in the background |
| `/applications/{folder}/letter/say` | `say_about_letter` | `message` | Application | Application, message kept | background |
| `/applications/{folder}/letter/again` | `send_again` | | Application | Application | background |
| `/applications/{folder}/letter/accept` | `accept_revision` | | Application | Application | push |
| `/applications/{folder}/letter/reject` | `reject_revision` | | Application | Application | push |
| `/applications/{folder}/letter/edit` | `edit_letter` | `body` | Application | Application, body kept and its box open | push |
| `/proposals` | `pursue` | `posting` (many, each `source/name`) | Proposals | Proposals; **partly done**: the refused ones are named, the others are pursued | push, once for each |
| `/proposals/{source}/{name}/dismiss` | `dismiss` | | Proposals | Proposals | push |
| `/documents` | `add_document` | `name`, `file` (multipart) | Documents | Documents, name kept | push |
| `/sources` | `register` | `url`, `label`, `rule` | Sources | Sources, entered kept | nothing: explored in the background |
| `/registrations/{identifier}/clear` | `clear_registration` | | Sources | never | |
| `/sources/{name}` | `save` | `text` (the whole config) | Source | Source, text kept | push |
| `/sources/{name}/enabled` | `set_source_enabled` | `enabled` | Source | Source | push |
| `/sources/{name}/poll` | `poll` | | Source | Source | **the network, for the whole walk**, push |
| `/sources/{name}/rederive` | `derive_again` | | **no redirect**: `200` with the Source page showing the difference | Source | **the network and the model**, in the request |
| `/sources/{name}/rederive/accept` | `accept_derived` | `proposed`, `base` (hidden, from the page before) | Source | Source | push |
| `/poll` | `poll_all` | | Sources | Sources | the network, for every Source, push |

Three of these do not fit "post, then redirect":

- `derive_again` answers with a page that exists nowhere else: the proposed config travels to the
  browser in hidden fields and back with `accept_derived`. Rejecting is a plain link to the Source.
- `pursue` can be half done.
- `new_application` and `create`, for a link already held with a text, render one page at another
  page's address, because the text may be too long for an address.

Statuses of a refusal: `NotFound` 404, `AlreadyExists` 409, `NotCommitted` 500, any other `Refused`
422. Where a refusal is shown: at the top (`notes.html`) unless the page kept what was entered, in
which case beside the form it belongs to.

### Serving a file (GET)

| Route | Handler | What | Caching | When it cannot |
| --- | --- | --- | --- | --- |
| `/applications/{folder}/letter.pdf` | `letter_pdf` | the Letter, printed on each request | `no-store`, inline | 503 without a printer or when printing fails, 404, 422; plain text |
| `/applications/{folder}/letter/revision.pdf` | `revision_pdf` | the waiting Revision, printed on each request | `no-store`, inline | same |
| `/applications/{folder}/packet/{name}` | `packet_file` | a built file of the Packet | `no-store`, as attachment name | 404 plain text |
| `/applications/{folder}/sent/{number}/{name}` | `sent_file` | a file of a Submission as it was sent | default | 404 plain text |

### Infrastructure

| Route | What |
| --- | --- |
| `/health` | `ok`, or 503 when the data directory is not there |
| `/favicon.ico` | the SVG favicon |
| `/manifest.webmanifest` | built for each request with absolute addresses from `url_for`: `start_url` the dashboard, `share_target` a GET of `/applications/new` with `title`, `text`, `url` → `link`; colours read out of the stylesheet's `--ground` |
| `/static/…` | `dashboard.css` (immutable when asked for as `?<hash>`, else `no-cache`), `fonts/` (11 woff2, immutable), two favicons, two icons |

Not routes, but part of the surface: `lifespan` runs the scheduled poll when a `schedule` is
given; `app.state.registrations` and `app.state.letters` are what tests reach to run background
work by hand.

## Inline scripts

All plain, in the templates, no build, no dependency. Seven, in eight `script` tags, plus the
bookmark button.

| Script | In | What it does | What it holds on to |
| --- | --- | --- | --- |
| theme | `base.html` head | sets `data-theme` from the system before first paint | `prefers-color-scheme` |
| busy | `base.html` | a `form[data-busy]` on submit: button text swapped, disabled, `aria-busy`, a `.busy-note` filled from `data-busy-note`; a second submit prevented; undone on `pageshow` from the back cache | `data-busy`, `data-busy-since`, `data-busy-note`. Used by: build Packet, poll, poll all, derive again |
| `keeps-its-place` | `application.html` | keeps the scroll position across the reload a form post causes | `sessionStorage`, key by path |
| `marks-new` | `application.html`, only with messages | marks answers that came since the last visit as new; while the tab is hidden, a dot in the title and the other favicon | `localStorage` `seen:<folder>`, `[data-answer]`, `visibilitychange`, the `kept-up` event |
| `citing` | `application.html`, unless read-only | a "Cite" button on a selection inside one `[data-citable]` passage; quotes it as Markdown into `#message` | selection events, `#message` |
| `keeps-up` | `application.html`, only while an answer is under way | every 3 s fetches this page's HTML, replaces `#letter` and `#conversation`, fires `kept-up`; never while a field is focused or the Letter's box is open; stops when the fresh page no longer carries the script | the page's own address, the two ids |
| `reloads-itself` | `sources.html`, only while a Registration is going | every 3 s `location.replace` with `?by-itself=1`; never while a field is focused or a form is busy; a second small script removes the parameter from the address bar | `by-itself`, which the server reads to decide what counts as seen |
| bookmark button | `web/bookmark.py`, a `javascript:` address on New Application | on another site: opens `/applications/new` with title, address and selection, cut to 8000 characters of address, with `cut=1` | the absolute address of `/applications/new` and its query names |

What these are, read as requirements on a single-page app: state that today lives in the reload
(scroll, what was typed, what is busy), work under way shown without stealing the user's field,
"seen" kept by the browser for answers and by the server for Registrations, and one behaviour
on somebody else's page that depends only on an address.

Server-side presentation that is not a script: Markdown of model answers rendered with
`markdown-it` (no HTML, no images) by two template filters; the Letter's difference as
`<ins>`/`<del>`; badge classes chosen in Python (`STATUS_BADGES`, `HEALTH_BADGES`,
`REGISTRATION_BADGES`, the Sources tab marker); the timeline placed with `--at` and `--row`.
The Letter's PDF has its own template and stylesheet in `src/jobs/letter/`, printed by Chromium;
it is not part of the web layer.

## Tests

`tests/conftest.py` calls itself seam A: the running application driven through its HTTP surface,
with a temporary data directory, a fixed clock, an offline network, a remembering committer, a
scripted model and a remembering printer. The `dashboard` fixture is a Starlette `TestClient`.
Two helpers in it already read markup: `register` (finds "Check its config") and `try_again`
(finds "Try again").

### What ties a test to the markup

Five kinds, from loose to tight. The counts further down do not tell 1 from 4; the column
"kinds" does.

1. **Words**: `"…" in page`. Survives any markup; with JSON it survives only if the words are
   still made by the server.
2. **Following**: a link or a form's `action` is found by its label and requested (`New
   Application`, `Delete this Application`, `Keep it`, `Mark sent`, `Reject`). The test walks as
   the user does and never names a route.
3. **Reading a form back**: the value of an `input`, the content of a `textarea`, the `option`s,
   what is `checked`, hidden fields. This is how "what was entered is kept" is asserted.
4. **Scoping**: a region is cut out by id or class (`section#documents`, `#submissions`,
   `#danger`, `ul#registrations`, `figure.timeline`, `footer`, the tab bar, `div.difference`),
   stripped of tags, and its words compared.
5. **Structure as the assertion**: timeline dots with their classes and `--at`/`--row`,
   `<ins>`/`<del>`, the tab markers' badge classes and hidden words, `iframe.letter-pdf`,
   `data-busy` attributes, the stylesheet link with its hash, the manifest link, the presence of
   `keeps-up` and `reloads-itself`.

No test uses an HTML parser: all of it is regular expressions over `response.text`, most wrapped
in a helper local to its file.

What is asserted beside the page: status codes (422 in 52 places, 404 in 21, 303 in 18, 500 in 8,
503 in 4, 409 in 2), the files in the data directory read back, and `committer.commits`.

### File by file

Counted by a script over the syntax tree: a test function counts as "markup" when an assertion
holds a tag, an attribute or a regular expression over the page, as "words" when it only looks
for text, as "disk" when it reads or checks files. Approximate, and a parametrised function counts
once. "Own app" means the file builds `create_app` itself beside the fixture.

**Do not touch the web layer** (6 files, 110 functions): `test_extraction` 43, `test_fetching` 36,
`test_store` 16, `test_no_personal_data` 9, `test_models` 5, `test_image` 1.
`test_fetching` uses Chromium, for the engine's own rendering of other people's pages.

**Drive the app over HTTP** (41 files):

| File | Tests | Markup | Words | Disk | Commits | Kinds | Notes |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `test_sources` | 39 | 9 | 25 | 20 | 6 | 1, 2, 3 | |
| `test_proposals` | 29 | 11 | 13 | 0 | 5 | 1, 4, 5 | tab marker; imports engine modules too |
| `test_registrations` | 26 | 6 | 12 | 5 | 4 | 1, 2, 4, 5 | `reloads-itself`, `by-itself`, tab marker; own app |
| `test_packet` | 25 | 2 | 14 | 10 | 2 | 1, 2, 3 | one test with the real printer; own app |
| `test_polling` | 25 | 2 | 11 | 5 | 3 | 1 | own app (schedule) |
| `test_bringing_in` | 24 | 4 | 10 | 4 | 5 | 1, 2, 3 | asserts redirects and their targets |
| `test_deletion` | 23 | 7 | 8 | 11 | 9 | 1, 2, 4 | walks dashboard → page → confirm |
| `test_application_documents` | 21 | 2 | 10 | 15 | 5 | 1, 3, 4 | |
| `test_letter_steering` | 20 | 8 | 10 | 11 | 3 | 1, 2, 4 | own app |
| `test_letter_pdf` | 20 | 9 | 5 | 1 | 1 | 1, 4, 5 | mostly the HTML handed to the printer, not the web page |
| `test_registering_by_selectors` | 20 | 3 | 14 | 7 | 3 | 1, 2 | |
| `test_application_page` | 19 | 9 | 6 | 6 | 4 | 2, 3, 4 | |
| `test_letter_revision` | 19 | 6 | 10 | 9 | 7 | 1, 2, 5 | `<ins>`/`<del>`, `data-citable`; own app |
| `test_applications` | 18 | 8 | 5 | 6 | 0 | 1, 2 | |
| `test_letter_answers` | 18 | 4 | 10 | 3 | 1 | 1, 2, 5 | `keeps-up`; 3 browser tests; own app |
| `test_documents` | 17 | 0 | 7 | 14 | 2 | 1 | |
| `test_dashboard` | 16 | 5 | 8 | 0 | 0 | 1, 5 | stylesheet address and caching, fonts, favicon |
| `test_submission` | 14 | 2 | 11 | 3 | 4 | 1, 2, 3, 4 | |
| `test_text_later` | 14 | 2 | 7 | 0 | 6 | 1, 3 | |
| `test_git_commits` | 13 | 3 | 4 | 12 | 3 | 1 | own app over a real git repository |
| `test_source_health` | 13 | 0 | 13 | 0 | 0 | 1 | own app |
| `test_pursue_gate` | 12 | 2 | 8 | 7 | 2 | 1, 3 | |
| `test_letter_material` | 12 | 0 | 11 | 2 | 1 | 1 | mostly what the model was asked |
| `test_letter_by_hand` | 11 | 5 | 3 | 6 | 4 | 2, 3 | 1 browser test |
| `test_letter_sent` | 10 | 6 | 3 | 5 | 2 | 1, 4 | |
| `test_linkedin` | 10 | 1 | 3 | 1 | 1 | 1 | |
| `test_several_postings_on_one_page` | 10 | 0 | 8 | 1 | 0 | 1 | |
| `test_letter_preview` | 9 | 5 | 3 | 3 | 1 | 4, 5 | the view switch as a tab bar |
| `test_rederivation` | 9 | 5 | 4 | 6 | 3 | 2, 3, 5 | hidden fields, `<ins>`/`<del>` lines |
| `test_rederiving_selectors` | 9 | 3 | 6 | 4 | 1 | 1, 5 | |
| `test_timeline` | 8 | 6 | 2 | 0 | 0 | 5 | the tightest: classes, order, inline custom properties |
| `test_commits` | 7 | 0 | 2 | 0 | 7 | 1 | |
| `test_git_pushes` | 7 | 0 | 5 | 7 | 4 | 1 | own app over real git |
| `test_bookmark_button` | 6 | 1 | 5 | 0 | 0 | 3, 5 | 3 browser tests; imports `jobs.web.bookmark` |
| `test_installable` | 5 | 0 | 2 | 0 | 0 | 5 | manifest link on every page, manifest JSON, icons |
| `test_waiting` | 3 | 0 | 3 | 0 | 0 | 5 | all 3 in the browser, against a real `uvicorn` |
| `test_on_a_phone` | 3 | 0 | 1 | 0 | 0 | 5 | 2 in the browser: no page wider than a phone, actions in view |
| `test_citing` | 2 | 0 | 0 | 0 | 0 | 5 | both in the browser |
| `test_development_banner` | 2 | 0 | 1 | 0 | 0 | 1 | own app |
| `test_footer` | 2 | 1 | 1 | 0 | 0 | 4 | the version, on every page |
| `test_prose_model` | 2 | 0 | 2 | 0 | 0 | 1 | own app |

Sums over the 41: 572 functions, 137 of them with a markup assertion, 286 with words only, 184
reading files, 99 looking at commits. Categories overlap.

### Tests in the real browser

Skipped where Chromium cannot start.

| File | Test is about | Depends on |
| --- | --- | --- |
| `test_citing` (2) | the Cite button | `citing` |
| `test_bookmark_button` (3) | the button pressed on another page, the cut | `bookmark.py`, the form's field names |
| `test_waiting` (3) | busy forms, a rederivation under way, the Sources page reloading | busy, `reloads-itself`; serves the app with `uvicorn` in a thread |
| `test_letter_answers` (3) | an answer arriving, marked new, scroll kept | `keeps-up`, `marks-new`, `keeps-its-place` |
| `test_letter_by_hand` (1) | no answer arrives under an open box | `keeps-up` |
| `test_on_a_phone` (2) | every page within a phone's width, actions in view | the stylesheet, every page |
| `test_letter_pdf` (1), `test_packet` (1) | the real printer | the engine, not the web layer |
| `test_fetching` (2) | rendering other people's pages | the engine |

Fourteen of the eighteen are about behaviour that moves into the single-page app whole.

### What the tests hold on to, in one list

- **The routes by address**: most tests post to literal paths (`/sources`, `/applications/…/letter/say`),
  a minority find them by following.
- **Form field names**, as the names of what is posted and as what is read back.
- **`303` and where it leads**, in 18 places, 11 of them in `test_bringing_in`.
- **Refusals as a status plus words in the page**, in about 80 places.
- **Words the server writes**: section headings, labels of links and buttons, the sentences of
  notes and refusals. The largest tie by far, and the one a move of wording into the client
  breaks without a test noticing why.
- **A dozen ids and classes**, listed under kinds 4 and 5.
- **`app.state.registrations` and `app.state.letters`**, through the two helpers in `conftest.py`.
- **Files and commits**: untouched by how pages are served.

## Facts the later tickets asked for

- **For the shape of the API**: the engine already answers in values, not markup. Handlers are
  thin: read the form, call one engine function in a thread, catch `Refused` and `NotCommitted`,
  redirect. The exceptions are the Application's page (7 reads, 28 values), the half-done pursue,
  the rederivation that lives only in the page, and the two GETs that write. Presentation that sits
  in Python today: three badge maps, the tab marker, the Markdown filters, the `goes` list of a
  Deletion, the default of "where" when marking sent.
- **For the test seam**: `create_app` and its fixtures hold whatever is served. What changes is
  what a test reads from an answer. Kinds 2 to 5 are about HTML; kind 1 depends on where the words
  are written.
- **For the cutover**: all pages share `base.html`, `tabs.html`, `notes.html` and one stylesheet,
  and link each other only through `url_for`. The Application's page is half of the templates and
  most of the scripts. The addresses the manifest, the share target and the bookmark button name
  are `/`, `/applications/new` and `/manifest.webmanifest`.
- **For the slicing**: by tab, the surface divides into Applications (dashboard, new, page,
  deletion: 24 routes, 4 templates, about 22 test files), Proposals (4 routes, 3 templates, 2
  test files), Sources and Registrations (10 routes, 2 templates, about 10 test files), Documents
  (2 routes, 1 template, 1 test file). The Application's page divides again along its sections, each with its
  own routes and test files: Posting and written fields, Documents, Packet and Submissions, Letter
  and Conversation, Deletion. Everything meets in one file, `web/__init__.py`, in one stylesheet
  and in `conftest.py`.
