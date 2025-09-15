#!/usr/bin/env python3
import os
import re
import json
import time
from datetime import datetime, timezone

# -------- 工具函数 --------

def iso_now() -> str:
    """返回 ISO8601 格式 UTC 时间戳"""
    return datetime.now(timezone.utc).isoformat()

def strip_html(html_content: str):
    """
    去除 HTML 标签，并提取正文、链接、图片、段落数量
    """
    # 删除 script / style 内容
    cleaned = re.sub(r'<script[^>]*>.*?</script>', '', html_content,
                     flags=re.DOTALL | re.IGNORECASE)
    cleaned = re.sub(r'<style[^>]*>.*?</style>', '', cleaned,
                     flags=re.DOTALL | re.IGNORECASE)

    # 提取链接 (href)
    links = re.findall(r'href=[\'"]?([^\'" >]+)', cleaned, flags=re.IGNORECASE)
    # 提取图片 (src)
    images = re.findall(r'src=[\'"]?([^\'" >]+)', cleaned, flags=re.IGNORECASE)

    # 段落数量（统计 p/div/li/section/article/br）
    para_tags = re.findall(r'<\s*(p|div|li|section|article|br)\b', cleaned, flags=re.IGNORECASE)
    paragraph_count = len(para_tags)

    # 去掉所有 HTML 标签
    text = re.sub(r'<[^>]+>', ' ', cleaned)
    text = re.sub(r'\s+', ' ', text).strip()

    if paragraph_count == 0 and text:
        paragraph_count = 1

    return text, links, images, paragraph_count

def text_stats(text: str):
    """统计单词数、句子数、平均词长"""
    words = re.findall(r"[A-Za-z0-9]+", text)
    sentences = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]
    wc = len(words)
    sc = len(sentences)
    avg_len = (sum(len(w) for w in words) / wc) if wc else 0.0
    return wc, sc, avg_len


# -------- 主流程 --------

def main():
    print(f"[{iso_now()}] Processor starting", flush=True)

    raw_dir = "/shared/raw"
    processed_dir = "/shared/processed"
    status_dir = "/shared/status"

    os.makedirs(processed_dir, exist_ok=True)
    os.makedirs(status_dir, exist_ok=True)

    # 1) 等待 fetch_complete.json
    fetch_done = os.path.join(status_dir, "fetch_complete.json")
    while not os.path.exists(fetch_done):
        print(f"[{iso_now()}] Waiting for {fetch_done}...", flush=True)
        time.sleep(2)

    # 2) 获取所有 HTML
    files = sorted([f for f in os.listdir(raw_dir) if f.endswith(".html")])
    if not files:
        print(f"[{iso_now()}] No HTML files found in {raw_dir}", flush=True)
        return

    processed_count = 0
    for fname in files:
        fpath = os.path.join(raw_dir, fname)
        try:
            with open(fpath, "rb") as f:
                raw = f.read()

            try:
                html = raw.decode("utf-8")
            except UnicodeDecodeError:
                html = raw.decode("latin-1", errors="ignore")

            text, links, images, para_count = strip_html(html)
            wc, sc, avg_wlen = text_stats(text)

            # 生成结果 JSON
            out = {
                "source_file": fname,
                "text": text,
                "statistics": {
                    "word_count": wc,
                    "sentence_count": sc,
                    "paragraph_count": para_count,
                    "avg_word_length": avg_wlen,
                },
                "links": links,
                "images": images,
                "processed_at": iso_now(),
            }

            base = os.path.splitext(fname)[0] + ".json"
            out_path = os.path.join(processed_dir, base)
            with open(out_path, "w", encoding="utf-8") as wf:
                json.dump(out, wf, ensure_ascii=False, indent=2)

            processed_count += 1
            print(f"[{iso_now()}] Processed {fname} -> {base}", flush=True)

        except Exception as e:
            print(f"[{iso_now()}] ERROR processing {fname}: {e}", flush=True)

    # 3) 写 process_complete.json
    status = {
        "timestamp": iso_now(),
        "documents_found": len(files),
        "documents_processed": processed_count,
    }
    with open(os.path.join(status_dir, "process_complete.json"), "w", encoding="utf-8") as sf:
        json.dump(status, sf, indent=2)

    print(f"[{iso_now()}] Processor complete", flush=True)


if __name__ == "__main__":
    main()
