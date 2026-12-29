from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

TOOLS_DIR = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS_DIR))

import minimal_sealed_asm as msa  # noqa: E402


def test_motorola_format_preserves_labels_and_symbol_defs() -> None:
    src = """
; comment
* star comment
DMACON EQU $DFF096
myval = 42
MYMAC MACRO
move.w #0,d0
ENDM
Start: moveq #0,d0
rts
"""
    formatted = msa.motorola_format(src)
    lines = formatted.splitlines()
    assert "; comment" in lines
    assert "* star comment" in lines
    assert "DMACON EQU $DFF096" in lines
    assert "myval = 42" in lines
    assert "MYMAC MACRO" in lines
    assert "Start:" in lines
    assert "\tmoveq #0,d0" in lines
    assert "\trts" in lines
    assert not any("SECTION" in line for line in lines)


def test_motorola_format_inject_section_opt_in() -> None:
    assert "SECTION" not in msa.motorola_format("\trts\n")
    assert "SECTION\tCode,CODE" in msa.motorola_format("\trts\n", inject_section=True)


def test_motorola_format_equ_compiles_with_vasm() -> None:
    if shutil.which("vasmm68k_mot") is None:
        pytest.skip("vasmm68k_mot not installed")
    src = "\tSECTION Code,CODE\nDMACON EQU $DFF096\n\trts\n"
    formatted = msa.motorola_format(src)
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        s_path = Path(d) / "test.s"
        out_path = Path(d) / "test.hunk"
        s_path.write_text(formatted)
        res = msa.vasm_fhunkexe(s_path, out_path)
    assert res["outcome"] == "PASS", res


@pytest.mark.parametrize(
    "fence_lang",
    ["", "asm", "assembly", "68000", "m68k", "68k"],
)
def test_extract_asm_fenced_blocks(fence_lang: str) -> None:
    text = f"Here is code:\n```{fence_lang}\n\tSECTION Code,CODE\n\trts\n```\nDone."
    extracted = msa.extract_asm(text)
    assert "```" not in extracted
    assert "SECTION Code,CODE" in extracted
    assert "rts" in extracted


def test_extract_asm_unfenced_strips_stray_fences() -> None:
    text = "Intro line\nSECTION Code,CODE\n\trts\n```\n"
    extracted = msa.extract_asm(text)
    assert "```" not in extracted
    assert extracted.startswith("SECTION Code,CODE")


def test_vasm_fhunkexe_handles_timeout_and_missing(tmp_path: Path) -> None:
    src = tmp_path / "a.s"
    out = tmp_path / "a.hunk"
    src.write_text("\trts\n")

    with patch.object(
        msa.subprocess,
        "run",
        side_effect=subprocess.TimeoutExpired(cmd=["vasmm68k_mot"], timeout=30),
    ):
        res = msa.vasm_fhunkexe(src, out)
    assert res["outcome"] == "FAIL"
    assert res["process_exit"] == -1
    assert "timed out" in res["error"].lower()

    with patch.object(
        msa.subprocess,
        "run",
        side_effect=FileNotFoundError("vasmm68k_mot not found"),
    ):
        res = msa.vasm_fhunkexe(src, out)
    assert res["outcome"] == "FAIL"
    assert res["process_exit"] == -1
    assert "not found" in res["error"].lower()


def test_target_gate_compile_error_cases(tmp_path: Path) -> None:
    tg = tmp_path / "TargetGateCLI"
    cfg = tmp_path / "cfg.json"
    src = tmp_path / "a.s"
    out = tmp_path / "out"

    mock_proc = subprocess.CompletedProcess(
        args=[str(tg)], returncode=1, stdout="not json", stderr="boom"
    )
    with patch.object(msa.subprocess, "run", return_value=mock_proc):
        res = msa.target_gate_compile(tg, cfg, src, out)
    assert res["outcome"] == "FAIL"
    assert res["error"] == "non-json stdout"
    assert res["process_exit"] == 1

    with patch.object(
        msa.subprocess,
        "run",
        side_effect=subprocess.TimeoutExpired(cmd=[str(tg)], timeout=60),
    ):
        res = msa.target_gate_compile(tg, cfg, src, out)
    assert res["outcome"] == "FAIL"
    assert res["process_exit"] == -1

    with patch.object(
        msa.subprocess,
        "run",
        side_effect=FileNotFoundError("missing"),
    ):
        res = msa.target_gate_compile(tg, cfg, src, out)
    assert res["outcome"] == "FAIL"
    assert res["process_exit"] == -1


def test_main_fails_fast_when_target_gate_missing(tmp_path: Path) -> None:
    missing_tg = tmp_path / "does-not-exist"
    out_dir = tmp_path / "results"
    rc = msa.main.__wrapped__ if hasattr(msa.main, "__wrapped__") else None
    assert rc is None
    with patch.object(
        sys,
        "argv",
        [
            "minimal_sealed_asm.py",
            "--adapter",
            str(tmp_path),
            "--output-dir",
            str(out_dir),
            "--compile-backend",
            "target-gate",
            "--target-gate-cli",
            str(missing_tg),
        ],
    ):
        assert msa.main() == 2
