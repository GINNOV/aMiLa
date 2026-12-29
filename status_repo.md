# Repository Status & Validation Report (`aMiLa`)

This document summarizes the current standalone **aMiLa** repository components, test coverage, and CI checks.

---

## 1. Repository Layout

| Directory | Purpose |
| :--- | :--- |
| `fine_tuning/` | Apple Silicon MLX inference server (`serve_playground.py`), model downloader (`download_model.sh`), deploy helper (`deploy.sh`), and `vasm` compile-gate scorer (`tools/minimal_sealed_asm.py`). |
| `mcp-server-vamigaweb/` | TypeScript MCP server wrapping Playwright + `vAmigaWeb` (`src/index.ts`, `src/helpers.ts`). |
| `Dataset/` | `corpus1/fetch_amiga_corpus.py` corpus builder plus vendored third-party training corpora (`corpus2/`, `corpus3/`). |
| `scripts/` | Worktree bootstrap helper (`setup-worktree.sh`). |

The native macOS SwiftUI IDE (`AmigaPlayground`) and its Swift tests live in the companion repository [`GINNOV/AmigaPlayground`](https://github.com/GINNOV/AmigaPlayground).

---

## 2. Automated Tests & CI

GitHub Actions (`.github/workflows/ci.yml`) runs on every push and pull request:

- **Python & Shell (`python-and-shell`)**
  - `python3 -m py_compile` on `fine_tuning/serve_playground.py`, `fine_tuning/tools/minimal_sealed_asm.py`, and `Dataset/corpus1/fetch_amiga_corpus.py`.
  - `bash -n` on `scripts/setup-worktree.sh`, `fine_tuning/deploy.sh`, and `fine_tuning/download_model.sh`.
  - `pytest -v fine_tuning/tests` covering:
    - `motorola_format()` (labels, `EQU`/`=`/`MACRO`, opt-in `SECTION` injection, and live `vasmm68k_mot` check when installed),
    - `extract_asm()` (fenced tags including `m68k`/`68k` and stray fence cleanup),
    - subprocess timeout/missing-binary error handling and fail-fast `--compile-backend target-gate` behavior,
    - `serve_playground.py` `prepare_argv()` (`--flag=value`, `--help`, defaults, relative path resolution),
    - `fetch_amiga_corpus.py` (`is_source_file`, `lha`/`lhasa` flags, symlink rejection, `.git/` exclusion).
- **MCP Server (`mcp-server`)**
  - `npm ci && npm test` compiles TypeScript (`tsc`) and runs Node built-in unit tests (`node --test build/helpers.test.js`) covering `validateAdfPath`, `clampDurationMs`, `requireString`, and `LogBuffer`.

---

## 3. Model Artifact Verification

The shipped adapter metadata is tracked in [`fine_tuning/runtime/model_version.json`](fine_tuning/runtime/model_version.json):

- Base model: `mlx-community/Qwen2.5-Coder-3B-Instruct-4bit`
- Adapter repo: [`bmove/amiga-playground-asm`](https://huggingface.co/bmove/amiga-playground-asm)
- `fine_tuning/download_model.sh` verifies the downloaded `adapters.safetensors` SHA-256 against `model_version.json`.
- Compile-gate benchmark: [`fine_tuning/tools/fixtures/benchmark.json`](fine_tuning/tools/fixtures/benchmark.json) (140 ASM entries covering **35 unique prompts × 4 seeds** across 7 families). `minimal_sealed_asm.py` deduplicates identical greedy (`temp=0`) generations by default and reports both total cases and unique prompt counts.

---

## 4. Verification Commands

```bash
# Python unit tests (from fine_tuning/)
cd fine_tuning && uv run pytest -v

# TypeScript build & unit tests (from mcp-server-vamigaweb/)
cd mcp-server-vamigaweb && npm ci && npm test
```
