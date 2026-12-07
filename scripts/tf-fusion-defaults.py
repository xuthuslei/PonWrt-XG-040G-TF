"""Use only pinned source; keep multicast and FullCone inactive on clean flash."""
import pathlib
import sys

PATCH = pathlib.Path("package/network/config/firewall4/patches/001-firewall4-add-support-for-fullcone-nat.patch")
IGMP = pathlib.Path("feeds/packages/net/igmpproxy/files/igmpproxy.config")
OLD = "+\toption fullcone\t\t1\n+\toption fullcone6\t0\n"
NEW = OLD.replace("fullcone\t\t1", "fullcone\t\t0")
IGMP_INACTIVE = (
    "# Configure the ISP IPTV upstream and trusted downstream before use.\n"
    "config igmpproxy\n"
    "\toption quickleave 0\n"
)


def apply_defaults(source):
    patch, igmp = source / PATCH, source / IGMP
    data, defaults = patch.read_text(), igmp.read_text()
    if data.count(OLD) != 1 or "config phyint" not in defaults:
        raise ValueError("Pinned FullCone or IGMP source defaults changed")
    patch.write_text(data.replace(OLD, NEW, 1))
    igmp.write_text(IGMP_INACTIVE)


if __name__ == "__main__":
    apply_defaults(pathlib.Path(sys.argv[1]))
