"""Run existing fictional browser fixtures sequentially; never hides failures."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlparse

SUITES = (
    "shell", "command", "document_workspace", "retrieval_canvas",
    "retrieval_compare", "retrieval_diagnostics", "answer_evidence",
    "knowledge_graph", "workflow_observatory", "workflow_approval",
    "ml_inspection", "assurance", "demo",
)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", default="http://localhost:47880")
    p.add_argument("--suite", action="append", choices=SUITES, help="Run selected suite(s); omit to run all thirteen.")
    args = p.parse_args()
    selected = tuple(dict.fromkeys(args.suite)) if args.suite else SUITES
    url = urlparse(args.base)
    if url.scheme != "http" or url.hostname not in {"localhost", "127.0.0.1"} or url.username or url.password or url.path not in {"", "/"} or url.query or url.fragment:
        p.error("Use only a local HTTP frontend origin.")
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            with pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"), args=["--no-sandbox"]):
                pass
    except Exception as exc:
        print(f"BLOCKED: Chromium/Playwright preflight failed ({type(exc).__name__}). No suites ran.")
        return 2
    root = Path(__file__).resolve().parent
    failures = []
    for name in selected:
        print(f"\n=== {name} ===", flush=True)
        try:
            result = subprocess.run([sys.executable, str(root / f"frontend_{name}_browser.py"), "--base", args.base], timeout=240, check=False)
            if result.returncode:
                failures.append(name)
        except subprocess.TimeoutExpired:
            print("FAIL: suite timed out", flush=True)
            failures.append(name)
    print(f"Browser fixture result: {len(selected)-len(failures)}/{len(selected)} passed.")
    if failures:
        print("Failed suites: " + ", ".join(failures))
    return int(bool(failures))

if __name__ == "__main__":
    sys.exit(main())
