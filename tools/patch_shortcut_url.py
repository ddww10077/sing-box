#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""[auto-opt] 让 `sb` 快捷命令也指向本 fork。

原版 sing-box.sh 的 create_shortcut() 会把 /etc/sing-box/sb.sh（/usr/bin/sb）写成：
  bash <(wget --no-check-certificate -qO- https://raw.githubusercontent.com/fscarmen/sing-box/main/sing-box.sh) $@
这里把其中的仓库地址换成 ddww10077/sing-box（带 auto-opt 补丁的版本）。幂等：已改过则跳过。

运行：python3 tools/patch_shortcut_url.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET = os.path.join(ROOT, "sing-box.sh")

OLD = r"bash <(wget --no-check-certificate -qO- https://raw.githubusercontent.com/fscarmen/sing-box/main/sing-box.sh) \$@"
NEW = r"bash <(wget --no-check-certificate -qO- https://raw.githubusercontent.com/ddww10077/sing-box/main/sing-box.sh) \$@"


def main():
    with open(TARGET, encoding="utf-8") as f:
        src = f.read()
    if NEW in src:
        print("sb shortcut url 已是本 fork，跳过")
        return 0
    n = src.count(OLD)
    if n != 1:
        print("未唯一命中旧 sb 地址：count =", n)
        return 1
    with open(TARGET, "w", encoding="utf-8", newline="\n") as f:
        f.write(src.replace(OLD, NEW, 1))
    print("sb shortcut url -> ddww10077/sing-box OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
