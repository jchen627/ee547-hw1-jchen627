#!/bin/bash
set -euo pipefail

if [ $# -ne 3 ]; then
  echo "Usage: $0 <query> <max_results> <output_dir>"
  echo "Example: $0 'cat:cs.LG' 10 output"
  exit 1
fi

QUERY="$1"
MAX_RESULTS="$2"
OUTPUT_DIR="$3"

mkdir -p "$OUTPUT_DIR"

# 解析宿主机绝对路径（Git Bash 下用 pwd -W；WSL/Linux 下用 pwd）
if ABS_PATH=$(cd "$OUTPUT_DIR" 2>/dev/null && pwd -W 2>/dev/null); then
  HOST_OUT="$ABS_PATH"
else
  HOST_OUT="$(cd "$OUTPUT_DIR" && pwd)"
fi



# ⬇️ 关键：关闭 Git Bash 的路径重写
export MSYS_NO_PATHCONV=1
export MSYS2_ARG_CONV_EXCL='*'   # 或者只排除 /data/*：'*/data/*'


docker run --rm \
  -v "$HOST_OUT":/data/output \
  arxiv-processor:latest \
  "$QUERY" "$MAX_RESULTS" /data/output



