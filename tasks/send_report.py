#!/usr/bin/env python3
"""
Turn model output (stdin) into a report file and email it with the task's send_email.py.

The model only writes text. This script, not the model, touches the disk and the mail
credentials. Output that isn't a complete HTML document is refused, so a refusal or an
error message is never mailed as a report and the Job shows as failed.
"""
import os
import re
import subprocess
import sys


def extract_html(content: str) -> str | None:
    """The HTML document inside the output (code fences and chatter dropped), or None."""
    match = re.search(r"<!DOCTYPE html.*</html\s*>", content, re.DOTALL | re.IGNORECASE)
    return match.group(0) if match else None


def main() -> int:
    content = sys.stdin.read()
    report_path = os.environ.get("REPORT_PATH", "/tmp/report.html")
    send_script = os.environ.get("SEND_SCRIPT", "/tasks/homelab-health/send_email.py")

    html = extract_html(content)
    if html is None:
        print("ERROR: the model did not return a complete HTML document, so nothing was sent.", file=sys.stderr)
        print(f"Output began: {content[:500]!r}", file=sys.stderr)
        return 1

    with open(report_path, "w") as f:
        f.write(html)
    print(f"Report written to {report_path} ({len(html)} characters)", flush=True)
    return subprocess.run([sys.executable, send_script, report_path]).returncode


if __name__ == "__main__":
    sys.exit(main())
