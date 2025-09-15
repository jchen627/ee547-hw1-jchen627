#!/bin/bash

if [ $# -ne 2 ]; then
    echo "Usage: $0 <input_file> <output_directory>"
    exit 1
fi

INPUT_FILE="$1"
OUTPUT_DIR="$2"

if [ ! -f "$INPUT_FILE" ]; then
    echo "Error: Input file $INPUT_FILE does not exist"
    exit 1
fi

mkdir -p "$OUTPUT_DIR"

# 转换成绝对路径（Windows Git Bash 下用 pwd -W）
ABS_INPUT="$(cd "$(dirname "$INPUT_FILE")"; pwd -W)/$(basename "$INPUT_FILE")"
ABS_OUTPUT="$(cd "$OUTPUT_DIR"; pwd -W)"

echo "宿主机输入文件: $ABS_INPUT"
echo "宿主机输出目录: $ABS_OUTPUT"

docker run --rm \
    --name http-fetcher \
    -v "$ABS_INPUT":/data/input/test_urls.txt:ro \
    -v "$ABS_OUTPUT":/data/output \
    http-fetcher:latest
