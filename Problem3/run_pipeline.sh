#!/bin/bash
set -euo pipefail

if [ $# -lt 1 ]; then
    echo "Usage: $0 <url1> [url2] [url3] ..."
    echo "Example: $0 https://example.com https://wikipedia.org"
    exit 1
fi

echo "Starting Multi-Container Pipeline"
echo "================================="

# 清理上次运行（容器与卷）
docker-compose down -v 2>/dev/null || true

# ---- 关键改动：把临时目录放在项目里，而不是 /tmp 或 D:\tmp ----
TEMP_DIR="$(pwd)/.tmp_pipeline_$$"
mkdir -p "$TEMP_DIR"
trap 'rm -rf "$TEMP_DIR"' EXIT

URLS_FILE="$TEMP_DIR/urls.txt"

# 生成 urls.txt
: > "$URLS_FILE"
for url in "$@"; do
    echo "$url" >> "$URLS_FILE"
done

echo "URLs to process:"
cat "$URLS_FILE"
echo ""

# 构建容器
echo "Building containers..."
docker-compose build --quiet

# 启动
echo "Starting pipeline..."
docker-compose up -d

# 等一会儿让容器就绪
sleep 3

# ---- 关键改动：显式把路径转为 Windows 格式给 docker cp（仅在 Git Bash/Windows 下）----
URLS_HOST_PATH="$URLS_FILE"
if command -v cygpath >/dev/null 2>&1; then
  URLS_HOST_PATH="$(cygpath -w "$URLS_FILE")"
fi
echo "Injecting URLs from: $URLS_HOST_PATH"
docker cp "$URLS_HOST_PATH" pipeline-fetcher:/shared/input/urls.txt

# 轮询等待 analyzer 结果
echo "Processing..."
MAX_WAIT=300
ELAPSED=0
while [ $ELAPSED -lt $MAX_WAIT ]; do
  # 用 volume 检查，而不是 docker exec
  if docker run --rm -v pipeline-shared-data:/data alpine \
       test -f /data/analysis/final_report.json; then
      echo "Pipeline complete"
      break
  fi
  sleep 5
  ELAPSED=$((ELAPSED + 5))
done


if [ $ELAPSED -ge $MAX_WAIT ]; then
  echo "Pipeline timeout after ${MAX_WAIT} seconds"
  docker-compose logs || true
  docker-compose down || true
  exit 1
fi

# 拷贝结果到本地
mkdir -p output
docker cp pipeline-analyzer:/shared/analysis/final_report.json output/
docker cp pipeline-analyzer:/shared/status output/ || true

# 清理容器（保留卷就去掉 -v；这里不删卷，方便排查）
docker-compose down

# 展示摘要
if [ -f "output/final_report.json" ]; then
  echo ""
  echo "Results saved to output/final_report.json"
  python3 -m json.tool output/final_report.json | head -20
else
  echo "Pipeline failed - no output generated"
  exit 1
fi
