import importlib.util
import json
import os
import pathlib
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"

def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

class Variants(unittest.TestCase):
    def test_variants_are_disjoint(self):
        variants = load("tf_packages")
        for name, expected in {
            "base": (),
            "openclash": ("luci-app-openclash", "mihomo-meta"),
            "nikki": ("luci-app-nikki", "nikki", "mihomo-meta"),
        }.items():
            with patch.dict(os.environ, FLAVOR=name):
                self.assertEqual(variants.packages(), expected)

    def test_fit_size_and_name_fail_closed(self):
        budget = load("tf-budget")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            other = root / "ponwrt-airoha-an7581-nokia_xg-040g-md-ubi-squashfs-sysupgrade.itb"
            other.touch()
            with self.assertRaisesRegex(ValueError, "exactly one"):
                budget.enforce(root, 1)
            fit = root / other.name.replace("-md-", "-tf-")
            with fit.open("wb") as f:
                f.truncate(1024**2 + 1)
            with self.assertRaisesRegex(ValueError, "exceeds"):
                budget.enforce(root, 1)
            budget.enforce(root, 2)

    def test_lucky_pin_refuses_new_version(self):
        pin = load("pin-lucky").pin
        with self.assertRaises(ValueError):
            pin("PKG_VERSION:=9\nPKG_HASH:=skip\n")
        pinned = pin("PKG_VERSION:=2.27.2\nPKG_HASH:=skip\ndefine Build/Prepare\n\told\nendef\n")
        self.assertIn("PKG_HASH:=eb3a0952", pinned)
        self.assertNotIn("PKG_HASH:=skip", pinned)

if __name__ == "__main__":
    unittest.main()
