"""`python -m ml <command>` starts only what the command needs."""
import importlib.util
import subprocess
import sys

import pytest

from ml import run
from ml.commands import LEARN_COMMANDS
from ml.config import REPO_ROOT


def test_every_command_names_a_module_that_exists():
    assert run.LEARN_COMMANDS is LEARN_COMMANDS
    assert [m for m in LEARN_COMMANDS.values() if importlib.util.find_spec(m) is None] == []


@pytest.mark.parametrize("command", ["source-audit", "pregame", "release-gate", "deep-loss", "source-ladder"])
def test_light_commands_start_without_the_numerical_libraries(command):
    code = ("import runpy, sys\nsys.argv = ['ml', sys.argv[1], '--help']\n"
            "try: runpy.run_module('ml', run_name='__main__')\n"
            "except SystemExit as e: print('EXIT', e.code, sorted({'numpy', 'pandas', 'scipy'} & set(sys.modules)))")
    out = subprocess.run([sys.executable, "-B", "-c", code, command], cwd=REPO_ROOT, capture_output=True, text=True, encoding="utf-8")
    assert "usage:" in out.stdout and out.stdout.rstrip().endswith("EXIT 0 []"), out.stdout[-300:] + out.stderr[-300:]
