from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

CORPUS1_DIR = Path(__file__).resolve().parents[2] / "Dataset" / "corpus1"
sys.path.insert(0, str(CORPUS1_DIR))

import fetch_amiga_corpus as fac  # noqa: E402


def test_is_source_file_case_insensitive_and_makefiles() -> None:
    for name in [
        "main.c",
        "MAIN.C",
        "boot.S",
        "copper.ASM",
        "header.INC",
        "Makefile",
        "GNUmakefile",
        "SMakefile",
    ]:
        assert fac.is_source_file(Path(name)), name

    for name in ["demo.exe", "disk.adf", "archive.lha", "notes.txt"]:
        assert not fac.is_source_file(Path(name)), name


def test_extract_lha_sources_rejects_symlinks_and_uses_lhasa_flag(
    tmp_path: Path,
) -> None:
    dest = tmp_path / "pkg"
    dest.mkdir()
    outside = tmp_path / "secret.c"
    outside.write_text("secret")

    captured_cmds: list[list[str]] = []

    def fake_run(cmd, capture_output=True, timeout=None):
        captured_cmds.append(cmd)
        assert timeout == 60
        # lha/lhasa flag must be combined xqfw=<dir>
        extract_arg = cmd[1]
        assert extract_arg.startswith("xqfw=")
        extract_dir = Path(extract_arg.split("=", 1)[1])
        (extract_dir / "good.s").write_text("\trts\n")
        (extract_dir / "GNUmakefile").write_text("all:\n")
        (extract_dir / "escape.c").symlink_to(outside)
        (extract_dir / "binary.o").write_bytes(b"\x00\x01")
        return subprocess.CompletedProcess(args=cmd, returncode=0)

    with (
        patch.object(fac.shutil, "which", return_value="/opt/homebrew/bin/lha"),
        patch.object(fac.subprocess, "run", side_effect=fake_run),
    ):
        count = fac.extract_lha_sources(b"fake-lha", dest)

    assert count == 2
    assert (dest / "good.s").is_file()
    assert (dest / "GNUmakefile").is_file()
    assert not (dest / "escape.c").exists()
    assert not (dest / "binary.o").exists()
    assert not (dest / "_lha_tmp").exists()
    assert len(captured_cmds) == 1


def test_extract_lha_sources_handles_nonzero_exit(tmp_path: Path) -> None:
    dest = tmp_path / "pkg"
    dest.mkdir()
    with (
        patch.object(fac.shutil, "which", return_value="/opt/homebrew/bin/lha"),
        patch.object(
            fac.subprocess,
            "run",
            return_value=subprocess.CompletedProcess(args=["lha"], returncode=1),
        ),
    ):
        assert fac.extract_lha_sources(b"bad", dest) == 0
    assert not (dest / "_lha_tmp").exists()


def test_build_manifest_and_stats_skip_dot_git(tmp_path: Path, capsys) -> None:
    repo = tmp_path / "github" / "owner__repo"
    (repo / ".git").mkdir(parents=True)
    (repo / ".git" / "ignored.c").write_text("should not be indexed")
    (repo / "src").mkdir()
    (repo / "src" / "main.c").write_text("int main(void) { return 0; }\n")
    (repo / "GNUmakefile").write_text("all:\n")

    total = fac.build_manifest(tmp_path)
    assert total == 2

    lines = (tmp_path / "corpus_manifest.jsonl").read_text().strip().splitlines()
    paths = [json.loads(line)["path"] for line in lines]
    assert "github/owner__repo/.git/ignored.c" not in paths
    assert "github/owner__repo/src/main.c" in paths
    assert "github/owner__repo/GNUmakefile" in paths

    fac.print_stats(tmp_path)
    out = capsys.readouterr().out
    assert "2 files" in out
