#!/usr/bin/env python3
"""Rebuild the index.md files of an OKF v0.2 bundle from concept frontmatter.

Usage:
    python3 okf-reindex.py [bundle_dir] [--check] [--verbose]

    --check    report what would change and exit 1 if anything is stale; write nothing
    --verbose  also list files that are already up to date

What it does
------------
* Walks EVERY directory in the bundle, however deeply nested, and regenerates
  that directory's index.md from what is inside it. A directory with no index
  gets one; a directory holding nothing worth listing is skipped.
* Each generated index lists, in this order and only where non-empty:
  its subdirectories, its concept files (from each file's frontmatter `title`,
  `type`, `status` and `description`), and its non-markdown files.
* Everything above the `okf-index:generated` marker is hand-written and is
  preserved exactly; everything below it is rewritten on every run. An index
  that predates the marker keeps whatever prose sits above its first list and
  gains the marker on the first run.
* An index that already presents its concepts as a table keeps the table; one
  that uses bullets keeps bullets. New indexes are written as tables.
* Refreshes the "Directories" list in the bundle-root index.md, keeping the
  hand-curated "Start here" section and everything else untouched. Directories
  already listed keep their existing label and blurb; new ones are appended
  with a placeholder blurb for you to edit. A directory counts as present when
  anything below it does, so a folder of folders is no longer dropped.
* Never touches log.md, the validators directory, or any non-.md file.

Files with no frontmatter, or with an empty `title`, are listed with their
filename as the label and flagged in the report so you can fix them.
"""
import os
import re
import sys
from urllib.parse import quote, unquote

try:
    import yaml
except ImportError:
    sys.exit("pip install pyyaml --break-system-packages")

RESERVED = {"index.md", "log.md"}
SKIP_DIRS = {".obsidian", ".git", "validators", "__pycache__"}
BULLET_RE = re.compile(r"^\s*[*-]\s+\[")
TABLE_ROW_RE = re.compile(r"^\s*\|")
ESCAPE_RE = re.compile(r"\\+u([0-9a-fA-F]{4})")
FENCE = "<!-- okf-index:generated — do not edit below this line -->"
FENCE_RE = re.compile(r"okf-index:generated")
SECTION_HEADINGS = ("## Subdirectories", "## Concepts & Documents", "## Files")
# The target may itself contain one level of parentheses -- a directory named
# "IYM(C)" is legal -- so match balanced pairs rather than stopping at the first
# ")". A plain [^)]+ truncated such a target and reported the directory missing.
ROOT_DIR_LINK_RE = re.compile(
    r"^\s*[*-]\s+\[(?P<label>[^\]]*)\]"
    r"\((?P<target>[^()]*(?:\([^()]*\)[^()]*)*)\)(?P<rest>.*)$")

args = [a for a in sys.argv[1:] if not a.startswith("--")]
flags = {a for a in sys.argv[1:] if a.startswith("--")}
CHECK = "--check" in flags
VERBOSE = "--verbose" in flags

BUNDLE = os.path.abspath(
    args[0] if args else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
)

changed, created, notes = [], [], []


def split_frontmatter(text):
    """Return (frontmatter_dict, body). Empty dict when there is no frontmatter."""
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    raw = text[4:end]
    try:
        fm = yaml.safe_load(raw) or {}
    except yaml.YAMLError:
        return {}, text[end + 4:]
    return (fm if isinstance(fm, dict) else {}), text[end + 4:]


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def clean(value):
    """Collapse a frontmatter string to one tidy line of index prose."""
    if value is None:
        return ""
    s = str(value).strip()
    # Some descriptions arrived carrying literal \uXXXX text rather than the real
    # character. Decode just those escapes -- decoding the whole string would
    # corrupt the non-ASCII characters (em dashes, curly quotes) already in it.
    s = ESCAPE_RE.sub(lambda m: chr(int(m.group(1), 16)), s)
    s = " ".join(s.split())
    # A description containing a pipe would break the table it is rendered into.
    return s.replace("|", "\\|")


def link(name):
    """Percent-encode a filename for use as a markdown link target."""
    return quote(name)


def first_heading_text(body):
    for line in body.splitlines():
        if line.startswith("#"):
            return line.lstrip("#").strip()
    return ""


def sort_key(entry):
    """Sort by filename, matching how the existing indexes are ordered."""
    return entry["filename"].lower()


def listdir(directory):
    try:
        return sorted(os.listdir(directory))
    except OSError as exc:
        notes.append(f"{relpath(directory)}: unreadable ({exc.strerror})")
        return []


def relpath(path):
    rel = os.path.relpath(path, BUNDLE).replace(os.sep, "/")
    return "." if rel == "." else rel


def subdirs(directory):
    """Child directories of `directory`, skipping the ones we never index."""
    out = []
    for name in listdir(directory):
        path = os.path.join(directory, name)
        if os.path.isdir(path) and name not in SKIP_DIRS and not name.startswith("."):
            out.append(name)
    return out


_collect_cache = {}


def collect(directory):
    """Return index entries for the concept files directly inside `directory`."""
    if directory in _collect_cache:
        return _collect_cache[directory]
    entries = []
    for filename in listdir(directory):
        path = os.path.join(directory, filename)
        if not os.path.isfile(path) or not filename.endswith(".md"):
            continue
        if filename in RESERVED:
            continue
        fm, body = split_frontmatter(read(path))
        rel = relpath(path)
        if not fm:
            # Not an OKF concept -- a raw source file dropped into the bundle.
            # okf-validate.py already reports these; leave them out of the index
            # rather than inventing a title for them.
            notes.append(f"{rel}: no frontmatter, NOT indexed (add frontmatter or move it out)")
            continue
        title = clean(fm.get("title"))
        description = clean(fm.get("description"))
        if not title:
            title = first_heading_text(body) or filename[:-3]
            notes.append(f"{rel}: no frontmatter title, used “{title}”")
        if not description:
            notes.append(f"{rel}: no frontmatter description")
        entries.append({
            "filename": filename,
            "title": title,
            "description": description,
            "type": clean(fm.get("type")),
            "status": clean(fm.get("status")),
        })
    entries.sort(key=sort_key)
    _collect_cache[directory] = entries
    return entries


def other_files(directory):
    """Non-markdown files sitting in `directory`, which the index links but never edits."""
    out = []
    for name in listdir(directory):
        path = os.path.join(directory, name)
        if os.path.isfile(path) and not name.endswith(".md") and not name.startswith("."):
            out.append(name)
    return out


_content_cache = {}


def has_content(directory):
    """True when this directory, or anything below it, has something to index."""
    if directory in _content_cache:
        return _content_cache[directory]
    _content_cache[directory] = False          # guard against symlink loops
    result = bool(collect(directory)) or bool(other_files(directory))
    if not result:
        result = any(has_content(os.path.join(directory, d)) for d in subdirs(directory))
    _content_cache[directory] = result
    return result


def render_subdirs(directory, names):
    lines = ["## Subdirectories", ""]
    for name in names:
        child = os.path.join(directory, name)
        n = len(collect(child))
        deeper = sum(1 for d in subdirs(child) if has_content(os.path.join(child, d)))
        bits = []
        if n:
            bits.append(f"{n} concept{'s' if n != 1 else ''}")
        if deeper:
            bits.append(f"{deeper} subfolder{'s' if deeper != 1 else ''}")
        suffix = f" - {', '.join(bits)}" if bits else ""
        # Link to the child's index.md, not the bare directory: a link ending in
        # "/" is a file-not-found in Obsidian and in most markdown previewers.
        lines.append(f"* [{name}/]({link(name)}/index.md){suffix}")
    return lines


def render_bullets(entries):
    lines = ["## Concepts & Documents", ""]
    for e in entries:
        suffix = f" - {e['description']}" if e["description"] else ""
        lines.append(f"* [{e['title']}]({link(e['filename'])}){suffix}")
    return lines


def render_empty():
    return ["## Concepts & Documents", "", "_No standalone concepts in this directory._"]


def render_table(entries):
    lines = ["## Concepts & Documents", "",
             "| Title | Type | Status | Description |",
             "| :--- | :--- | :--- | :--- |"]
    for e in entries:
        # An absent type or status renders as an empty cell; okf-validate.py is
        # where a missing required field is reported, not the index.
        t = f"`{e['type']}`" if e["type"] else ""
        st = f"`{e['status']}`" if e["status"] else ""
        lines.append(f"| [{e['title']}]({link(e['filename'])}) | {t} | "
                     f"{st} | {e['description']} |")
    return lines


def render_files(names):
    lines = ["## Files", ""]
    for name in names:
        lines.append(f"* [{name}]({link(name)})")
    return lines


def preamble_for(old, directory):
    """Everything above the generated marker, plus the marker itself."""
    lines = old.splitlines()
    fence_at = next((i for i, ln in enumerate(lines) if FENCE_RE.search(ln)), None)
    if fence_at is not None:
        head = lines[:fence_at]
        marker = lines[fence_at]
    else:
        # Pre-marker index: keep the prose above whatever list it already has.
        cut = next((i for i, ln in enumerate(lines)
                    if BULLET_RE.match(ln) or TABLE_ROW_RE.match(ln)
                    or ln.strip() in SECTION_HEADINGS), None)
        head = lines if cut is None else lines[:cut]
        marker = FENCE
    while head and not head[-1].strip():
        head.pop()
    if not head:
        title = os.path.basename(directory) or "Root"
        head = [f"# Index of {title}"]
    return head + ["", marker, ""]


def rebuild_subindex(directory):
    index_path = os.path.join(directory, "index.md")
    rel = relpath(index_path)
    entries = collect(directory)
    children = [d for d in subdirs(directory) if has_content(os.path.join(directory, d))]
    files = other_files(directory)
    if not (entries or children or files):
        return

    is_new = not os.path.exists(index_path)
    old = "" if is_new else read(index_path)
    # An index that already presents its concepts as a table keeps the table.
    table = bool(re.search(r"^\s*\|\s*\[", old, re.M)) or "| Title | Type |" in old or is_new

    body = []
    if children:
        body += render_subdirs(directory, children) + [""]
    if entries:
        body += (render_table(entries) if table else render_bullets(entries)) + [""]
    else:
        body += render_empty() + [""]
    if files:
        body += render_files(files) + [""]
    head = preamble_for(old, directory)
    new = "\n".join(head + body).rstrip("\n") + "\n"

    if new == old:
        if VERBOSE:
            print(f"  ok       {rel} ({len(entries)} entries)")
        return

    if is_new:
        created.append(rel)
        notes.append(f"{rel}: created (directory had no index)")
    else:
        changed.append(rel)
    old_generated = old.split(FENCE, 1)[1] if FENCE in old else old
    old_links = {unquote(l) for l in re.findall(r"\]\(([^)]+)\)", old_generated)}
    new_links = {e["filename"] for e in entries} | {d + "/" for d in children} | set(files)
    head_links = {unquote(l) for l in re.findall(r"\]\(([^)]+)\)", "\n".join(head))}
    kept = head_links & new_links
    if kept:
        notes.append(f"{rel}: {len(kept)} link(s) above the marker are now generated "
                     "below it too; consider trimming the hand-written list")
    added = sorted(new_links - old_links)
    # A link that still appears above the marker has not been lost, only moved.
    removed = sorted(l for l in old_links - new_links - head_links
                     if not l.startswith(("http", "/")))
    # A dropped link that points outside this directory was added by hand. Say so:
    # a generated index only lists what is beside it, and index.md links are
    # superseded by the Subdirectories section.
    outside = [l for l in removed if "/" in l.rstrip("/") and not l.endswith("index.md")]
    if outside:
        notes.append(f"{rel}: dropped {len(outside)} hand-added link(s) to other "
                     f"directories — move them above the marker to keep them: "
                     + ", ".join(outside[:3]) + (" …" if len(outside) > 3 else ""))
    detail = []
    if added:
        detail.append("+" + ", ".join(added[:4]) + (" …" if len(added) > 4 else ""))
    if removed:
        detail.append("-" + ", ".join(removed[:4]) + (" …" if len(removed) > 4 else ""))
    verb = "would create" if (CHECK and is_new) else "created" if is_new else \
           "stale" if CHECK else "wrote"
    print(f"  {verb:13} {rel} ({len(entries)} entries)"
          + (f"  {'; '.join(detail)}" if detail else "  descriptions updated"))
    if not CHECK:
        write(index_path, new)


def rebuild_root_directories():
    """Refresh the Directories list in the root index.md, preserving its prose."""
    index_path = os.path.join(BUNDLE, "index.md")
    if not os.path.exists(index_path):
        notes.append("index.md: no bundle-root index, skipped directory list")
        return

    old = read(index_path)
    lines = old.splitlines()
    start = next((i for i, ln in enumerate(lines)
                  if ln.startswith("#") and ln.lstrip("#").strip().lower() == "directories"), None)
    if start is None:
        notes.append("index.md: no “Directories” heading, left untouched")
        return

    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("#")), len(lines))

    # Remember the label and blurb already written for each directory.
    existing = {}
    order = []
    for ln in lines[start + 1:end]:
        m = ROOT_DIR_LINK_RE.match(ln)
        if not m:
            continue
        # Decode %20 and friends so an encoded target still matches the real
        # directory name on disk.
        target = unquote(m.group("target")).rstrip("/")
        # Targets are written as "Dir/index.md"; older ones as a bare "Dir/".
        if target.endswith("/index.md"):
            target = target[: -len("/index.md")]
        target = target.split("/")[-1]
        existing[target] = ln.rstrip()
        order.append(target)

    # A directory counts when anything below it does, not only its own files --
    # a folder of folders such as Research/ is a section of the bundle too.
    dirs = sorted(d for d in subdirs(BUNDLE)
                  if has_content(os.path.join(BUNDLE, d)))
    present = [d for d in order if d in dirs] + [d for d in dirs if d not in order]

    block = []
    for d in present:
        if d in existing:
            block.append(existing[d])
        else:
            label = d.replace("-", " ").replace("_", " ").title()
            count = len(collect(os.path.join(BUNDLE, d)))
            block.append(f"* [{label}]({link(d)}/index.md) - {count} entries (describe this directory)")
            notes.append(f"index.md: added directory “{d}”, edit its blurb")
    for d in order:
        if d not in dirs:
            notes.append(f"index.md: dropped missing directory “{d}”")

    new_lines = lines[:start + 1] + [""] + block + ([""] if end < len(lines) else [])
    new_lines += lines[end:]
    new = "\n".join(new_lines).rstrip("\n") + "\n"

    if new == old:
        if VERBOSE:
            print(f"  ok       index.md ({len(present)} directories)")
        return
    changed.append("index.md")
    print(f"  {'stale' if CHECK else 'wrote':13} index.md ({len(present)} directories)")
    if not CHECK:
        write(index_path, new)


def walk_dirs(root):
    """Every directory under `root`, deepest last, skipping the ones we never index."""
    for dirpath, dirnames, _ in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames
                             if d not in SKIP_DIRS and not d.startswith("."))
        if os.path.abspath(dirpath) != os.path.abspath(root):
            yield dirpath


def main():
    if not os.path.isdir(BUNDLE):
        sys.exit(f"not a directory: {BUNDLE}")
    print(f"{'Checking' if CHECK else 'Reindexing'}: {BUNDLE}\n")

    for directory in walk_dirs(BUNDLE):
        rebuild_subindex(directory)
    rebuild_root_directories()

    if notes:
        print("\nNotes:")
        for n in notes:
            print(f"  - {n}")

    print()
    total = changed + created
    if not total:
        print("Every index is up to date.")
        return 0
    summary = f"{len(changed)} rewritten, {len(created)} created"
    if CHECK:
        print(f"{len(total)} index file(s) are stale ({summary}). "
              "Run without --check to write them.")
        return 1
    print(f"Rewrote {len(changed)} and created {len(created)} index file(s). "
          "Consider adding a line to log.md.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
