#!/usr/bin/env python3
"""Decline firmware artifacts above the chosen CI FIT budget."""
import pathlib
import sys

def enforce(directory, maximum_mib):
    if not 1 <= maximum_mib <= 128:
        raise ValueError("CI FIT budget must be between 1 and 128 MiB")
    matches = list(directory.glob("*-nokia_xg-040g-tf-ubi-squashfs-sysupgrade.itb"))
    if len(matches) != 1:
        raise ValueError("Expected exactly one TF sysupgrade FIT")
    size = matches[0].stat().st_size
    if size > maximum_mib * 1024**2:
        raise ValueError(f"TF FIT {size / 1024**2:.2f} MiB exceeds CI budget {maximum_mib} MiB")
    print(f"TF FIT: {size / 1024**2:.2f} MiB, CI budget: {maximum_mib} MiB")

if __name__ == "__main__":
    enforce(pathlib.Path(sys.argv[1]), int(sys.argv[2]))
