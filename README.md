# aMiLa

Apple Silicon MLX serving runtime, `vasm` compile-gate harness, Amiga C/ASM source corpus, and `vAmigaWeb` MCP server — companion to [AmigaPlayground](https://github.com/GINNOV/AmigaPlayground).

[![Latest Release](https://img.shields.io/github/v/release/GINNOV/aMiLa?label=Release&style=for-the-badge&color=2ea043)](https://github.com/GINNOV/aMiLa/releases/latest) [![CI](https://img.shields.io/github/actions/workflow/status/GINNOV/aMiLa/ci.yml?branch=master&label=CI&style=for-the-badge)](https://github.com/GINNOV/aMiLa/actions/workflows/ci.yml) [![Amiga Playground IDE](https://img.shields.io/badge/IDE-AmigaPlayground-0969da?style=for-the-badge)](https://github.com/GINNOV/AmigaPlayground) [![Hugging Face Model](https://img.shields.io/badge/Model-Hugging%20Face-ff6b35?style=for-the-badge)](https://huggingface.co/bmove/amiga-playground-asm) [![ginnov.github.io](https://img.shields.io/badge/Website-ginnov.github.io-6e40c9?style=for-the-badge)](https://ginnov.github.io)

![aMiLa — Amiga Playground ASM](fine_tuning/huggingface/assets/banner.jpg)

## What's Inside

- **[`fine_tuning/`](fine_tuning/README.md)** — Apple Silicon MLX serving runtime (`serve_playground.py`), model downloader/deployer (`download_model.sh`, `deploy.sh`), and `vasm` compile-gate evaluation harness (`tools/minimal_sealed_asm.py`).
- **[`Dataset/`](Dataset/corpus3/README.md)** — Corpus fetcher (`corpus1/fetch_amiga_corpus.py`) plus raw and catalogued third-party Amiga C/ASM source corpora (`corpus2/`, `corpus3/`).
- **[`mcp-server-vamigaweb/`](mcp-server-vamigaweb/README.md)** — Playwright MCP server connecting coding agents to the `vAmigaWeb` emulator.
- **`code_assets/` & `scripts/`** — Sample Amiga media assets (`.mod`, `.iff`, `.gif`, `.png`) and the worktree bootstrap script ([`scripts/setup-worktree.sh`](scripts/setup-worktree.sh)).

## Quick Start

```bash
# Local MLX model server on Apple Silicon (port 1234, model id: amiga-playground-asm)
cd fine_tuning && uv sync && ./download_model.sh && ./deploy.sh

# Run Python & MCP server tests
cd fine_tuning && uv run pytest -v
cd mcp-server-vamigaweb && npm ci && npm test
```

## Want to run or tweak it yourself?

Give this to your coding agent to set up `aMiLa` locally if you want to massage the code yourself:

```text
Clone https://github.com/GINNOV/aMiLa, inspect AGENTS.md, fine_tuning/, Dataset/, and mcp-server-vamigaweb/, run bash scripts/setup-worktree.sh on Apple Silicon, verify with cd fine_tuning && uv run pytest -v and cd mcp-server-vamigaweb && npm test, and let me know when it's ready to work on.
```

## More in the Amiga Suite

Part of the open-source Amiga tools collection at [ginnov.github.io](https://ginnov.github.io):

| Project | What it does |
| --- | --- |
| [ADFinder](https://github.com/GINNOV/ADFinder) | Finder-style macOS manager for ADF/HDF disks — X-Copy Pro, NDOS trackloaders, DD/HD & RDB partitions, Bootblock Manager & Edit in PixDeluxe |
| [AmigaROMExplorer](https://github.com/GINNOV/AmigaROMExplorer) | macOS Kickstart ROM workbench, custom ROM builder, visual KS 1.3 boot screen editor, split-chip/EPROM prep, Quick Look & MCP server |
| [AuDeluxe](https://github.com/GINNOV/AuDeluxe) | macOS tracker player with ProTracker 2.3D view & Paula scope, IFF 8SVX, ADF audio extractor, WAV export & playable Quick Look |
| [PixDeluxe](https://github.com/GINNOV/PixDeluxe) | macOS Amiga pixel-art editor, IFF/ILBM/PBM viewer, folder browser, batch PNG/JPEG converter & built-in Finder Quick Look |
| [IFFViewer](https://github.com/GINNOV/IFFViewer) | Standalone macOS Finder thumbnails & Spacebar Quick Look previews for Amiga IFF images |
| [AmigaPlayground](https://github.com/GINNOV/AmigaPlayground) | Native macOS 68k assembly IDE with local Apple Silicon MLX AI, `vasm`, ADF export & emulator integration |
| [AmigaLoginScreen](https://github.com/GINNOV/AmigaLoginScreen) | Universal macOS droplet & CLI for classic Kickstart boot screens or pixel art on desktop & macOS 14+ lock screen |
| [send2adf](https://github.com/GINNOV/send2adf) | Lightweight C CLI to package files & folders into bootable 880 KB Amiga ADF disk images |
| [swiftlibIFF](https://github.com/GINNOV/swiftlibIFF) | Memory-safe zero-dependency Swift Package (`CSafeIFF` + `SwiftLibIFF`) for decoding Amiga IFF/ILBM/PBM images |
| [amiga-tutorials](https://github.com/GINNOV/amiga-tutorials) | Commodore Amiga 68k assembly tutorials, *Total Amiga Assembler* archive & NDK 3.9 starter project |

## Links & License

- [AmigaPlayground](https://github.com/GINNOV/AmigaPlayground) · [Hugging Face Model](https://huggingface.co/bmove/amiga-playground-asm) · [Releases](https://github.com/GINNOV/aMiLa/releases/latest) · [status_repo.md](status_repo.md) · [LICENSE](LICENSE)
- License: Repository code is [MIT](LICENSE); the Hugging Face adapter card and packaging are Apache-2.0; vendored third-party sources under `Dataset/` retain their respective upstream licenses.
