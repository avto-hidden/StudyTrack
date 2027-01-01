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
- Versioned REST API with JSON result management, account isolation and pagination
- Responsive desktop, tablet and mobile layouts with collapsible keyboard-accessible navigation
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

## Responsive layout

The workspace adapts at 1024 px and uses a compact expandable Menu on tablets
and phones. Keyboard users can open it with Enter or Space and close it with
Escape. Navigation stays available when JavaScript is disabled. Wide tables
scroll inside their own region instead of widening the page. Try 320, 390,
768 and 1440 px in browser device mode with both themes.

## REST API (v1)

Sign in to the local application and open `/api-docs` for the API reference.
This version uses the existing Flask session cookie, not a standalone API key.
It is intended for same-origin or other clients with an authenticated session.
Write requests require `X-CSRF-Token` from `GET /api/v1/session`.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | /api/v1/results | List personal practice results |
| POST | /api/v1/results | Create a result |
| GET | /api/v1/results/{id} | Read a result |
| PUT | /api/v1/results/{id} | Replace skill scores |
| DELETE | /api/v1/results/{id} | Delete a result |
| GET | /api/v1/analytics | Personal analytics |
| GET | /api/v1/goals | Personal goals |
| GET | /api/v1/tasks | Planner tasks |
| GET | /api/v1/vocabulary | Vocabulary |
| GET | /api/v1/study-sessions | Logged time and statistics |

Collection endpoints support `limit` (1–100) and `offset` (nonnegative;
maximum 1000000). Result bodies use numeric fields `listening`, `reading`,
`writing`, and `speaking`; the overall score is calculated by the server.
Study session timestamps use Unix seconds (UTC); durations use seconds.
Authentication failures and API errors return JSON.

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
