import sys
import os
import json
import time
import datetime
import re
import urllib.request
from urllib import error  # 用于捕获 HTTPError / URLError

def get_utc_timestamp():
    # 生成 ISO-8601 UTC 时间戳（Z 结尾）
    return datetime.datetime.now(datetime.UTC).isoformat().replace("+00:00", "Z")

def main():
    # 参数检查：必须两个参数
    if len(sys.argv) != 3:
        print("Usage: python fetch_and_process.py <input_file> <output_dir>")
        sys.exit(1)

    input_file = sys.argv[1]
    output_dir = sys.argv[2]

    # 确保输出目录存在
    os.makedirs(output_dir, exist_ok=True)

    # 读取 URL 列表
    with open(input_file, "r", encoding="utf-8") as f:
        urls = [line.strip() for line in f if line.strip()]

    responses = []
    errors = []
    status_distribution = {}
    total_bytes = 0
    response_times = []

    processing_start = get_utc_timestamp()

    for url in urls:
        record = {
            "url": url,
            "status_code": None,
            "response_time_ms": None,
            "content_length": None,
            "word_count": None,
            "timestamp": get_utc_timestamp(),
            "error": None
        }

        start = time.time()
        try:
            # 发送请求（10 秒超时）
            with urllib.request.urlopen(url, timeout=10) as resp:
                content = resp.read()
                end = time.time()

                # 基本信息
                record["status_code"] = resp.getcode()
                record["response_time_ms"] = (end - start) * 1000.0
                record["content_length"] = len(content)

                # 汇总统计（仅成功响应计入时延平均值与总字节）
                response_times.append(record["response_time_ms"])
                total_bytes += len(content)

                # 状态码分布（字符串键）
                code_str = str(record["status_code"])
                status_distribution[code_str] = status_distribution.get(code_str, 0) + 1

                # 仅当 Content-Type 含 text 时统计词数
                ctype = resp.headers.get("Content-Type", "")
                if "text" in ctype.lower():
                    try:
                        text = content.decode(errors="ignore")
                        words = re.findall(r"[A-Za-z0-9]+", text)
                        record["word_count"] = len(words)
                    except Exception:
                        record["word_count"] = None

        except error.HTTPError as e:
            # 有响应但状态码错误（如 404/500）
            end = time.time()
            record["response_time_ms"] = (end - start) * 1000.0
            record["status_code"] = e.code
            record["error"] = f"HTTPError: {e.reason}"
            # HTTPError 也进入状态码分布
            code_str = str(e.code)
            status_distribution[code_str] = status_distribution.get(code_str, 0) + 1
            errors.append(f"[{record['timestamp']}] [{url}]: HTTPError {e.code} {e.reason}")

        except error.URLError as e:
            # 无法建立连接/超时/域名解析失败等 → 无状态码
            end = time.time()
            record["response_time_ms"] = (end - start) * 1000.0
            record["error"] = f"URLError: {e.reason}"
            errors.append(f"[{record['timestamp']}] [{url}]: URLError {e.reason}")

        except Exception as e:
            # 其他未知错误
            end = time.time()
            record["response_time_ms"] = (end - start) * 1000.0
            record["error"] = str(e)
            errors.append(f"[{record['timestamp']}] [{url}]: {str(e)}")

        # 别忘了把每条记录加入汇总列表
        responses.append(record)

    processing_end = get_utc_timestamp()

    # 写 responses.json（逐条结果）
    with open(os.path.join(output_dir, "responses.json"), "w", encoding="utf-8") as f:
        json.dump(responses, f, indent=2)

    # 写 summary.json（汇总）
    summary = {
        "total_urls": len(urls),
        "successful_requests": sum(1 for r in responses if r["error"] is None),
        "failed_requests": sum(1 for r in responses if r["error"] is not None),
        "average_response_time_ms": (sum(response_times) / len(response_times)) if response_times else 0.0,
        "total_bytes_downloaded": total_bytes,
        "status_code_distribution": status_distribution,
        "processing_start": processing_start,
        "processing_end": processing_end
    }
    with open(os.path.join(output_dir, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    # 写 errors.log（仅当有错误）
    if errors:
        with open(os.path.join(output_dir, "errors.log"), "w", encoding="utf-8") as f:
            f.write("\n".join(errors))
if __name__ == "__main__":
    main()        