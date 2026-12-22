#!/usr/bin/env python3
"""Make the r/<id>.html link-preview pages for every entry (same as the site's Publish button).

Runs after each sync so films and albums added automatically get a picture when shared,
without waiting for the next Publish. Uses only the standard library.
"""
import json
import os
import re
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = "https://lucianoslog.com/"
ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
SPOIL_RE = re.compile(r"^\s*\**this review may contain spoilers\.?\**\s*", re.I)


def lb_art():
    """The Letterboxd posters built into the site (art id -> image link)."""
    try:
        page = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
        base = re.search(r'var LB_BASE = "([^"]+)"', page).group(1)
        rows = json.loads(re.search(r"var LB_POSTERS = (\[.*?\]);\n", page, re.S).group(1))
        return {r[0]: base + r[3] for r in rows}
    except Exception:
        return {}


def local_copy(url, entry_id):
    """Save an outside poster into art/ so Twitter and Discord load it from lucianoslog.com.
    Returns the art file name, or "" if it can't be downloaded."""
    name = "share-" + entry_id + ".jpg"
    path = os.path.join(ROOT, "art", name)
    if os.path.exists(path):
        return name
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (lucianoslog.com share previews)"})
        data = urllib.request.urlopen(req, timeout=20).read()
        if data[:3] != b"\xff\xd8\xff" and data[:4] != b"\x89PNG":
            return ""
        open(path, "wb").write(data)
        return name
    except Exception as exc:
        print("  couldn't save poster:", url[:80], exc)
        return ""


def stars(x):
    r = float(x.get("rating") or 0)
    if r > 0:
        return "★" * int(r) + ("½" if r % 1 else "")
    return "0 stars" if x.get("zero") else ""


def page_for(x, lbmap):
    e = lambda t: str(t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\"", "&quot;")
    title = (x.get("title") or "Untitled") + (" — " + x["creator"] if x.get("creator") else "")
    review = SPOIL_RE.sub("", x.get("review") or "")
    spoilers = x.get("spoilers") or review != (x.get("review") or "")
    rev = re.sub(r"\*\*|__|\*", "", review)
    rev = re.sub(r"\s+", " ", rev).strip()
    if len(rev) > 180:
        rev = re.sub(r"\s+\S*$", "", rev[:177]) + "…"
    if spoilers and rev:
        rev = "This review may contain spoilers."
    if not rev:
        rev = ("Watched" if x.get("medium") == "film" else "Heard") + " and logged on luciano's log."
    desc = " · ".join(p for p in [stars(x), rev] if p)
    art = x.get("art") or ""
    if art and os.path.exists(os.path.join(ROOT, "art", art + ".jpg")):
        img = BASE + "art/" + art + ".jpg"
    else:
        outside = (art and lbmap.get(art)) or x.get("cover") or ""
        saved = local_copy(outside, x["id"]) if outside else ""
        img = BASE + "art/" + saved if saved else (outside or BASE + "og.png")
    target = "../?r=" + x["id"]
    url = BASE + "r/" + x["id"]
    return (
        '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">\n'
        f"<title>{e(title)} · luciano's log</title>\n"
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f'<meta name="description" content="{e(desc)}">\n'
        "<meta property=\"og:site_name\" content=\"luciano's log\">\n<meta property=\"og:type\" content=\"article\">\n"
        f'<meta property="og:title" content="{e(title)}">\n<meta property="og:description" content="{e(desc)}">\n'
        f'<meta property="og:url" content="{e(url)}">\n'
        f'<meta property="og:image" content="{e(img)}">\n<meta name="twitter:card" content="summary_large_image">\n'
        f'<meta name="twitter:image" content="{e(img)}">\n'
        f'<meta name="twitter:title" content="{e(title)}">\n<meta name="twitter:description" content="{e(desc)}">\n'
        f'<link rel="canonical" href="{e(url)}">\n<meta http-equiv="refresh" content="0; url={e(target)}">\n'
        f"<script>location.replace({json.dumps(target)});</script>\n"
        f'</head><body><p><a href="{e(target)}">{e(title)}</a></p></body></html>\n'
    )


def main():
    data = json.load(open(os.path.join(ROOT, "entries.json"), encoding="utf-8"))
    lbmap = lb_art()
    out_dir = os.path.join(ROOT, "r")
    os.makedirs(out_dir, exist_ok=True)
    made = 0
    for x in data.get("entries", []):
        if not ID_RE.match(str(x.get("id", ""))):
            continue
        path = os.path.join(out_dir, x["id"] + ".html")
        new = page_for(x, lbmap)
        old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
        if old != new:
            open(path, "w", encoding="utf-8").write(new)
            made += 1
    print(f"Share pages updated: {made}")


if __name__ == "__main__":
    main()
