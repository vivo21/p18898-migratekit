"""旧 Flask 2.3 + SQLAlchemy 1.4 + SQLite 工单系统（契约冻结参考实现）。"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from flask import Flask  # noqa: E402

from config import LEGACY_DB  # noqa: E402
from db import close_session  # noqa: E402
from views import admin_views, auth_views, comments, customers, stats, tickets  # noqa: E402
from views.errors import register_errors  # noqa: E402


def create_app():
    app = Flask(__name__, template_folder=str(HERE / "templates"))
    app.json.ensure_ascii = False
    app.json.sort_keys = False
    app.config["MAX_CONTENT_LENGTH"] = 4 * 1024 * 1024
    app.config["LEGACY_DB"] = LEGACY_DB
    for bp in (stats.bp, tickets.bp, comments.bp, customers.bp, auth_views.bp, admin_views.bp):
        app.register_blueprint(bp)
    app.teardown_appcontext(close_session)
    register_errors(app)
    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=9001, threaded=True, use_reloader=False)
