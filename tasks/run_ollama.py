#!/usr/bin/env python3
"""
Generic Ollama runner for tasks that produce file output without tool use.
Reads the full prompt from stdin, calls Ollama's native /api/chat endpoint,
extracts the HTML report, writes it to disk, and sends it via send_email.py.
"""
import json
import os
import re
import subprocess
import sys
import urllib.request


def extract_html(content: str) -> str:
    # Strip markdown code fences if present
    fence = re.search(r"```html\s*(.*?)```", content, re.DOTALL)
    if fence:
        return fence.group(1).strip()
    # Find bare HTML block
    start = re.search(r"<!DOCTYPE html>", content, re.IGNORECASE)
    end = re.search(r"</html>", content, re.IGNORECASE)
    if start and end:
        return content[start.start() : end.end()]
    return content  # fall back to raw content


def main() -> None:
    prompt = sys.stdin.read()

    # Note: must be the bare host, not the OpenAI-compat /v1 base — the
    # OpenAI-compat endpoint silently ignores num_ctx and truncates long
    # reports at the model's default 4096-token context window.
    base_url = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434/v1").removesuffix("/v1")
    model = os.environ.get("OLLAMA_MODEL", "gemma3:4b")
    num_ctx = int(os.environ.get("OLLAMA_NUM_CTX", "16384"))
    report_path = os.environ.get("REPORT_PATH", "/tmp/report.html")
    send_script = os.environ.get("SEND_SCRIPT", "/tasks/homelab-health/send_email.py")

    print(f"Calling Ollama at {base_url} model={model} num_ctx={num_ctx}", flush=True)

    payload = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "options": {"temperature": 0.1, "num_ctx": num_ctx},
    }).encode()
    req = urllib.request.Request(
        f"{base_url}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=600) as resp:
        result = json.load(resp)

    if result.get("done_reason") != "stop":
        print(f"WARNING: generation ended early (done_reason={result.get('done_reason')})", flush=True)

    html = extract_html(result["message"]["content"])

    with open(report_path, "w") as f:
        f.write(html)
    print(f"Report written to {report_path} ({len(html)} bytes)", flush=True)

    subprocess.run(["python3", send_script, report_path], check=True)


if __name__ == "__main__":
    main()
