"""Measure initial static JS referenced by the rendered production HTML."""
import argparse
import gzip
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

class Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scripts = set()
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        url = a.get("src") if tag == "script" else a.get("href") if tag == "link" and (a.get("as") == "script" or a.get("rel") == "modulepreload") else None
        if url and url.startswith("/_next/static/") and urlparse(url).path.endswith(".js"):
            self.scripts.add(urlparse(url).path.removeprefix("/_next/"))

def report(build):
    build = build.resolve()
    if not (build / "BUILD_ID").is_file():
        raise SystemExit("Production build required (npm run build).")
    html = build / "server/app/index.html"
    if not html.is_file():
        raise SystemExit("Missing prerendered root HTML.")
    parser = Assets()
    parser.feed(html.read_text())
    if not parser.scripts:
        raise SystemExit("No initial static JavaScript references found.")
    raw = compressed = 0
    for asset in sorted(parser.scripts):
        file = (build / asset).resolve()
        if not file.is_relative_to(build / "static"):
            raise SystemExit("Invalid asset path.")
        data = file.read_bytes()
        raw += len(data)
        compressed += len(gzip.compress(data, mtime=0))
    return len(parser.scripts), raw, compressed

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("build", type=Path, nargs="?", default=Path("frontend/.next"))
    p.add_argument("--baseline", type=Path)
    a = p.parse_args()
    count, raw, compressed = report(a.build)
    print(f"Initial HTML-referenced JS: {count} files, {raw:,} raw bytes, {compressed:,} estimated gzip bytes")
    if a.baseline:
        before = report(a.baseline)
        print(f"Baseline: {before[0]} files, {before[1]:,} raw bytes, {before[2]:,} estimated gzip bytes")
        print(f"Raw delta: {raw-before[1]:+,} bytes; estimated gzip delta: {compressed-before[2]:+,} bytes")
