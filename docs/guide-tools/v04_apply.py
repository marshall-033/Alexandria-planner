"""One-off: adds the 0.4 slides to docs/guide/<lang>.html from v04_blocks/<lang>.json and renumbers slides.
Usage: python3 v04_apply.py ru en de ..."""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
GUIDE = HERE.parent / "guide"


def section_span(html: str, sid: str) -> tuple[int, int]:
    a = html.index(f'<section class="slide" id="{sid}">')
    return a, html.index("</section>", a) + len("</section>")


def apply(lang: str) -> None:
    f = GUIDE / f"{lang}.html"
    html = f.read_text(encoding="utf-8")
    if 'id="backup"' in html:
        print(lang, "already done"); return
    B = json.loads((HERE / "v04_blocks" / f"{lang}.json").read_text(encoding="utf-8"))

    html = re.sub(r'(<span class="kicker">[^<]*)0\.3', r"\g<1>0.4", html, count=1)
    # profile table: the second row's last sentence is the language count
    a, b = section_span(html, "profile")
    sec = html[a:b]
    rows = re.findall(r"<tr><td>[^<]*</td><td>(.*?)</td></tr>", sec)
    old = rows[1]
    new = re.sub(r"[^.。]*[.。]\s*$", "", old.rstrip()).rstrip() + " " + B["languages"]
    sec = sec.replace(old, new.strip(), 1)
    html = html[:a] + sec + html[b:]

    # table of contents
    def toc_items(items):
        return "".join(f'\n    <li><a href="#{i}"><i>00</i>{t}</a></li>' for i, t in items)
    m = re.search(r'<li><a href="#phone">.*?</li>', html)
    html = html[:m.end()] + toc_items(B["toc_everyone"]) + html[m.end():]
    m = re.search(r'<li><a href="#self-update">.*?</li>', html)
    html = html[:m.end()] + toc_items(B["toc_admin"]) + html[m.end():]

    # first launch
    a, b = section_span(html, "setup")
    sec = html[a:b]
    start = sec.index('<p class="lead">')
    end = sec.index("</figure>", sec.index("img/00-mode.webp")) + len("</figure>")
    sec = sec[:start] + B["setup_intro"] + "\n    " + B["faq_install"] + sec[end:]
    last_li = sec.rindex("<li><b>")
    sec = sec[:last_li] + B["setup_demo_step"] + "\n      " + sec[last_li:]
    html = html[:a] + sec + html[b:]

    # phone: share menu note, then the new "for everyone" slides
    a, b = section_span(html, "phone")
    html = html[:b - len("</section>")] + "  " + B["phone_share"] + "\n  </section>\n\n  " + B["everyone"] + html[b:]
    # admin slides after one-click update
    a, b = section_span(html, "self-update")
    html = html[:b] + "\n\n  " + B["admin"] + html[b:]

    # renumber slides, their comments and the table of contents in document order
    n = iter(range(1, 100))
    html = re.sub(r'<span class="num">\d+</span>', lambda _: f'<span class="num">{next(n)}</span>', html)
    n = iter(range(1, 100))
    html = re.sub(r"<!-- (?:\d+|NEW \w[\w-]*) -->", lambda _: f"<!-- {next(n):02d} -->", html)
    n = iter(range(1, 100))
    toc_a, toc_b = html.index('<nav class="toc"'), html.index("</nav>")
    toc = re.sub(r"<i>\d+</i>", lambda _: f"<i>{next(n):02d}</i>", html[toc_a:toc_b])
    html = html[:toc_a] + toc + html[toc_b:]
    slides = len(re.findall(r'<section class="slide"', html))
    assert len(re.findall(r"<i>\d+</i>", toc)) == slides + 1, (lang, slides)  # + the author block
    f.write_text(html, encoding="utf-8")
    print(lang, "ok,", slides, "slides")


for lang in sys.argv[1:]:
    apply(lang)
