#!/usr/bin/env python3
"""Build index.html (the clay interface) from bundle/.

Usage: python3 scripts/build_site.py            (run from the repository root)

Reads every markdown file in bundle/, puts the records into site/template.html,
inlines vendor/marked.min.js and the clay picture site/hero.jpg, so index.html
is one standalone file (fonts load from Google Fonts and jsDelivr, with fallbacks). The same file works on GitHub Pages and as a claude.ai page.
"""
import base64
import datetime
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUNDLE = os.path.join(ROOT, "bundle")

# folder (relative to bundle/) -> section key
SECTIONS = [
    ("AI generated/Proposal", "proposal"),
    ("AI generated/Covenant", "covenant"),
    ("AI generated/Meetings", "meetings"),
    ("AI generated/Practices", "practices"),
    ("AI generated/Concepts", "concepts"),
    ("AI generated/Notes", "notes"),
    ("Clippings", "clippings"),
    ("Hierarchy", "reading"),
]


def section_for(rel):
    for folder, key in SECTIONS:
        if rel == folder or rel.startswith(folder + "/"):
            return key
    return "about"


def parse_scalar(v):
    v = v.strip()
    if v.startswith("[") and v.endswith("]"):
        return [x.strip().strip("\"'") for x in v[1:-1].split(",") if x.strip()]
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    return v


def split_front_matter(text):
    if not text.startswith("---"):
        return {}, text
    lines = text.splitlines()
    for k in range(1, len(lines)):
        if lines[k].strip() == "---":
            meta = {}
            for line in lines[1:k]:
                m = re.match(r"^([A-Za-z_]+):\s*(.*)$", line)
                if m and m.group(2).strip():
                    meta[m.group(1)] = parse_scalar(m.group(2))
            return meta, "\n".join(lines[k + 1:]).lstrip("\n")
    return {}, text


def first_heading(body):
    m = re.search(r"^#\s+(.+)$", body, re.M)
    return m.group(1).strip() if m else None


def main():
    records, files = [], []
    for root, dirs, names in os.walk(BUNDLE):
        dirs.sort()
        for name in sorted(names):
            path = os.path.join(root, name)
            rel = os.path.relpath(path, BUNDLE).replace(os.sep, "/")
            folder = os.path.dirname(rel)
            sec = section_for(folder)
            if sec == "about":  # bundle index, tools: not for the public page
                continue
            if not name.endswith(".md"):
                if name.endswith((".html", ".pdf", ".docx")):
                    files.append({"path": rel, "name": name, "section": sec})
                continue
            if name == "index.md" and rel != "index.md":
                continue
            with open(path, encoding="utf-8") as f:
                text = f.read()
            meta, body = split_front_matter(text)
            slug = name[:-3]
            title = meta.get("title") or first_heading(body) or slug.replace("-", " ").capitalize()
            if rel == "index.md":
                title, slug = "About this bundle", "bundle-index"
            if rel == "log.md":
                title, slug = "What changed, day by day", "bundle-log"
            tags = meta.get("tags") or []
            if isinstance(tags, str):
                tags = [tags]
            records.append({
                "slug": slug,
                "section": sec,
                "title": title,
                "description": meta.get("description", ""),
                "date": str(meta.get("date", "")),
                "tags": tags,
                "body": body,
            })
    titles = {r["title"].lower() for r in records}
    norm = lambda n: os.path.splitext(n)[0].replace("-", " ").lower()
    files = [f for f in files if norm(f["name"]) not in titles]
    order = {k: i for i, (_, k) in enumerate(SECTIONS)}
    order["about"] = len(order)
    records.sort(key=lambda r: (order[r["section"]], r["slug"]))
    data = {
        "built": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d"),
        "records": records,
        "files": files,
    }
    with open(os.path.join(ROOT, "site", "template.html"), encoding="utf-8") as f:
        html = f.read()
    with open(os.path.join(ROOT, "site", "hero.jpg"), "rb") as f:
        hero = "data:image/jpeg;base64," + base64.b64encode(f.read()).decode("ascii")
    with open(os.path.join(ROOT, "vendor", "marked.min.js"), encoding="utf-8") as f:
        marked = f.read()
    ways = {}
    wdir = os.path.join(ROOT, "site", "ways")
    if os.path.isdir(wdir):
        for n in sorted(os.listdir(wdir)):
            k, ext = os.path.splitext(n)
            if ext.lower() in (".jpg", ".jpeg"):
                with open(os.path.join(wdir, n), "rb") as f:
                    ways[k] = "data:image/jpeg;base64," + base64.b64encode(f.read()).decode("ascii")
    data["ways"] = ways
    mdir = os.path.join(ROOT, "media")
    if os.path.isdir(mdir):
        for n in sorted(os.listdir(mdir)):
            if not n.startswith(".") and os.path.isfile(os.path.join(mdir, n)):
                data["files"].append({"path": n, "name": n, "section": "media", "dir": "media"})
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = html.replace("/*@@BUNDLE_DATA@@*/null", payload)
    html = html.replace("/*@@HERO_IMG@@*/", hero)
    html = html.replace("/*@@MARKED_JS@@*/", marked.replace("</script", "<\\/script"))
    with open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8", newline="\n") as f:
        f.write(html)
    print(f"build_site: {len(records)} records, {len(files)} linked files, {len(html)//1024} KB")


if __name__ == "__main__":
    main()
