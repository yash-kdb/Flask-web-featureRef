# FeatureRef

A Flask web app for product/software feature documentation with admin panel, user authentication, and live search.

## Project Structure

```
featureref/
├── app.py               # Main Flask app (routes, models, auth)
├── requirements.txt
└── templates/
    ├── base.html        # Shared layout + nav + live search
    ├── index.html       # Homepage with stats and recent features
    ├── features.html    # Filterable feature list
    ├── feature_detail.html
    ├── login.html
    ├── register.html
    ├── admin.html       # Admin dashboard (tabbed: features/categories/users)
    └── admin_feature_form.html
```

## Setup

```bash
# 1. Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the app
python app.py
```

Open http://127.0.0.1:5000 in your browser.

## First-run

1. Go to `/register` and create your first account — it automatically becomes **admin**.
2. Log in, then visit `/admin` to add categories and features.

## Features

| Feature | Details |
|---|---|
| Auth | Register / Login / Logout via Flask-Login |
| Roles | First user = admin; subsequent users = regular |
| Admin panel | Create, edit, delete features; manage categories; view users |
| Search | Live navbar search (debounced) via `/api/search`; filter page with category + status dropdowns |
| Feature docs | Title, summary, full description, status (stable/beta/deprecated), version, category |
| DB | SQLite via SQLAlchemy — zero config, file-based |

## Customisation tips

- **Markdown descriptions**: add `flask-markdown` or `mistune`, render `feature.description` through it in `feature_detail.html`.
- **Production**: swap SQLite for PostgreSQL by changing `SQLALCHEMY_DATABASE_URI`. Set `SECRET_KEY` via env var.
- **Pagination**: wrap `Feature.query` results with `paginate()` in `features()` route.
