"""Generate per-variant Kconfig and runtime validation requirements."""
import os
import pathlib
import sys

CI = pathlib.Path(__file__).resolve().parent.parent
OPTIONAL = {
    "base": (),
    "openclash": ("luci-app-openclash", "mihomo-meta"),
    "nikki": ("luci-app-nikki", "nikki", "mihomo-meta"),
    "combined": ("luci-app-openclash", "luci-app-nikki", "nikki", "mihomo-meta"),
    "fusion": ("luci-app-openclash", "luci-app-nikki", "nikki", "mihomo-meta", "igmpproxy", "kmod-nft-fullcone"),
}

def packages():
    flavor = os.environ.get("FLAVOR", "base")
    return OPTIONAL[flavor]

if __name__ == "__main__":
    names = [x for x in (CI / "config/required-packages.txt").read_text().splitlines()
             if x and not x.startswith("#")]
    print("# CONFIG_LUCI_APP_OPENCLASH_INCLUDE_CORE is not set")
    for name in sorted(set(names) | set(packages())):
        print(f"CONFIG_PACKAGE_{name}=y")
