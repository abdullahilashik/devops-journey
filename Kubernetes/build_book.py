"""Build a PDF book from the Kubernetes/*.md chapters.

Pass 1 renders the book with placeholder page numbers in the index,
reads the PDF to find where each chapter starts, then pass 2 renders
again with the real page numbers.
"""
import html, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE / "pylib"))
from markdown_it import MarkdownIt  # noqa: E402
from pypdf import PdfReader  # noqa: E402

SRC = HERE  # the chapters sit next to this script
OUT = HERE / "Kubernetes-From-Local-Lab-to-Production.pdf"
EDGE = r"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
AUTHOR = "Abdullahil Ashik Md Arefin"
BOOK_TITLE = "Kubernetes"
SUBTITLE = "From a Local Lab to Production"

md = MarkdownIt("commonmark").enable("table").enable("strikethrough")


def chapter_key(p: Path):
    return [int(x) for x in p.stem.split("-")[1].split(".")]


def chapter_title(text: str, num: str) -> str:
    step = re.escape(num.split(".")[0] if num != "3.2" else "none")
    m = re.search(rf"\*\*Step\s+{step}:\s*(.+?)\*\*", text)
    if m:
        return m.group(1).strip().rstrip(".")
    return {"3.2": "The Deployment YAML, Line by Line"}.get(num, f"Chapter {num}")


def inline(title: str) -> str:
    # Render `code` in titles; escape the rest.
    return md.renderInline(title)


chapters = [("intro", "Introduction", "A Roadmap from Local Lab to Production",
             (SRC / "introduction.md").read_text(encoding="utf-8"))]
for p in sorted(SRC.glob("chapter-*.md"), key=chapter_key):
    num = p.stem.split("-", 1)[1]
    text = p.read_text(encoding="utf-8")
    chapters.append((num, f"Chapter {num}", chapter_title(text, num), text))

CSS = """
@page { size: A4; margin: 22mm 20mm 22mm 20mm;
  @bottom-center { content: counter(page); font: 10pt 'Segoe UI', sans-serif; color: #666; } }
@page :first { @bottom-center { content: none; } }
body { font: 10.5pt/1.55 'Segoe UI', Calibri, sans-serif; color: #1d1d1f; }
.cover { height: 250mm; display: flex; flex-direction: column; justify-content: center; text-align: center; }
.cover h1 { font-size: 46pt; margin: 0; color: #326ce5; letter-spacing: 1px; }
.cover .sub { font-size: 20pt; color: #333; margin-top: 8mm; }
.cover .rule { width: 60mm; height: 3px; background: #326ce5; margin: 14mm auto; }
.cover .by { font-size: 11pt; color: #777; text-transform: uppercase; letter-spacing: 2px; }
.cover .author { font-size: 18pt; margin-top: 3mm; }
.toc { page-break-before: always; }
.toc h1 { font-size: 24pt; color: #326ce5; border-bottom: 2px solid #326ce5; padding-bottom: 3mm; }
.toc ol { list-style: none; padding: 0; margin: 0; }
.toc li { display: flex; align-items: baseline; padding: 1.6mm 0; break-inside: avoid; }
.toc a { color: inherit; text-decoration: none; }
.toc .lab { flex: 0 0 25mm; font-weight: 600; color: #326ce5; }
.toc .ttl { flex: 0 1 auto; }
.toc .dots { flex: 1 1 auto; border-bottom: 1px dotted #999; margin: 0 2mm; transform: translateY(-1mm); }
.toc .pg { flex: 0 0 10mm; text-align: right; font-variant-numeric: tabular-nums; }
.chapter { page-break-before: always; }
.chapter > header { margin-bottom: 8mm; border-bottom: 2px solid #326ce5; padding-bottom: 4mm; }
.chapter > header .lab { font-size: 12pt; text-transform: uppercase; letter-spacing: 2px; color: #326ce5; font-weight: 600; }
.chapter > header h1 { font-size: 22pt; margin: 2mm 0 0; line-height: 1.25; }
.marker { font-size: 1pt; color: #fff; }
h2 { font-size: 16pt; } h3 { font-size: 13.5pt; color: #1f4fa8; margin-top: 7mm; } h4 { font-size: 11.5pt; }
h2, h3, h4 { break-after: avoid; }
code { font-family: Consolas, 'Cascadia Mono', monospace; font-size: 9.3pt; background: #f1f3f6; padding: 0 3px; border-radius: 3px; }
pre { background: #f6f8fa; border: 1px solid #dde2e8; border-left: 3px solid #326ce5; padding: 3mm 4mm; border-radius: 4px;
      white-space: pre-wrap; word-wrap: break-word; }
pre code { background: none; padding: 0; font-size: 8.8pt; line-height: 1.45; }
blockquote { border-left: 3px solid #f0ad4e; background: #fff8ec; margin: 4mm 0; padding: 2mm 4mm; }
table { border-collapse: collapse; width: 100%; margin: 4mm 0; font-size: 9.5pt; }
th, td { border: 1px solid #cfd6de; padding: 1.5mm 2.5mm; text-align: left; vertical-align: top; }
th { background: #eef3fc; }
tr { break-inside: avoid; }
hr { border: none; border-top: 1px solid #ddd; margin: 6mm 0; }
a { color: #1f4fa8; }
"""


def build_html(pages: dict) -> str:
    toc_items, bodies = [], []
    for i, (num, label, title, text) in enumerate(chapters):
        anchor = f"ch-{i}"
        pg = pages.get(anchor, "000")
        toc_items.append(
            f'<li><a href="#{anchor}" class="lab">{html.escape(label.replace("Chapter ", "Ch. "))}</a>'
            f'<a href="#{anchor}" class="ttl">{inline(title)}</a><span class="dots"></span>'
            f'<span class="pg">{pg}</span></li>')
        bodies.append(
            f'<section class="chapter" id="{anchor}"><header><div class="lab">{html.escape(label)}'
            f'<span class="marker">@@{anchor}@@</span></div><h1>{inline(title)}</h1></header>'
            f'{md.render(text)}</section>')
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>{BOOK_TITLE}: {SUBTITLE}</title><meta name="author" content="{AUTHOR}"><style>{CSS}</style></head><body>
<div class="cover"><h1>{BOOK_TITLE}</h1><div class="sub">{SUBTITLE}</div><div class="rule"></div>
<div class="by">Written by</div><div class="author">{AUTHOR}</div></div>
<nav class="toc"><h1>Contents</h1><ol>{''.join(toc_items)}</ol></nav>
{''.join(bodies)}</body></html>"""


def render(pages: dict) -> list:
    src = HERE / "book.html"
    src.write_text(build_html(pages), encoding="utf-8")
    subprocess.run([EDGE, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    "--generate-pdf-document-outline", f"--print-to-pdf={OUT}",
                    src.resolve().as_uri()], check=True, capture_output=True, timeout=180)
    found = {}
    for n, page in enumerate(PdfReader(OUT).pages, start=1):
        text = re.sub(r"\s", "", page.extract_text() or "")
        for m in re.finditer(r"@@ch-(\d+)@@", text, re.IGNORECASE):
            found.setdefault(f"ch-{m.group(1)}", str(n))
    return found


pass1 = render({})
pass2 = render(pass1)
assert pass1 == pass2, f"page numbers moved between passes: {pass1} vs {pass2}"
assert len(pass2) == len(chapters), f"found {len(pass2)} of {len(chapters)} chapters"
print("pages:", len(PdfReader(OUT).pages))
for i, c in enumerate(chapters):
    print(f"{pass2[f'ch-{i}']:>4}  {c[1]}: {c[2]}")
(HERE / "book.html").unlink(missing_ok=True)
print(OUT)
