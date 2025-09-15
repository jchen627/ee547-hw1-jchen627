#!/usr/bin/env python3
import os
import re
import json
import time
from collections import Counter
from itertools import islice
from datetime import datetime, timezone

# ----------------- 小工具 -----------------

def iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()

TOKEN_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?|[0-9]+")
SENT_SPLIT_RE = re.compile(r"[.!?]+")

def tokenize(text: str):
    return TOKEN_RE.findall(text.lower())

def split_sentences(text: str):
    return [s.strip() for s in SENT_SPLIT_RE.split(text) if s.strip()]

def jaccard_similarity(words1, words2) -> float:
    s1, s2 = set(words1), set(words2)
    if not s1 and not s2:
        return 0.0
    inter = len(s1 & s2)
    union = len(s1 | s2)
    return inter / union if union else 0.0

def bigrams(tokens):
    for i in range(len(tokens) - 1):
        yield (tokens[i], tokens[i + 1])

# ----------------- 主逻辑 -----------------

def main():
    print(f"[{iso_now()}] Analyzer starting", flush=True)

    processed_dir = "/shared/processed"
    status_dir    = "/shared/status"
    analysis_dir  = "/shared/analysis"
    os.makedirs(analysis_dir, exist_ok=True)

    # 1) 等 Processor 完成
    proc_done = os.path.join(status_dir, "process_complete.json")
    while not os.path.exists(proc_done):
        print(f"[{iso_now()}] Waiting for {proc_done}...", flush=True)
        time.sleep(2)

    # 2) 读取所有 processed/*.json
    files = sorted(f for f in os.listdir(processed_dir) if f.endswith(".json"))
    if not files:
        print(f"[{iso_now()}] No processed JSON found in {processed_dir}", flush=True)
        return

    # 为全局统计做累积
    corpus_tokens: list[str] = []
    corpus_chars = 0
    total_sentences = 0

    # 保存每个文档的 tokens / 句子数 / 字符数，用于相似度与可读性
    per_doc_tokens = {}
    per_doc_sentences = {}
    per_doc_chars = {}

    for fname in files:
        path = os.path.join(processed_dir, fname)
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        text = data.get("text", "")
        toks = tokenize(text)
        sents = split_sentences(text)

        per_doc_tokens[fname]    = toks
        per_doc_sentences[fname] = len(sents)
        per_doc_chars[fname]     = sum(len(t) for t in toks)

        corpus_tokens.extend(toks)
        total_sentences += len(sents)
        corpus_chars += sum(len(t) for t in toks)

    # 3) Top 100 words
    total_words = len(corpus_tokens)
    vocab = Counter(corpus_tokens)
    top_100_words = []
    if total_words > 0:
        for w, c in vocab.most_common(100):
            top_100_words.append({
                "word": w,
                "count": c,
                "frequency": round(c / total_words, 6)
            })

    # 4) 文档相似度（Jaccard）
    document_similarity = []
    for i in range(len(files)):
        for j in range(i + 1, len(files)):
            f1, f2 = files[i], files[j]
            sim = jaccard_similarity(per_doc_tokens[f1], per_doc_tokens[f2])
            document_similarity.append({
                "doc1": f1,
                "doc2": f2,
                "similarity": round(sim, 6)
            })

    # 5) Top bigrams（全语料 bigram 计数）
    bigram_counter = Counter()
    for fname in files:
        bigram_counter.update(bigrams(per_doc_tokens[fname]))

    top_bigrams = [
        {"bigram": f"{w1} {w2}", "count": c}
        for (w1, w2), c in islice(bigram_counter.most_common(50), 0, None)
    ]

    # 6) Readability（简化版）
    avg_sentence_length = (total_words / total_sentences) if total_sentences else 0.0
    avg_word_length     = (corpus_chars / total_words) if total_words else 0.0
    # 一个简单的“复杂度”指标：两者乘积
    complexity_score    = avg_sentence_length * avg_word_length

    # 7) 汇总并写出
    report = {
        "processing_timestamp": iso_now(),
        "documents_processed": len(files),
        "total_words": total_words,
        "unique_words": len(vocab),
        "top_100_words": top_100_words,
        "document_similarity": document_similarity,
        "top_bigrams": top_bigrams,
        "readability": {
            "avg_sentence_length": round(avg_sentence_length, 6),
            "avg_word_length": round(avg_word_length, 6),
            "complexity_score": round(complexity_score, 6),
        }
    }

    out_path = os.path.join(analysis_dir, "final_report.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print(f"[{iso_now()}] Analyzer complete -> {out_path}", flush=True)


if __name__ == "__main__":
    main()
