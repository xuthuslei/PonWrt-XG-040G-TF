#!/usr/bin/env python3
import json
import os
import pathlib
import sys

from devices import discover

PROFILE = "nokia_xg-040g-tf-ubi"
DEVICES = {
    "TF": ("an7581", PROFILE),
    "MF": ("an7583", "nokia_xg-040g-mf-ubi"),
}
FLAVORS = ["argon-lite", "base", "openclash", "nikki", "combined"]


def make_plan(source, requested):
    if requested not in FLAVORS + ["all", "mf-openclash"]:
        raise ValueError("Unknown firmware variant")
    catalog = discover(source)
    devices = {"MF": DEVICES["MF"]} if requested == "mf-openclash" else DEVICES
    for subtarget, profile in devices.values():
        if profile not in catalog["targets"].get(subtarget, []):
            raise ValueError(f"Upstream does not select {profile} for {subtarget}; refusing other profiles")
    catalog.update(targets={target: [profile] for target, profile in devices.values()}, profile_count=len(devices))
    return catalog, {"include": [
        {"device": device, "subtarget": target, "profile": profile, "flavor": flavor}
        for device, (target, profile) in devices.items()
        for flavor in (FLAVORS if requested == "all" else [requested])
    ]}


if __name__ == "__main__":
    source, output = map(pathlib.Path, sys.argv[1:])
    catalog, matrix = make_plan(source, os.environ["REQUESTED_FLAVOR"])
    output.write_text(json.dumps(catalog, indent=2) + "\n")
    with open(os.environ["GITHUB_OUTPUT"], "a") as stream:
        print("source_commit=" + catalog["source_commit"], file=stream)
        print("matrix=" + json.dumps(matrix, separators=(",", ":")), file=stream)
