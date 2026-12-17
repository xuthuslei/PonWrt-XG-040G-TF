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
    def test_dual_plan_isolates_only_the_two_ubi_profiles(self):
        plan = load("tf-plan")
        from devices import config_fragment
        with patch.object(plan, "discover", return_value={"source_commit": "test", "targets": {
            "an7581": ["nokia_xg-040g-tf-ubi", "nokia_xg-040g-md-ubi"],
            "an7583": ["nokia_xg-040g-mf", "nokia_xg-040g-mf-ubi"],
        }}):
            catalog, matrix = plan.make_plan(None, "argon-lite")
        self.assertEqual(catalog["profile_count"], 2)
        self.assertEqual([row["device"] for row in matrix["include"]], ["TF", "MF"])
        for row in matrix["include"]:
            config = config_fragment(catalog, row["subtarget"])
            selected = [line for line in config.splitlines() if line.startswith("CONFIG_TARGET_DEVICE_airoha_") and line.endswith("=y")]
            self.assertEqual(selected, [f"CONFIG_TARGET_DEVICE_airoha_{row['subtarget']}_DEVICE_{row['profile']}=y"])

    def test_dual_plan_cannot_substitute_non_ubi_mf(self):
        plan = load("tf-plan")
        with patch.object(plan, "discover", return_value={"targets": {
            "an7581": ["nokia_xg-040g-tf-ubi"], "an7583": ["nokia_xg-040g-mf"],
        }}):
            with self.assertRaisesRegex(ValueError, "nokia_xg-040g-mf-ubi"):
                plan.make_plan(None, "argon-lite")

    def test_variant_package_selections(self):
        variants = load("tf_packages")
        for name, expected in {
            "base": (),
            "mf-openclash": ("luci-theme-argon", "luci-app-openclash", "mihomo-meta"),
            "argon-lite": ("luci-theme-argon",),
            "openclash": ("luci-app-openclash", "mihomo-meta"),
            "nikki": ("luci-app-nikki", "nikki", "mihomo-meta"),
            "combined": ("luci-app-openclash", "luci-app-nikki", "nikki", "mihomo-meta", "luci-theme-argon"),
        }.items():
            with patch.dict(os.environ, FLAVOR=name):
                self.assertEqual(variants.packages(), expected)

    def test_mf_openclash_targets_mf_ubi_only(self):
        plan = load("tf-plan")
        with patch.object(plan, "discover", return_value={"targets": {
            "an7583": ["nokia_xg-040g-mf", "nokia_xg-040g-mf-ubi"],
        }}):
            catalog, matrix = plan.make_plan(None, "mf-openclash")
        self.assertEqual(catalog["targets"], {"an7583": ["nokia_xg-040g-mf-ubi"]})
        self.assertEqual(matrix["include"], [{"device": "MF", "subtarget": "an7583",
            "profile": "nokia_xg-040g-mf-ubi", "flavor": "mf-openclash"}])
        with patch.dict(os.environ, FLAVOR="mf-openclash"):
            self.assertEqual(load("tf_packages").excluded_packages(), ("luci-app-nikki", "nikki"))

    def test_mf_openclash_checks_core_and_default_disabled_without_nikki(self):
        from image_packages import OPENCLASH_PROXY_PATHS, validate_combined_proxy
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            core, link, init, config = [root / p for p in OPENCLASH_PROXY_PATHS]
            for path in (core, link, init, config):
                path.parent.mkdir(parents=True, exist_ok=True)
            core.write_bytes(bytes.fromhex("7f454c460201" + "00" * 12 + "b700"))
            core.chmod(0o755)
            init.touch()
            init.chmod(0o755)
            link.symlink_to("/usr/libexec/mihomo")
            config.write_text("config openclash 'config'\n option enable '0'\n")
            validate_combined_proxy(root, openclash_only=True)
            config.write_text("config openclash 'config'\n option enable '1'\n")
            with self.assertRaisesRegex(ValueError, "disabled"):
                validate_combined_proxy(root, openclash_only=True)

    def test_argon_lite_rejects_proxy_packages(self):
        from validate import validate_profile
        profile = "nokia_xg-040g-tf-ubi"
        meta = {"version": {"board": profile, "target": "airoha/an7581"},
                "supported_devices": ["nokia,xg-040g-tf-ubi"]}
        with patch.dict(os.environ, FLAVOR="argon-lite"):
            errors = validate_profile(meta, meta, profile, "an7581",
                                      {"luci-theme-argon", "mihomo-meta", "luci-app-openclash", "luci-app-nikki"})
        for name in ("mihomo-meta", "luci-app-openclash", "luci-app-nikki"):
            self.assertIn(f"{profile}: forbidden rootfs package {name}", errors)
        self.assertFalse(any("luci-theme-argon" in e for e in errors))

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
