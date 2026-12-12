#!/usr/bin/env python3
"""Deterministic conformance check for an OKF v0.2 bundle.

Usage:  python3 okf-validate.py [bundle_dir]

Checks the three normative conformance rules from SPEC.md section 11, plus
advisory checks (link targets, resource paths, trust tiers). Advisory findings
never fail the run: the spec requires consumers to tolerate broken links,
missing optional fields, and unknown types.
"""
import os, re, sys, glob
from urllib.parse import unquote

try:
    import yaml
except ImportError:
    sys.exit("pip install pyyaml --break-system-packages")

RESERVED = {"index.md", "log.md"}
BUNDLE = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else
                         os.path.join(os.path.dirname(__file__), "..", ".."))

errors, warnings, stats = [], [], {"concepts": 0, "types": {}, "tiers": {}}


def split_fm(text):
    if not text.startswith("---\n"):
        return None, text
    end = text.find("\n---", 3)
    if end == -1:
        return None, text
    return text[4:end], text[end + 4:]


def trust_tier(fm):
    v = fm.get("verified")
    if not v:
        return "unverified"
    if isinstance(v, dict):
        v = [v]
    return "human-reviewed" if any(
        str(e.get("by", "")).startswith("human:") for e in v) else "machine-confirmed"


all_md = [p for p in glob.glob(os.path.join(BUNDLE, "**", "*.md"), recursive=True)]
concept_ids = {os.path.relpath(p, BUNDLE).replace(os.sep, "/") for p in all_md}

for path in sorted(all_md):
    rel = os.path.relpath(path, BUNDLE).replace(os.sep, "/")
    name = os.path.basename(path)
    text = open(path, encoding="utf-8").read()
    raw, body = split_fm(text)

    # --- rule 3: reserved filenames ---
    if name in RESERVED:
        if name == "index.md":
            if raw is not None:
                if rel != "index.md":
                    errors.append(f"{rel}: only the bundle-root index.md may carry frontmatter (SPEC 8)")
                else:
                    keys = set((yaml.safe_load(raw) or {}).keys())
                    if keys - {"okf_version"}:
                        errors.append(f"{rel}: root index.md frontmatter may contain only okf_version, found {sorted(keys)}")
            if not re.search(r"^# .+", body or text, re.M):
                errors.append(f"{rel}: index.md needs at least one section heading (SPEC 8)")
        else:  # log.md
            if raw is not None:
                errors.append(f"{rel}: log.md must not carry frontmatter (SPEC 9)")
            dates = re.findall(r"^## (.+)$", text, re.M)
            bad = [d for d in dates if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d.strip())]
            if bad:
                errors.append(f"{rel}: log date headings must be ISO 8601 YYYY-MM-DD, found {bad}")
        continue

    # --- rule 1: parseable frontmatter ---
    if raw is None:
        errors.append(f"{rel}: no parseable YAML frontmatter block (SPEC 11.1)")
        continue
    try:
        fm = yaml.safe_load(raw) or {}
    except yaml.YAMLError as e:
        errors.append(f"{rel}: frontmatter does not parse as YAML - {e}")
        continue
    if not isinstance(fm, dict):
        errors.append(f"{rel}: frontmatter is not a mapping")
        continue

    # --- rule 2: non-empty type ---
    t = fm.get("type")
    if not t or not str(t).strip():
        errors.append(f"{rel}: missing or empty required field 'type' (SPEC 11.2)")
        continue

    stats["concepts"] += 1
    stats["types"][t] = stats["types"].get(t, 0) + 1
    tier = trust_tier(fm)
    stats["tiers"][tier] = stats["tiers"].get(tier, 0) + 1

    # --- advisory: recommended fields ---
    for f in ("title", "description"):
        if not fm.get(f):
            warnings.append(f"{rel}: no {f} (recommended, SPEC 4.1)")

    # --- advisory: generated.by actor convention ---
    g = fm.get("generated")
    if isinstance(g, dict):
        by = str(g.get("by", ""))
        if not (by.startswith("human:") or by.startswith("process:") or "/" in by):
            warnings.append(f"{rel}: generated.by '{by}' does not follow the actor convention (SPEC 7)")
    elif g is not None:
        warnings.append(f"{rel}: generated should be a mapping with by/at")

    # --- advisory: resource path resolves ---
    for field, val in (("resource", fm.get("resource")),):
        if val and not str(val).startswith(("http://", "https://")):
            base = BUNDLE if str(val).startswith("/") else os.path.dirname(path)
            target = os.path.normpath(os.path.join(base, str(val).lstrip("/")))
            if not os.path.exists(target):
                warnings.append(f"{rel}: {field} path does not resolve -> {val}")

    # --- advisory: bundle-relative links resolve ---
    # Fenced code blocks and inline code spans are not markdown; a regex or an
    # f-string inside them is not a link. Strip them before scanning, or every
    # documented script reports phantom broken links like "{link}" and "?=\s|$".
    scan = re.sub(r"^[ \t]*(```|~~~).*?^[ \t]*\1[ \t]*$", "", body, flags=re.S | re.M)
    scan = re.sub(r"`[^`\n]*`", "", scan)
    for label, href in re.findall(r"\[([^\]]*)\]\(([^)\s]+)\)", scan):
        if href.startswith(("http://", "https://", "#", "mailto:")):
            continue
        href = unquote(href.split("#")[0])
        if not href:
            continue
        if href.startswith("/"):
            tgt = href.lstrip("/")
        else:
            tgt = os.path.normpath(os.path.join(os.path.dirname(rel), href)).replace(os.sep, "/")
        if tgt.endswith("/"):
            if not os.path.isdir(os.path.join(BUNDLE, tgt)):
                warnings.append(f"{rel}: link target directory missing -> {href}")
        elif tgt not in concept_ids and not os.path.exists(os.path.join(BUNDLE, tgt)):
            warnings.append(f"{rel}: link target missing -> {href}")

print(f"OKF v0.2 conformance check: {BUNDLE}")
print(f"  concept documents: {stats['concepts']}")
print("  types: " + ", ".join(f"{k} ({v})" for k, v in sorted(stats["types"].items())))
print("  trust tiers: " + ", ".join(f"{k} ({v})" for k, v in sorted(stats["tiers"].items())))
print()
if warnings:
    print(f"advisory ({len(warnings)}) - non-blocking under SPEC 11:")
    for w in warnings:
        print("  -", w)
    print()
if errors:
    print(f"NOT CONFORMANT - {len(errors)} error(s):")
    for e in errors:
        print("  -", e)
    sys.exit(1)
print("CONFORMANT with OKF v0.2 (SPEC section 11).")
