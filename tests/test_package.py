"""The package's public surface and demo entry point."""

import subprocess
import sys

import fellerbuncher


def test_public_api_exported():
    for name in fellerbuncher.__all__:
        assert hasattr(fellerbuncher, name), name


def test_dictconfig_paths_point_into_package():
    cfg = fellerbuncher.build_logging_config()
    assert cfg["formatters"]["json"]["()"] == "fellerbuncher.formatter.HarvestJSONFormatter"
    assert cfg["filters"]["no_errors"]["()"] == "fellerbuncher.formatter.NonErrorFilter"
    assert cfg["handlers"]["queue_handler"]["class"] == "fellerbuncher.handlers.StructuredQueueHandler"


def test_python_m_runs_demo(tmp_path):
    env = {"PATH": "", "PYTHONIOENCODING": "utf-8"}  # no EMAIL_* -> email disabled
    result = subprocess.run(
        [sys.executable, "-m", "fellerbuncher"],
        cwd=tmp_path, env=env, capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert "Fellerbuncher started" in result.stdout
    assert "ZeroDivisionError" in result.stderr
    assert (tmp_path / "logs" / "fellerbuncher.log.jsonl").exists()
