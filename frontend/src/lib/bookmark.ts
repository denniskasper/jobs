/** The bookmark button: a `javascript:` address which, kept in the bookmarks bar and pressed on
 * another site's page, opens the page that creates an Application with that page's title, address
 * and selection. Nothing about that page reaches the service but what the browser sends. */

// The longest address the button opens. The service refuses a request whose line and headers pass
// 16 KiB together; half of it leaves the headers their room.
const ADDRESS_LIMIT = 8000

// The selection is cut, a whole character at a time, to the most that keeps the address within
// the limit, and `cut` then tells the form so. Written without line breaks: a browser drops them
// from an address, and the statements are kept apart by semicolons alone.
const SCRIPT = [
  '(function(){',
  'var target=TARGET,limit=LIMIT;',
  'var chars=Array.from(String(getSelection()));',
  'function address(n){',
  "return target+'?title='+encodeURIComponent(document.title)",
  "+'&link='+encodeURIComponent(location.href)",
  "+'&text='+encodeURIComponent(chars.slice(0,n).join(''))",
  "+(n<chars.length?'&cut=1':'');}",
  'var n=chars.length;',
  'if(address(n).length>limit){',
  'var low=0,high=n-1;',
  'while(low<high){var middle=Math.ceil((low+high)/2);',
  'if(address(middle).length<=limit)low=middle;else high=middle-1;}',
  'n=low;}',
  'location.href=address(n);',
  '})()',
].join('')

export function bookmarkButton(target: string): string {
  const script = SCRIPT.replace('TARGET', () => JSON.stringify(target)).replace(
    'LIMIT',
    String(ADDRESS_LIMIT),
  )
  // The browser percent-decodes a `javascript:` address before it runs it.
  return `javascript:${script.replaceAll('%', '%25')}`
}
