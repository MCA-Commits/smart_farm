# Agrova – Smart Agriculture Management Platform

Flask + SQLAlchemy + SQLite, with HTML/CSS/JS frontend and Chart.js.
Routes: `/` Home · `/login` · `/register` · `/forgot` · `/dashboard` (login required) · `/dashboard/<module>` (working, persistent farm modules).

## Install and run (Windows PowerShell)
```
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
flask --app run init-db
python run.py
```
Then open http://127.0.0.1:5000

## Run tests
```
python -m unittest discover -v
```

## Dashboard health status
The dashboard calculates a 0–100 farm health score from overdue activities,
unresolved pest and disease records, and inventory items at or below their
reorder level. The summary is recalculated whenever the dashboard is opened.

macOS/Linux: replace `venv\Scripts\activate` with `source venv/bin/activate`.

## Notes
- The database (`instance/agrova.db`) is also created automatically on first start; `init-db` is safe to re-run.
- Passwords are hashed (Werkzeug, salted). Sessions are server-side records with expiry; forms use CSRF tokens.
- Password reset: no email service is configured, so the reset link is shown on screen (dev mode). Disable with `AGROVA_SHOW_RESET_LINK=0` and add email sending before real use.
- Google login is not shown because OAuth is not configured. Weather is demonstration data (no API configured).
- New accounts start with clearly labelled sample data; use "Clear sample data" on the dashboard.
- Needs internet for Chart.js and Google Fonts (CDN). Set `AGROVA_HTTPS=1` when serving over HTTPS. Do not run with `debug=True` in production.
