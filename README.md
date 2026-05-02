# Lintu live menu

Электронное меню кофейни Lintu для ТВ. Источник данных — Google Sheets.

## Как это работает

```
Google Sheets (Меню/Акции/Настройки)
            │
            ▼
   GitHub Actions cron (каждые 5 мин)
   ИЛИ Apps Script кнопка → webhook
            │
            ▼
   scripts/build.py — тянет CSV, парсит, генерит:
       dist/index.html  ← данные встроены inline
       dist/data.json   ← те же данные отдельно
            │
            ▼
   Cloudflare Pages (раздаёт статику)
            │
            ▼
   Браузер ТВ:
   1) рендер из inline-data — мгновенно
   2) опционально догружает /data.json (same-origin) для свежих правок
```

Браузер ТВ **никогда** не ходит в `docs.google.com` — это ключевой момент.
На Сбер ТВ запросы туда висели.

## Локальная разработка

```bash
# собрать актуальную версию
python3 scripts/build.py

# поднять локальный сервер
cd dist && python3 -m http.server 8000

# открыть http://localhost:8000
```

## Ручной деплой

```bash
python3 scripts/build.py
# затем drag-drop папки dist/ в Cloudflare Pages / Netlify
```

## Авто-деплой (GitHub Actions → Cloudflare Pages)

См. `.github/workflows/deploy.yml`. Триггеры:
- cron каждые 5 минут
- push в `main`
- ручной запуск (Run workflow в UI GitHub)
- `repository_dispatch` (webhook от Apps Script)

## Apps Script-кнопка для срочных правок

В таблице — **Расширения → Apps Script** → новая функция:

```javascript
function deployNow() {
  var token = 'YOUR_GH_PERSONAL_ACCESS_TOKEN';   // GitHub PAT с правами `workflow`
  var owner = 'YOUR_GH_USERNAME';
  var repo = 'lintu-menu';
  var url = 'https://api.github.com/repos/' + owner + '/' + repo + '/dispatches';
  UrlFetchApp.fetch(url, {
    method: 'post',
    contentType: 'application/json',
    headers: { 'Authorization': 'Bearer ' + token, 'Accept': 'application/vnd.github+json' },
    payload: JSON.stringify({ event_type: 'sheet-changed' }),
  });
  SpreadsheetApp.getUi().alert('Деплой запущен!');
}
```

Затем в редакторе кнопок таблицы: **Вставка → Рисунок** → нарисовать кнопку →
правый клик → **Назначить скрипт** → `deployNow`. Жмёшь — деплой.

## Структура листов в Google Sheets

| Лист       | Колонки                                                                | Что внутри |
|------------|------------------------------------------------------------------------|------------|
| Меню       | визуальная сетка (B-E классика+авторские, G-J освежающие, L-O не кофе+допы) | напитки, цены 0.2/0.3/0.4 |
| Акции      | `тег \| текст \| активна`                                              | до 4 активных промо |
| Настройки  | `ключ \| значение`                                                     | qr_url, app_title, app_cashback, header_tag |

## Секреты для GitHub Actions

Идут в **Settings → Secrets and variables → Actions** на GitHub:

- `CLOUDFLARE_API_TOKEN` — токен с правами на Pages (см. ниже)
- `CLOUDFLARE_ACCOUNT_ID` — Account ID из дашборда Cloudflare
