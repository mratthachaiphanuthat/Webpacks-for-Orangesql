"""Copy every remote image the pack uses into content/media/lujo-noir/images/ and point the data at the copies.

    python editor/fetch_media.py          # download, then rewrite data/*.json
    python editor/fetch_media.py --dry    # only list what would be downloaded

Run it when the pack should stop depending on the old site's image URLs. After it
finishes, run editor/build.py (or save once in the editor) and publish.
Files that cannot be downloaded are listed and their URLs are left as they are.
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMAGES = ROOT / "content" / "media" / "lujo-noir" / "images"
URL = re.compile(r"^https?://\S+\.(?:jpe?g|png|gif|webp|svg|avif)$", re.I)


def files():
    yield from [ROOT / "data" / "site.json", ROOT / "data" / "projects.json"]
    yield from sorted((ROOT / "data" / "pages").glob("*.json"))


def walk(node, fn):
    if isinstance(node, dict):
        return {k: walk(v, fn) for k, v in node.items()}
    if isinstance(node, list):
        return [walk(v, fn) for v in node]
    if isinstance(node, str) and URL.match(node):
        return fn(node)
    return node


def local_name(url):
    # keep the year/month folders so names from different months never clash
    m = re.search(r"/uploads/(.+)$", url)
    rel = m.group(1) if m else url.rsplit("/", 1)[-1]
    return re.sub(r"[^A-Za-z0-9._/-]+", "-", rel).lstrip("/")


def main():
    dry = "--dry" in sys.argv
    done, failed = {}, []

    def fetch(url):
        if url in done:
            return done[url]
        rel = local_name(url)
        target = IMAGES / rel
        if dry:
            print("would fetch", url)
            return url
        if not target.exists():
            try:
                with urllib.request.urlopen(url, timeout=60) as r:
                    data = r.read()
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            except Exception as exc:  # report and keep the remote URL
                failed.append("{}  ({})".format(url, exc))
                done[url] = url
                return url
        done[url] = "images/" + rel
        return done[url]

    for f in files():
        data = json.loads(f.read_text(encoding="utf-8"))
        new = walk(data, fetch)
        if new != data and not dry:
            f.write_text(json.dumps(new, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ok = sum(1 for v in done.values() if v.startswith("images/"))
    print("{} image(s) now in content/media/lujo-noir/images/.".format(ok))
    if failed:
        print("{} could not be downloaded (left as links):\n  ".format(len(failed)) + "\n  ".join(failed))


if __name__ == "__main__":
    main()
