import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "container"))

from backend.routes.update import _parse_opencode_version  # noqa: E402


def test_parse_opencode_version():
    assert _parse_opencode_version("opencode v2.6.7\n") == "2.6.7"
    assert _parse_opencode_version("2.7.0") == "2.7.0"
    assert _parse_opencode_version("") is None
    assert _parse_opencode_version("no version here") is None
