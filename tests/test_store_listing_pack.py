import contextlib
import importlib.util
import io
import os
import sys
import tempfile
import unittest

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    raise SystemExit("Pillow is required: pip install -r skills/store-listing-assets-skill/scripts/requirements.txt")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "skills", "store-listing-assets-skill", "scripts")


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(SCRIPTS, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


scaffold = load("scaffold_pack")
validate = load("validate_pack")


def run(mod, argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = mod.main(argv)
    return code, buf.getvalue()


class SecretDetection(unittest.TestCase):
    def test_detects(self):
        for text in [
            "Password: abc12345",
            "デモアカウント パスワード：Hunter2xyz",
            "トークン: ghp_abcdefghijklmnopqrstuvwxyz0123456789",
            "client_secret: abcd1234",
            "AKIAIOSFODNN7EXAMPLE",
            "-----BEGIN PRIVATE KEY-----",
            "-----BEGIN RSA PRIVATE KEY-----",
        ]:
            self.assertTrue(validate.scan_secrets(text), text)

    def test_allows_references(self):
        for text in [
            "パスワードは書かない。保管場所は 1Password の参照のみ。",
            "パスワード: 1Password の「demo」項目を参照",
            "# デモアカウント参照\n保管場所（Secure Vault）だけを書く。",
        ]:
            self.assertFalse(validate.scan_secrets(text), text)


class ScaffoldAndValidate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = self.tmp.name
        code, _ = run(scaffold, ["demo", "1.0", "--out", self.out])
        self.assertEqual(code, 0)
        self.pack = os.path.join(self.out, "demo", "1.0")

    def tearDown(self):
        self.tmp.cleanup()

    def test_scaffold_does_not_overwrite(self):
        path = os.path.join(self.pack, "01_copy", "master-copy.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write("# keep\n")
        code, out = run(scaffold, ["demo", "1.0", "--out", self.out])
        self.assertEqual(code, 0)
        self.assertIn("skipped(existing)", out)
        with open(path, encoding="utf-8") as f:
            self.assertEqual(f.read(), "# keep\n")

    def test_scaffold_rejects_bad_names(self):
        for slug in ["../x", "a/b", ".hidden", ""]:
            code, _ = run(scaffold, [slug or "''", "1.0", "--out", self.out])
            self.assertEqual(code, 2, slug)

    def test_fresh_pack_passes_with_manifest_warnings(self):
        code, out = run(validate, [self.pack])
        self.assertEqual(code, 0, out)
        self.assertIn("manifest field is empty: app_name", out)

    def test_missing_required_file(self):
        os.remove(os.path.join(self.pack, "05_build", "build-pointer.md"))
        code, out = run(validate, [self.pack])
        self.assertEqual(code, 1)
        self.assertIn("missing required file: 05_build/build-pointer.md", out)

    def _shot(self, store, dev, name, size, mode="RGB"):
        d = os.path.join(self.pack, "02_images", "screenshots", store, dev)
        os.makedirs(d, exist_ok=True)
        color = (10, 20, 30, 0) if mode == "RGBA" else (10, 20, 30)
        Image.new(mode, size, color).save(os.path.join(d, name))

    def test_size_check(self):
        self._shot("apple", "iphone", "ok.png", (1320, 2868))
        self._shot("apple", "iphone", "bad.png", (1000, 2000))
        code, out = run(validate, [self.pack, "--expect", "apple=iphone:1320x2868"])
        self.assertEqual(code, 1)
        self.assertIn("size mismatch 02_images/screenshots/apple/iphone/bad.png", out)
        self.assertNotIn("size mismatch 02_images/screenshots/apple/iphone/ok.png", out)

    def test_missing_folder(self):
        code, out = run(validate, [self.pack, "--expect", "apple=ipad:2064x2752"])
        self.assertEqual(code, 1)
        self.assertIn("missing screenshot folder", out)

    def test_transparency_is_a_problem(self):
        self._shot("apple", "iphone", "alpha.png", (100, 200), mode="RGBA")
        code, out = run(validate, [self.pack])
        self.assertEqual(code, 1)
        self.assertIn("has transparency", out)

    def test_opaque_rgba_is_fine(self):
        d = os.path.join(self.pack, "02_images", "screenshots", "apple", "iphone")
        os.makedirs(d, exist_ok=True)
        Image.new("RGBA", (100, 200), (1, 2, 3, 255)).save(os.path.join(d, "opaque.png"))
        code, _ = run(validate, [self.pack])
        self.assertEqual(code, 0)

    def test_secret_warning_and_key_file(self):
        with open(os.path.join(self.pack, "06_review", "review-notes.md"), "w", encoding="utf-8") as f:
            f.write("パスワード：Hunter2xyz\n")
        with open(os.path.join(self.pack, "05_build", "AuthKey_ABC.p8"), "w") as f:
            f.write("x")
        code, out = run(validate, [self.pack])
        self.assertEqual(code, 1)
        self.assertIn("possible secret-like text in 06_review/review-notes.md", out)
        self.assertNotIn("Hunter2xyz", out)
        self.assertIn("key/credential-like file", out)

    def test_char_limit(self):
        with open(os.path.join(self.pack, "01_copy", "master-copy.md"), "w", encoding="utf-8") as f:
            f.write("# マスター\n\n## 短い紹介（1文）\n" + "あ" * 81 + "\n\n## 詳しい説明\n" + "い" * 10 + "\n")
        code, out = run(validate, [self.pack, "--limit", "短い紹介=80"])
        self.assertEqual(code, 1)
        self.assertIn("over limit", out)
        code, _ = run(validate, [self.pack, "--limit", "短い紹介=100"])
        self.assertEqual(code, 0)

    def test_pack_not_found(self):
        code, _ = run(validate, [os.path.join(self.out, "nope")])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
