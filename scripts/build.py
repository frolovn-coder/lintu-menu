"""
Сборка статической версии меню.

Тянет CSV из 3 листов Google Sheets (Меню/Акции/Настройки), парсит,
встраивает прямо в HTML как inline JSON и пишет в dist/index.html.

После сборки страница рендерится мгновенно даже без работающего fetch
(нужно для Сбер ТВ и подобных, где запрос к docs.google.com может висеть).
JS на странице всё равно попытается обновить данные через fetch — где
работает (телефон, нормальный браузер) обновится; где нет — останется
то, что было на момент сборки.

Запуск: python3 scripts/build.py
"""
import csv
import json
import re
import shutil
import sys
from io import StringIO
from pathlib import Path
from datetime import datetime
from urllib.request import urlopen, Request

ROOT = Path(__file__).resolve().parent.parent
SRC_HTML = ROOT / 'index.html'
DST_DIR = ROOT / 'dist'
DST_HTML = DST_DIR / 'index.html'
SRC_LOGO = ROOT / 'lintu-logo.png'
DST_LOGO = DST_DIR / 'lintu-logo.png'

SHEET_ID = '1J4nnMVvObBRkRLreFZB3CTvi-S25lIFuIVWxIccsb5A'
GIDS = {
    'menu':     '675277046',
    'promos':   '1815313017',
    'settings': '1946426947',
}
CSV_URL_TPL = (
    'https://docs.google.com/spreadsheets/d/{sid}/gviz/tq?tqx=out:csv&gid={gid}'
)

BLOCKS = [
    {'name': 1,  'prices': [2,  3,  4]},
    {'name': 6,  'prices': [7,  8,  9]},
    {'name': 11, 'prices': [12, 13, 14]},
]


def fetch_csv(gid: str) -> str:
    url = CSV_URL_TPL.format(sid=SHEET_ID, gid=gid)
    req = Request(url, headers={'User-Agent': 'lintu-build/1.0'})
    with urlopen(req, timeout=20) as r:
        return r.read().decode('utf-8')


def parse_csv(text: str) -> list[list[str]]:
    return list(csv.reader(StringIO(text)))


def is_price(v: str) -> bool:
    return bool(re.match(r'^\d{2,4}$', (v or '').strip()))


def parse_menu(rows: list[list[str]]) -> list[dict]:
    cats: dict[str, dict] = {}
    for block in BLOCKS:
        current = None
        for row in rows:
            raw = (row[block['name']] if len(row) > block['name'] else '').strip()
            if not raw:
                continue
            prices = [
                int((row[c] or '').strip()) if c < len(row) and is_price(row[c]) else None
                for c in block['prices']
            ]
            has_price = any(p is not None for p in prices)
            if not has_price and (raw.startswith('*') or 'холодным' in raw.lower()):
                continue
            if re.match(r'^0\.\d', raw):
                continue
            if not has_price:
                title = re.sub(r'^ТЕКУЩЕЕ МЕНЮ\s+', '', raw, flags=re.I).strip()
                key = title.lower()
                if key not in cats:
                    cats[key] = {'title': title, 'items': [], '_keys': set()}
                current = cats[key]
            elif current:
                cold = '*' in raw
                name = raw.replace('*', '').strip()
                k = name.lower()
                if k in current['_keys']:
                    continue
                current['_keys'].add(k)
                current['items'].append({'name': name, 'cold': cold, 'prices': prices})
    # выкидываем служебные _keys из вывода
    return [{'title': c['title'], 'items': c['items']} for c in cats.values()]


def parse_promos(rows: list[list[str]]) -> list[dict]:
    yes_re = re.compile(r'^(да|yes|true|1|✓|✔|on)$', re.I)
    items: list[dict] = []
    for r in rows[1:]:
        if not r or not (r[0] if len(r) > 0 else '').strip():
            continue
        flag = (r[2] if len(r) > 2 else '').strip()
        if not yes_re.match(flag):
            continue
        items.append({
            'tag': (r[0] if len(r) > 0 else '').strip(),
            'text': (r[1] if len(r) > 1 else '').strip(),
        })
        if len(items) >= 4:
            break
    return items


def parse_settings(rows: list[list[str]]) -> dict:
    obj: dict[str, str] = {}
    for r in rows[1:]:
        if not r or not (r[0] if len(r) > 0 else '').strip():
            continue
        k = r[0].strip()
        v = (r[1] if len(r) > 1 else '').strip()
        obj[k] = v
    return obj


def main() -> int:
    print('Тянем CSV из Google Sheets…')
    menu_csv = fetch_csv(GIDS['menu'])
    promos_csv = fetch_csv(GIDS['promos'])
    settings_csv = fetch_csv(GIDS['settings'])

    print('Парсим…')
    menu = parse_menu(parse_csv(menu_csv))
    promos = parse_promos(parse_csv(promos_csv))
    settings = parse_settings(parse_csv(settings_csv))

    data = {
        'menu': menu,
        'promos': promos,
        'settings': settings,
        'built_at': datetime.now().isoformat(timespec='seconds'),
    }

    if not menu:
        print('ВНИМАНИЕ: меню пустое, что-то не так с парсингом', file=sys.stderr)
        return 2

    html = SRC_HTML.read_text(encoding='utf-8')
    pattern = re.compile(
        r'<script id="menu-data"[^>]*>.*?</script>',
        re.DOTALL,
    )
    inline = (
        '<script id="menu-data" type="application/json">'
        + json.dumps(data, ensure_ascii=False, separators=(',', ':'))
        + '</script>'
    )
    new_html, n = pattern.subn(inline, html, count=1)
    if n == 0:
        print('ОШИБКА: в index.html не найден placeholder <script id="menu-data">', file=sys.stderr)
        return 3

    DST_DIR.mkdir(parents=True, exist_ok=True)
    DST_HTML.write_text(new_html, encoding='utf-8')

    # data.json для same-origin fetch — браузеру не нужно ходить в docs.google.com
    (DST_DIR / 'data.json').write_text(
        json.dumps(data, ensure_ascii=False, separators=(',', ':')),
        encoding='utf-8',
    )

    if SRC_LOGO.exists():
        shutil.copy2(SRC_LOGO, DST_LOGO)

    total = sum(len(c['items']) for c in menu)
    print(f'Готово: {DST_HTML} ({len(new_html)} байт)')
    print(f'  меню: {len(menu)} разделов · {total} позиций')
    print(f'  акции: {len(promos)} активных')
    print(f'  настройки: {len(settings)} ключей')
    return 0


if __name__ == '__main__':
    sys.exit(main())
