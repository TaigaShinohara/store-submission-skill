#!/usr/bin/env python3
"""Validate a store listing pack.

Checks (automatic only; content still needs a human):
  - required files, empty manifest fields
  - image readability, exact size (--expect), real transparency in screenshots
  - heading-level character counts, optional limits (--limit)
  - secret-like text and key/credential files (detection is best-effort, not a guarantee)

Usage:
  validate_pack.py <pack_dir> [--expect store=device:WxH ...] [--limit "見出し=N" ...]
Example:
  validate_pack.py ./store-packs/app/1.0 --expect apple=iphone:1320x2868 --limit "短い紹介=80"
Exit code: 0 ok, 1 problems found, 2 usage/environment error.
"""
import argparse
import os
import re
import sys

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    print("ERROR Pillow is required: pip install -r requirements.txt")
    sys.exit(2)

REQUIRED = [
    "00_manifest.yaml", "01_copy/master-copy.md", "03_legal/privacy-policy.md",
    "04_declarations/data-map.yaml", "04_declarations/privacy-answers.md",
    "04_declarations/permission-justifications.md", "04_declarations/age-rating-answers.md",
    "05_build/build-pointer.md", "06_review/review-notes.md", "07_submission/pack-status.md",
]
MANIFEST_REQUIRED_FIELDS = ["app_name", "developer_display_name", "category", "price_model",
                            "support_email", "privacy_policy_url", "target_stores"]
KEY_FILE_SUFFIXES = (".p8", ".p12", ".pfx", ".jks", ".keystore", ".pem", ".key", ".mobileprovision", ".cer")
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg")
TEXT_SUFFIXES = (".md", ".yaml", ".yml", ".txt", ".json", ".env", ".cfg", ".ini", ".toml")

_SEP = r"[\s　]*[:：=＝][\s　]*"
SECRET_PATTERNS = [
    re.compile(r"(password|passwd|pwd|api[_-]?key|secret|token|passcode)" + _SEP + r"\S+", re.I),
    re.compile(r"(パスワード|暗証番号|パスコード|トークン|シークレット|秘密鍵|APIキー|アクセスキー|リカバリーコード|認証コード|ワンタイム)" + _SEP + r"\S+"),
    re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"),
    re.compile(r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}\b"),
]
# a line that only points at where a secret is kept is not a secret
REFERENCE_HINT = re.compile(r"(参照|保管|vault|1password|keychain|キーチェーン|書かない|書かず|入れない|ref\b|reference)", re.I)


def posix_rel(path, base):
    return os.path.relpath(path, base).replace(os.sep, "/")


def has_real_transparency(im):
    if im.mode in ("RGBA", "LA"):
        return im.getchannel("A").getextrema()[0] < 255
    if im.mode == "P" and "transparency" in im.info:
        return True
    return False


def scan_secrets(text):
    """Return True if any line looks like it contains a secret value."""
    for line in text.splitlines():
        if REFERENCE_HINT.search(line) and "BEGIN" not in line:
            continue
        if any(p.search(line) for p in SECRET_PATTERNS):
            return True
    return False


def split_sections(text):
    """Split markdown into {heading: body} by '#'-style headings."""
    sections, current, buf = {}, None, []
    for line in text.splitlines():
        m = re.match(r"^#{1,6}\s+(.*\S)\s*$", line)
        if m:
            if current is not None:
                sections[current] = "\n".join(buf).strip()
            current, buf = m.group(1), []
        else:
            buf.append(line)
    if current is not None:
        sections[current] = "\n".join(buf).strip()
    return sections


def read_text(path):
    with open(path, encoding="utf-8", errors="ignore") as f:
        return f.read()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pack")
    ap.add_argument("--expect", action="append", default=[],
                    help="store=device:WxH ; checks every image under 02_images/screenshots/<store>/<device>/")
    ap.add_argument("--limit", action="append", default=[],
                    help='"heading=N": max characters for the section whose heading starts with the given text (01_copy only)')
    a = ap.parse_args(argv)
    problems, warnings = [], []

    if not os.path.isdir(a.pack):
        print(f"ERROR pack not found: {a.pack}")
        return 2

    for rel in REQUIRED:
        if not os.path.isfile(os.path.join(a.pack, rel)):
            problems.append(f"missing required file: {rel}")

    manifest = os.path.join(a.pack, "00_manifest.yaml")
    if os.path.isfile(manifest):
        mtext = read_text(manifest)
        for field in MANIFEST_REQUIRED_FIELDS:
            m = re.search(rf"^{field}:[ \t]*(.*)$", mtext, re.M)
            val = (m.group(1).strip() if m else "")
            if not m or val in ("", '""', "''", "[]"):
                warnings.append(f"manifest field is empty: {field}")

    images = []
    for root, _, files in os.walk(os.path.join(a.pack, "02_images")):
        for fn in files:
            if fn.lower().endswith(IMAGE_SUFFIXES):
                path = os.path.join(root, fn)
                rel = posix_rel(path, a.pack)
                try:
                    with Image.open(path) as im:
                        im.load()
                        images.append((rel, im.size, im.format))
                        if rel.startswith("02_images/screenshots/") and has_real_transparency(im):
                            problems.append(f"screenshot has transparency (convert to opaque RGB): {rel}")
                except Exception as e:
                    problems.append(f"unreadable image: {rel}: {e}")

    for exp in a.expect:
        try:
            store_dev, size = exp.split(":", 1)
            store, dev = store_dev.split("=", 1)
            w, h = (int(x) for x in size.lower().split("x"))
        except Exception:
            problems.append(f"bad --expect format: {exp} (want store=device:WxH)")
            continue
        prefix = f"02_images/screenshots/{store}/{dev}/"
        if not os.path.isdir(os.path.join(a.pack, "02_images", "screenshots", store, dev)):
            problems.append(f"missing screenshot folder: {prefix}")
            continue
        found = [i for i in images if i[0].startswith(prefix)]
        if not found:
            problems.append(f"no screenshots in {prefix}")
        for rel, (iw, ih), _fmt in found:
            if (iw, ih) != (w, h):
                problems.append(f"size mismatch {rel}: {iw}x{ih} != expected {w}x{h}")

    for root, _, files in os.walk(a.pack):
        for fn in files:
            path = os.path.join(root, fn)
            rel = posix_rel(path, a.pack)
            low = fn.lower()
            if low.endswith(KEY_FILE_SUFFIXES) or low in (".env", "id_rsa", "id_ed25519") or \
                    (low.endswith(".json") and "service" in low and "account" in low):
                problems.append(f"key/credential-like file in pack (remove it; keep only a reference): {rel}")
                continue
            if low.endswith(TEXT_SUFFIXES) or low == ".env":
                if scan_secrets(read_text(path)):
                    warnings.append(f"possible secret-like text in {rel} (check manually; do not print the value)")

    limits = {}
    for lim in a.limit:
        try:
            key, n = lim.rsplit("=", 1)
            limits[key.strip()] = int(n)
        except Exception:
            problems.append(f"bad --limit format: {lim} (want 見出し=N)")
    copy_dir = os.path.join(a.pack, "01_copy")
    if os.path.isdir(copy_dir):
        print("character counts per section (Unicode code points; the store may count differently):")
        for root, _, files in os.walk(copy_dir):
            for fn in sorted(files):
                if not fn.lower().endswith((".md", ".txt")):
                    continue
                path = os.path.join(root, fn)
                rel = posix_rel(path, a.pack)
                sections = split_sections(read_text(path))
                if not sections:
                    print(f"  {rel}  (no headings) {len(read_text(path).strip())} chars")
                for head, body in sections.items():
                    n = len(body)
                    print(f"  {rel} :: {head}  {n}")
                    for key, limit in limits.items():
                        if head.startswith(key) and n > limit:
                            problems.append(f"over limit {rel} :: {head}: {n} > {limit}")

    print(f"images found: {len(images)}")
    for rel, (w, h), fmt in images:
        print(f"  {rel}  {w}x{h} {fmt}")
    for msg in warnings:
        print(f"WARNING {msg}")
    for msg in problems:
        print(f"PROBLEM {msg}")
    print("RESULT:", "FAIL" if problems else "OK (automatic checks only; content still needs human review)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
