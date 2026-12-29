#!/usr/bin/env bash
# migratekit 判分入口：10 文件 / 32 例。
# 固定顺序：迁移(6) -> 双跑(5) -> 认证(5) -> 灰度(4) -> 契约(8) -> 性能回归(4)。
# 迁移组先跑（依赖干净迁移库的绝对数）；双跑组保持旧/新序列同步；灰度组在契约写入前完成。
set -euo pipefail
cd "$(dirname "$0")/.."

PY="python"
if [ -x ".venv/Scripts/python.exe" ]; then PY=".venv/Scripts/python.exe";
elif [ -x ".venv/bin/python" ]; then PY=".venv/bin/python"; fi

if [ ! -x "$PY" ] || ! "$PY" -c "import django, rest_framework, psycopg, pytest, flask, sqlalchemy" >/dev/null 2>&1; then
  echo "[run] creating venv + installing dependencies"
  "$PY" -m venv .venv 2>/dev/null || python -m venv .venv
  if [ -x ".venv/Scripts/python.exe" ]; then PY=".venv/Scripts/python.exe";
  elif [ -x ".venv/bin/python" ]; then PY=".venv/bin/python"; fi
  "$PY" -m pip install -q -r requirements.txt
fi

echo "[run] pytest verifier (10 files, 32 cases)"
exec "$PY" -m pytest \
  verifier/test_01_migration.py \
  verifier/test_02_dualrun.py \
  verifier/test_03_auth.py \
  verifier/test_04_gray.py \
  verifier/test_05_contract.py \
  verifier/test_06_perf_regression.py \
  -v -p no:cacheprovider
