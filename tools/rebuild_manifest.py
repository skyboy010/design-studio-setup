"""Normalize line endings to LF, sync RENDER_PRESETS hashes, and rebuild manifest.json."""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "design-studio-setup"
STUDIO_PY = SKILL_DIR / "assets" / "workstation" / "studio" / "studio.py"
SCRIPTS_DIR = SKILL_DIR / "assets" / "workstation" / "library" / "scripts"
MANIFEST = SKILL_DIR / "manifest.json"

TEXT_EXTS = {
    ".py", ".ps1", ".md", ".in", ".yaml", ".yml", ".json",
    ".toml", ".ms", ".jsx", ".rb", ".txt", ".svg",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalize_lf(folder: Path) -> int:
    changed = 0
    for f in sorted(folder.rglob("*")):
        if not f.is_file() or f == MANIFEST:
            continue
        if any(part in ("__pycache__", ".git") for part in f.parts):
            continue
        if f.name in (".DS_Store", "Thumbs.db"):
            continue
        if f.suffix.lower() not in TEXT_EXTS:
            continue
        raw = f.read_bytes()
        if b"\x00" in raw:
            continue
        normalized = raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
        if normalized != raw:
            f.write_bytes(normalized)
            changed += 1
    return changed


def sync_render_presets() -> dict:
    presets = {
        "vray": sha256(SCRIPTS_DIR / "vray_check.ms"),
        "corona": sha256(SCRIPTS_DIR / "corona_check.ms"),
    }
    text = STUDIO_PY.read_text(encoding="utf-8")
    replacement = f"RENDER_PRESETS={presets!r}"
    new_text, count = re.subn(r"^RENDER_PRESETS=\{[^\n]*\}$", replacement, text, flags=re.M)
    if count != 1:
        raise RuntimeError(f"Expected 1 RENDER_PRESETS line in studio.py, found {count}")
    if new_text != text:
        STUDIO_PY.write_bytes(new_text.encode("utf-8"))
        print("Updated RENDER_PRESETS in studio.py")
    else:
        print("RENDER_PRESETS already up to date")
    return presets


def rebuild_manifest() -> dict:
    entries = {}
    for f in sorted(SKILL_DIR.rglob("*")):
        if not f.is_file() or f == MANIFEST:
            continue
        if any(part in ("__pycache__", ".git") for part in f.parts):
            continue
        if f.name in (".DS_Store", "Thumbs.db"):
            continue
        rel = f.relative_to(SKILL_DIR).as_posix()
        entries[rel] = sha256(f)
    sorted_entries = dict(sorted(entries.items(), key=lambda kv: kv[0]))
    content = json.dumps(sorted_entries, ensure_ascii=False, indent=2) + "\n"
    MANIFEST.write_bytes(content.encode("utf-8"))
    return sorted_entries


def verify_manifest() -> None:
    expected = json.loads(MANIFEST.read_text(encoding="utf-8"))
    actual = {
        f.relative_to(SKILL_DIR).as_posix(): sha256(f)
        for f in SKILL_DIR.rglob("*")
        if f.is_file()
        and f != MANIFEST
        and "__pycache__" not in f.parts
        and ".git" not in f.parts
        and f.name not in (".DS_Store", "Thumbs.db")
    }
    if expected != actual:
        missing = set(expected) - set(actual)
        extra = set(actual) - set(expected)
        diff = [k for k in set(expected) & set(actual) if expected[k] != actual[k]]
        raise RuntimeError(f"Manifest mismatch! missing={missing}, extra={extra}, diff={diff}")
    print(f"Manifest verified: {len(actual)} files match.")


def main() -> int:
    changed = normalize_lf(SKILL_DIR)
    print(f"Normalized LF in {changed} file(s).")
    presets = sync_render_presets()
    print("RENDER_PRESETS:", json.dumps(presets))
    entries = rebuild_manifest()
    print(f"Wrote {MANIFEST} ({len(entries)} entries).")
    verify_manifest()
    return 0


if __name__ == "__main__":
    sys.exit(main())
