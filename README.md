# StudyTrack
[![StudyTrack Tests](https://github.com/avto-hidden/StudyTrack/actions/workflows/tests.yml/badge.svg)](https://github.com/avto-hidden/StudyTrack/actions/workflows/tests.yml)

A Flask web application for tracking IELTS practice scores.

## Features

- Enter Listening, Reading, Writing and Speaking scores
- Calculate the overall IELTS band score
- Save results in SQLite
- View previous practice results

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

## Future Improvements

- Progress charts
- Score targets
- Automated tests
- CSV export