"""Generate per-variant Kconfig and runtime validation requirements."""
import os
import pathlib
import sys

CI = pathlib.Path(__file__).resolve().parent.parent
OPTIONAL = {
    "argon-lite": ("luci-theme-argon",),
    "base": (),
    "mf-openclash": ("luci-theme-argon", "luci-app-openclash", "mihomo-meta"),
    "openclash": ("luci-app-openclash", "mihomo-meta"),
    "nikki": ("luci-app-nikki", "nikki", "mihomo-meta"),
    "combined": ("luci-app-openclash", "luci-app-nikki", "nikki", "mihomo-meta", "luci-theme-argon"),
}

PROXY_PACKAGES = ("luci-app-openclash", "openclash", "luci-app-nikki", "nikki", "mihomo-meta", "mihomo", "clash-meta", "clash")

def excluded_packages():
    flavor = os.environ.get("FLAVOR")
    if flavor == "mf-openclash":
        return ("luci-app-nikki", "nikki")
    return PROXY_PACKAGES if flavor == "argon-lite" else ()

def packages():
    flavor = os.environ.get("FLAVOR", "base")
    return OPTIONAL[flavor]

if __name__ == "__main__":
    names = [x for x in (CI / "config/required-packages.txt").read_text().splitlines()
             if x and not x.startswith("#")]
    print("# CONFIG_LUCI_APP_OPENCLASH_INCLUDE_CORE is not set")
    for name in sorted(set(names) | set(packages())):
        print(f"CONFIG_PACKAGE_{name}=y")
    for name in excluded_packages():
        print(f"# CONFIG_PACKAGE_{name} is not set")
