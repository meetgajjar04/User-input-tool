# User Panel + Admin Panel + SQL Database + Excel Export

A small Flask app demonstrating the full flow:

1. **User panel** (`/`) — a public form where a user enters data.
2. **API** (`POST /api/submit`) — called by the form (via JS `fetch`), validates
   and stores the data in a **SQLite** database (`data.db`, via SQLAlchemy).
3. **Admin panel** (`/admin`) — login-protected dashboard that lists every
   record stored in the database.
4. **Excel export** (`/admin/export`) — one click to download all records as
   a `.xlsx` file (built with pandas + openpyxl).

## Project structure

```
webapp/
├── app.py                 # Flask app: routes, models, API, admin, export
├── requirements.txt
├── data.db                # created automatically on first run
├── templates/
│   ├── base.html
│   ├── index.html         # user form
│   ├── login.html         # admin login
│   └── admin.html         # admin dashboard/table
└── static/
    └── style.css
```

## Setup

```bash
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

The app runs at `http://127.0.0.1:5000/`.

- User form: `http://127.0.0.1:5000/`
- Admin panel: `http://127.0.0.1:5000/admin`
  - Default login: `admin` / `admin123`
  - **Change this before deploying anywhere real** — set the
    `ADMIN_USERNAME` and `ADMIN_PASSWORD` environment variables, and set a
    strong `SECRET_KEY` too:
    ```bash
    export SECRET_KEY="something-long-and-random"
    export ADMIN_USERNAME="youradmin"
    export ADMIN_PASSWORD="a-strong-password"
    ```

## How it fits together

- The user form on `/` submits via JavaScript `fetch()` to `POST /api/submit`
  as JSON: `{ "name": ..., "email": ..., "phone": ..., "message": ... }`.
- `/api/submit` validates the payload and inserts a row into the `entries`
  table in `data.db` using SQLAlchemy.
- Anyone can also call the API directly, e.g.:
  ```bash
  curl -X POST http://127.0.0.1:5000/api/submit \
    -H "Content-Type: application/json" \
    -d '{"name":"Jane Doe","email":"jane@example.com","phone":"12345","message":"Hi"}'
  ```
- The admin panel queries the same table and renders it as an HTML table,
  with a delete button per row.
- `GET /admin/export` builds a pandas DataFrame from all rows and streams it
  back as a downloadable `.xlsx` file — no temp files written to disk.
- `GET /api/entries` (admin-only) returns the same data as JSON, useful if
  you want to hook up another tool or dashboard later.

## Customizing the fields

Right now the form/table/DB collect generic fields: `name`, `email`,
`phone`, `message`. To collect different data:

1. Edit the `Entry` model in `app.py` (add/remove columns).
2. Update the `api_submit()` function to read the new fields.
3. Update `templates/index.html` (form inputs) and `templates/admin.html`
   (table columns) to match.
4. Delete `data.db` (or write a migration) so the schema is recreated.

## Notes / production considerations

- This uses Flask's built-in dev server (`debug=True`) — fine for local
  testing, not for production. Use `gunicorn`/`waitress` behind a real web
  server for production, and turn `debug` off.
- Admin auth here is a simple hardcoded username/password in session —
  good enough for a small internal tool, but for anything public-facing
  you'd want proper password hashing storage (a Users table), rate
  limiting on login, and HTTPS.
- SQLite is used for simplicity; swap `SQLALCHEMY_DATABASE_URI` to a
  Postgres/MySQL connection string for production-scale use — the rest of
  the code (models, API, export) doesn't need to change.
