#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys, os, json, time, datetime, re
import urllib.request
from urllib.error import URLError, HTTPError
import xml.etree.ElementTree as ET

# ----- Config -----
ARXIV_API = "http://export.arxiv.org/api/query"
STOPWORDS = {
    'the','a','an','and','or','but','in','on','at','to','for','of','with','by','from','up','about',
    'into','through','during','is','are','was','were','be','been','being','have','has','had','do',
    'does','did','will','would','could','should','may','might','can','this','that','these','those',
    'i','you','he','she','it','we','they','what','which','who','when','where','why','how','all',
    'each','every','both','few','more','most','other','some','such','as','also','very','too','only',
    'so','than','not'
}
# Atom namespace used by arXiv
NS = {"atom": "http://www.w3.org/2005/Atom"}

# ----- Utils -----
def utc_now_iso():
    # ISO-8601 UTC with Z suffix
    return datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")

def log_line(log_path, msg):
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(f"[{utc_now_iso()}] {msg}\n")

def tokenise_words(text):
    # keep alnum & hyphen words; case-insensitive for counting
    # we'll use lower for stats but preserve original elsewhere
    return re.findall(r"[A-Za-z0-9\-]+", text)

def split_sentences(text):
    # split by ., !, ? ; keep non-empty trimmed
    parts = re.split(r"[\.!\?]+", text)
    return [p.strip() for p in parts if p.strip()]

def avg(nums):
    return (sum(nums) / len(nums)) if nums else 0.0

def ensure_iso_utc(s):
    # arXiv returns like 2025-01-01T12:00:00Z already; normalize anyway
    try:
        dt = datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt.astimezone(datetime.timezone.utc).isoformat().replace("+00:00", "Z")
    except Exception:
        return s

# ----- Text analytics (per abstract) -----
def analyze_abstract(abstract_text):
    words = tokenise_words(abstract_text)
    words_lower = [w.lower() for w in words]
    words_no_stop = [w for w in words_lower if w not in STOPWORDS]
    total_word_count = len(words_lower)
    unique_word_count = len(set(words_lower))

    # frequency for top 20 (exclude stopwords)
    freq = {}
    for w in words_no_stop:
        freq[w] = freq.get(w, 0) + 1
    top20 = sorted(freq.items(), key=lambda kv: (-kv[1], kv[0]))[:20]

    # avg word length (over all words)
    avg_word_len = avg([len(w) for w in words_lower])

    # sentence stats
    sentences = split_sentences(abstract_text)
    sent_word_counts = [len(tokenise_words(s)) for s in sentences]
    total_sentences = len(sentences)
    avg_w_per_sent = avg(sent_word_counts)
    longest_sent = ""
    shortest_sent = ""
    if sentences:
        idx_max = max(range(len(sentences)), key=lambda i: sent_word_counts[i])
        idx_min = min(range(len(sentences)), key=lambda i: sent_word_counts[i])
        longest_sent = sentences[idx_max]
        shortest_sent = sentences[idx_min]

    # technical terms
    uppercase_terms = sorted(set([w for w in words if re.search(r"[A-Z]", w)]))
    numeric_terms = sorted(set([w for w in words if re.search(r"\d", w)]))
    hyphen_terms  = sorted(set([w for w in words if "-" in w and len(w) > 1]))

    return {
        "total_words": total_word_count,
        "unique_words": unique_word_count,
        "total_sentences": total_sentences,
        "avg_words_per_sentence": avg_w_per_sent,
        "avg_word_length": avg_word_len,
        "top_20_words": [{"word": w, "frequency": c} for (w, c) in top20],
        "longest_sentence": longest_sent,
        "shortest_sentence": shortest_sent,
        "technical_terms": {
            "uppercase_terms": uppercase_terms,
            "numeric_terms": numeric_terms,
            "hyphenated_terms": hyphen_terms,
        },
    }, words_lower, set(words_lower)

# ----- XML parsing -----
def parse_entry(entry):
    # Required fields; skip if missing
    id_full = entry.find("atom:id", NS)
    title_el = entry.find("atom:title", NS)
    summary_el = entry.find("atom:summary", NS)
    published = entry.find("atom:published", NS)
    updated = entry.find("atom:updated", NS)

    if None in (id_full, title_el, summary_el, published, updated):
        return None  # caller will log

    arxiv_id = id_full.text.strip().rsplit("/", 1)[-1]
    title = title_el.text.strip().replace("\n", " ")
    abstract = summary_el.text.strip()
    published_iso = ensure_iso_utc(published.text.strip())
    updated_iso = ensure_iso_utc(updated.text.strip())

    # Authors
    authors = []
    for a in entry.findall("atom:author", NS):
        name = a.find("atom:name", NS)
        if name is not None and name.text:
            authors.append(name.text.strip())

    # Categories from attributes term
    categories = []
    for c in entry.findall("atom:category", NS):
        term = c.get("term")
        if term:
            categories.append(term.strip())

    return {
        "arxiv_id": arxiv_id,
        "title": title,
        "authors": authors,
        "abstract": abstract,
        "categories": categories,
        "published": published_iso,
        "updated": updated_iso,
    }

# ----- HTTP / API -----
def fetch_arxiv_feed(query, max_results, log_path):
    """Return XML text from arXiv; handle 429 with retry."""
    params = f"search_query={urllib.parse.quote(query)}&start=0&max_results={int(max_results)}"
    url = f"{ARXIV_API}?{params}"
    log_line(log_path, f"Starting ArXiv query: {query}")
    headers = {"User-Agent": "arxiv-metadata-processor/1.0 (mailto:someone@example.com)"}
    req = urllib.request.Request(url, headers=headers)

    attempts = 0
    while attempts < 3:
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                xml_text = resp.read().decode("utf-8", errors="replace")
                return xml_text
        except HTTPError as e:
            if e.code == 429:
                attempts += 1
                log_line(log_path, f"HTTP 429 rate limited; sleeping 3s and retrying ({attempts}/3)")
                time.sleep(3)
                continue
            else:
                log_line(log_path, f"Network error: HTTP {e.code} {e.reason}")
                raise
        except URLError as e:
            log_line(log_path, f"Network error: {e.reason}")
            raise
        except Exception as e:
            log_line(log_path, f"Network error: {str(e)}")
            raise
    # if here, retries exhausted
    raise RuntimeError("Exceeded retry attempts due to 429 rate limiting.")

# ----- Main -----
def main():
    # 我们期望：脚本名 + 3 个参数
   # print("DEBUG argv:", sys.argv)
    if len(sys.argv) != 4:
        print("Usage: python arxiv_processor.py <query> <max_results> <output_dir>", file=sys.stderr)
        sys.exit(1)

    query = sys.argv[1]

    try:
        max_results = int(sys.argv[2])
    except ValueError:
        print("Error: max_results must be an integer between 1 and 100", file=sys.stderr)
        sys.exit(1)

    if max_results < 1 or max_results > 100:
        print("Error: max_results must be between 1 and 100", file=sys.stderr)
        sys.exit(1)

    output_dir = sys.argv[3]
    os.makedirs(output_dir, exist_ok=True)
    papers_json_path   = os.path.join(output_dir, "papers.json")
    corpus_json_path   = os.path.join(output_dir, "corpus_analysis.json")
    log_path           = os.path.join(output_dir, "processing.log")

    t0 = time.time()
    # fetch feed
    try:
        xml_text = fetch_arxiv_feed(query, max_results, log_path)
    except Exception:
        # already logged; exit with code 1
        sys.exit(1)

    # parse XML
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        log_line(log_path, f"Invalid XML from API: {str(e)}")
        # Fatal because we can't parse entries at all
        sys.exit(1)

    entries = root.findall("atom:entry", NS)
    log_line(log_path, f"Fetched {len(entries)} results from ArXiv API")

    papers = []
    # Global corpus stats
    corpus_total_words = 0
    corpus_unique_global = set()
    doc_freq = {}  # word -> document count
    all_words_flat = []  # for top counts
    abstract_lengths = []  # per-abstract total words
    category_distribution = {}

    uppercase_terms_global = set()
    numeric_terms_global = set()
    hyphen_terms_global = set()

    processed = 0
    for entry in entries:
        paper = parse_entry(entry)
        if paper is None:
            log_line(log_path, "Warning: missing required fields; skipping one entry")
            continue

        # per-abstract analysis
        stats, words_lower, words_set = analyze_abstract(paper["abstract"])
        paper["abstract_stats"] = {
            "total_words": stats["total_words"],
            "unique_words": stats["unique_words"],
            "total_sentences": stats["total_sentences"],
            "avg_words_per_sentence": stats["avg_words_per_sentence"],
            "avg_word_length": stats["avg_word_length"]
        }

        # collect global metrics
        corpus_total_words += stats["total_words"]
        corpus_unique_global.update(words_lower)
        abstract_lengths.append(stats["total_words"])
        all_words_flat.extend([w for w in words_lower if w not in STOPWORDS])
        for w in words_set:
            if w not in STOPWORDS:
                doc_freq[w] = doc_freq.get(w, 0) + 1

        # collect global technical terms (preserve original case by re-scan on original abstract)
        # reuse analyze_abstract’s technical_terms (which used original-case tokens)
        uppercase_terms_global.update(stats["technical_terms"]["uppercase_terms"])
        numeric_terms_global.update(stats["technical_terms"]["numeric_terms"])
        hyphen_terms_global.update(stats["technical_terms"]["hyphenated_terms"])

        # categories distribution
        for c in paper.get("categories", []):
            category_distribution[c] = category_distribution.get(c, 0) + 1

        papers.append(paper)
        log_line(log_path, f"Processing paper: {paper['arxiv_id']}")
        processed += 1

    # write papers.json
    with open(papers_json_path, "w", encoding="utf-8") as f:
        json.dump(papers, f, ensure_ascii=False, indent=2)

    # corpus aggregation
    # top 50 words by corpus frequency (exclude stopwords), with document frequency
    freq_all = {}
    for w in all_words_flat:
        freq_all[w] = freq_all.get(w, 0) + 1
    top50 = sorted(freq_all.items(), key=lambda kv: (-kv[1], kv[0]))[:50]
    top50_struct = [{"word": w, "frequency": c, "documents": doc_freq.get(w, 0)} for (w, c) in top50]

    corpus = {
        "query": query,
        "papers_processed": processed,
        "processing_timestamp": utc_now_iso(),
        "corpus_stats": {
            "total_abstracts": processed,
            "total_words": corpus_total_words,
            "unique_words_global": len(corpus_unique_global),
            "avg_abstract_length": avg(abstract_lengths),
            "longest_abstract_words": max(abstract_lengths) if abstract_lengths else 0,
            "shortest_abstract_words": min(abstract_lengths) if abstract_lengths else 0,
        },
        "top_50_words": top50_struct,
        "technical_terms": {
            "uppercase_terms": sorted(uppercase_terms_global),
            "numeric_terms": sorted(numeric_terms_global),
            "hyphenated_terms": sorted(hyphen_terms_global),
        },
        "category_distribution": dict(sorted(category_distribution.items(), key=lambda kv: (-kv[1], kv[0])))
    }
    with open(corpus_json_path, "w", encoding="utf-8") as f:
        json.dump(corpus, f, ensure_ascii=False, indent=2)

    t1 = time.time()
    log_line(log_path, f"Completed processing: {processed} papers in {t1 - t0:.2f} seconds")
    # be polite to arXiv (1 request every >=3s) — we only made one, but sleep here if needed
    # time.sleep(3)

if __name__ == "__main__":
    # Exactly three args are required by the assignment:
    # <query> <max_results> <output_dir>
    if len(sys.argv) != 4:
        print("Usage: python arxiv_processor.py <query> <max_results> <output_dir>", file=sys.stderr)
        sys.exit(1)
    main()
