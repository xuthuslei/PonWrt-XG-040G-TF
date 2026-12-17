#!/usr/bin/env bash
# Sourced by customize.sh from the PonWrt source root.
tf_clone() {
  local repo="$1" rev="$2" dir="$3"
  git init -q "$dir"
  git -C "$dir" fetch -q --depth=1 "https://github.com/$repo.git" "$rev"
  git -C "$dir" checkout -q --detach FETCH_HEAD
  test "$(git -C "$dir" rev-parse HEAD)" = "$rev"
  record_commit "$repo" "$dir"
}

tf_copy() {
  local src="$1" name="$2"
  test -f "$src/Makefile"
  # Remove only duplicate feed links, never delete pinned feed repositories.
  local link
  for link in ./package/feeds/*/"$name"; do
    if [[ -L "$link" ]]; then rm -- "$link"; fi
  done
  test ! -e "./package/tf-custom/$name"
  cp -a "$src" "./package/tf-custom/$name"
}

tf_apps() (
  tmp="$(mktemp -d)"
  trap 'rm -rf "$tmp"' EXIT
  mkdir -p ./package/tf-custom
  tf_clone sirpdboy/luci-app-lucky 31f068051de9798c0fb8f3e1d8e32310b4063e5d "$tmp/lucky"
  tf_copy "$tmp/lucky/luci-app-lucky" luci-app-lucky
  tf_copy "$tmp/lucky/lucky" lucky
  python3 "$(dirname "${BASH_SOURCE[0]}")/pin-lucky.py" ./package/tf-custom/lucky/Makefile
  tf_clone sbwml/luci-app-mosdns a8a6caffe04167dbb17407a63463eb4ce7243873 "$tmp/mosdns"
  for name in mosdns luci-app-mosdns geo2txt; do
    tf_copy "$tmp/mosdns/$name" "$name"
  done
  tf_clone tty228/luci-app-wechatpush e7d4d49b14f3755039cc236130afa7cfc65b1e09 "$tmp/wechatpush"
  tf_copy "$tmp/wechatpush" luci-app-wechatpush
  if [[ "${FLAVOR:-base}" == argon-lite || "${FLAVOR:-base}" == combined || "${FLAVOR:-base}" == mf-openclash ]]; then
    tf_clone jerrykuku/luci-theme-argon 18aebbe2a76f1047a8fd5d1ff26bf7c0e7eb834d "$tmp/argon"
    tf_copy "$tmp/argon" luci-theme-argon
  fi
  case "${FLAVOR:-base}" in
    base|argon-lite) ;;
    openclash|nikki|combined|mf-openclash)
      tf_clone nikkinikki-org/OpenWrt-nikki aaf46bf02a9ab2b5a8ab3fcaa5f84c99e56585bf "$tmp/nikki"
      tf_copy "$tmp/nikki/mihomo-meta" mihomo-meta
      if [[ "$FLAVOR" == nikki || "$FLAVOR" == combined ]]; then
        tf_copy "$tmp/nikki/nikki" nikki
        tf_copy "$tmp/nikki/luci-app-nikki" luci-app-nikki
      fi
      if [[ "$FLAVOR" == openclash || "$FLAVOR" == combined || "$FLAVOR" == mf-openclash ]]; then
        tf_clone vernesong/OpenClash 079aa841b63a91850c29eaf4593fe84a191fe7d2 "$tmp/openclash"
        tf_copy "$tmp/openclash/luci-app-openclash" luci-app-openclash
      fi
      ;;
    *) echo "Unsupported flavor: $FLAVOR" >&2; exit 2 ;;
  esac
)
