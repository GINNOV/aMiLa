#!/usr/bin/env python3
"""Amiga Playground MLX server.

Loads runtime/base + runtime/adapter. Canonical model id: amiga-playground-asm.

Works around mlx_lm.server dropping --adapter-path when remapping model ids.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

FT = Path(__file__).resolve().parent
DEFAULT_BASE = FT / "runtime" / "base"
DEFAULT_ADAPTER = FT / "runtime" / "adapter"
CANONICAL_ID = "amiga-playground-asm"


def _install_patches() -> None:
    from mlx_lm import server as mlx_server

    provider_cls = getattr(mlx_server, "ModelProvider", None)
    if provider_cls is None:
        raise RuntimeError(
            "Incompatible mlx-lm version: mlx_lm.server.ModelProvider not found "
            "(expected mlx-lm>=0.20.0,<0.35.0)."
        )
    for attr in ("__init__", "load", "load_default"):
        if not hasattr(provider_cls, attr):
            raise RuntimeError(
                f"Incompatible mlx-lm version: ModelProvider.{attr} not found "
                "(expected mlx-lm>=0.20.0,<0.35.0)."
            )

    original_init = provider_cls.__init__

    def patched_init(self, cli_args, *args, **kwargs):
        original_init(self, cli_args, *args, **kwargs)
        model = cli_args.model
        adapter = cli_args.adapter_path
        # mlx_lm seeds maps with "default_model". Replace with our product id only.
        self._model_map.pop("default_model", None)
        self._adapter_map.pop("default_model", None)
        self._draft_model_map.pop("default_model", None)
        keys = {
            CANONICAL_ID,
            model,
            str(Path(model).resolve()) if model else None,
            Path(model).name if model else None,
        }
        for key in keys:
            if not key:
                continue
            self._model_map[key] = model
            self._adapter_map[key] = adapter

    def patched_load_default(self):
        # Upstream load_default() hardcodes key "default_model".
        if self._model_map.get(CANONICAL_ID) is not None:
            self.load(CANONICAL_ID)

    def patched_load(self, model_path, adapter_path=None, draft_model_path=None):
        # Resolve using the *request* id first (fixes upstream map order bug).
        request_id = model_path
        if request_id == "default_model":
            raise ValueError(
                "Unknown model id 'default_model'. Use 'amiga-playground-asm'."
            )
        # mlx_lm request parser defaults draft_model to the string "default_model".
        # That is not a repo id — treat it as "no draft".
        if draft_model_path in (None, "default_model", ""):
            draft_model_path = None
        adapter_path = self._adapter_map.get(request_id, adapter_path)
        model_path = self._model_map.get(request_id, model_path)
        if adapter_path is None:
            adapter_path = self._adapter_map.get(model_path, self.cli_args.adapter_path)
        if draft_model_path is not None:
            draft_model_path = self._draft_model_map.get(
                draft_model_path, draft_model_path
            )
        model_key = (model_path, adapter_path, draft_model_path)
        if self.model_key != model_key:
            self._load(*model_key)
        return self.model, self.tokenizer

    mlx_server.ModelProvider.__init__ = patched_init
    mlx_server.ModelProvider.load = patched_load
    mlx_server.ModelProvider.load_default = patched_load_default


def prepare_argv(
    argv: list[str],
    default_base: Path = DEFAULT_BASE,
    default_adapter: Path = DEFAULT_ADAPTER,
) -> tuple[list[str], str | None, str | None, bool]:
    """Normalize CLI flags, apply defaults, and resolve model/adapter paths before chdir."""
    args = list(argv)
    if "-h" in args or "--help" in args:
        return args, None, None, True

    def find_flag(name: str) -> tuple[int | None, str | None, bool]:
        prefix = f"{name}="
        for idx, token in enumerate(args):
            if token == name:
                val = args[idx + 1] if idx + 1 < len(args) else None
                return idx, val, False
            if token.startswith(prefix):
                return idx, token[len(prefix) :], True
        return None, None, False

    def ensure_default(name: str, default_value: str) -> None:
        idx, _, _ = find_flag(name)
        if idx is None:
            args[0:0] = [name, default_value]

    ensure_default("--model", str(default_base))
    ensure_default("--adapter-path", str(default_adapter))
    ensure_default("--port", "1234")
    ensure_default("--host", "127.0.0.1")

    def resolve_path_flag(name: str) -> str | None:
        idx, val, is_eq = find_flag(name)
        if idx is None or val is None:
            return None
        resolved = str(Path(val).expanduser().resolve())
        if is_eq:
            args[idx] = f"{name}={resolved}"
        elif idx + 1 < len(args):
            args[idx + 1] = resolved
        return resolved

    model = resolve_path_flag("--model")
    adapter = resolve_path_flag("--adapter-path")
    return args, model, adapter, False


def main(argv: list[str] | None = None) -> None:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    argv, model, adapter, is_help = prepare_argv(raw_argv)

    if is_help:
        sys.argv = [sys.argv[0], *argv]
        from mlx_lm.server import main as mlx_main

        mlx_main()
        return

    if not model or not Path(model).exists():
        print(
            f"Missing base model at {model}. Run ./download_model.sh",
            file=sys.stderr,
        )
        sys.exit(2)
    if not adapter or not (Path(adapter) / "adapters.safetensors").exists():
        print(
            f"Missing adapter at {adapter}/adapters.safetensors. Run ./download_model.sh",
            file=sys.stderr,
        )
        sys.exit(2)

    os.chdir(FT)
    sys.argv = [sys.argv[0], *argv]
    _install_patches()

    from mlx_lm.server import main as mlx_main

    print(
        f"Amiga Playground MLX: base={model} adapter={adapter} "
        f"model_id={CANONICAL_ID}",
        flush=True,
    )
    mlx_main()


if __name__ == "__main__":
    main()
