/** The bookmark button: a `javascript:` address which, kept in the bookmarks bar and pressed on
 * another site's page, opens the page that creates an Application with that page's title, address
 * and selection. Nothing about that page reaches the service but what the browser sends. */

// The selection travels behind the `#`, which a browser keeps to itself: the service refuses a
// request whose line and headers pass 16 KiB together, and the text of many a Posting does. What
// the browser takes there is far more than any Posting, and what is past MOST characters is left
// off, since an address it does not take would open nothing at all.
//
// With nothing selected it says so on that page, where the text still is, and goes on without a
// text only when told to. Written without line breaks: a browser drops them from an address, and
// the statements are kept apart by semicolons alone.
const MOST = 150_000

const NOTHING_SELECTED =
  "No text is selected, so the Posting would come without its text. Cancel, select the Posting's text and press Bring in again, or press OK to bring it in without."

const SCRIPT = [
  '(function(){',
  'var target=TARGET,text=String(getSelection());',
  'if(!text.trim()&&!confirm(QUESTION))return;',
  "location.href=target+'?title='+encodeURIComponent(document.title)",
  "+'&link='+encodeURIComponent(location.href)",
  "+'#text='+encodeURIComponent(Array.from(text).slice(0,MOST).join(''));",
  '})()',
].join('')

export function bookmarkButton(target: string): string {
  const script = SCRIPT.replace('TARGET', () => JSON.stringify(target))
    .replace('QUESTION', () => JSON.stringify(NOTHING_SELECTED))
    .replace('MOST', String(MOST))
  // The browser percent-decodes a `javascript:` address before it runs it.
  return `javascript:${script.replaceAll('%', '%25')}`
}

const inAttribute = (text: string) =>
  text.replaceAll('&', '&amp;').replaceAll('"', '&quot;').replaceAll('<', '&lt;')

/** A file of bookmarks, as browsers export and import them, with the bookmark button in it. It is
 * the one way to give the button an icon: a browser takes a bookmark's from the site it leads to,
 * and a `javascript:` address leads to none. `icon` is a `data:` address. */
export function bookmarkFile(button: string, icon: string): string {
  return `<!DOCTYPE NETSCAPE-Bookmark-file-1>
<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">
<TITLE>Bookmarks</TITLE>
<H1>Bookmarks</H1>
<DL><p>
    <DT><A HREF="${inAttribute(button)}" ICON="${icon}">Bring in</A>
</DL><p>
`
}

/** The text a bookmark button brought along, off the `#` of the address it opened. */
export function textBehind(hash: string): string | undefined {
  return new URLSearchParams(hash.replace(/^#/, '')).get('text') ?? undefined
}
