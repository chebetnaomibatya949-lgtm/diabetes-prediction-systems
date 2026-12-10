from app import create_app
from app.config import Config

app = create_app()

if __name__ == "__main__":
    print(f"\n  Diabetes Prediction System running at  http://{Config.HOST}:{Config.PORT}\n  Press Ctrl+C to stop.\n")
    try:
        from waitress import serve
        serve(app, host=Config.HOST, port=Config.PORT)
    except ImportError:
        app.run(host=Config.HOST, port=Config.PORT)
