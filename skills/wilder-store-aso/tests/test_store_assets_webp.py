import hashlib
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import store_assets_webp as mod


def _make_sample_png(path: Path, size=(120, 80), color=(212, 168, 72)) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", size, color)
    img.save(path, format="PNG")


class StoreAssetsWebpTests(unittest.TestCase):
    def _build_fixture_repo(self, root: Path) -> None:
        for loc in ("en-US", "zh-CN"):
            base = root / "docs/fastlane/metadata/android" / loc / "images"
            _make_sample_png(base / "icon.png", (64, 64), (30, 12, 22))
            _make_sample_png(base / "phoneScreenshots/1.png", (108, 192), (180, 130, 60))
        _make_sample_png(root / "docs/fastlane/screenshots/en-US/1.png", (126, 273), (90, 40, 110))
        # Unrelated app asset must NEVER be touched by auto-discovery
        _make_sample_png(root / "assets/branding/logo.png", (32, 32), (255, 255, 255))

    def test_roundtrip_compress_restore_and_sha_dedup(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._build_fixture_repo(root)
            dirs = mod.discover_asset_dirs(root, None)
            self.assertEqual(len(dirs), 3)

            st0 = mod.run_status(dirs)
            self.assertEqual(st0["png"]["count"], 5)
            self.assertEqual(st0["png"]["unique_blobs"], 3)
            self.assertTrue(st0["ready_for_store_upload"])

            # Dry-run leaves PNGs intact
            dr = mod.run_compress(dirs, 75, 6, False, True, None, root, require_cwebp=False)
            self.assertEqual(dr["status"], "dry_run")
            self.assertEqual(len(mod.iter_images(dirs, ".png")), 5)

            # Real post-publish compress + backup
            backup = root / "temp/backup"
            comp = mod.run_compress(dirs, 75, 6, False, False, backup, root, require_cwebp=False)
            self.assertEqual(comp["status"], "ok")
            self.assertEqual(comp["converted"], 5)
            self.assertEqual(comp["unique_encoded"], 3)
            self.assertEqual(len(mod.iter_images(dirs, ".png")), 0)
            self.assertEqual(len(mod.iter_images(dirs, ".webp")), 5)
            self.assertTrue((backup / "docs/fastlane/metadata/android/en-US/images/icon.png").exists())
            # Unrelated app asset untouched
            self.assertTrue((root / "assets/branding/logo.png").exists())

            # Identical locales produce byte-identical WebP blobs for Git dedup
            en_w = (root / "docs/fastlane/metadata/android/en-US/images/icon.webp").read_bytes()
            zh_w = (root / "docs/fastlane/metadata/android/zh-CN/images/icon.webp").read_bytes()
            self.assertEqual(hashlib.sha256(en_w).hexdigest(), hashlib.sha256(zh_w).hexdigest())

            st1 = mod.run_status(dirs)
            self.assertFalse(st1["ready_for_store_upload"])
            self.assertEqual(st1["webp"]["unique_blobs"], 3)

            # Pre-publish restore produces verified 24-bit RGB PNG (depth=8, type=2)
            rest = mod.run_restore(dirs, keep_source=False, dry_run=False)
            self.assertEqual(rest["status"], "ok")
            self.assertEqual(rest["restored"], 5)
            self.assertEqual(len(mod.iter_images(dirs, ".webp")), 0)
            self.assertEqual(len(mod.iter_images(dirs, ".png")), 5)
            for p in mod.iter_images(dirs, ".png"):
                raw = p.read_bytes()
                w, h = mod.verify_png_rgb24(raw)
                self.assertGreater(w, 0)
                self.assertGreater(h, 0)
                bit_depth, color_type = struct.unpack(">BB", raw[24:26])
                self.assertEqual((bit_depth, color_type), (8, 2))

            # Idempotent noop when already restored
            noop = mod.run_restore(dirs, keep_source=False, dry_run=False)
            self.assertEqual(noop["status"], "noop")

    def test_missing_cwebp_fails_when_required_and_invalid_path_exits_2(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._build_fixture_repo(root)
            dirs = mod.discover_asset_dirs(root, None)
            with mock.patch("shutil.which", return_value=None):
                with self.assertRaises(RuntimeError):
                    mod.run_compress(dirs, 75, 6, False, False, None, root, require_cwebp=True)
            self.assertEqual(mod.main(["--root", str(root), "--paths", "nonexistent_dir", "status"]), 2)
            self.assertEqual(mod.main(["status", "--root", str(root), "--paths", "nonexistent_dir"]), 2)


if __name__ == "__main__":
    unittest.main()
