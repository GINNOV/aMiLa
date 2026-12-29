from __future__ import annotations

import sys
from pathlib import Path

FT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FT_DIR))

import serve_playground as sp  # noqa: E402


def test_prepare_argv_help_bypasses_defaults() -> None:
    args, model, adapter, is_help = sp.prepare_argv(["--help"])
    assert is_help is True
    assert args == ["--help"]
    assert model is None
    assert adapter is None

    _, _, _, is_short_help = sp.prepare_argv(["-h"])
    assert is_short_help is True


def test_prepare_argv_injects_defaults_and_resolves_paths(tmp_path: Path) -> None:
    base = tmp_path / "base"
    adapter = tmp_path / "adapter"
    args, model, adapter_path, is_help = sp.prepare_argv(
        [], default_base=base, default_adapter=adapter
    )
    assert is_help is False
    assert model == str(base.resolve())
    assert adapter_path == str(adapter.resolve())
    assert "--port" in args
    assert "1234" in args
    assert "--host" in args
    assert "127.0.0.1" in args


def test_prepare_argv_handles_equals_and_relative_paths(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.chdir(tmp_path)
    args, model, adapter, is_help = sp.prepare_argv(
        [
            "--model=./my_base",
            "--adapter-path",
            "rel_adapter",
            "--port=8080",
            "--host=0.0.0.0",
        ]
    )
    assert is_help is False
    assert model == str((tmp_path / "my_base").resolve())
    assert adapter == str((tmp_path / "rel_adapter").resolve())
    assert f"--model={model}" in args
    assert adapter in args
    assert args.count("--port") == 0  # preserved --port=8080 form
    assert "--port=8080" in args
    assert "--host=0.0.0.0" in args
