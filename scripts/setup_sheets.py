"""
Заполняет листы 'Акции' и 'Настройки' в таблице Lintu, печатает gid'ы всех листов.

Перед запуском: таблица должна быть расшарена с SA email
(см. service_account.json -> client_email) с ролью Editor.
"""
import gspread
from google.oauth2.service_account import Credentials

SHEET_ID = '1J4nnMVvObBRkRLreFZB3CTvi-S25lIFuIVWxIccsb5A'
SA_PATH = '/Users/fro.lov.n/Desktop/nezefir_debt_bot/service_account.json'
SCOPES = ['https://www.googleapis.com/auth/spreadsheets']

PROMOS = [
    ['тег',           'текст',                       'активна'],
    ['утренний кофе', 'американо до 11 за 99 ₽',     'да'],
    ['раф недели',    'фисташка 350 ₽',              'да'],
    ['5-я в подарок', 'копи штампы в приложении',    'да'],
    ['happy hour',    '−20% на латте до 12:00',      'нет'],
]

SETTINGS = [
    ['ключ',         'значение'],
    ['qr_url',       'https://taplink.cc/lintu'],
    ['app_title',    'приложение lintu'],
    ['app_cashback', '+ кешбек\nна каждый заказ'],
    ['header_tag',   'live menu · весна 26'],
]


def fill(ws, data):
    ws.clear()
    rows, cols = len(data), len(data[0])
    if ws.col_count < cols:
        ws.add_cols(cols - ws.col_count)
    if ws.row_count < rows:
        ws.add_rows(rows - ws.row_count)
    # RAW, чтобы строки с '+', '-', '=' не воспринимались как формулы.
    ws.update(values=data, range_name=f'A1:{chr(64 + cols)}{rows}',
              value_input_option='RAW')
    ws.freeze(rows=1)
    ws.format(f'A1:{chr(64 + cols)}1', {'textFormat': {'bold': True}})


def main():
    creds = Credentials.from_service_account_file(SA_PATH, scopes=SCOPES)
    client = gspread.authorize(creds)
    sh = client.open_by_key(SHEET_ID)

    titles = [w.title for w in sh.worksheets()]
    print(f'Существующие листы: {titles}')

    promos_ws = sh.worksheet('Акции') if 'Акции' in titles else sh.add_worksheet('Акции', 10, 5)
    settings_ws = sh.worksheet('Настройки') if 'Настройки' in titles else sh.add_worksheet('Настройки', 10, 3)

    fill(promos_ws, PROMOS)
    fill(settings_ws, SETTINGS)

    print('\nГотово. Gid листов:')
    for ws in sh.worksheets():
        print(f'  {ws.title}: {ws.id}')


if __name__ == '__main__':
    main()
