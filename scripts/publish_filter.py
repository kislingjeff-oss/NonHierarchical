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
SKIP_PATHS = {"AI generated/Notes", "AI generated/Meetings", "log.md",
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
              "Clippings/survival-gardens-toolkit.md"}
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
                if ext == ".md":
                    text = clean_markdown(text)
                elif PRIVATE.search(text):
                    text = "".join(l for l in text.splitlines(keepends=True) if not PRIVATE.search(l))
                with open(target, "w", encoding="utf-8", newline="\n") as f:
                    f.write(text)
            else:
                shutil.copyfile(path, target)
            kept += 1
    print(f"publish_filter: kept {kept} files, skipped {skipped}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
