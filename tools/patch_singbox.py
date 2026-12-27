#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""[auto-opt] 环境自适应补丁：给 sing-box.sh 打上 6 处优化（幂等，可重复执行）。

1. REALITY SNI 自动挑选：按序探测候选域名，第一个 TLS1.3 + X25519 握手成功的胜出；
   国内机自动落到 www.taobao.com / www.qq.com，海外机保持 addons.mozilla.org 等；
   可用 config.conf / 环境变量 REALITY_SNI 手动指定（跳过探测）。
2. geosite-openai 规则集：安装时下载到本地并校验 SRS 文件头，失败则跳过（不再用 remote 规则集）。
3. wget 超时：--tries=2 --timeout=3 → 15（版本探测不再秒超时）。
4. check_cdn 降频：-D / -N / -S / -A / -V 等管理命令不再跑 CDN 探测（避免断网时卡死）。
5. 代理环境守卫：检测到 http(s)_proxy / all_proxy 且未显式给 SERVER_IP 时报错，
   避免把代理出口 IP 写进节点地址。
（第 6 处「sb 快捷命令指向本 fork」由同目录 patch_shortcut_url.py 负责）

运行：python3 tools/patch_singbox.py
成功返回 0 并写 opt_status.json；任一处未唯一命中则返回 1 且不改动 sing-box.sh。
"""
import datetime
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET = os.path.join(ROOT, "sing-box.sh")
STATUS = os.path.join(ROOT, "opt_status.json")
MARKER = "[auto-opt]"

# ---------------------------------------------------------------- OLD blocks

OLD_R1 = "TLS_SERVER_DEFAULT=addons.mozilla.org\n"

OLD_R2 = "  ssl_certificate $TLS_SERVER_DEFAULT\n"

OLD_R3 = """  if [ "$IS_TUN" = 'is_tun' ]; then
    OPENAI_RULE_SET='[
            {
                "tag":"geosite-openai",
                "type":"remote",
                "format":"binary",
                "url":"https://raw.githubusercontent.com/SagerNet/sing-geosite/rule-set/geosite-openai.srs"
            }
        ]'
"""

OLD_R5 = "[ \"$IS_UNINSTALL\" != 'is_uninstall' ] && check_cdn\n"

OLD_R6A = "sing-box_variables() {\n  STEP_NUM=0\n"

OLD_R6B = '  [ -z "$SERVER_IP" ] && error " $(text 47) "\n\n  # 根据 IPv4 和 IPv6 的网络状态'

# ---------------------------------------------------------------- NEW blocks

NEW_R1 = r"""TLS_SERVER_DEFAULT=addons.mozilla.org
# [auto-opt] REALITY SNI 自动挑选：按序探测候选域名，第一个完成 TLS1.3 + X25519 握手的胜出，
# 海外机保持 addons.mozilla.org / www.apple.com 等境外大站，国内机自动落到 www.taobao.com / www.qq.com；
# 也可在 config.conf 写 REALITY_SNI='域名'（或 export REALITY_SNI=域名）手动指定（手动指定时跳过探测）。
REALITY_SNI_CANDIDATES='addons.mozilla.org www.apple.com www.taobao.com www.qq.com www.microsoft.com'
REALITY_SNI_FALLBACK='www.taobao.com'
reality_sni_probe() {
  local D="$1"
  [ -n "$D" ] || return 1
  timeout 4 openssl s_client -connect "${D}:443" -servername "$D" -tls1_3 -groups X25519 </dev/null 2>&1 | grep -q 'TLSv1.3'
}
reality_sni_pick() {
  local D
  if [ -n "${REALITY_SNI:-}" ]; then echo "$REALITY_SNI"; return 0; fi
  for D in $REALITY_SNI_CANDIDATES; do
    if reality_sni_probe "$D"; then echo "$D"; return 0; fi
  done
  echo "$REALITY_SNI_FALLBACK"
}
"""

NEW_R2 = r"""  # [auto-opt] 自动挑选 REALITY SNI（REALITY_SNI 有值时直接使用）
  TLS_SERVER_DEFAULT=$(reality_sni_pick)
  info "\n [auto-opt] Reality SNI: ${TLS_SERVER_DEFAULT} \n"
  ssl_certificate $TLS_SERVER_DEFAULT
"""

NEW_R3 = r"""  # [auto-opt] geosite-openai：安装时下载到本地（校验 SRS 文件头），下载失败或无 TUN 时跳过该规则集，
  # 避免 sing-box 启动时拉 remote rule_set 失败导致 FATAL crash loop
  local IS_TUN_OPENAI=''
  if [ "$IS_TUN" = 'is_tun' ]; then
    wget --no-check-certificate -qO ${WORK_DIR}/geosite-openai.srs --timeout=15 --tries=2 "https://raw.githubusercontent.com/SagerNet/sing-geosite/rule-set/geosite-openai.srs" 2>/dev/null
    if [ "$(head -c 3 ${WORK_DIR}/geosite-openai.srs 2>/dev/null)" = 'SRS' ]; then
      IS_TUN_OPENAI='ok'
    else
      rm -f ${WORK_DIR}/geosite-openai.srs
    fi
  fi
  if [ "$IS_TUN" = 'is_tun' ] && [ "$IS_TUN_OPENAI" = 'ok' ]; then
    OPENAI_RULE_SET='[
            {
                "tag":"geosite-openai",
                "type":"local",
                "format":"binary",
                "path":"'"${WORK_DIR}"'/geosite-openai.srs"
            }
        ]'
"""

NEW_R5 = r"""# [auto-opt] 管理类命令（-D 改配置 / -N 看链接 / -S -A 启停 / -V 版本）不跑 CDN 探测，避免断网环境或误操作时卡住
if [ "$IS_UNINSTALL" != 'is_uninstall' ]; then
  case " ${*^^} " in
    *" -D "*|*" -N "*|*" -S "*|*" -A "*|*" -V "*) : ;;
    *) check_cdn ;;
  esac
fi
"""

NEW_R6A = """sing-box_variables() {
  local SERVER_IP_BEFORE="${SERVER_IP:-}"
  STEP_NUM=0
"""

NEW_R6B = r"""  [ -z "$SERVER_IP" ] && error " $(text 47) "

  # [auto-opt] 走代理安装（http_proxy/https_proxy/all_proxy）时，自动探测到的 IP 是代理出口 IP，
  # 必须显式给 SERVER_IP，否则生成的节点地址是错的
  if [ -z "$SERVER_IP_BEFORE" ] && [ -n "${http_proxy:-}${https_proxy:-}${HTTP_PROXY:-}${HTTPS_PROXY:-}${all_proxy:-}${ALL_PROXY:-}" ] && [ "$SERVER_IP" = "$SERVER_IP_DEFAULT" ]; then
    error "\n [auto-opt] 检测到 http_proxy/https_proxy/all_proxy 环境变量：当前自动探测到的是代理出口 IP，不能当节点地址。\n 请在 config.conf 填写 SERVER_IP='你的VPS公网IP'（或加参数 --SERVER_IP）后重试。\n"
  fi

  # 根据 IPv4 和 IPv6 的网络状态"""

results = []


def rep(text, old, new, label):
    n = text.count(old)
    if n != 1:
        results.append({"id": label, "ok": False, "found": n})
        return text
    results.append({"id": label, "ok": True})
    return text.replace(old, new, 1)


def rep_all(text, old, new, label, expect):
    n = text.count(old)
    if n != expect:
        results.append({"id": label, "ok": False, "found": n, "expect": expect})
        return text
    results.append({"id": label, "ok": True, "replaced": n})
    return text.replace(old, new)


def main():
    with open(TARGET, encoding="utf-8") as f:
        src = f.read()

    if MARKER in src:
        # 自愈：早期版本打出的 R5 漏了注释符 "# "（bash 会尝试执行一行 [auto-opt] 命令），这里顺手修掉
        fixed = src.replace("\n[auto-opt] 管理类命令", "\n# [auto-opt] 管理类命令")
        if fixed != src:
            with open(TARGET, "w", encoding="utf-8", newline="\n") as f:
                f.write(fixed)
            out = fixed.encode("utf-8")
            if os.path.exists(STATUS):
                with open(STATUS, encoding="utf-8") as f:
                    status = json.load(f)
                status["repaired"] = "comment-prefix"
                status["new_sha256_16"] = hashlib.sha256(out).hexdigest()[:16]
                status["new_size"] = len(out)
                status["new_lines"] = fixed.count("\n")
                with open(STATUS, "w", encoding="utf-8", newline="\n") as f:
                    json.dump(status, f, ensure_ascii=False, indent=2)
                    f.write("\n")
            print("repaired: comment prefix; new sha256_16", hashlib.sha256(out).hexdigest()[:16])
        else:
            print("sing-box.sh 已打过 [auto-opt] 补丁，跳过")
        return 0

    new = src
    new = rep(new, OLD_R1, NEW_R1, "1-reality-sni-auto-pick")
    new = rep(new, OLD_R2, NEW_R2, "1b-reality-sni-call-site")
    new = rep(new, OLD_R3, NEW_R3, "2-geosite-openai-local")
    new = rep_all(new, "--tries=2 --timeout=3", "--tries=2 --timeout=15", "3-wget-timeout-15", 3)
    new = rep(new, OLD_R5, NEW_R5, "4-check-cdn-gate")
    new = rep(new, OLD_R6A, NEW_R6A, "5a-server-ip-guard-var")
    new = rep(new, OLD_R6B, NEW_R6B, "5b-server-ip-guard")

    ok = all(r["ok"] for r in results) and new != src
    status = {
        "ok": ok,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "base_sha256_16": hashlib.sha256(src.encode("utf-8")).hexdigest()[:16],
        "patches": results,
    }
    if ok:
        with open(TARGET, "w", encoding="utf-8", newline="\n") as f:
            f.write(new)
        out = new.encode("utf-8")
        status["new_sha256_16"] = hashlib.sha256(out).hexdigest()[:16]
        status["new_size"] = len(out)
        status["new_lines"] = new.count("\n")
        print("patched OK:", status["new_sha256_16"], status["new_size"], "bytes")
    else:
        print("patched FAILED:", json.dumps(results, ensure_ascii=False))
    with open(STATUS, "w", encoding="utf-8", newline="\n") as f:
        json.dump(status, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
