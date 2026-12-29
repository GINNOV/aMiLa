#!/usr/bin/env python3
"""Minimal sealed-style ASM scorer (no reliability.campaign_* dependency).

Self-contained so multi-agent collisions on reliability/ cannot block scoring.

Pipeline per case:
  1) MLX generate first-shot (temp=0) with given adapter
  2) Extract + Motorola-format (tabs for directives/ops)
  3) TargetGateCLI compile  OR  vasmm68k_mot -Fhunkexe fallback
  4) Aggregate per-family pass/fail (threshold 18/20)

Usage:
  cd aMiLa/fine_tuning
  uv run python tools/minimal_sealed_asm.py \\
    --adapter runtime/adapter \\
    --output-dir /tmp/asm-score \\
    --limit 0

--limit 0 means all ASM cases (140). Use --limit 14 for a quick probe.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]  # aMiLa/fine_tuning
DEFAULT_BENCHMARK = Path(__file__).resolve().parent / "fixtures" / "benchmark.json"
DEFAULT_GATE_CONFIG = Path(__file__).resolve().parent / "fixtures" / "target-gates.json"
DEFAULT_MODEL = ROOT / "runtime" / "base"
DEFAULT_TG = (
    Path(__file__).resolve().parents[2].parent
    / "AmigaPlayground/.build/arm64-apple-macosx/debug/TargetGateCLI"
)
THRESHOLD = 18
SEEDS_NOTE = "benchmark case seeds; greedy generations deduplicated per unique prompt by default"

_SYMBOL_DEF_RE = re.compile(
    r"^([A-Za-z_@.][\w@.]*)\s+(EQU|EQUR|FEQU|SET|REG|MACRO|RS(?:\.[BWL])?|SO(?:\.[BWL])?|FO(?:\.[BWL])?)\b(.*)$",
    re.IGNORECASE,
)
_SYMBOL_ASSIGN_RE = re.compile(r"^([A-Za-z_@.][\w@.]*)\s*=(.*)$")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode())


def motorola_format(source: str, inject_section: bool = False) -> str:
    """Labels and symbol/macro definitions at column 0; directives/ops tab-indented."""
    lines_out: list[str] = []
    for raw in source.splitlines():
        line = raw.rstrip()
        if not line.strip():
            lines_out.append("")
            continue
        stripped = line.strip()
        if stripped.startswith(";") or stripped.startswith("*"):
            lines_out.append(stripped)
            continue
        m = re.match(r"^([A-Za-z_@.][\w@.]*)\s*:(.*)$", stripped)
        if m:
            label, rest = m.group(1), m.group(2).strip()
            lines_out.append(f"{label}:")
            if rest:
                lines_out.append(f"\t{rest}")
            continue
        if _SYMBOL_DEF_RE.match(stripped) or _SYMBOL_ASSIGN_RE.match(stripped):
            lines_out.append(stripped)
            continue
        lines_out.append(f"\t{stripped}")
    body = "\n".join(lines_out).strip() + "\n"
    if inject_section and not re.search(r"(?im)^\s*section\b", body):
        body = "\tSECTION\tCode,CODE\n" + body
    return body


def extract_asm(text: str) -> str:
    m = re.search(r"```(?:[a-zA-Z0-9_+-]*)[ \t]*\r?\n([\s\S]*?)```", text)
    if m:
        return m.group(1).strip() + "\n"
    m_inline = re.search(r"```(?:[a-zA-Z0-9_+-]+)[ \t]+([\s\S]*?)```", text)
    if m_inline:
        return m_inline.group(1).strip() + "\n"
    lines = [line for line in text.splitlines() if not line.strip().startswith("```")]
    start = 0
    for i, line in enumerate(lines):
        if re.match(
            r"^\s*(SECTION|XDEF|XREF|_Main|_Entry|[A-Za-z_][\w.]*:)",
            line,
            re.I,
        ):
            start = i
            break
    return "\n".join(lines[start:]).strip() + "\n"


def vasm_fhunkexe(source_path: Path, out_path: Path) -> dict[str, Any]:
    try:
        proc = subprocess.run(
            [
                "vasmm68k_mot",
                "-m68000",
                "-Fhunkexe",
                "-o",
                str(out_path),
                str(source_path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
        return {
            "tool": "vasmm68k_mot",
            "outcome": "FAIL",
            "error": str(exc),
            "process_exit": -1,
            "stdout": "",
            "stderr": "",
            "binary": None,
        }
    ok = proc.returncode == 0 and out_path.is_file() and out_path.stat().st_size > 0
    return {
        "tool": "vasmm68k_mot",
        "outcome": "PASS" if ok else "FAIL",
        "process_exit": proc.returncode,
        "stdout": proc.stdout[-2000:],
        "stderr": proc.stderr[-2000:],
        "binary": str(out_path) if ok else None,
    }


def target_gate_compile(
    tg: Path,
    config: Path,
    source: Path,
    out_dir: Path,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.run(
            [
                str(tg),
                "compile",
                "--config",
                str(config),
                "--language",
                "asm",
                "--output-dir",
                str(out_dir),
                "--source",
                str(source),
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
        return {
            "tool": "target_gate_cli",
            "outcome": "FAIL",
            "error": str(exc),
            "process_exit": -1,
        }
    try:
        payload = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError:
        payload = {
            "outcome": "FAIL",
            "error": "non-json stdout",
            "stdout": proc.stdout[-1000:],
            "stderr": proc.stderr[-1000:],
            "process_exit": proc.returncode,
        }
    if "outcome" not in payload:
        payload["outcome"] = "FAIL" if proc.returncode != 0 else "PASS"
    payload["process_exit"] = proc.returncode
    return payload


def load_model(model_path: Path, adapter_path: Path, temperature: float = 0.0):
    from mlx_lm import load
    from mlx_lm.sample_utils import make_sampler

    model, tokenizer = load(str(model_path), adapter_path=str(adapter_path))
    sampler = make_sampler(temp=temperature)
    return model, tokenizer, sampler


def generate_one(
    model,
    tokenizer,
    sampler,
    prompt: str,
    max_tokens: int = 2048,
    seed: int | None = None,
) -> str:
    if seed is not None:
        import mlx.core as mx

        mx.random.seed(int(seed))
    from mlx_lm import generate

    messages = [{"role": "user", "content": prompt}]
    if hasattr(tokenizer, "apply_chat_template"):
        prompt_text = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
    else:
        prompt_text = prompt
    out = generate(
        model,
        tokenizer,
        prompt=prompt_text,
        max_tokens=max_tokens,
        sampler=sampler,
        verbose=False,
    )
    text = out if isinstance(out, str) else str(out)
    if prompt_text in text:
        text = text.split(prompt_text, 1)[-1]
    return text


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--benchmark", type=Path, default=DEFAULT_BENCHMARK)
    ap.add_argument("--gate-config", type=Path, default=DEFAULT_GATE_CONFIG)
    ap.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    ap.add_argument("--adapter", type=Path, required=True)
    ap.add_argument("--output-dir", type=Path, required=True)
    ap.add_argument("--target-gate-cli", type=Path, default=DEFAULT_TG)
    ap.add_argument("--limit", type=int, default=0, help="0 = all ASM cases")
    ap.add_argument(
        "--max-tokens",
        type=int,
        default=None,
        help="Override per-case generation.max_new_tokens (default: from benchmark or 2048)",
    )
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument(
        "--inject-missing-section",
        action="store_true",
        help="Prepend SECTION Code,CODE when model output omits a SECTION directive",
    )
    ap.add_argument(
        "--no-dedupe-greedy",
        action="store_true",
        help="Re-run identical prompts at temp=0 across different seeds instead of reusing cache",
    )
    ap.add_argument(
        "--compile-backend",
        choices=("target-gate", "vasm", "both"),
        default="both",
    )
    args = ap.parse_args()

    has_tg = args.target_gate_cli.is_file()
    if args.compile_backend == "target-gate" and not has_tg:
        print(
            f"TargetGateCLI not found at {args.target_gate_cli}; "
            "pass --target-gate-cli or use --compile-backend vasm",
            file=sys.stderr,
        )
        return 2
    if args.compile_backend == "both" and not has_tg:
        print(
            f"warning: TargetGateCLI not found at {args.target_gate_cli}; "
            "running vasmm68k_mot once per case instead of both backends",
            file=sys.stderr,
        )

    out: Path = args.output_dir
    if out.exists() and any(out.iterdir()):
        print(f"output-dir must be empty/fresh: {out}", file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)
    (out / "raw").mkdir()
    (out / "source").mkdir()
    (out / "compile").mkdir()
    (out / "cases").mkdir()

    bench = json.loads(args.benchmark.read_text())
    cases = [c for c in bench["cases"] if c.get("language") == "asm"]
    partial_run = bool(args.limit and args.limit > 0)
    if partial_run:
        cases = cases[: args.limit]

    meta = {
        "schema_version": 1,
        "harness": "minimal_sealed_asm",
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "benchmark": str(args.benchmark.resolve()),
        "benchmark_sha256": sha256_bytes(args.benchmark.read_bytes()),
        "adapter": str(args.adapter.resolve()),
        "model": str(args.model.resolve()),
        "case_count": len(cases),
        "partial_run": partial_run,
        "threshold": THRESHOLD,
        "generation": {
            "temperature": args.temperature,
            "max_tokens": args.max_tokens if args.max_tokens is not None else "per-case",
            "dedupe_greedy": args.temperature == 0.0 and not args.no_dedupe_greedy,
            "repairs": 0,
            "first_shot_only": True,
        },
        "inject_missing_section": args.inject_missing_section,
        "compile_backend": args.compile_backend,
        "notes": SEEDS_NOTE,
    }
    (out / "run-meta.json").write_text(json.dumps(meta, indent=2) + "\n")

    print(f"Loading model + adapter ({len(cases)} cases)…", flush=True)
    model, tokenizer, sampler = load_model(
        args.model, args.adapter, temperature=args.temperature
    )
    print("Loaded.", flush=True)

    use_tg = args.compile_backend in ("target-gate", "both") and has_tg
    dedupe_greedy = args.temperature == 0.0 and not args.no_dedupe_greedy
    greedy_cache: dict[tuple[str, int], str] = {}
    unique_prompt_outcomes: dict[str, bool] = {}
    family_stats: dict[str, Counter[str]] = defaultdict(Counter)
    results: list[dict[str, Any]] = []
    t0 = time.time()

    for i, case in enumerate(cases, 1):
        case_id = case["case_id"]
        family = case["family"]
        prompt = case["prompt"]
        seed = case.get("generation", {}).get("seed")
        case_max_tokens = (
            args.max_tokens
            if args.max_tokens is not None
            else int(case.get("generation", {}).get("max_new_tokens", 2048))
        )
        # encourage format that sealed VASM accepts
        prompt_fmt = (
            prompt
            + "\n\nOutput only Motorola 68000 assembly for vasm. "
            "Put SECTION, XDEF, and instructions with a leading tab. "
            "Labels end with colon at column 0. No prose."
        )
        cache_key = (prompt_fmt, case_max_tokens)
        cached_greedy_reuse = dedupe_greedy and cache_key in greedy_cache
        print(
            f"[{i}/{len(cases)}] {case_id}"
            + (" (cached greedy)" if cached_greedy_reuse else ""),
            flush=True,
        )
        if cached_greedy_reuse:
            gen_text = greedy_cache[cache_key]
        else:
            try:
                gen_text = generate_one(
                    model,
                    tokenizer,
                    sampler,
                    prompt_fmt,
                    max_tokens=case_max_tokens,
                    seed=seed,
                )
            except Exception as exc:  # noqa: BLE001 — harness must not die mid-run
                gen_text = f"; GENERATION_ERROR: {exc}\n"
            if dedupe_greedy:
                greedy_cache[cache_key] = gen_text

        raw_path = out / "raw" / f"{case_id}.txt"
        raw_path.write_text(gen_text)
        asm = motorola_format(
            extract_asm(gen_text), inject_section=args.inject_missing_section
        )
        src_path = out / "source" / f"{case_id}.s"
        src_path.write_text(asm)

        compile_dir = out / "compile" / case_id
        compile_dir.mkdir(parents=True, exist_ok=True)
        compile_result: dict[str, Any]
        if use_tg:
            compile_result = target_gate_compile(
                args.target_gate_cli,
                args.gate_config.resolve(),
                src_path.resolve(),
                compile_dir.resolve(),
            )
            if args.compile_backend == "both":
                compile_result["vasm_direct"] = vasm_fhunkexe(
                    src_path, compile_dir / "program.vasm.hunk"
                )
        else:
            compile_result = vasm_fhunkexe(src_path, compile_dir / "program.hunk")

        outcome = str(compile_result.get("outcome", "FAIL")).upper()
        passed = outcome == "PASS"
        family_stats[family]["total"] += 1
        family_stats[family]["passed" if passed else "failed"] += 1
        prompt_sha = sha256_text(prompt_fmt)
        unique_prompt_outcomes[prompt_sha] = (
            unique_prompt_outcomes.get(prompt_sha, True) and passed
        )

        case_rec = {
            "case_id": case_id,
            "family": family,
            "seed": seed,
            "variant_index": case.get("variant_index"),
            "max_tokens": case_max_tokens,
            "cached_greedy_reuse": cached_greedy_reuse,
            "benchmark_prompt_sha256": sha256_text(prompt),
            "prompt_sha256": prompt_sha,
            "raw_sha256": sha256_bytes(gen_text.encode()),
            "source_sha256": sha256_bytes(asm.encode()),
            "compile_outcome": outcome,
            "compile": compile_result,
        }
        (out / "cases" / f"{case_id}.json").write_text(
            json.dumps(case_rec, indent=2) + "\n"
        )
        results.append(case_rec)

    families = []
    causes: list[str] = []
    for family, stats in sorted(family_stats.items()):
        total = stats["total"]
        passed = stats["passed"]
        failed = stats["failed"]
        family_threshold = (
            math.ceil(total * THRESHOLD / 20) if total < 20 else THRESHOLD
        )
        threshold_met = passed >= family_threshold
        critical_veto = passed == 0  # zero-pass family is a hard fail signal
        families.append(
            {
                "family": family,
                "total": total,
                "passed": passed,
                "failed": failed,
                "blocked": 0,
                "threshold": family_threshold,
                "threshold_met": threshold_met,
                "critical_veto": critical_veto,
            }
        )
        if not threshold_met:
            causes.append(f"threshold:{family}")
        if critical_veto:
            causes.append(f"critical_veto:{family}")

    eligible = (
        not partial_run
        and all(f["threshold_met"] and not f["critical_veto"] for f in families)
        and bool(families)
    )
    unique_prompt_count = len(unique_prompt_outcomes)
    unique_pass_count = sum(1 for ok in unique_prompt_outcomes.values() if ok)
    report = {
        "schema_version": 1,
        "harness": "minimal_sealed_asm",
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": round(time.time() - t0, 1),
        "partial_run": partial_run,
        "eligible": eligible,
        "threshold": THRESHOLD,
        "families": families,
        "causes": causes,
        "case_count": len(results),
        "pass_count": sum(1 for r in results if r["compile_outcome"] == "PASS"),
        "fail_count": sum(1 for r in results if r["compile_outcome"] != "PASS"),
        "unique_prompt_count": unique_prompt_count,
        "unique_pass_count": unique_pass_count,
        "adapter": str(args.adapter.resolve()),
        "adapter_sha256": sha256_bytes(
            (args.adapter / "adapters.safetensors").read_bytes()
        )
        if (args.adapter / "adapters.safetensors").is_file()
        else None,
    }
    (out / "scoreboard.json").write_text(json.dumps(report, indent=2) + "\n")

    # Markdown scoreboard
    lines = [
        "# Minimal sealed ASM scoreboard",
        "",
        f"**Eligible:** `{eligible}`",
        f"**Partial run:** `{partial_run}`",
        f"**Pass/Fail:** {report['pass_count']}/{report['case_count']}",
        f"**Unique prompts passed:** {unique_pass_count}/{unique_prompt_count}",
        f"**Adapter:** `{report.get('adapter_sha256')}`",
        f"**Elapsed:** {report['elapsed_seconds']}s",
        "",
        "| Family | Pass | Fail | Threshold | Met |",
        "|--------|-----:|-----:|----------:|----:|",
    ]
    for f in families:
        lines.append(
            f"| {f['family']} | {f['passed']} | {f['failed']} | "
            f"{f['threshold']}/{f['total']} | {'YES' if f['threshold_met'] else 'NO'} |"
        )
    lines.append("")
    (out / "scoreboard.md").write_text("\n".join(lines) + "\n")

    print(
        json.dumps(
            {
                k: report[k]
                for k in (
                    "eligible",
                    "partial_run",
                    "pass_count",
                    "fail_count",
                    "unique_prompt_count",
                    "unique_pass_count",
                    "families",
                )
            },
            indent=2,
        )
    )
    print(f"Wrote {out / 'scoreboard.md'}")
    return 0 if (eligible or (partial_run and all(f["threshold_met"] for f in families))) else 1


if __name__ == "__main__":
    raise SystemExit(main())
