#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""[auto-opt] 把 tools/readme_enhance/part*.md 合并后插入 README.md（幂等）。

插入位置：README.md 开头标题区之后、「# 目录」之前；同时给目录补上对应条目。
重复执行时整块替换（<!-- ddww10077-enhance:start --> ... <!-- ddww10077-enhance:end -->）。

运行：python3 tools/apply_readme.py
"""
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
README = os.path.join(ROOT, "README.md")
PARTS_DIR = os.path.join(ROOT, "tools", "readme_enhance")
START = "<!-- ddww10077-enhance:start -->"
END = "<!-- ddww10077-enhance:end -->"
ANCHOR = "* * *\n\n# 目录"
TOC_OLD = "- [1.更新信息](README.md#1更新信息)\n"
TOC_NEW = (
    "- [0.本仓库增强说明（ddww10077 fork 版）](README.md#0本仓库增强说明ddww10077-fork-版)\n"
    "  - [0.1 安装脚本（ddww10077 版）](README.md#01-安装脚本ddww10077-版)\n"
    "  - [0.2 国外 VPS 保姆级教程（交互安装逐项说明）](README.md#02-国外-vps-保姆级教程交互安装逐项说明)\n"
    "  - [0.3 国内 VPS 保姆级教程（GitHub 直连不通时的做法）](README.md#03-国内-vps-保姆级教程github-直连不通时的做法)\n"
    "  - [0.4 注意事项](README.md#04-注意事项)\n"
    "  - [0.5 常见问题 FAQ](README.md#05-常见问题-faq)\n"
    "- [1.更新信息](README.md#1更新信息)\n"
)


def main():
    parts = sorted(glob.glob(os.path.join(PARTS_DIR, "part*.md")))
    if len(parts) < 4:
        print("readme_enhance 缺 part 文件，跳过：", parts)
        return 0
    body = "\n\n".join(open(p, encoding="utf-8").read().strip() for p in parts)
    block = START + "\n" + body + "\n\n" + END + "\n"

    with open(README, encoding="utf-8") as f:
        readme = f.read()

    if START in readme and END in readme:
        a = readme.index(START)
        b = readme.index(END) + len(END) + 1
        new = readme[:a] + block + readme[b:]
    else:
        n = readme.count(ANCHOR)
        if n != 1:
            print("README 锚点未唯一命中：", n)
            return 1
        new = readme.replace(ANCHOR, block + "\n" + ANCHOR, 1)
        if new.count(TOC_OLD) == 1:
            new = new.replace(TOC_OLD, TOC_NEW, 1)
        else:
            print("目录锚点未唯一命中，跳过目录更新：", new.count(TOC_OLD))

    if new != readme:
        with open(README, "w", encoding="utf-8", newline="\n") as f:
            f.write(new)
        print("README updated, bytes:", len(new.encode("utf-8")))
    else:
        print("README 无变化")
    return 0


if __name__ == "__main__":
    sys.exit(main())
