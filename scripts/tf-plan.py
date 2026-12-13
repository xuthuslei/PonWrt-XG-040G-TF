#!/usr/bin/env python3
import json
import os
import pathlib
import sys

from devices import discover

PROFILE = "nokia_xg-040g-tf-ubi"
FLAVORS = ["argon-lite", "base", "openclash", "nikki", "combined"]


def make_plan(source, requested):
    if requested not in FLAVORS + ["all"]:
        raise ValueError("Unknown firmware variant")
    catalog = discover(source)
    if PROFILE not in catalog["targets"]["an7581"]:
        raise ValueError(f"Upstream does not select {PROFILE}; refusing other device profiles")
    catalog.update(targets={"an7581": [PROFILE]}, profile_count=1)
    return catalog, {"flavor": FLAVORS if requested == "all" else [requested]}


if __name__ == "__main__":
    source, output = map(pathlib.Path, sys.argv[1:])
    catalog, matrix = make_plan(source, os.environ["REQUESTED_FLAVOR"])
    output.write_text(json.dumps(catalog, indent=2) + "\n")
    with open(os.environ["GITHUB_OUTPUT"], "a") as stream:
        print("source_commit=" + catalog["source_commit"], file=stream)
        print("matrix=" + json.dumps(matrix, separators=(",", ":")), file=stream)
