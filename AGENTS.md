# aMiLa — agent notes

## Layout

- Companion repo [`GINNOV/AmigaPlayground`](https://github.com/GINNOV/AmigaPlayground) — native macOS SwiftUI editor (Xcode + SPM)
- `fine_tuning/` — MLX LoRA runtime / `uv` Python server (`serve_playground.py`)
- `scripts/setup-worktree.sh` — bootstrap after `git worktree add`

## Worktrees

`aMiLa` is a standalone repository ([`GINNOV/aMiLa`](https://github.com/GINNOV/aMiLa)). Multi-step agent work should use a linked worktree, then bootstrap:

```bash
# from aMiLa primary on master
git worktree add -b feat-amila-x ../aMiLa-feat-amila-x master
cd ../aMiLa-feat-amila-x
bash scripts/setup-worktree.sh
# optional: COPY_RUNTIME=1  or  DOWNLOAD_MODEL=1
```

Cursor may run setup via `.cursor/worktrees.json` (path is relative to repository root).

Do not run two MLX servers on port **1234** at once. Prefer one shared server from primary, or pick another port.

Xcode build products use `AMIGA_PLAYGROUND_BUILD_DIR` (set by the setup script) so parallel worktrees do not stomp the same DerivedData-style folder.

## Commands

```bash
# Swift app (companion repo: https://github.com/GINNOV/AmigaPlayground)
cd ../AmigaPlayground && bash script/build_and_run.sh

# Local model server
cd fine_tuning && uv sync && uv run python serve_playground.py --port 1234
```
