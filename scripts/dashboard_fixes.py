"""Small display corrections. No portfolio calculation or trade rule changes."""
from __future__ import annotations
import html
import json
from pathlib import Path
from bs4 import BeautifulSoup


_TICKER_CHARS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-")
FAVICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E"
           "%3Crect width='16' height='16' rx='3' fill='%231f2a44'/%3E"
           "%3Cpath d='M3 11l3-3 2 2 5-5' stroke='%2334d399' stroke-width='2' fill='none'/%3E%3C/svg%3E")


def rs_tab_taps(soup: BeautifulSoup) -> int:
    """Make each row of the RS tab's Top10 lists open the ticker detail on tap.

    The RS63 / RS126 / RS189 Top10 rows (.rsx-item) carry the ticker only as
    text, so the page-wide [data-tkone] tap handler never sees them. The ticker
    is the first <b> inside .rsx-name. Returns the number of rows fixed.
    """
    fixed = 0
    for item in soup.select('#t-rs .rsx-item'):
        if item.get('data-tkone'):
            continue
        name = item.select_one('.rsx-name b')
        ticker = name.get_text(strip=True).upper() if name else ''
        if ticker and len(ticker) <= 15 and set(ticker) <= _TICKER_CHARS:
            item['data-tkone'] = ticker
            fixed += 1
    return fixed


def apply(text: str, root: Path) -> str:
    from tab_layout import restore
    text = restore(text)  # the modules expect their cards at the old places; render_jev_ranking lays the tabs out again
    text = text.replace("NQ運用判定（専用）", "NQ露出上限")
    soup = BeautifulSoup(text, "html.parser")
    rs_tab_taps(soup)
    # Browsers request /favicon.ico (404) when the page names no icon.
    if soup.head is not None and soup.head.find('link', rel='icon') is None:
        soup.head.append(soup.new_tag('link', attrs={'rel': 'icon', 'href': FAVICON}))
    # Only the two legacy Core 12 tables need containment; table styling stays.
    for table in soup.select('#t-port table'):
        if 'core-table-wrap' not in table.parent.get('class', []):
            wrapper = soup.new_tag('div', attrs={'class': 'core-table-wrap',
                'style': 'max-width:100%;overflow-x:auto;-webkit-overflow-scrolling:touch'})
            table.wrap(wrapper)
    # The sub-theme table can be a few px wider than a 375px phone; let it scroll.
    for table in soup.select('table.secrs'):
        if 'secrs-wrap' not in table.parent.get('class', []):
            table.wrap(soup.new_tag('div', attrs={'class': 'secrs-wrap',
                'style': 'max-width:100%;overflow-x:auto;-webkit-overflow-scrolling:touch'}))
    expo = soup.select_one('#taExpo')
    if expo:
        content = expo.get_text().replace('目標露出：', '目標露出（上限）：').replace(' ・ フル投資', '')
        expo.clear()
        label = soup.new_tag('span', attrs={'class': 'mut', 'style': 'font-weight:600'})
        label.string = '目標露出（上限）：'
        expo.append(label)
        expo.append(content.split('：', 1)[-1])
    estimate = soup.select_one('#taEst')
    if estimate:
        estimate.clear()
        estimate.append(BeautifulSoup('<span class="sar-badge est">推定・TradingViewで色を確認</span>', 'html.parser'))
    for script in soup.find_all('script'):
        raw = script.string
        if raw and 'function _nqExpo' in raw:
            script.string = raw.replace('フル投資：個別100%・レバ100%。', '目標露出（上限）：個別100%・レバ100%。').replace('目標露出：', '目標露出（上限）：').replace(' ・ フル投資', '').replace("'フル投資'", "'上限まで許容'").replace("return '個別 '", "return '目標露出（上限）：個別 '")
    card = soup.select_one('#taCard')
    badge = soup.select_one('#t-port .def-badge')
    old = soup.select_one('#taExecutionNote')
    if old:
        old.decompose()
    if card and badge and 'F2 点灯' in badge.get_text():
        note = soup.new_tag('div', attrs={'id': 'taExecutionNote', 'class': 'sub'})
        note.string = 'SOXL/TQQQの新規トランシェ保留中（F2）。露出上限と執行上の注意は別。売買ルール本体は変更しません。'
        card.select_one('.ta-top').insert_after(note)
    old = soup.select_one('#mc57-correction-note')
    if old:
        old.decompose()
    path = root / 'data/mc57.json'
    mc = json.loads(path.read_text()) if path.exists() else {}
    corrections = mc.get('corrections', [])
    if corrections:
        c = corrections[-1]
        target = soup.select_one('[data-history-key="mc57"] details.cxpl')
        if target:
            note = soup.new_tag('div', attrs={'id': 'mc57-correction-note', 'class': 'sub'})
            note.string = f"訂正公開 {c['published_at']}：{c['previous_mc57']:.2f} → {c['corrected_mc57']:.2f}。理由：{c['reason']}"
            target.append(note)
    text = str(soup).replace('<footer class="disc">', "<footer class='disc'>")
    try:  # 手動更新の案内 under the header (display only)
        import refresh_help
        text = refresh_help.apply(text, root)
    except Exception as exc:
        print(f"refresh help skipped: {exc!r}", flush=True)
    try:  # 局面チェック: re-render from the state stored in the page (display only)
        import phase_check
        text = phase_check.rerender(text, root)
    except Exception as exc:
        print(f"phase check re-render skipped: {exc!r}", flush=True)
    try:  # 過熱セクターの目印: re-render from the state stored in the page (display only)
        import sector_heat
        text = sector_heat.rerender(text, root)
    except Exception as exc:
        print(f"sector heat re-render skipped: {exc!r}", flush=True)
    try:  # 高値圏の目印: re-render from the state stored in the page (display only)
        import high_zone
        text = high_zone.rerender(text, root)
    except Exception as exc:
        print(f"high zone re-render skipped: {exc!r}", flush=True)
    try:  # 予測の答え合わせ: re-render from the committed log (display only)
        import prediction_log
        text = prediction_log.rerender(text, root)
    except Exception as exc:
        print(f"prediction log re-render skipped: {exc!r}", flush=True)
    try:  # F1〜F3の推移: re-render from the state stored in the page (display only)
        import regime_history
        text = regime_history.rerender(text, root)
    except Exception as exc:
        print(f"regime history re-render skipped: {exc!r}", flush=True)
    try:  # FTDの騙しチェック: re-render from the state stored in the page (display only)
        import ftd_check
        text = ftd_check.rerender(text, root)
    except Exception as exc:
        print(f"ftd check re-render skipped: {exc!r}", flush=True)
    try:  # 今回の下げの分解: re-render from the state stored in the page (display only)
        import decline_anatomy
        text = decline_anatomy.rerender(text, root)
    except Exception as exc:
        print(f"decline anatomy re-render skipped: {exc!r}", flush=True)
    try:  # SNS用の画像カード: redraw from the states stored in the page (display only)
        import post_cards
        text = post_cards.rerender(text, root)
    except Exception as exc:
        print(f"post cards skipped: {exc!r}", flush=True)
    try:  # 青の地図 tab: redraw from the state stored in the page or seed (display only)
        import blue_map
        text = blue_map.rerender(text, root)
    except Exception as exc:
        print(f"blue map skipped: {exc!r}", flush=True)
    try:  # RS tab: RS線の更新, redrawn from the stored state (display only)
        import rsline_map
        text = rsline_map.rerender(text, root)
    except Exception as exc:
        print(f"RS line map skipped: {exc!r}", flush=True)
    try:  # ステージ tab: redraw from the state stored in the page or seed (display only)
        import stage_map
        text = stage_map.rerender(text, root)
    except Exception as exc:
        print(f"stage map skipped: {exc!r}", flush=True)
    try:  # Themes tab: 横断テーマ, redrawn from the stored state (display only)
        import cross_themes
        text = cross_themes.rerender(text, root)
    except Exception as exc:
        print(f"cross themes skipped: {exc!r}", flush=True)
    try:  # 検索 tab: static page part, rows come from chart-data/finder.json (display only)
        import stock_finder
        text = stock_finder.rerender(text, root)
    except Exception as exc:
        print(f"finder skipped: {exc!r}", flush=True)
    try:  # notice when an added card missed the latest close
        import display_health
        text = display_health.apply(text, root)
    except Exception as exc:
        print(f"display health skipped: {exc!r}", flush=True)
    try:  # fold the explanations and internal notes on every tab (screenshot-clean)
        import explain_fold
        text = explain_fold.apply(text)
    except Exception as exc:
        print(f"explain fold skipped: {exc!r}", flush=True)
    try:  # ⛶ full-screen button on every card (SNS screenshots)
        import card_share
        text = card_share.apply(text)
    except Exception as exc:
        print(f"card share skipped: {exc!r}", flush=True)
    return text


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('--root', default='.')
    a = p.parse_args()
    root = Path(a.root)
    path = root / 'source-mc57.html'
    path.write_text(apply(path.read_text(), root), encoding='utf-8')
