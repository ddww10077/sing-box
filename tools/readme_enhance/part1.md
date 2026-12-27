> **本段是 ddww10077 fork 的增强说明与保姆级教程；下方原文是上游 [fscarmen/sing-box](https://github.com/fscarmen/sing-box) 的完整 README，两者冲突时以本段为准。**

## 0.本仓库增强说明（ddww10077 fork 版）

本仓库是 [fscarmen/sing-box](https://github.com/fscarmen/sing-box) 的 fork：原版功能、菜单、交互一概不变，只针对「国内 VPS 直连 GitHub / Cloudflare 不稳」的几个常见翻车点做了一版**环境自适应**改造。补丁打在 `sing-box.sh` 上（脚本见 [`tools/patch_singbox.py`](tools/patch_singbox.py)、[`tools/patch_shortcut_url.py`](tools/patch_shortcut_url.py)，由 GitHub Actions 自动执行并提交回来；`opt_status.json` 是最近一次打补丁的结果记录）。

| # | 原版的坑 | 本仓库的改法 |
| --- | --- | --- |
| 1 | REALITY 伪装域名（SNI）写死 `addons.mozilla.org`，国内机连不上它，REALITY 握手永远失败 | 安装时自动探测：按 `addons.mozilla.org` → `www.apple.com` → `www.taobao.com` → `www.qq.com` → `www.microsoft.com` 顺序，选第一个能完成 **TLS1.3 + X25519** 握手的域名；全失败兜底 `www.taobao.com`。海外机通常选中 `addons.mozilla.org`，国内机通常选中 `www.apple.com` 或 `www.taobao.com`。可在 config.conf 写 `REALITY_SNI='域名'` 手动指定 |
| 2 | TUN 模式里 `geosite-openai` 用 remote 规则集，sing-box 启动时去 GitHub 拉 `.srs` 拉不到就 FATAL，服务无限崩溃重启 | 安装时就把 `geosite-openai.srs` 下载到 `/etc/sing-box/geosite-openai.srs`（校验文件头 `SRS`），配置里改成 `"type":"local"` 的本地规则集；下载失败或系统没 TUN 就直接不用这个规则集，绝不再拖垮主进程 |
| 3 | 版本探测 wget `--timeout=3`，网络稍慢就误判失败 | 三处版本探测超时放宽到 15 秒 |
| 4 | 每次 `sb -d` / `-N` / `-S` / `-A` / `-V` 之前都要先跑一遍 `check_cdn` 探测（直连 raw.githubusercontent.com 与 cloudflared releases），断网或被墙就卡在那 | 这些管理类命令直接跳过 CDN 探测（安装流程不受影响） |
| 5 | 挂着 `http_proxy/https_proxy/all_proxy` 安装时，自动探测到的"服务器 IP"其实是代理出口 IP，静默写进节点 → 节点全废 | 检测到代理环境变量、而你却没有显式指定 `SERVER_IP` 时直接报错，提示去 config.conf 填真实公网 IP |
| 6 | 装完后的 `sb` 快捷命令（`/etc/sing-box/sb.sh`）拉的是上游 fscarmen 的脚本 | `sb` 改为拉本仓库 main 的 `sing-box.sh`（同样带以上优化） |

> 注意第 6 条：`sb` 每次运行都要去 GitHub raw 拉一次脚本。国内机如果 raw 不通，`sb` 本身也要在代理/隧道环境下才能用（见 0.3 节最后的「本地脚本法」）。

## 0.1 安装脚本（ddww10077 版）

**① 交互式安装（推荐对照 0.2 / 0.3 教程一步步来）**

```
bash <(wget -qO- https://raw.githubusercontent.com/ddww10077/sing-box/main/sing-box.sh)
```

**② 配合配置文件一键非交互安装**

先下载配置文件（模板里每项都有中英文注释）：

```
wget -O config.conf https://raw.githubusercontent.com/ddww10077/sing-box/main/config.conf
```

用 `vim config.conf`（或 `nano config.conf`）按注释填好——新手至少把 `SERVER_IP` 看一眼——再执行：

```
bash <(wget -qO- https://raw.githubusercontent.com/ddww10077/sing-box/main/sing-box.sh) -f config.conf
```

**③ 原版极速安装（不提问，直接装全部 13 个协议 + 订阅，不推荐新手）**

中文版：

```
bash <(wget -qO- https://raw.githubusercontent.com/ddww10077/sing-box/main/sing-box.sh) -l
```

英文版把 `-l` 换成 `-k`。另外 `-c` = 强制中文界面（配合交互安装，跳过语言选择）。

**装好之后**，脚本会生成 `sb` 命令，之后任何操作都可以敲 `sb` 进菜单：`sb -n` 看节点、`sb -d` 改配置、`sb -r` 增删协议、`sb -u` 卸载。

### 安装前准备（国内/国外通用）

1. **系统**：Debian 11/12、Ubuntu 20.04/22.04/24.04 这类 LTS 最稳（脚本还支持 CentOS / Alpine / Armbian / Fedora / Arch）。建议用干净的系统，别和其他代理脚本混装。
2. **root 登录**：不是 root 先 `sudo -i`。
3. **确认有 wget**：没有的话，Debian/Ubuntu 执行 `apt-get update && apt-get install -y wget`；CentOS 执行 `yum install -y wget`。
4. **安全组 / 防火墙放行入站端口**（到云厂商控制台——阿里云/腾讯云/AWS/Oracle 的「安全组」或「防火墙」里加规则）：
   - 你安装时填的**起始端口**（单协议就是这一个；多协议是连续的 N 个）；
   - 选了「订阅」或 Argo 的，还要放行**Nginx 端口**（安装时填/随机给的那个，`sb -n` 的订阅地址里也能看到）；
   - 协议类型 **TCP 和 UDP 都放行**最省心（Reality/Trojan/WS 走 TCP；Hysteria2、TUIC 走 UDP）。
5. **系统时间要准**（REALITY 对时间敏感）：`timedatectl` 看 NTP 是否 active，没开就 `timedatectl set-ntp true`。
