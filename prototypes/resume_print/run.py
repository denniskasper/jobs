"""PROTOTYPE, throwaway: does the engine's printer reproduce the resume built outside it?

Takes a resume as it is built today (Markdown, its stylesheet, its photo) and the PDF that build
made, prints the same Markdown through the engine's own Printer in a few ways, and writes a report
that sets each beside the reference: page count, where the pages break, the words on each page,
and the pages as pictures with what differs marked red.

    .venv/bin/python prototypes/resume_print/run.py RESUME.md STYLE.css PHOTO.png REFERENCE.pdf OUT/

OUT belongs in the data directory or outside the repository: it shows a resume.
"""

import base64
import difflib
import html
import io
import re
import subprocess
import sys
from pathlib import Path

import pypdf
from markdown_it import MarkdownIt
from PIL import Image, ImageChops

from jobs.printing import ChromiumPrinter

# As the engine sets a Letter today: markup in the text is shown, no picture is fetched.
AS_LETTER = MarkdownIt("commonmark", {"html": False}).disable("image")
# With raw HTML let through, as the build outside the engine does.
WITH_HTML = MarkdownIt("commonmark", {"html": True})

# What the stylesheet would gain so that a rule written in Markdown, `---`, is the page break.
BREAK_RULE = "\nhr { break-after: page; border: 0; margin: 0; height: 0; visibility: hidden; }\n"

BREAK_DIV = re.compile(r'<div style="page-break-before: always;"></div>')
PHOTO_LINE = re.compile(r"^<img [^>]*>\n", re.MULTILINE)
RAW_LINK = re.compile(r'<a href="([^"]+)"[^>]*>([^<]+)</a>')
# The stylesheet's rules for print. The build outside the engine sets the page as a screen would
# show it, so there they never applied.
PRINT_BLOCK = re.compile(r"/\* Print optimizations \*/\s*@media print \{.*\}\s*\}\s*$", re.DOTALL)


def page(stylesheet: str, body: str, photo: str = "") -> str:
    return (
        '<!DOCTYPE html><html><head><meta charset="utf-8"><title>Resume</title>'
        f"<style>{stylesheet}</style></head><body>{photo}{body}</body></html>"
    )


def variants(markdown: str, stylesheet: str, photo: bytes) -> dict[str, tuple[str, str]]:
    """Each way of printing through the engine, by name: what it is, and the page."""
    embedded = (
        '<img src="data:image/png;base64,'
        f'{base64.b64encode(photo).decode()}" alt="Profile photo" width="120">'
    )
    # The text as the applicant would write it with no raw HTML: `---` where the page breaks,
    # a Markdown link, and no photo line, the photo being the template's to place.
    plain = RAW_LINK.sub(r"[\2](\1)", BREAK_DIV.sub("---", PHOTO_LINE.sub("", markdown)))
    return {
        "A": (
            "As a Letter is set today: raw HTML shown as text, no picture, the file untouched.",
            page(stylesheet, AS_LETTER.render(markdown)),
        ),
        "B": (
            "Raw HTML let through, the file untouched, the photo still a relative file name.",
            page(stylesheet, WITH_HTML.render(markdown)),
        ),
        "C": (
            "No raw HTML at all: `---` is the page break by one stylesheet rule, the link is a "
            "Markdown link, and the template places the photo, embedded in the page.",
            page(stylesheet + BREAK_RULE, AS_LETTER.render(plain), embedded),
        ),
        "D": (
            "As C, and the stylesheet without its rules for print, which the build outside the "
            "engine never applied.",
            page(PRINT_BLOCK.sub("", stylesheet) + BREAK_RULE, AS_LETTER.render(plain), embedded),
        ),
    }


def pictures(pdf: Path, into: Path, stem: str) -> list[Path]:
    subprocess.run(["pdftoppm", "-r", "80", "-png", str(pdf), str(into / stem)], check=True)
    return sorted(into.glob(f"{stem}-*.png"))


def words(pdf: Path) -> list[str]:
    return [(each.extract_text() or "") for each in pypdf.PdfReader(pdf).pages]


def first_words(text: str) -> str:
    return " ".join(text.split()[:6])


def differing(one: Path, other: Path, into: Path) -> tuple[float, Path]:
    """How much of the page differs, and a picture of the reference with that marked red."""
    a, b = Image.open(one).convert("RGB"), Image.open(other).convert("RGB")
    if a.size != b.size:
        b = b.resize(a.size)
    mask = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > 60 else 0)
    share = sum(1 for v in mask.tobytes() if v) / (a.width * a.height)
    marked = Image.composite(Image.new("RGB", a.size, (220, 0, 0)), a, mask)
    out = into / f"diff-{other.stem}.png"
    marked.save(out)
    return share, out


def embed(picture: Path) -> str:
    data = io.BytesIO(picture.read_bytes()).getvalue()
    return f'<img src="data:image/png;base64,{base64.b64encode(data).decode()}">'


def main() -> None:
    source, style, photo, reference, out = (Path(each) for each in sys.argv[1:6])
    out.mkdir(parents=True, exist_ok=True)
    printer = ChromiumPrinter()
    reference_pictures = pictures(reference, out, "reference")
    reference_words = words(reference)
    sections = []
    summary = []
    made = variants(
        source.read_text(encoding="utf-8"), style.read_text(encoding="utf-8"), photo.read_bytes()
    )
    for name, (what, content) in made.items():
        pdf = out / f"engine-{name}.pdf"
        pdf.write_bytes(printer.print(content))
        its_pictures = pictures(pdf, out, f"engine-{name}")
        its_words = words(pdf)
        same_words = " ".join(" ".join(its_words).split()) == " ".join(
            " ".join(reference_words).split()
        )
        breaks = [first_words(each) for each in its_words]
        rows = []
        shares = []
        for index, picture in enumerate(its_pictures):
            if index < len(reference_pictures):
                share, marked = differing(reference_pictures[index], picture, out)
                shares.append(share)
                rows.append(
                    f"<tr><td>{embed(reference_pictures[index])}</td><td>{embed(picture)}</td>"
                    f"<td>{embed(marked)}<br>{share:.2%} of the page differs</td></tr>"
                )
            else:
                rows.append(f"<tr><td>no such page</td><td>{embed(picture)}</td><td></td></tr>")
        lost = [
            line
            for line in difflib.unified_diff(
                " ".join(reference_words).split(), " ".join(its_words).split(), lineterm="", n=0
            )
            if line[:1] in "+-" and line[:3] not in ("+++", "---")
        ]
        summary.append(
            f"<tr><td>{name}</td><td>{html.escape(what)}</td><td>{len(its_words)}</td>"
            f"<td>{'yes' if same_words else 'no'}</td>"
            f"<td>{', '.join(f'{each:.2%}' for each in shares)}</td></tr>"
        )
        sections.append(
            f"<h2>{name}. {html.escape(what)}</h2>"
            f"<p>{len(its_words)} pages against {len(reference_words)}. Pages begin: "
            f"{html.escape(' / '.join(breaks))}</p>"
            f"<p>Words that differ ({len(lost)}): <code>{html.escape(' '.join(lost[:60]))}</code></p>"
            "<table><tr><th>built outside the engine</th><th>the engine's printer</th>"
            f"<th>what differs, in red</th></tr>{''.join(rows)}</table>"
        )
        print(
            name,
            len(its_words),
            "pages; same words:",
            same_words,
            "; differs:",
            [f"{each:.2%}" for each in shares],
            "; words off:",
            len(lost),
        )
        if lost:
            print("   ", " ".join(lost[:40]))
    (out / "report.html").write_text(
        "<!DOCTYPE html><meta charset='utf-8'><title>PROTOTYPE: the resume through the engine's "
        "printer</title><style>body{font:14px sans-serif;margin:2em}img{width:100%;border:1px "
        "solid #999}td{vertical-align:top;padding:4px;width:33%}table{border-collapse:collapse}"
        "th{text-align:left}.s td{width:auto;border:1px solid #ccc;padding:6px}</style>"
        "<h1>PROTOTYPE: the resume through the engine's printer</h1>"
        f"<p>Reference: {len(reference_words)} pages, beginning "
        f"{html.escape(' / '.join(first_words(each) for each in reference_words))}</p>"
        "<table class='s'><tr><th></th><th>how</th><th>pages</th><th>same words</th>"
        f"<th>differs, per page</th></tr>{''.join(summary)}</table>" + "".join(sections),
        encoding="utf-8",
    )
    print("report:", out / "report.html")


if __name__ == "__main__":
    main()
