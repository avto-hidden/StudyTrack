# StudyTrack
[![StudyTrack Tests](https://github.com/avto-hidden/StudyTrack/actions/workflows/tests.yml/badge.svg)](https://github.com/avto-hidden/StudyTrack/actions/workflows/tests.yml)

A Flask web application for tracking IELTS practice scores.

## Features

- Private user accounts, registration, login and logout
- Personal IELTS practice dashboard and interactive progress charts
- Add, edit and delete practice results; export your own history as CSV
- Smart analytics, individual skill goals and an exam countdown
- Personal study planner with task completion tracking
- Personal vocabulary trainer with translations, examples, search and learned-word tracking
- Flashcard review rounds with answer reveal and persistent learned-word status
- Server-side practice stopwatch, pause/resume, saved sessions and time by IELTS skill
- Dark and light themes
- Password hashing, session-based access checks and CSRF protection for forms

## Technologies

- Python
- Flask
- SQLite
- HTML
- CSS

## Installation

Clone the repository:

```bash
git clone https://github.com/avto-hidden/StudyTrack.git
cd StudyTrack
```

Create a virtual environment on Windows:

```powershell
python -m venv .venv
```

Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Run the application:

```bash
python app.py
```

Open http://127.0.0.1:5000 in your browser.

## Testing

Run the automated test suite:

```bash
python -m unittest discover -s tests -v
```

Tests use temporary databases and cover authentication, result management,
personal goals, planning, CSV export and cross-account access restrictions.

## Updating from the earlier local version

Back up `studytrack.db` before updating. Older anonymous practice records and
legacy planner/goal tables are retained but are not automatically assigned to
any user. Sign in to start a personal workspace. Keep the database and backup
files out of Git.

## Development status

StudyTrack runs locally for development. Before deploying publicly, configure
a persistent secret through `STUDYTRACK_SECRET_KEY`, HTTPS and secure cookies,
rate limits for authentication, and production hosting. The development server
is bound to localhost. Without a configured secret, restarting the server
invalidates existing sessions.

## Roadmap

- Spaced repetition and review scheduling
- Mobile usability improvements
- Production deployment
