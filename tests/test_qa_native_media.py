"""Test bounded native setup recovery without any package installation."""
import shutil
import subprocess
from pathlib import Path

import pytest

BASH = shutil.which("bash")
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "qa_native_media.sh"


@pytest.mark.skipif(BASH is None, reason="Bash not available")
@pytest.mark.parametrize(
    "initial,normal,recovery,expected,trace",
    [(1, 0, 0, 0, []), (0, 1, 0, 0, ["mock:standard"]),
     (0, 0, 1, 0, ["mock:standard", "mock:signed"]),
     (0, 0, 0, 1, ["mock:standard", "mock:signed"])],
)
def test_native_recovery_is_bounded_and_fail_closed(initial, normal, recovery, expected, trace):
    body = """
source "$1"
ready="$2"
normal="$3"
recovery="$4"
native_ready() { [[ "$ready" == 1 ]]; }
standard_install() {
  echo mock:standard
  [[ "$normal" == 1 ]] || return 1
  ready=1
}
signed_noble_install() {
  echo mock:signed
  [[ "$recovery" == 1 ]] || return 1
  ready=1
}
ensure_native_media
"""
    result = subprocess.run(
        [BASH, "-c", body, "qa-test", str(SCRIPT), str(initial), str(normal), str(recovery)],
        capture_output=True, text=True, check=False, timeout=10,
    )
    assert result.returncode == expected
    assert result.stdout.splitlines() == trace
    if expected:
        assert "no inference evidence" in result.stderr
