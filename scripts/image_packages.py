#!/usr/bin/env python3
"""Read the installed package database from FIT or tar sysupgrade images."""
import os
import pathlib
import re
import struct
import subprocess
import tarfile
import tempfile
from temperature_files import validate_temperature_files, TEMPERATURE_PATHS


def fdtget(image, node, prop, kind="x"):
    return subprocess.check_output(
        ["fdtget", "-t", kind, str(image), node, prop], text=True
    ).strip()


def rootfs_from_fit(image):
    nodes = subprocess.check_output(
        ["fdtget", "-l", str(image), "/images"], text=True
    ).splitlines()
    candidates = []
    for name in nodes:
        node = "/images/" + name
        if fdtget(image, node, "type", "s") == "filesystem":
            candidates.append(node)
    if len(candidates) != 1:
        raise ValueError(f"Expected one rootfs in FIT image, found {candidates}")
    node = candidates[0]
    props = subprocess.check_output(
        ["fdtget", "-p", str(image), node], text=True
    ).splitlines()
    size = int(fdtget(image, node, "data-size"), 16)
    if "data-position" in props:
        offset = int(fdtget(image, node, "data-position"), 16)
    elif "data-offset" in props:
        with image.open("rb") as stream:
            _, total_size = struct.unpack(">II", stream.read(8))
        offset = (total_size + 3) // 4 * 4 + int(fdtget(image, node, "data-offset"), 16)
    else:
        raise ValueError("FIT rootfs is not external data")
    if size <= 0 or offset < 40 or offset + size > image.stat().st_size:
        raise ValueError("FIT rootfs range is outside the image")
    with image.open("rb") as stream:
        stream.seek(offset)
        return stream.read(size)


def rootfs_from_tar(image):
    with tarfile.open(image, "r:*") as archive:
        members = [x for x in archive.getmembers() if x.isfile() and x.name.endswith("/root")]
        if len(members) != 1:
            raise ValueError("Expected one root file in the sysupgrade tar")
        with archive.extractfile(members[0]) as stream:
            return stream.read()


def parse_packages(text):
    packages, name = {}, None
    for line in text.splitlines():
        if line.startswith("P:"):
            name = line[2:]
        elif line.startswith("Package: "):
            name = line[9:]
        elif name and line.startswith("V:"):
            packages[name] = line[2:]
        elif name and line.startswith("Version: "):
            packages[name] = line[9:]
    if not packages:
        raise ValueError("No installed packages found in the rootfs database")
    return packages


COMBINED_PROXY_PATHS = (
    "usr/libexec/mihomo", "usr/bin/mihomo", "etc/openclash/core/clash_meta",
    "etc/init.d/openclash", "etc/init.d/nikki", "etc/config/openclash", "etc/config/nikki",
)


def validate_combined_proxy(root):
    core = root / COMBINED_PROXY_PATHS[0]
    if core.is_symlink() or not core.is_file() or not os.access(core, os.X_OK):
        raise ValueError("Shared Mihomo core is missing or not executable")
    with core.open("rb") as stream:
        hdr = stream.read(20)
    if len(hdr) != 20 or hdr[:6] != b"\x7fELF\x02\x01" or int.from_bytes(hdr[18:20], "little") != 183:
        raise ValueError("Shared Mihomo core is not AArch64 ELF")
    for rel in COMBINED_PROXY_PATHS[1:3]:
        link = root / rel
        if not link.is_symlink() or os.readlink(link) != "/usr/libexec/mihomo":
            raise ValueError(f"{rel} does not point to the shared core")
    for rel in COMBINED_PROXY_PATHS[3:5]:
        if not (root / rel).is_file() or not os.access(root / rel, os.X_OK):
            raise ValueError(f"{rel} is missing or not executable")
    for rel, flag in (("etc/config/openclash", "enable"), ("etc/config/nikki", "enabled")):
        sections = re.split(r"(?m)^config[ \t]+", (root / rel).read_text())
        main = [s for s in sections[1:] if s.splitlines()[0].split()[-1].strip("'\"") == "config"]
        if len(main) != 1 or not re.search(rf"(?m)^\s*option\s+['\"]?{flag}['\"]?\s+['\"]?0['\"]?\s*$", main[0]):
            raise ValueError(f"{rel} does not ship with proxy disabled")


def validate_fusion_defaults(root):
    firewall = (root / "etc/config/firewall").read_text().split("config zone", 1)[0]
    for option in ("fullcone", "fullcone6"):
        if not re.search(rf"(?m)^\s*option\s+{option}\s+0\s*$", firewall):
            raise ValueError(f"{option} is not disabled in the shipped firewall defaults")
    igmp = (root / "etc/config/igmpproxy").read_text()
    if not re.search(r"(?m)^config igmpproxy\s*$", igmp) or re.search(r"(?m)^\s*config\s+phyint\b", igmp):
        raise ValueError("IPTV proxy must ship without active multicast interfaces")


def image_packages(image, require_temperature=False, require_combined_proxy=False, require_fusion=False):
    image = pathlib.Path(image)
    with image.open("rb") as stream:
        magic = stream.read(4)
    rootfs = rootfs_from_fit(image) if magic == b"\xd0\x0d\xfe\xed" else rootfs_from_tar(image)
    if rootfs[:4] != b"hsqs":
        raise ValueError("The sysupgrade rootfs is not squashfs")
    with tempfile.TemporaryDirectory() as temporary:
        path = pathlib.Path(temporary) / "rootfs.squashfs"
        path.write_bytes(rootfs)
        if require_temperature:
            directory = pathlib.Path(temporary) / "temperature"
            result = subprocess.run(
                ["unsquashfs", "-no-progress", "-no-xattrs", "-processors", "1",
                 "-d", str(directory), str(path), *TEMPERATURE_PATHS],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            )
            if result.returncode:
                raise ValueError("Cannot extract temperature integration files: " + result.stderr)
            errors = validate_temperature_files(directory)
            if errors:
                raise ValueError("\n".join(errors))
        if require_combined_proxy:
            directory = pathlib.Path(temporary) / "combined-proxy"
            subprocess.run(
                ["unsquashfs", "-no-progress", "-no-xattrs", "-processors", "1",
                 "-d", str(directory), str(path), *COMBINED_PROXY_PATHS],
                check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            )
            validate_combined_proxy(directory)
        if require_fusion:
            directory = pathlib.Path(temporary) / "fusion"
            subprocess.run(
                ["unsquashfs", "-no-progress", "-no-xattrs", "-processors", "1",
                 "-d", str(directory), str(path), "etc/config/firewall", "etc/config/igmpproxy"],
                check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            )
            validate_fusion_defaults(directory)
        for db in ["lib/apk/db/installed", "usr/lib/apk/db/installed",
                   "usr/lib/opkg/status", "var/lib/opkg/status"]:
            result = subprocess.run(
                ["unsquashfs", "-cat", str(path), db],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            )
            if result.returncode == 0 and result.stdout:
                return parse_packages(result.stdout)
    raise ValueError("No apk/opkg installed package database found in the image")

