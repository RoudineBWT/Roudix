# Build step of noctalia.nix: the GTK-free top of each page (everything above its
# first widget code) becomes an importable core, so the logic has one source.
import re, sys
from pathlib import Path

PAGES = {"kernel": "# ── Styling", "scheduler": "class SchedulerPage", "hwsync": "class HwSyncPage"}
src, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
for page, marker in PAGES.items():
    text = (src / f"{page}.py").read_text(encoding="utf-8")
    head, found, _ = text.partition("\n" + marker)
    if not found:
        sys.exit(f"extract_core: marker {marker!r} not found in {page}.py")
    head = re.sub(r"(?m)^(import gi\b|gi\.require_version|from gi\.repository).*\n", "", head)
    (out / f"hw_{page}_core.py").write_text(head + "\n", encoding="utf-8")
