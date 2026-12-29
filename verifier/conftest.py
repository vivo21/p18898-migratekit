import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "verifier") not in sys.path:
    sys.path.insert(0, str(ROOT / "verifier"))

import harness  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _services():
    harness.setup()
    try:
        yield harness
    finally:
        harness.teardown()
