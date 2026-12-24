# Sales and Operations Analytics Platform

Status: Phase 6 (reports, tests, hardening). Needs Python 3.10-3.13 and PostgreSQL 14+.

## Setup (PowerShell, from the project root)
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1      # if blocked: Set-ExecutionPolicy -Scope Process RemoteSigned
pip install -r backend\requirements.txt
Copy-Item .env.example .env       # then edit the secrets
# psql is in C:\Program Files\PostgreSQL\<version>\bin
psql -U postgres -v app_password="SAME_AS_DB_PASSWORD" -f scripts\create_db.sql
cd backend
python manage.py makemigrations --check
python manage.py migrate
python manage.py seed
pytest
python manage.py runserver        # http://127.0.0.1:8000/admin/
```
Expected: 11 tests pass and the seed creates 200,000 orders and 500,000 items.
Demo users: `admin`, `manager`, `analyst` (West), password = `SEED_PASSWORD`.

## Notes
- Django owns the schema. Flask must never migrate it.
- `on_delete` is applied by Django, not by database cascades. Raw SQL deletes must delete children first.
- One product appears once per order; a repeated CSV line updates that item.

## Phase 2: API
Add `JWT_SECRET` (50+ random characters) to `.env`, then `pip install -r backend\requirements.txt`,
and from `backend`: `python manage.py migrate`, `pytest`, `python manage.py runserver`.

In a second PowerShell window:
```powershell
$body = @{username="analyst"; password="YOUR_SEED_PASSWORD"} | ConvertTo-Json
$r = Invoke-RestMethod http://127.0.0.1:8000/api/auth/login/ -Method Post -Body $body -ContentType "application/json"
$h = @{Authorization = "Bearer $($r.access)"}
Invoke-RestMethod "http://127.0.0.1:8000/api/orders/?page_size=3" -Headers $h | ConvertTo-Json -Depth 4
```
Expected: only West orders. Admin screen: http://127.0.0.1:8000/admin/ (log in as `admin`).

| Endpoint | Access |
|---|---|
| POST /api/auth/login/, refresh/, logout/ | public (login: 10 per minute) |
| GET /api/auth/me/ | logged in |
| GET /api/orders/, /api/orders/{id}/ | region scoped for analysts |
| GET /api/products/, /api/regions/ | logged in |
| POST, PATCH /api/regions/; /api/users/ | admin |

Order filters: status, region, date_from, date_to, search, ordering, page, page_size.

## Phase 3: CSV upload
Activate `.venv` in each window. From the project root:
```powershell
pip install -r ingestion\requirements.txt
cd ingestion
pytest                                  # 5 tests
flask --app app run --port 8001         # window 1 (keep Django running too)
python worker.py                        # window 2, from ingestion
```
Window 3, from the project root (`$r` is the analyst login from Phase 2):
```powershell
curl.exe -H "Authorization: Bearer $($r.access)" -F "file=@scripts/sample_sales.csv" http://127.0.0.1:8001/ingest/uploads
curl.exe -H "Authorization: Bearer $($r.access)" http://127.0.0.1:8001/ingest/uploads/ID
curl.exe -H "Authorization: Bearer $($r.access)" http://127.0.0.1:8001/ingest/uploads/ID/errors.csv
```
Expected: status completed, 3 rows loaded, 3 failed (wrong region, bad date, unknown SKU).

Analysts upload for their region, admins for any; managers cannot upload. Limit: 5 MB, 100,000 rows.
Run only one worker. Production-style serving on Windows: `waitress-serve --port=8001 app:app`.

## Phase 4: React app
Needs Node 20.19+ or 22.12+. Keep Django, Flask and the worker running, then in a fourth window:
```powershell
cd frontend
npm install
npm test        # 2 tests
npm run build   # type check and production build
npm run dev     # http://localhost:5173
```
Sign in as `analyst`: you see KPI cards, upload, and West orders only. `admin` sees all regions;
`manager` sees all regions and has no upload box.

New API: `GET /api/kpis/` (filters: region, date_from, date_to). Completed orders only.
Growth compares the last two full calendar months.

## Phase 5: SQL analytics and dashboards
```powershell
pip install -r ingestion\requirements.txt
cd backend
python manage.py migrate     # indexes and the daily_sales materialized view
pytest                       # 12 tests
python manage.py explain     # query plans with and without the indexes (development only)
cd ..\ingestion
pytest                       # 7 tests
```
Restart Flask and the worker, then click **Show charts** in the React app.

- Window functions and CTEs: `ingestion/analytics.py`.
- `daily_sales` is refreshed by the worker after each upload and by `seed`. Edits made in Django
  admin appear after the next upload, or after `REFRESH MATERIALIZED VIEW daily_sales;`.
- Growth compares each month with the previous month that has data; the current month is partial.

Index timings on 200,000 orders (Linux test machine, 25 newest orders):

| Query | Without | With |
|---|---|---|
| All regions | 24.8 ms (parallel sequential scan) | 0.03 ms |
| One region | 0.20 ms (walks the date index and filters) | 0.06 ms |

## Phase 6: reports, tests, hardening
No new migrations. Restart Django, Flask and the worker, then:
```powershell
cd backend;      pytest          # 14 tests
cd ..\ingestion; pytest          # 8 tests
cd ..\frontend;  npm install
npm test                          # 2 tests
npx playwright install chromium   # once, a browser download
$env:E2E_PASSWORD="YOUR_SEED_PASSWORD"
npm run e2e                       # 3 tests; all four services must be running
```
The browser tests write sample uploads and reports to your development database.

Reports: every role can generate them; analysts are limited to their region when requesting,
generating and downloading. Users see their own reports (admin sees all). Files are in `reports/`.
Django and the worker must see the same folder (`REPORT_DIR`).

Known limits: old report files are not cleaned up; login throttling is per server process.
