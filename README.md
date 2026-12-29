# Fischel: Placement Portal

A campus placement portal where companies post drives, students apply, and admins oversee the process. Built with Flask, SQLAlchemy, Celery, Redis and Vue.

![Fischel home page](docs/home.png)

## Features

- **Students:** register, upload a resume, apply to open drives, track applications and respond to offers.
- **Companies:** create and close drives, review applicants, schedule interviews and make offers.
- **Admins:** approve companies and drives, manage accounts and view placement statistics.
- **Background jobs:** daily reminder emails, a monthly report for the admin, and CSV exports.

## Access rules

Every route except the home page, sign-in and registration needs a token, and each role can only use its own routes. Users are identified by the token, never by an id in the request.

| Data | Who can read it |
| --- | --- |
| Resume | The student, admins, and companies the student applied to |
| CSV export | The user who created it |
| Applications to a drive | The company that posted it, and admins |

## Run it locally

You need Python 3.12 or later.

```bash
git clone https://github.com/bayesed-opinion/campus-placement-portal.git
cd campus-placement-portal
python -m venv venv
source venv/bin/activate   # venv\Scripts\activate on Windows
pip install -r requirements.txt
cp .env.example .env       # then set SECRET_KEY
flask create-admin
python app.py
```

Open http://127.0.0.1:5000. Without Redis, the cache is kept in memory and exports run in the web process. Scheduled emails need the full setup below.

## Run everything with Docker

This starts the web app, a Celery worker, the scheduler and Redis. Set `SECRET_KEY` in `.env` first, and `MAIL_USERNAME` and `MAIL_PASSWORD` if you want emails to be sent.

```bash
docker compose up --build -d
docker compose exec web flask create-admin
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

## Layout

```
app.py            application factory and the create-admin command
celery_worker.py  entry point for the worker and scheduler
config.py         settings read from the environment
security.py       tokens and role checks
validation.py     input checks
cache_keys.py     per-user caching
tasks.py          exports, reminders and the monthly report
models/           database tables
routes/           one file per role, plus sign-in and downloads
static/app.js     Vue front end
```

The API is described in [api.yaml](api.yaml), and the original write-up is in [docs/project-report.pdf](docs/project-report.pdf).

## Limitations

- There are no database migrations. A database from before December 2026 has to be recreated.
- Students enter their own CGPA, and nothing verifies it.
- Sign-in attempts are not rate limited.

## Licence

[MIT](LICENSE). Built for the IIT Madras BS in Data Science and Applications.
