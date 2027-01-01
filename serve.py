"""Run StudyTrack with Waitress instead of the development server."""

from deployment import waitress_settings


def main():
    settings = waitress_settings()
    from app import app
    from waitress import serve

    print(f"StudyTrack WSGI server listening on {settings['host']}:{settings['port']}", flush=True)
    serve(app, **settings)


if __name__ == "__main__":
    main()
