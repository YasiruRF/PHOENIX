"""Plain-text family back ends: HTML, Markdown and TXT. All derive from the same Document as PDF and DOCX."""
from __future__ import annotations

import html
import re

from .model import Document

_CSS = ("body{font-family:Arial,Helvetica,sans-serif;font-size:11pt;line-height:1.35;max-width:48rem;margin:2rem auto;"
        "padding:0 1rem;color:#000}h1{font-size:1.7rem;margin:0}h2{font-size:1.1rem;border-bottom:1px solid #000;"
        "margin:1.2rem 0 .4rem;text-transform:uppercase}h3{font-size:1rem;margin:.7rem 0 0}p{margin:.15rem 0}"
        ".dates,.meta{font-size:.9rem}ul{margin:.2rem 0 .2rem 1.2rem;padding:0}")


def render_html(doc: Document, path: str) -> str:
    e = html.escape
    out = ["<!doctype html>", '<html lang="en">', "<head>", '<meta charset="utf-8">',
           f"<title>{e(doc.title)}</title>", f"<style>{_CSS}</style>", "</head>", "<body>",
           f"<header><h1>{e(doc.name)}</h1>"]
    if doc.headline:
        out.append(f"<p>{e(doc.headline)}</p>")
    out += [f"<p>{e(line)}</p>" for line in doc.contact]
    out.append("</header>")
    for s in doc.sections:
        out += [f"<section><h2>{e(s.heading)}</h2>"]
        out += [f"<p>{e(t)}</p>" for t in s.paragraphs]
        out += [f"<p><strong>{e(c)}:</strong> {e(v)}</p>" for c, v in s.skill_lines]
        last = None
        for en in s.entries:
            if en.group and en.group != last:
                out.append(f'<p class="group"><em>{e(en.group)}</em></p>')
            last = en.group or last
            out.append(f"<h3>{e(en.title)}</h3>")
            if en.dates:
                out.append(f'<p class="dates">{e(en.dates)}</p>')
            if en.meta:
                out.append(f'<p class="meta">{e(en.meta)}</p>')
            if en.bullets:
                out.append("<ul>" + "".join(f"<li>{e(b)}</li>" for b in en.bullets) + "</ul>")
        out.append("</section>")
    out += ["</body>", "</html>"]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")
    return path


def _md(text: str) -> str:
    """Escape the few characters that would change meaning in Markdown (they do not change the visible words)."""
    return re.sub(r"([\\`*_{}\[\]<>])", r"\\\1", text)


def render_markdown(doc: Document, path: str) -> str:
    out = [f"# {_md(doc.name)}", ""]
    if doc.headline:
        out += [_md(doc.headline), ""]
    out += [_md(line) + "  " for line in doc.contact] + [""]
    for s in doc.sections:
        out += [f"## {_md(s.heading)}", ""]
        out += [_md(t) + "\n" for t in s.paragraphs]
        out += [f"**{_md(c)}:** {_md(v)}  " for c, v in s.skill_lines]
        if s.skill_lines:
            out.append("")
        last = None
        for en in s.entries:
            if en.group and en.group != last:
                out += [f"*{_md(en.group)}*", ""]
            last = en.group or last
            out.append(f"### {_md(en.title)}")
            out += [_md(x) + "  " for x in (en.dates, en.meta) if x]
            out.append("")
            out += [f"- {_md(b)}" for b in en.bullets]
            if en.bullets:
                out.append("")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out).rstrip() + "\n")
    return path


def render_text(doc: Document, path: str) -> str:
    out = [doc.name.upper()]
    if doc.headline:
        out.append(doc.headline)
    out += doc.contact + [""]
    for s in doc.sections:
        out += [s.heading.upper(), ""]
        out += [*s.paragraphs]
        out += [f"{c}: {v}" for c, v in s.skill_lines]
        if s.paragraphs or s.skill_lines:
            out.append("")
        last = None
        for en in s.entries:
            if en.group and en.group != last:
                out.append(en.group)
            last = en.group or last
            out.append(en.title)
            out += [x for x in (en.dates, en.meta) if x]
            out += [f"- {b}" for b in en.bullets]
            out.append("")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out).rstrip() + "\n")
    return path
