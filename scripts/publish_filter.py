#!/usr/bin/env python3
"""Copy the OKF bundle into the public repository, without private material.

Usage: python3 scripts/publish_filter.py STAGING_DIR BUNDLE_DIR

STAGING_DIR is a full copy of OKF-non-hierarchical (from Google Drive).
BUNDLE_DIR is the repository's bundle/ folder. It is replaced.

Rules (Jeff, 2026-12-12):
  * Do not publish anything that names the earlier accompaniment program.
    Drop the files in SKIP_FILES. Drop any line, front-matter source entry,
    or log section that matches PRIVATE.
  * Do not publish the Obsidian settings or very large files.
  * Do not publish the committee's own business (Jeff, 2026-12-12): the draft
    notes, the first-meeting plan and the change log. Drop index lines that
    link to them, and lines in COMMITTEE. Remove the phrases in STRIP.
  * Do not publish the old proposal PDF (it cannot be filtered) or links to
    Jeff's private Claude Docs (claude.ai/artifact).
  * Hold back the NewCO drafts and records and the second draft of the
    proposal until Jeff reviews them (2026-12-18, 2026-12-19). Records tagged
    `newco-source` are held back in any folder, because records move out of
    Clippings/ into topic folders. Full-text web clips (tag `clippings`) are
    held back too: the site links to other people's works, it does not copy them. Folders left with only an index.md are
    dropped. In every index.md, drop lines that link to a file or folder that
    was not published, and lines in HELD.
  * Never publish the Correspondence/ folder (2026-12-20): it holds records of
    private emails. Records tagged `held-for-review` are held back in any
    folder until Jeff removes the tag (he publishes drafts himself).
"""
import os
import re
import shutil
import sys

PRIVATE = re.compile(r"qscm|social change ministry|north meadow|claude\.ai/artifact", re.I)
COMMITTEE = re.compile(r"share the questions with the planning committee", re.I)
STRIP = [re.compile(r"A draft for the planning committee to rewrite or set aside\.\s*", re.I)]
SKIP_FILES = {"lessons-from-qscm.md"}
SKIP_DIRS = {".obsidian", ".git", ".trash"}
SKIP_PATHS = {"Correspondence", "AI generated/Notes", "AI generated/Meetings", "log.md", "Merge GitHub.md",
              "Hierarchy/Unlearning hierarchy among ourselves.pdf",
              "AI generated/NewCO/what-changed-and-why.md",
              # NewCO drafts and records: held back until Jeff reviews them.
              "AI generated/NewCO", "My writing",
              # Second draft of the proposal: held back until Jeff reviews it.
              "AI generated/Proposal/unlearning-hierarchy-among-ourselves-v2.md",
              "Clippings/burn-it-down-mayorga.md",
              "Clippings/bym-quaker-peace-testimony.md",
              "Clippings/ccw-guide-for-military-cos.md",
              "Clippings/dmma-points-of-unity-zine.md",
              "Clippings/dmma-points-of-unity.md",
              "Clippings/dmma-zine-volume-1.md",
              "Clippings/iowa-yearly-meeting-brief-history.md",
              "Clippings/mutual-aid-study-guide-radical-in-progress.md",
              "Clippings/spade-mutual-aid-teaching-guide.md",
              "Clippings/survival-gardens-toolkit.md",
              # Full texts of other people's works (2026-12-20): the site links
              # to them, it does not copy them. These files carry no clippings tag.
              "Hierarchy/full-text",
              # Research map (2026-12-20): its .md is tagged held-for-review and
              # its pictures describe the private Correspondence records.
              "AI generated/Research"}
HELD = re.compile(r"NewCO|My writing|My%20writing|-v2\b", re.I)
# newco-source records, and full-text web clips (tag "clippings", from the
# Obsidian web clipper): only links to other people's works are published.
HELD_TAG = re.compile(r"^tags:.*\b(?:newco-source|held-for-review)\b|^\s*-\s*\"?clippings\"?\s*$", re.M)
MD_LINK = re.compile(r"\]\(([^)\s]+)\)")
SKIP_LINK = re.compile(r"\]\((?:\.\./)*(?:Notes|Meetings)/")
MAX_BYTES = 20 * 1024 * 1024
TEXT_EXT = {".md", ".html", ".txt", ".py", ".json", ".yml", ".yaml"}


def clean_front_matter(lines):
    """Drop list entries in front matter (sources:, related:) that match PRIVATE."""
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^(\s*)- ", line)
        if m:
            indent = len(m.group(1))
            j = i + 1
            while j < len(lines):
                nxt = lines[j]
                n_ind = len(nxt) - len(nxt.lstrip(" "))
                if re.match(r"^\s*- ", nxt) and n_ind <= indent:
                    break
                if nxt.strip() and n_ind <= indent:
                    break
                j += 1
            block = lines[i:j]
            if not PRIVATE.search("".join(block)):
                out.extend(block)
            i = j
            continue
        if not PRIVATE.search(line):
            out.append(line)
        i += 1
    return out


def clean_markdown(text):
    lines = text.splitlines(keepends=True)
    fm, body = [], lines
    if lines and lines[0].strip() == "---":
        for k in range(1, len(lines)):
            if lines[k].strip() == "---":
                fm = [lines[0]] + clean_front_matter(lines[1:k]) + [lines[k]]
                body = lines[k + 1:]
                break
    out, drop_level = [], None
    for line in body:
        h = re.match(r"^(#{1,6})\s", line)
        if h:
            level = len(h.group(1))
            if drop_level is not None and level <= drop_level:
                drop_level = None
            if drop_level is None and PRIVATE.search(line):
                drop_level = level
                continue
        if drop_level is not None:
            continue
        if PRIVATE.search(line) or SKIP_LINK.search(line) or COMMITTEE.search(line):
            continue
        for rx in STRIP:
            line = rx.sub("", line)
        out.append(line)
    return "".join(fm + out)


def main(src, dest):
    if os.path.isdir(dest):
        shutil.rmtree(dest)
    kept = skipped = 0
    for root, dirs, files in os.walk(src):
        rel = os.path.relpath(root, src)
        relp = "" if rel == "." else rel.replace(os.sep, "/") + "/"
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and relp + d not in SKIP_PATHS)
        for name in sorted(files):
            path = os.path.join(root, name)
            if name in SKIP_FILES or relp + name in SKIP_PATHS or os.path.getsize(path) > MAX_BYTES:
                skipped += 1
                continue
            target = os.path.normpath(os.path.join(dest, rel, name))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            ext = os.path.splitext(name)[1].lower()
            if ext in TEXT_EXT:
                with open(path, encoding="utf-8", errors="replace") as f:
                    text = f.read()
                if ext == ".md" and HELD_TAG.search(text.split("\n---", 1)[0]):
                    skipped += 1
                    continue
                if ext == ".md":
                    text = clean_markdown(text)
                elif PRIVATE.search(text):
                    text = "".join(l for l in text.splitlines(keepends=True) if not PRIVATE.search(l))
                with open(target, "w", encoding="utf-8", newline="\n") as f:
                    f.write(text)
            else:
                shutil.copyfile(path, target)
            kept += 1
    dropped = drop_empty_dirs(dest)
    clean_indexes(dest)
    print(f"publish_filter: kept {kept} files, skipped {skipped}, dropped {dropped} empty folders")


def drop_empty_dirs(dest):
    """Remove folders (below the root) that hold nothing but an index.md."""
    dropped = 0
    for root, dirs, files in os.walk(dest, topdown=False):
        if os.path.abspath(root) == os.path.abspath(dest):
            continue
        if not os.listdir(root) or (os.listdir(root) == ["index.md"]):
            shutil.rmtree(root)
            dropped += 1
    return dropped


def link_ok(index_dir, href):
    from urllib.parse import unquote
    if re.match(r"^[a-z]+:|^#", href, re.I):
        return True
    target = os.path.normpath(os.path.join(index_dir, unquote(href.split("#")[0])))
    return os.path.exists(target)


def clean_indexes(dest):
    """In each index.md, drop lines in HELD and lines that link to held material."""
    for root, _, files in os.walk(dest):
        if "index.md" not in files:
            continue
        path = os.path.join(root, "index.md")
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines(keepends=True)
        out = [l for l in lines
               if not HELD.search(l) and all(link_ok(root, h) for h in MD_LINK.findall(l))]
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write("".join(out))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
