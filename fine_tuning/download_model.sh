#!/usr/bin/env bash
# Download Amiga Playground ASM runtime (Apple Silicon MLX).
# Layout:
#   runtime/base/     Qwen2.5-Coder-3B-Instruct-4bit
#   runtime/adapter/  Amiga ASM LoRA (POR)
set -euo pipefail

cd "$(dirname "$0")"

if command -v hf >/dev/null 2>&1; then
  HF_CMD=(hf)
elif command -v uv >/dev/null 2>&1; then
  HF_CMD=(uv run hf)
else
  echo "Missing Hugging Face CLI (hf) and uv. https://huggingface.co/docs/huggingface_hub/guides/cli" >&2
  exit 1
fi

BASE_REPO="${HF_BASE_MODEL_REPO:-mlx-community/Qwen2.5-Coder-3B-Instruct-4bit}"
ADAPTER_REPO="${HF_ADAPTER_REPO:-bmove/amiga-playground-asm}"
BASE_DIR="runtime/base"
ADAPTER_DIR="runtime/adapter"

TMP=""
cleanup() {
  if [[ -n "${TMP:-}" && -d "$TMP" ]]; then
    rm -rf "$TMP"
  fi
}
trap cleanup EXIT

echo "Base:    $BASE_REPO -> $BASE_DIR"
mkdir -p "$BASE_DIR"
"${HF_CMD[@]}" download "$BASE_REPO" --type model --local-dir "$BASE_DIR"

echo "Adapter: $ADAPTER_REPO -> $ADAPTER_DIR"
TMP="$(mktemp -d)"
"${HF_CMD[@]}" download "$ADAPTER_REPO" --type model --local-dir "$TMP"
mkdir -p "$ADAPTER_DIR"
if [[ -f "$TMP/adapters/adapters.safetensors" ]]; then
  cp "$TMP/adapters/adapters.safetensors" "$ADAPTER_DIR/adapters.safetensors"
  [[ -f "$TMP/adapters/adapter_config.json" ]] && cp "$TMP/adapters/adapter_config.json" "$ADAPTER_DIR/adapter_config.json"
elif [[ -f "$TMP/adapters.safetensors" ]]; then
  cp "$TMP/adapters.safetensors" "$ADAPTER_DIR/adapters.safetensors"
  [[ -f "$TMP/adapter_config.json" ]] && cp "$TMP/adapter_config.json" "$ADAPTER_DIR/adapter_config.json"
else
  echo "Error: adapters.safetensors not found in $ADAPTER_REPO" >&2
  exit 1
fi

if command -v shasum >/dev/null 2>&1; then
  ACTUAL_SHA="$(shasum -a 256 "$ADAPTER_DIR/adapters.safetensors" | awk '{print $1}')"
  echo "Adapter SHA256: $ACTUAL_SHA"
  if [[ "$ADAPTER_REPO" == "bmove/amiga-playground-asm" && "${SKIP_SHA_VERIFY:-0}" != "1" && -f runtime/model_version.json ]]; then
    EXPECTED_SHA="$(python3 -c 'import json; print(json.load(open("runtime/model_version.json")).get("adapter_sha256", ""))' 2>/dev/null || true)"
    if [[ -n "$EXPECTED_SHA" && "$ACTUAL_SHA" != "$EXPECTED_SHA" ]]; then
      echo "Error: adapter SHA256 mismatch! expected=$EXPECTED_SHA actual=$ACTUAL_SHA" >&2
      echo "Set SKIP_SHA_VERIFY=1 to bypass if you intentionally updated the adapter." >&2
      exit 1
    fi
  fi
fi

echo ""
echo "Ready:"
echo "  uv run python serve_playground.py"
echo "  # or: ./deploy.sh"
echo "App model id: amiga-playground-asm"
