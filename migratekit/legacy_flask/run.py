"""启动旧服务：python run.py [port]（默认 9001）。"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from app import app  # noqa: E402

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 9001
    app.run(host="127.0.0.1", port=port, threaded=True, use_reloader=False)
