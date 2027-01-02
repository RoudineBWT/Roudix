# Build step of noctalia.nix: the GTK-free parts of roudix-switcher.py (data,
# local.nix reading/writing, scans) become roudix_switcher_core.py, so both
# versions share one source.
import re, sys
from pathlib import Path

# (start marker or None for the top of the file, end marker)
BLOCKS = [
    (None, "# id (as used in EDITORS"),
    ("# id (as used in EDITORS", "_ROUDIX_THEME_UNSET = object()"),   # APP_ICON_THEME_NAMES
    ("# ── ASCII logo thumbnails", "_ascii_preview_css_loaded = False"),
    ("# roudix.iconTheme id -> the on-disk variant", "class _RowTitle"),
    ("# ── Noctalia: screen", "class RadiusRow"),
]


def extract(source: str) -> str:
    parts = []
    for start, end in BLOCKS:
        begin = 0 if start is None else source.find("\n" + start)
        stop = source.find("\n" + end, max(begin, 0))
        if begin < 0 or stop < 0:
            sys.exit(f"extract_core: marker not found ({start!r} .. {end!r})")
        parts.append(source[begin:stop])
    return re.sub(r"(?m)^(import gi\b|gi\.require_version|from gi\.repository).*\n", "", "\n".join(parts)) + "\n"


if __name__ == "__main__":
    Path(sys.argv[2]).write_text(extract(Path(sys.argv[1]).read_text(encoding="utf-8")), encoding="utf-8")
