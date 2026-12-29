# aMiLa

Open-source Commodore Amiga 68k AI fine-tuning pipeline, `vasm`-verified ASM/C dataset corpus, and `vAmigaWeb` MCP server — companion to [AmigaPlayground](https://github.com/GINNOV/AmigaPlayground).

[![Amiga Playground IDE](https://img.shields.io/badge/IDE-AmigaPlayground-2ea043?style=for-the-badge)](https://github.com/GINNOV/AmigaPlayground) [![Hugging Face Model](https://img.shields.io/badge/Model-Hugging%20Face-ff6b35?style=for-the-badge)](https://huggingface.co/bmove/amiga-playground-asm) [![ginnov.github.io](https://img.shields.io/badge/Website-ginnov.github.io-6e40c9?style=for-the-badge)](https://ginnov.github.io)

## What's Inside

- **`fine_tuning/`** — Apple Silicon MLX serving runtime, model downloader, and evaluation harness.
- **`Dataset/`** — Curated, `vasm`-verified Amiga 68k assembly and C training corpus.
- **`mcp-server-vamigaweb/`** — MCP server connecting coding agents to the `vAmigaWeb` emulator.
- **`code_assets/` & `scripts/`** — Shared helper scripts, reference sources, and verification tooling.

## Want to run or tweak it yourself?

Give this to your coding agent to set up `aMiLa` locally if you want to massage the code yourself:

```text
Clone https://github.com/GINNOV/aMiLa, inspect AGENTS.md, fine_tuning/, Dataset/, and mcp-server-vamigaweb/, set up the local environment on Apple Silicon, and let me know when it's ready to work on.
```

## More in the Amiga Suite

Part of the open-source Amiga tools collection at [ginnov.github.io](https://ginnov.github.io):

| Project | What it does |
| --- | --- |
| [ADFinder](https://github.com/GINNOV/ADFinder) | Finder-style macOS manager for ADF/HDF disks (DD/HD, RDB partitions, Bootblock Manager, hex/text edit & compare) |
| [AmigaROMExplorer](https://github.com/GINNOV/AmigaROMExplorer) | macOS Kickstart ROM workbench, custom ROM builder, visual KS 1.3 boot screen editor, EPROM prep, Quick Look & MCP server |
| [AuDeluxe](https://github.com/GINNOV/AuDeluxe) | macOS tracker-module player, live pattern view, WAV converter, AI playlists & Quick Look previewer |
| [PixDeluxe](https://github.com/GINNOV/PixDeluxe) | macOS IFF/ILBM/PBM viewer, folder browser, batch PNG/JPEG converter & built-in Finder Quick Look |
| [IFFViewer](https://github.com/GINNOV/IFFViewer) | Standalone macOS Finder thumbnails & Spacebar Quick Look previews for Amiga IFF images |
| [AmigaPlayground](https://github.com/GINNOV/AmigaPlayground) | Native macOS 68k assembly IDE with local Apple Silicon MLX AI, `vasm`, ADF export & emulator integration |
| [AmigaLoginScreen](https://github.com/GINNOV/AmigaLoginScreen) | macOS droplet & CLI to set classic Kickstart boot screens or pixel art as wallpaper & lock screen |
| [send2adf](https://github.com/GINNOV/send2adf) | Lightweight C CLI to package files & folders into bootable 880 KB Amiga ADF disk images |
| [swiftlibIFF](https://github.com/GINNOV/swiftlibIFF) | Memory-safe zero-dependency Swift Package (`CSafeIFF` + `SwiftLibIFF`) for decoding Amiga IFF/ILBM/PBM images |
| [amiga-tutorials](https://github.com/GINNOV/amiga-tutorials) | Commodore Amiga 68k assembly tutorials, *Total Amiga Assembler* archive & NDK 3.9 starter project |

## Links & License

- [AmigaPlayground](https://github.com/GINNOV/AmigaPlayground) · [Hugging Face Model](https://huggingface.co/bmove/amiga-playground-asm) · [status_repo.md](status_repo.md) · [LICENSE](LICENSE)
