#!/usr/bin/env python3
"""Maintainer tool: pulls the option descriptions of Umbriel's official docs into
pkgs/roudix-config/umbriel-option-docs.json, which roudix-config shows under each option of "All options".

  python3 scripts/sync-umbriel-docs.py                 # needs `umbriel` on PATH and network access
  python3 scripts/sync-umbriel-docs.py --schema s.json # schema saved with `umbriel config schema --json`
  python3 scripts/sync-umbriel-docs.py --pages-dir d/  # read the .mdx pages from a local folder

`umbriel config schema --json` lists the real keys but has no prose. The docs
(github.com/noctalia-dev/noctalia-docs, src/content/docs/umbriel/*.mdx) have a table per section.
A description is attached to an option only when "<section>.<key>" exists in the schema, so a table
that is misread can't put text on the wrong option. Re-run after each Umbriel update and commit
the JSON; options it doesn't cover keep an automatic "kind of value, range, default" line.
Check the docs' licence before committing their text to your repository.
"""
import argparse
import datetime
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

RAW = "https://raw.githubusercontent.com/noctalia-dev/noctalia-docs/main/src/content/docs/umbriel/{}.mdx"
SITE = "https://docs.noctalia.dev/umbriel/{}/"
PAGES = ["configuration", "appearance", "title-bars", "animation", "effects", "layout", "layout-scrolling",
         "layout-dwindle", "layout-master", "layout-stacking", "window-states", "tab-groups", "workspaces",
         "workspaces-setups", "workspaces-switching", "workspaces-moving", "workspaces-configuration",
         "scratchpads", "workspaces-overview", "spread-overview", "outputs", "display-features", "input",
         "pointer-and-focus", "keybinds", "streaming", "layer-rules", "xwayland"]
KEY_COLS = ("key", "option", "name", "setting", "field")
DESC_COLS = ("description", "effect", "meaning", "what it does", "notes")
MAX_LEN = 240


def slugify(heading: str) -> str:
    s = re.sub(r"[^\w\s-]", "", heading.strip().lower())
    return re.sub(r"\s+", "-", s)


def clean(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)      # [label](url) -> label
    text = re.sub(r"<[^>]+>", " ", text).replace("`", "").replace("\\|", "|")
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > MAX_LEN:
        cut = text[:MAX_LEN]
        end = max(cut.rfind(". "), cut.rfind("; "))
        text = cut[:end + 1] if end > 60 else cut.rsplit(" ", 1)[0] + "…"
    return text


def split_row(line: str) -> list[str]:
    line = line.strip().replace("\\|", "\0")
    return [c.replace("\0", "\\|").strip() for c in line.strip("|").split("|")]


def parse_page(text: str, slug: str):
    """Yield (candidate section headers, key, description, url) for each table row."""
    lines = text.splitlines()
    headers: list[str] = []
    heading, in_code, lang, i = "", False, "", 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            in_code, lang = (not in_code), (line[3:].strip() if not in_code else lang)
            i += 1
            continue
        if in_code:
            if lang.startswith("toml"):
                m = re.match(r"^\s*\[\[?\s*([^\]\s]+)\s*\]\]?\s*(#.*)?$", line)
                if m:
                    headers.append(m.group(1).replace('"', ""))
            i += 1
            continue
        if re.match(r"^#{2,4} ", line):
            heading = line.lstrip("#").strip()
        if line.startswith("|"):
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append(lines[i])
                i += 1
            cols = [c.strip("` ").lower() for c in split_row(block[0])]
            k = next((n for n, c in enumerate(cols) if c in KEY_COLS), None)
            d = next((n for n, c in enumerate(cols) if c in DESC_COLS), None)
            if k is None or d is None:
                continue
            anchor = "#" + slugify(heading) if heading else ""
            for row in block[2:]:
                cells = split_row(row)
                if len(cells) <= max(k, d):
                    continue
                key = cells[k].strip("` ")
                desc = clean(cells[d])
                if desc and re.fullmatch(r"[A-Za-z0-9_.\-]+", key):
                    yield list(reversed(headers[-10:])), key, desc, SITE.format(slug) + anchor
            continue
        i += 1


def load_schema(arg: str | None) -> dict:
    if arg:
        raw = json.loads(Path(arg).read_text(encoding="utf-8"))
    else:
        raw = json.loads(subprocess.run(["umbriel", "config", "schema", "--json"], capture_output=True,
                                        text=True, check=True).stdout)
    return raw


def page_text(slug: str, pages_dir: str | None) -> str | None:
    if pages_dir:
        p = Path(pages_dir) / f"{slug}.mdx"
        return p.read_text(encoding="utf-8") if p.exists() else None
    try:
        with urllib.request.urlopen(RAW.format(slug), timeout=20) as r:
            return r.read().decode("utf-8")
    except urllib.error.URLError as e:
        print(f"  skipped {slug}: {e}", file=sys.stderr)
        return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--schema")
    ap.add_argument("--pages-dir")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "pkgs/roudix-config/umbriel-option-docs.json"))
    a = ap.parse_args()

    schema = load_schema(a.schema)
    paths = {o["path"] for o in schema.get("options", []) if isinstance(o, dict) and "path" in o}
    found: dict = {}
    for slug in PAGES:
        text = page_text(slug, a.pages_dir)
        if text is None:
            continue
        for sections, key, desc, url in parse_page(text, slug):
            for sec in sections + [""]:
                cand = f"{sec}.{key}" if sec else key
                if cand in paths:
                    found.setdefault(cand, {"d": desc, "u": url})
                    break
    scalars = [p for p in paths if "[" not in p and "<" not in p]
    out = {"generated": datetime.date.today().isoformat(), "umbriel_version": schema.get("version"),
           "options": dict(sorted(found.items()))}
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(found)} of {len(scalars)} schema options documented → {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
