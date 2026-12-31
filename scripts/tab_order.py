"""One place that decides the order of the tabs (display only).

The modules insert their own tab link next to a neighbour; this runs last (render_jev_ranking.render, before the page hash)
and sorts the links.  The order follows the daily use: decide -> where the money is, wide to narrow -> look for names ->
look back -> publish and rules.  A tab that is not listed keeps its place before the archive.  Labels and sections are untouched.
"""
from __future__ import annotations

import re

ORDER = ("t-market", "t-alloc",                                         # 今日の判断
         "t-rotation", "t-themes", "t-blue", "t-lead", "t-rs", "t-stage",  # 資金の流れ（広い → 狭い）。t-lead は tab_layout.py が作る
         "t-find", "t-today", "t-movers", "t-jev",                                # 銘柄を探す
         "t-narr", "t-weekly", "t-record",                              # 背景と振り返り
         "t-post1", "t-rules")                                          # 発信とルール
LAST = "t-port"                                                         # アーカイブ
# a link with the start / end comments its module uses to find it again
LINK = re.compile(r'(?:<!-- (\w+)_NAV_START -->)?<a\b[^>]*\bhref="#(t-[\w-]+)"[^>]*>.*?</a>(?:<!-- \w+_NAV_END -->)?', re.S)


def apply(text: str) -> str:
    m = re.search(r"<nav>(.*?)</nav>", text, re.S)
    if not m:
        return text
    links = [(x.group(2), x.group(0)) for x in LINK.finditer(m.group(1))]
    if not links or LINK.sub("", m.group(1)).strip() or len({k for k, _ in links}) != len(links):
        print("tab order: unexpected content in the navigation; left as it is", flush=True)
        return text
    pos = {k: i for i, k in enumerate(ORDER)} | {LAST: len(ORDER) + 1}
    links.sort(key=lambda x: pos.get(x[0], len(ORDER)))
    return text[:m.start(1)] + "".join(x for _, x in links) + text[m.end(1):]
