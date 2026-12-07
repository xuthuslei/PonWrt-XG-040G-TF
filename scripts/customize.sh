#!/usr/bin/env bash
set -euo pipefail

# This script runs inside the cloned PonWrt source tree, after feeds install.
# Keep NAND/UBI layout untouched; only add runtime packages here.
: > ./custom-package-commits.tsv

record_commit() {
  printf '%s\t%s\n' "$1" "$(git -C "$2" rev-parse HEAD)" >> ./custom-package-commits.tsv
}

remove_matches() {
  local pattern="$1"
  find ./package ./feeds/luci ./feeds/packages \
    -maxdepth 4 -type d -iname "*${pattern}*" 2>/dev/null \
    -print -exec rm -rf {} + || true
}

import_footstrap() {
  local tmp
  tmp="$(mktemp -d)"
  remove_matches "footstrap"

  # The upstream repository contains the OpenWrt package one directory below
  # its root, so it cannot be imported with clone_direct().
  git clone --depth=1 --single-branch --branch main \
    https://github.com/VizzleTF/luci-theme-footstrap.git "$tmp/footstrap"

  if [ ! -f "$tmp/footstrap/luci-theme-footstrap/Makefile" ]; then
    echo "ERROR: luci-theme-footstrap Makefile not found"
    exit 1
  fi

  cp -a "$tmp/footstrap/luci-theme-footstrap" ./package/luci-theme-footstrap
  record_commit VizzleTF/luci-theme-footstrap "$tmp/footstrap"
  rm -rf "$tmp"
}

import_airoha_npu() {
  # The former bingoguo93/luci-app-airoha-npu endpoint is no longer public.
  # Pin to a known public upstream revision supporting AN7581 and AN7583.
  local repo="rchen14b/luci-app-airoha-npu"
  local revision="14521b8414da1e98517a295d8ec267087c7dde8e"
  local dest="./package/luci-app-airoha-npu"
  local required

  remove_matches "luci-app-airoha-npu"
  git init -q "$dest"
  git -C "$dest" remote add origin "https://github.com/${repo}.git"
  if [ "$(git -C "$dest" remote get-url origin)" != "https://github.com/${repo}.git" ]; then
    echo "ERROR: wrong Airoha NPU origin; expected https://github.com/${repo}.git" >&2
    exit 1
  fi
  git -C "$dest" fetch --depth=1 origin "$revision"
  git -C "$dest" -c advice.detachedHead=false checkout --detach FETCH_HEAD

  for required in \
    Makefile \
    htdocs/luci-static/resources/view/airoha_npu/status.js \
    root/usr/libexec/rpcd/luci.airoha_npu \
    root/usr/share/luci/menu.d/luci-app-airoha-npu.json \
    root/usr/share/rpcd/acl.d/luci-app-airoha-npu.json; do
    if [ ! -f "$dest/$required" ]; then
      echo "ERROR: pinned Airoha NPU package is missing $required" >&2
      exit 1
    fi
  done
  if ! grep -Fq 'include $(TOPDIR)/feeds/luci/luci.mk' "$dest/Makefile"; then
    echo "ERROR: pinned Airoha NPU package Makefile is not feed-compatible" >&2
    exit 1
  fi
  # Drop the author's older nested packaging template to avoid duplicate scans.
  rm -rf -- "$dest/luci-app-airoha-npu"
  record_commit "$repo" "$dest"
}

source "$(dirname "$0")/import-tf-apps.sh"
tf_apps
if [[ "${FLAVOR:-base}" == fusion ]]; then
  python3 "$(dirname "$0")/tf-fusion-defaults.py" .
fi
import_airoha_npu
import_footstrap
# Connect autocore to the pinned LuCI feed before package metadata is generated.
python3 "$(dirname "$0")/integrate-temperature.py" .

# This unselected audio package has a circular codec dependency with this
# source/feed snapshot. Exclude only its installed feed symlink so the
# Kconfig parser can load a clean menu; no requested firmware package uses it.
if [ -L ./package/feeds/packages/squeezelite ]; then
  rm ./package/feeds/packages/squeezelite
fi

# The pinned packages feed retains an unused MPD Kconfig self-cycle and
# libevdev's input-support feature guard blocks libudev-zero / usbutils.
python3 "$(dirname "$0")/adjust-feed-packages.py" .

# Force package metadata to be regenerated after adding/removing package trees.
rm -rf ./tmp

echo "Third-party package import completed."
