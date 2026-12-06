#!/usr/bin/env python3
"""Verify the publisher's pinned arm64 Lucky release during OpenWrt download."""
import pathlib
import re
import sys

def pin(text):
    if text.count("PKG_HASH:=skip") != 1 or "PKG_VERSION:=2.27.2\n" not in text:
        raise ValueError("Lucky recipe changed; update its pinned arm64 digest")
    text = text.replace("PKG_HASH:=skip", """PKG_SOURCE:=lucky_2.27.2_Linux_arm64.tar.gz
PKG_SOURCE_URL:=https://github.com/gdy666/lucky/releases/download/v2.27.2
PKG_HASH:=eb3a095238595193dab1fb486eed2a19d46190f37d4efd6630cc53e97d853466""")
    text, n = re.subn(r"(?ms)^define Build/Prepare\n.*?^endef$", """define Build/Prepare
	mkdir -p $(PKG_BUILD_DIR)
	tar -xzf $(DL_DIR)/$(PKG_SOURCE) -C $(PKG_BUILD_DIR)
endef""", text)
    if n != 1:
        raise ValueError("Lucky Prepare recipe did not match")
    return text

if __name__ == "__main__":
    p = pathlib.Path(sys.argv[1])
    p.write_text(pin(p.read_text()))
