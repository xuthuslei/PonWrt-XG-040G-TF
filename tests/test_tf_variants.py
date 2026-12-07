import importlib.util
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

class Variants(unittest.TestCase):
    def test_variant_package_selections(self):
        variants = load("tf_packages")
        for name, expected in {
            "base": (),
            "openclash": ("luci-app-openclash", "mihomo-meta"),
            "nikki": ("luci-app-nikki", "nikki", "mihomo-meta"),
            "combined": ("luci-app-openclash", "luci-app-nikki", "nikki", "mihomo-meta"),
            "fusion": ("luci-app-openclash", "luci-app-nikki", "nikki", "mihomo-meta", "igmpproxy", "kmod-nft-fullcone"),
        }.items():
            with patch.dict(os.environ, FLAVOR=name):
                self.assertEqual(variants.packages(), expected)

    def test_combined_checks_shared_core_and_disabled_main_sections(self):
        from image_packages import COMBINED_PROXY_PATHS, validate_combined_proxy
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            core, nikki_link, clash_link, clash_init, nikki_init, clash, nikki = [
                root / p for p in COMBINED_PROXY_PATHS
            ]
            for path in (core, nikki_link, clash_link, clash_init, nikki_init, clash, nikki):
                path.parent.mkdir(parents=True, exist_ok=True)
            core.write_bytes(b"\x7fELF\x02\x01" + bytes(12) + b"\xb7\x00")
            for path in (clash_init, nikki_init):
                path.touch()
            for path in (core, clash_init, nikki_init):
                path.chmod(0o755)
            for link in (nikki_link, clash_link):
                link.symlink_to("/usr/libexec/mihomo")
            clash.write_text("config openclash 'config'\n option enable '0'\n")
            nikki.write_text("config status 'status'\n\nconfig config 'config'\n option 'enabled' '0'\n")
            validate_combined_proxy(root)
            nikki.write_text("config status 'status'\n option enabled '0'\n"
                             "config config 'config'\n option enabled '1'\n")
            with self.assertRaisesRegex(ValueError, "disabled"):
                validate_combined_proxy(root)
            clash_link.unlink()
            with self.assertRaisesRegex(ValueError, "shared core"):
                validate_combined_proxy(root)

    def test_fusion_defaults_stay_inactive(self):
        from image_packages import validate_fusion_defaults
        defaults = load("tf-fusion-defaults")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for path, content in ((defaults.PATCH, defaults.OLD),
                                  (defaults.IGMP, "config igmpproxy\nconfig phyint\n")):
                file = root / path
                file.parent.mkdir(parents=True)
                file.write_text(content)
            defaults.apply_defaults(root)
            self.assertEqual(defaults.NEW, (root / defaults.PATCH).read_text())
            config = root / "etc/config"
            config.mkdir(parents=True)
            (config / "firewall").write_text((root / defaults.PATCH).read_text().replace("+", ""))
            (config / "igmpproxy").write_text((root / defaults.IGMP).read_text())
            validate_fusion_defaults(root)
            with (config / "igmpproxy").open("a") as f:
                f.write("config phyint\n")
            with self.assertRaisesRegex(ValueError, "without active"):
                validate_fusion_defaults(root)
            with self.assertRaisesRegex(ValueError, "changed"):
                defaults.apply_defaults(root)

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
