#!/usr/bin/env python3
"""Builds preview.html: the README roughly the way GitHub shows it in dark mode.

Only for looking at it locally (the file is in .gitignore). Open it in a browser:

    python3 scripts/preview.py && xdg-open preview.html

Covers just the markdown this README uses: HTML blocks, ## headings, paragraphs,
**bold**, [links](url) and `code`. Everything else passes through as it is.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def inline(s):
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\[(.+?)\]\((.+?)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r"`(.+?)`", r"<code>\1</code>", s)
    return s


def md_to_html(md):
    out, para = [], []

    def flush():
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            para.clear()

    in_html = False
    for line in md.splitlines():
        if line.startswith("<!--"):
            flush(); in_html = "-->" not in line; out.append(line); continue
        if in_html and "-->" in line:
            out.append(line); in_html = False; continue
        if line.startswith("<") and not line.startswith("<sub"):
            flush()
            in_html = not line.rstrip().endswith(">") or in_html
            out.append(line)
            continue
        if in_html or line.startswith("  "):
            out.append(line)
            continue
        if line.startswith("## "):
            flush()
            out.append(f"<h2>{inline(line[3:])}</h2>")
        elif not line.strip():
            flush()
        else:
            para.append(line)
    flush()
    return "\n".join(out)


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FaeArtz README preview</title>
<style>
  body {{ background: #0d1117; color: #e6edf3; margin: 0;
         font: 16px/1.5 -apple-system, "Segoe UI", "Noto Sans", Helvetica, Arial, sans-serif; }}
  main {{ max-width: 900px; margin: 32px auto; padding: 24px 32px;
         border: 1px solid #30363d; border-radius: 6px; }}
  .hint {{ color: #7d8590; font-size: 12px; margin-bottom: 16px; }}
  a {{ color: #4493f8; text-decoration: none; }} a:hover {{ text-decoration: underline; }}
  h2 {{ border-bottom: 1px solid #30363d; padding-bottom: .3em; font-size: 1.5em; font-weight: 600; }}
  img {{ max-width: 100%; }}
  table {{ border-collapse: collapse; }} td {{ border: 1px solid #30363d; padding: 6px 13px; }}
  code {{ background: #6e768166; padding: .2em .4em; border-radius: 6px; font-size: 85%; }}
  sub {{ color: #7d8590; }}
  /* light mode like GitHub light; the <picture> tags switch the images by themselves */
  @media (prefers-color-scheme: light) {{
    body {{ background: #fff; color: #1f2328; }} main, h2, td {{ border-color: #d1d9e0; }}
    a {{ color: #0969da; }} .hint, sub {{ color: #59636e; }}
  }}
</style></head>
<body><main>
<div class="hint">FaeArtz/README.md (local preview, reload for the animation)</div>
{body}
</main></body></html>
"""

if __name__ == "__main__":
    html = PAGE.format(body=md_to_html((ROOT / "README.md").read_text(encoding="utf-8")))
    (ROOT / "preview.html").write_text(html, encoding="utf-8")
    print(f"wrote {ROOT / 'preview.html'}")
