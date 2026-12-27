# 【Sing-box 全家桶】

<!-- ddww10077-enhance:start -->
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

## 0.2 国外 VPS 保姆级教程（交互安装逐项说明）

> 适用：海外 / 香港 / 新加坡 / 日本等能直连 GitHub 的 VPS。国内 VPS 请直接看 0.3 节（只多一步代理隧道，交互问答完全一样）。
> 下文假设 VPS 公网 IP 是 `1.2.3.4`、SSH 端口 `22`，请换成你自己的。

### 第 1 步：登录 VPS

在自己电脑的终端（Windows 用 PowerShell 或 Windows Terminal）里执行：

```
ssh root@1.2.3.4
```

回车后输入 root 密码（输入时屏幕不显示任何字符，这是正常的，输完直接回车）。SSH 端口不是 22 的加 `-p`，例如：

```
ssh root@1.2.3.4 -p 50694
```

首次连接会问 `Are you sure you want to continue connecting (yes/no/[fingerprint])?`，输入 `yes` 回车。登录成功后提示符会变成 `root@xxx:~#` 之类。

### 第 2 步：运行安装脚本

```
bash <(wget -qO- https://raw.githubusercontent.com/ddww10077/sing-box/main/sing-box.sh)
```

脚本会先自动做一轮检测（系统、架构、依赖、出口 IP），屏幕上滚几行字，不需要操作。随后开始逐项提问，**下面把每一屏都讲清楚**。

### 第 3 步：逐屏交互说明

**（1）语言选择**

```
Language:
 1. English (default)
 2. 简体中文
请选择:
```

输入 **2** 再回车 → 中文界面。⚠️ **直接回车 = 英文**（默认是 1），很多新手栽在这。
嫌麻烦可以安装命令末尾加 `-c` 跳过这步（强制中文）。

**（2）主菜单（未安装状态）**

```
1.  极速安装模式 (所有协议 + 订阅) (sb -l)
2.  安装 Sing-box + Argo + 订阅 ( 额外依赖: nginx )
3.  安装 Sing-box + Argo ( 额外依赖: nginx )
4.  安装 Sing-box + 订阅 ( 额外依赖: nginx )
5.  安装 Sing-box
6.  升级内核、安装BBR、DD脚本 (sb -b)
7.  安装 ArgoX 脚本 (argo + xray) [https://github.com/fscarmen/argox]
8.  安装 sba 脚本 (argo + sing-box) [https://github.com/fscarmen/sba]
9.  安装 TCP brutal
0.  退出
请选择:
```

| 选项 | 含义 | 新手建议 |
| --- | --- | --- |
| 1 | 一键装全部 13 个协议 + 订阅（还会尝试开 Argo 临时隧道） | ❌ 不推荐：端口一大串、出问题难排查 |
| 2 | Sing-box + Argo 隧道 + 订阅 | VPS 的 IP/端口被墙、只能靠 Cloudflare 中转时用 |
| 3 | Sing-box + Argo 隧道（不要订阅） | 同上，且不需要客户端订阅 |
| **4** | **Sing-box + 订阅（nginx）** | ✅ **推荐**：直连 VPS + 一条订阅地址导入所有客户端 |
| 5 | 只装 Sing-box，不装订阅 | 只想要一条 `vless://...` 链接、复制走就完事 |
| 6~9 | 第三方脚本（换内核/BBR、ArgoX、sba、TCP brutal） | ❌ 新手别碰 |

这里输入 **4** 回车（下文按「选 4 + 只装 VLESS + Reality 一个协议」的路线讲）。

**（3）选协议**

```
多选需要安装的协议(比如 hgbd)，输入顺序决定端口分配，订阅节点按端口升序排列:
  a. all (默认)
 b. XTLS + reality
 c. hysteria2
 d. tuic
 e. ShadowTLS
 f. shadowsocks
 g. trojan
 h. vmess + ws
 i. vless + ws + tls
 j. H2 + reality
 k. gRPC + reality
 l. AnyTLS
 m. naive
 n. Snell v6
请选择:
```

- 输入字母组合（如 `b`、`bg`、`bc`）；**输入顺序决定端口顺序**：先 b 后 g → b 用起始端口，g 用下一个。
- ⚠️ **直接回车 = a = 装全部 13 个协议**，新手千万别回车。
- 新手推荐 **`b`**（VLESS + Reality：抗封锁最好、不用域名、全平台客户端都支持）。
- 想加个 Hysteria2（UDP，速度快但部分宽带会限制 UDP）就输 `bc`。

**（4）起始端口**

```
 1 . XTLS + reality
请输入开始的端口号。必须是 100 - 65520，需要连续1个空闲的端口 (默认为: 8881):
```

- 直接回车 = 8881。
- 从起始端口起、连续的 N 个端口（N = 你选的协议数）都要空闲；被占用会红字提示「正在使用中的端口」，换一个即可。
- 记住这个端口，安全组要放行。

**（5）Nginx 端口**（只有选 2/3/4 或带订阅/Argo 时才会问）

```
请输入 nginx 端口号，必须是 100 - 65520 (默认为: 43127):
```

脚本会随机算一个空闲端口作默认值，**直接回车**即可（想固定就输一个 100-65520 的端口）。这个端口也要在安全组放行（订阅地址里就是它）。

**（6）服务器地址**

```
请输入服务器地址（IP 或域名）(默认为: 1.2.3.4):
```

- 默认值 = 脚本探测到的本机公网 IP。**没走代理的话直接回车**。
- 也可以填域名（DDNS；NAT 小鸡公网 IP 天天变时用域名）。
- 如果这台机器挂了代理、或出口 IP 和真实 IP 不一致（见 0.3 节），**必须手动输入真实公网 IP**，否则节点地址就是错的。

**（7）REALITY 私钥**（选了 b / j / k 才会问）

```
请输入 reality 的密钥(privateKey)，跳过则随机生成:
```

**直接回车** = 随机生成（推荐）。要固定就粘贴 43 位 base64url 私钥。

**（8）Hysteria2 子选项**（选了 c 才会问）

先提示「Hysteria2 Realm 与端口跳跃不能同时使用（二选一）……」，然后：

```
Hysteria2 Realm 适用于回国或者没有公网入口的机器；
有公网入口时不建议使用。是否启用？[y/N] (默认为 N):
```

- **直接回车 = N**（有公网 IP 的 VPS 不要开 Realm）。
- 回车后问端口跳跃：

```
请输入端口范围，例如 50000:51000，如要禁用请留空:
```

**留空回车 = 禁用**（新手推荐）。想开就填 `50000:51000` 这种（范围在 10000-65535 内、不能和别的服务冲突），并且安全组要对这一整段放行 UDP。

**（9）WebSocket 系列选项**（选了 h / i 才有）

- 选了 Argo（菜单 2 / 3）时会问：

```
请输入 Argo 域名 (如果没有，可以跳过以使用 Argo 临时域名):
```

  **直接回车 = Cloudflare 临时隧道**（`trycloudflare.com`，每次重启域名会变）；有固定域名就填域名，接着粘贴 Cloudflare 给的 Token / Json / API 值。

- 没选 Argo 时会问 `请输入 VMESS 域名:` / `请输入 VLESS 域名:`（把你自己域名解析到这台 VPS），然后让你选优选 CDN：

```
 1. openai.com
 2. staticdelivery.nexusmods.com
 3. www.shopify.com
 ...
请选择或者填入优选地址（域名 / IPv4 / [IPv6]，可选 :端口），默认为 openai.com:
```

  输序号，或直接回车用默认 `openai.com`。

**（10）UUID**

```
请输入 UUID (默认为: 6f8e2c1a-0b3d-4f5e-9a7b-2c4d6e8f0a1b):
```

**直接回车** 用随机 UUID（推荐）；装完忘了也没事，`sb -n` 随时看。自己填的话必须是 36 位标准 UUID（8-4-4-4-12 十六进制）。

**（11）节点名称**

```
请输入节点名称 (默认为: 🇺🇸 hostname):
```

**直接回车** 用默认（旗帜 emoji + 主机名）；想改名就输，支持 emoji。

**（12）自动安装阶段（不用操作）**

接下来脚本自动跑，屏幕会依次出现：

- 绿色 `[auto-opt] Reality SNI: xxx` —— 本仓库增强版自动选中的 REALITY 伪装域名（海外机一般是 `addons.mozilla.org`）；
- `下载 Sing-box 中，请稍等 ...` → 校验配置 → 启动服务；
- `Sing-box 开启 成功`（选了 Argo 还会有 `Argo 开启 成功`）；
- 最后把**节点链接（vless://…）、订阅地址、二维码**全部打印出来。

把 `vless://...` 整行或订阅地址复制走即可。这些内容同时保存在 `/etc/sing-box/list`，订阅文件在 `/etc/sing-box/subscribe/`。

### 第 4 步：装完以后——`sb` 菜单

以后 SSH 登录后敲 `sb` 回车，进入主菜单（已安装状态）：

```
1 .  查看节点信息 (sb -n)
2 .  关闭 Sing-box (sb -s)        ← 当前是开启就显示"关闭"，反之显示"开启"
3 .  关闭 Argo (sb -a)
4 .  更换 Argo 隧道 (sb -t)
5 .  修改节点配置 (sb -d)
6 .  同步 Sing-box 和 Argo 至最新版本 (sb -v)
7 .  升级内核、安装BBR、DD脚本 (sb -b)
8 .  增加 / 删除协议 (sb -r)
9 .  卸载 (sb -u)
10.  安装 ArgoX 脚本 (argo + xray) [https://github.com/fscarmen/argox]
11.  安装 sba 脚本 (argo + sing-box) [https://github.com/fscarmen/sba]
12.  安装 TCP brutal
0 .  退出
请选择:
```

| 选项 | 干嘛的 |
| --- | --- |
| 1 / `sb -n` | 重新打印全部节点链接、订阅地址、二维码（忘了复制就回来找它） |
| 2 / `sb -s` | 启停 Sing-box 服务 |
| 3 / `sb -a` | 启停 Argo 隧道服务 |
| 4 / `sb -t` | 换 Argo 隧道（域名 / Token / Json） |
| 5 / `sb -d` | 改配置：优选域名、**Reality SNI**、监听端口、Nginx 端口、节点名称、UUID、服务器地址、客户端指纹、动态订阅、WARP 账户、自定义路由等 |
| 6 / `sb -v` | 把 sing-box / cloudflared 升到最新版 |
| 8 / `sb -r` | 给已有安装加协议 / 删协议（不用重装） |
| 9 / `sb -u` | 卸载干净 |

### 第 5 步：把节点导入客户端

- **订阅（推荐）**：V2rayN / Clash Verge Rev / 小火箭 Shadowrocket / Throne / sing-box 官方客户端 → 「新建订阅」→ 粘贴 `sb -n` 里的订阅地址 → 更新订阅。
- **单链接**：复制整行 `vless://...` → 客户端「从剪贴板导入」；手机可直接扫终端里打印的二维码。
- 选中节点 → 做一次连通性测试 → 能通就收工。

### 第 6 步：装完自检（可选）

看服务状态：

```
systemctl status sing-box --no-pager
```

出现 `Active: active (running)` 即正常。看端口有没有在监听：

```
ss -lntup | grep sing-box
```

（端口换成你装的）能看到监听就说明服务正常、本机防火墙也没拦；**本机在听但客户端连不上，九成是云厂商安全组没放行**。

在 VPS 上看外网通不通：

```
curl -I --max-time 8 https://www.gstatic.com/generate_204
```

返回 `HTTP/2 204` 说明 VPS 出网正常（节点最终好不好用以客户端实测为准）。

## 0.3 国内 VPS 保姆级教程（GitHub 直连不通时的做法）

国内机房（如阿里云北京、腾讯云等）的 VPS 往往**连不上 GitHub raw（raw.githubusercontent.com）**：直接跑安装命令会卡在 `Connecting to raw.githubusercontent.com` 或超时；而且脚本内部还要从 GitHub 下载 sing-box 二进制、jq、订阅模板等，光把脚本本身弄进去还不够。

**思路**：在你自己的电脑上开代理（Clash Verge / v2rayN 等），用 SSH 的**反向隧道**把电脑的代理端口"借"给 VPS，让 VPS 在安装的这几分钟里借你的代理下载；装完之后节点服务独立运行，不再依赖这个代理。

> 以下假设：VPS IP `47.95.158.215`、SSH 端口 `50694`、你电脑上的代理混合端口 `127.0.0.1:7897`（Clash Verge 默认）。请换成你自己的实际值。

### 第 1 步：电脑上开好代理

Clash Verge 打开（至少确认它的混合端口在监听，默认 7897；v2rayN 默认 10808 之类）。先确认本机浏览器能正常走代理上网。

### 第 2 步：带着反向隧道 SSH 登录 VPS

在**你自己电脑**的 PowerShell 里执行（是你电脑，不是 VPS）：

```
ssh -R 17897:127.0.0.1:7897 root@47.95.158.215 -p 50694
```

- `-R 17897:127.0.0.1:7897` 的意思：在 VPS 上开一个 `127.0.0.1:17897` 端口，转发到**你电脑**的 `127.0.0.1:7897`（即你的代理）。`17897` 只是 VPS 上一个随便挑的本地端口，不冲突即可。
- 登录成功后**这个 SSH 窗口别关**（关了隧道就断）。

### 第 3 步：在 VPS 里导出代理环境变量

在刚才登录进去的那个 VPS 终端里逐条执行：

```
export http_proxy=http://127.0.0.1:17897
```

```
export https_proxy=http://127.0.0.1:17897
```

```
export all_proxy=socks5h://127.0.0.1:17897
```

验证隧道通没通（在 VPS 里执行）：

```
curl -sI --max-time 10 https://raw.githubusercontent.com/ddww10077/sing-box/main/sing-box.sh | head -1
```

返回 `HTTP/1.1 200 OK` 就说明 VPS 已经通过你的电脑走代理了。⚠️ 这三个 `export` 只对**当前这个 SSH 窗口**有效，断开重登要重新 export。

### 第 4 步：下载配置文件，填好真实 IP（关键！）

```
wget -O config.conf https://raw.githubusercontent.com/ddww10077/sing-box/main/config.conf
```

```
vim config.conf
```

（不熟 vim：`apt-get install -y nano && nano config.conf`，改完 `Ctrl+O` 回车保存、`Ctrl+X` 退出）

**新手只改这三行**：

- `LANGUAGE='c'` —— 中文安装
- `CHOOSE_PROTOCOLS='b'` —— 只装 VLESS + Reality（想交互选择就留空）
- `SERVER_IP='47.95.158.215'` —— **必改！** 填这台 VPS 的真实公网 IP

**为什么 SERVER_IP 必须手填**：你挂着 `http_proxy`，脚本自动探测公网 IP 时走的是代理出口，探测到的是**代理的出口 IP（比如香港）**，不是 VPS 的 IP——之前踩过这个坑。本仓库增强版会直接拦住：没显式给 SERVER_IP 时红字报错退出（原版则会把错误 IP 默默写进节点，节点全废）。

`REALITY_SNI` 留空即可（自动探测，国内机会自动选到 `www.apple.com` 或 `www.taobao.com`）。
`PORT_NGINX` 留空 = 自动挑空闲端口（想固定可填一个 100-65520 的）。

### 第 5 步：执行安装

```
bash <(wget -qO- https://raw.githubusercontent.com/ddww10077/sing-box/main/sing-box.sh) -f config.conf
```

- 带了 `-f config.conf` 所以**全程不提问**，直接开装。
- 也可以不带 `-f` 走交互（跟 0.2 节一样按提示敲），只是**「请输入服务器地址」那一步必须手输 `47.95.158.215`**，千万别回车用默认值。
- 期间会看到绿色 `[auto-opt] Reality SNI: www.apple.com`（或 `www.taobao.com`）——这就是自动选中的伪装域名。
- 装完屏幕会打印节点链接 / 订阅地址；忘了就 `sb -n`。

### 第 6 步：收尾

- 装完后关隧道、关 SSH 窗口都**不影响**已装好的 Sing-box（它是 systemd 守护的服务）。
- 但在国内机上以后敲 `sb` / `sb -n` / `sb -d` 时，`sb` 仍会去 GitHub raw 拉脚本 → 不通 → 还是需要「隧道 + export」。**偷懒办法（推荐）**：趁隧道还通，把脚本在本地存一份：

```
wget -O /root/sing-box.sh https://raw.githubusercontent.com/ddww10077/sing-box/main/sing-box.sh
```

  以后用 `bash /root/sing-box.sh -n` 看节点、`bash /root/sing-box.sh -d` 改配置，效果和 `sb -n` / `sb -d` 一样，**完全不走网络拉脚本**。

### 国内机容易踩的坑（本仓库增强版已处理，了解即可）

| 坑 | 现象 | 谁解决了它 |
| --- | --- | --- |
| SNI 写死 `addons.mozilla.org`（Fastly，国内不通） | 节点看着装好了，客户端一直转圈；日志里没有任何 REALITY 认证成功记录 | 增强版自动挑 SNI → `www.apple.com` / `www.taobao.com` |
| geosite-openai 是 remote 规则集 | sing-box 服务反复崩溃重启，`journalctl -u sing-box` 里 `FATAL ... i/o timeout` | 增强版安装时下载成本地 `.srs`，失败就不挂该规则集 |
| 走代理装 → 自动探测 IP 变成代理出口 IP | 节点链接里地址是海外 IP，怎么连都不通 | 增强版强制手填 SERVER_IP，没填直接报错 |
| 版本探测 3 秒超时 | 「下载最新版本失败」脚本退出 | 超时放宽到 15 秒 |
| `sb -d` 等管理命令先跑 CDN 探测 | 断网/被墙时卡半天甚至死掉 | 管理类命令跳过 CDN 探测 |

## 0.4 注意事项

### 端口与网络
- **安全组 / 防火墙**：云厂商控制台的「安全组 / 防火墙」（入方向）必须放行你装的端口 + Nginx 端口（若启用订阅 / Argo）。协议 TCP/UDP 都放行最省心。VPS 系统自带的 ufw / firewalld，脚本会自动放行，一般不用手管。
- **端口占用**：从起始端口起的连续 N 个端口（N = 选的协议数）都要空闲，脚本会检测并提示「正在使用中的端口」。
- 选了 **Hysteria2 端口跳跃** 的话，跳跃范围整段 UDP 都要在安全组放行。
- 别和其他代理脚本 / 服务共用端口；也别装过旧版脚本的机器上反复叠装——卸载用 `sb -u`。

### 关于 REALITY SNI（本仓库增强重点）
- 安装时自动按顺序探测 `addons.mozilla.org → www.apple.com → www.taobao.com → www.qq.com → www.microsoft.com`，取第一个 **TLS1.3 + X25519** 握手成功的；全部失败兜底 `www.taobao.com`。安装日志里的 `[auto-opt] Reality SNI: xxx` 就是结果。
- 想手动指定：config.conf 里写 `REALITY_SNI='www.taobao.com'`（或 `export REALITY_SNI=域名` 后再跑脚本）。
- **不要用 `www.bing.com` / `www.baidu.com` 当 SNI**：bing 在国内解析到 202.89.233.100/101，只支持 TLS1.2；百度同理——REALITY 只认 TLS1.3。
- 装完想换 SNI：`sb -d` → 选「Reality SNI」项。若你手工改 `/etc/sing-box/conf/*reality_inbounds.json`，记得同步 `/etc/sing-box/list` 与 `/etc/sing-box/subscribe/` 下的文件，再 `systemctl restart sing-box`。
- 海外机自动会选 `addons.mozilla.org`（首选）；如果你这台连它也抽风，用 `sb -d` 或 `REALITY_SNI` 换成 `www.apple.com`。

### 关于 geosite-openai 与 TUN
- 增强版安装时把 `geosite-openai.srs` 下到 `/etc/sing-box/geosite-openai.srs` 并校验文件头 `SRS`，配置里用 `"type":"local"` 本地规则集。
- 下载失败、或系统不支持 TUN：自动跳过该规则集（再也不会出现「启动时拉 remote rule_set 失败 → FATAL 崩溃循环」）。
- 想手动补：把 `geosite-openai.srs` 放到 `/etc/sing-box/geosite-openai.srs` 并在 route 配置里用 local 路径（或重装一遍）。
- OpenVZ 等不支持 TUN 的机器脚本会自动识别，不存在 TUN 相关问题。

### 关于代理安装（国内机重点）
- 走 `http_proxy / https_proxy / all_proxy` 安装时**必须**显式 `SERVER_IP`，否则新脚本直接报错（见 0.3 第 4 步）。
- 隧道窗口 / 代理 export 关了不影响已装好的服务，只影响之后敲 `sb`（重新 export 即可，或用 0.3 的本地脚本法）。
- 不需要给 VPS 配全局代理，`export` 只作用于当前 shell。

### 关于仓库自动打补丁（GitHub Actions）
- 本仓库的 `sing-box.sh` 是 `tools/patch_singbox.py` + `tools/patch_shortcut_url.py` 在 GitHub Actions 里打好补丁后由机器人提交回来的（提交记录里 `github-actions[bot]` 那条）。`opt_status.json` 记录最近一次打补丁的结果（各补丁是否命中、打完的 SHA256、字节数）。
- **什么时候要手动补跑**：你点了 GitHub 的 **Sync fork** 同步上游后，上游会覆盖 `sing-box.sh` 成未打补丁的原版 → 去仓库 **Actions → auto-opt sing-box.sh → Run workflow（Branch 选 main）**，十几秒后机器人自动重新打补丁并提交回来（README 的同步同理：Actions → readme-sync → Run workflow）。
- 如果上游大改导致补丁锚点对不上：workflow 会**报错失败且不改动任何文件**（fail-safe，不会把脚本弄坏），等 `tools/` 里的补丁脚本更新即可。
- 不要去 Re-run 历史里失败的那几条旧记录（它们跑在旧 commit 上，重跑还是失败）。

### 日常运维
- 看状态：`systemctl status sing-box --no-pager`；看日志：`journalctl -u sing-box -n 50 --no-pager`。
- **临时开 trace 日志查 REALITY**：编辑 `/etc/sing-box/conf/00_log.json`，`"level":"trace"` 并加 `"output":"/etc/sing-box/logs/box.log"` → `systemctl restart sing-box` → `grep -E "REALITY|Authentication" /etc/sing-box/logs/box.log` → 查完记得改回 `"level":"error"` 并清空日志（`: > /etc/sing-box/logs/box.log`），trace 日志非常占磁盘。
- 升级：`sb -v`；改配置：`sb -d`；加协议：`sb -r`；卸载：`sb -u`。
- 备份：`/etc/sing-box/` 目录就是全部配置 + 节点链接（可 `tar czf` 备份）。
- 时间：REALITY 对时间敏感，`timedatectl` 确认 NTP 已同步。

## 0.5 常见问题 FAQ

| 现象 | 原因 / 解决 |
| --- | --- |
| `wget: command not found` | 先装 wget：`apt-get update && apt-get install -y wget`（CentOS 用 yum） |
| 安装命令卡在 `Connecting to raw.githubusercontent.com` | 国内机直连 GitHub raw 不通 → 走 0.3 节（SSH -R 隧道 + export 代理） |
| 红字 `[auto-opt] 检测到 http_proxy/https_proxy/all_proxy 环境变量…` | 代理环境安装但没给 SERVER_IP：去 config.conf 填 `SERVER_IP='真实IP'`，或交互安装时手输真实 IP |
| `Sing-box 开启 失败` / 服务反复重启 | `journalctl -u sing-box -n 80 --no-pager` 看报错；最常见的是网络拉取失败，增强版已修掉 geosite-openai remote 那条 |
| 节点装好了，客户端测速一直转圈 | 依次查：① 云安全组放行没有 ② 客户端与服务器时间差 ③ `journalctl` 里有没有 REALITY 记录 ④ 用 `sb -d` 换个 SNI 试 |
| `sb: command not found` | 没装完或装失败；重跑安装脚本，装好会 `ln -sf /etc/sing-box/sb.sh /usr/bin/sb` |
| `sb -n` / `sb -d` 卡住不动 | `sb` 每次都去 GitHub raw 拉脚本，国内机 raw 不通就这样 → 用 0.3 的本地脚本法：`bash /root/sing-box.sh -n` |
| 忘了订阅地址 / UUID | `sb -n`；或直接看 `/etc/sing-box/list` |
| 用 `sb -d` 改了端口后连不上 | 安全组也要同步放行新端口（改端口会热加载配置，不用重启） |
| 想推倒重来 | `sb -u` 卸载干净，再跑安装脚本 |

<!-- ddww10077-enhance:end -->

* * *

# 目录

- [0.本仓库增强说明（ddww10077 fork 版）](README.md#0本仓库增强说明ddww10077-fork-版)
  - [0.1 安装脚本（ddww10077 版）](README.md#01-安装脚本ddww10077-版)
  - [0.2 国外 VPS 保姆级教程（交互安装逐项说明）](README.md#02-国外-vps-保姆级教程交互安装逐项说明)
  - [0.3 国内 VPS 保姆级教程（GitHub 直连不通时的做法）](README.md#03-国内-vps-保姆级教程github-直连不通时的做法)
  - [0.4 注意事项](README.md#04-注意事项)
  - [0.5 常见问题 FAQ](README.md#05-常见问题-faq)
- [1.更新信息](README.md#1更新信息)
- [2.项目特点](README.md#2项目特点)
- [3.Sing-box for VPS 运行脚本](README.md#3sing-box-for-vps-运行脚本)
  - [交互输入快捷键](README.md#交互输入快捷键)
- [4.无交互极速安装](README.md#4无交互极速安装)
- [5.Json Argo Tunnel 获取 (推荐)](README.md#5json-argo-tunnel-获取-推荐)
- [6.Token Argo Tunnel 方案设置任意端口回源以使用 CDN](README.md#6token-argo-tunnel-方案设置任意端口回源以使用-cdn)
- [7.使用 Cloudflare API 自动创建 Argo](README.md#7使用-cloudflare-api-自动创建-argo)
- [8.Vmess / Vless 方案设置任意端口回源以使用 CDN](README.md#8vmess--vless-方案设置任意端口回源以使用-cdn)
- [9.Docker 和 Docker compose 安装](README.md#9docker-和-docker-compose-安装)
- [10.Throne 设置 shadowTLS 方法](README.md#10throne-设置-shadowtls-方法)
- [11.主体目录文件及说明](README.md#11主体目录文件及说明)
- [12.自签证书在不同客户端中的处理方式对比](README.md#12自签证书在不同客户端中的处理方式对比)
- [13.鸣谢下列作者的文章和项目](README.md#13鸣谢下列作者的文章和项目)
- [14.感谢赞助商](README.md#14感谢赞助商)
- [15.免责声明](README.md#15免责声明)
- [16.开源证书](README.md#16开源证书)


* * *
## 1.更新信息
2026.12.23 v1.3.33 Quick tunnel domain watcher: for ad-hoc (trycloudflare.com) tunnels, the argo daemon now runs a built-in watcher that detects the domain change after a cloudflared restart and refreshes the subscription automatically (sb -n) within 30s, no manual action needed; the watcher lifecycle follows the argo service and is removed when switching to token/Json tunnels; existing installs using a quick tunnel need a reinstall to get this feature; 临时隧道域名守护：临时隧道（trycloudflare.com）在 argo 守护内嵌 watch，cloudflared 重启导致域名变化后 30 秒内自动刷新订阅（sb -n），无需手动干预；watch 跟随 argo 服务开停，切换到 Token/Json 隧道后自动移除；旧版本使用临时隧道的用户需重装以获得该功能

2026.12.10 v1.3.32 Support changing the nginx port in `sb -d`: the Cloudflare tunnel origin, subscription and WebSocket nodes follow the new port; try / Json tunnels sync the origin and restart argo automatically, token tunnels prompt the Cloudflare dashboard; 支持 -d 修改 nginx 端口：Cloudflare 隧道回源、订阅与 WebSocket 节点随之更新，临时 / Json 隧道自动同步回源并重启 argo，Token 隧道提示在 Cloudflare 面板修改

2026.11.17 v1.3.31 1. Add dynamic subscription (render subscription by request Host): a post-install feature, available via `sb -d` only after a fresh install with subscription enabled. Direct node servers follow the access address (IPv4/IPv6/Domain/Tunnel), supporting multi-IP servers and IPv6 address pools; 2. Add the `--SUBSCRIBE` installation argument (`true`=enable subscriptions (default), `false`=disable subscriptions, `dynamic`=enable subscriptions and enable dynamic subscription immediately after installation); the `SUBSCRIBE` setting in the `-f` configuration file works the same way; 3. Add TLS and SNI to VMess client configurations for Clash, V2rayN, Throne, ShadowRocket and sing-box clients; 新增动态订阅（按请求 Host 实时渲染）：安装后功能，需先完成新安装并开启订阅，再通过 `sb -d` 添加；直连节点 server 跟随访问地址（IPv4/IPv6/域名/固定隧道），适配多 IP 机器与 IPv6 地址池; 2. 新增 `--SUBSCRIBE` 安装传参（三值：`true`=开启订阅（默认）、`false`=关闭、`dynamic`=开启订阅并安装后立即开启动态订阅），`-f` 配置文件中 `SUBSCRIBE` 同效; 3. VMess 客户端配置增加 TLS 和 SNI，覆盖 Clash、V2rayN、Throne、ShadowRocket 与 sing-box 客户端

2026.11.07 v1.3.30 Add Snell v6 inbound with V2rayN, Throne, Clash Verge, Shadowrocket and sing-box client configuration output; 新增 Snell v6 入站，并输出 V2rayN、Throne、Clash Verge、Shadowrocket 和 sing-box 客户端配置

2026.10.31 v1.3.29 Hysteria2 流量不再通过 WARP 出站，存量 Hysteria2 专属 WARP 路由自动清理；Hysteria2 Realm 功能保持不变

<details>
    <summary>历史更新 history（点击即可展开或收起）</summary>
<br>

>2026.10.22 v1.3.28 sync cloudflared (Argo) in [sb -v], independent from sing-box https://github.com/fscarmen/sing-box/issues/364; [sb -v] 支持同步升级 cloudflared (Argo)，与 Sing-box 相互独立 https://github.com/fscarmen/sing-box/issues/364
>
>2026.10.13 v1.3.27 [sb -d]: switch XTLS reality between xtls-rprx-vision and multiplex; [sb -d] 添加 XTLS reality 的 xtls-rprx-vision 与多路复用相互切换
>
>2026.10.13 v1.3.26 1. Fix the firewall allow rules being appended after an existing `REJECT`/`DROP` rule on the `INPUT` chain, which left node and `nginx` ports unreachable on images such as Oracle OCI and OpenVZ; the rules are now inserted before the first `REJECT`/`DROP` rule https://github.com/fscarmen/sing-box/issues/353; 2. Fix occasional empty version detection when checking for `sing-box` updates, which could abort installation or upgrade; the version is now read from the lightweight `releases.atom` feed first, with the GitHub API as fallback https://github.com/fscarmen/sing-box/issues/355; 3. Enable `readline` line editing on interactive inputs: arrow keys move the cursor, `Home` / `End` and `Ctrl+A` / `Ctrl+E` jump to line start / end, `Ctrl+W` deletes the previous word, `Ctrl+U` clears to line start, `Ctrl+K` deletes to line end, `Ctrl+Y` undoes the last deletion, `Ctrl+L` clears the screen; editing keys are no longer inserted into the value https://github.com/fscarmen/sing-box/pull/357#issuecomment-6137941771; 4. Make the uninstall path fully offline: `sb -u` no longer runs CDN detection and no longer pre-downloads subscription templates, binaries or `cloudflared`, so it completes immediately on hosts that cannot reach GitHub https://github.com/fscarmen/sing-box/issues/358; 5. update GitHub proxy CDN endpoints https://github.com/fscarmen/sing-box/issues/359; 1. 修复入站放行规则被追加到 `INPUT` 链已有的 `REJECT`/`DROP` 规则之后，导致甲骨文 OCI、OpenVZ 等镜像上节点端口与 `nginx` 端口无法访问的问题；放行规则现改为插入到第一条 `REJECT`/`DROP` 规则之前 https://github.com/fscarmen/sing-box/issues/353; 2. 修复检测 `sing-box` 更新时偶尔取不到最新版本号、导致安装或升级中断的问题；改为优先从体积很小的 `releases.atom` 获取，GitHub API 作为兜底 https://github.com/fscarmen/sing-box/issues/355; 3. 交互输入启用 `readline` 行编辑：方向键移动光标，`Home` / `End` 与 `Ctrl+A` / `Ctrl+E` 跳到行首 / 行尾，`Ctrl+W` 删除光标前一个词，`Ctrl+U` 清空到行首，`Ctrl+K` 删除到行尾，`Ctrl+Y` 撤销上一次删除，`Ctrl+L` 清屏；编辑键不再被当作内容插入输入值 https://github.com/fscarmen/sing-box/pull/357#issuecomment-6137941771; 4. 卸载流程完全离线化：`sb -u` 不再执行 CDN 探测，也不再预下载订阅模板、二进制与 `cloudflared`，GitHub 不可达时也能立即完成卸载 https://github.com/fscarmen/sing-box/issues/358; 5. 更换 GitHub 代理与 CDN 加速节点 https://github.com/fscarmen/sing-box/issues/359
>
>2026.09.16 v1.3.25 Add Hysteria2 ignore_client_bandwidth toggle in [sb -d], default off; [sb -d] 新增 Hysteria2 ignore_client_bandwidth 开关，新安装默认关闭
>
>2026.08.21 v1.3.24 1. Add no-TUN environment support; 2. Fix Alpine OpenRC service stop error; 1. 新增无 TUN 环境支持; 2. 修复 Alpine OpenRC 服务停止误报
>
>2026.08.14 v1.3.23 Force HTTP/2 transport for cloudflared tunnels; cloudflared 隧道统一使用 HTTP/2 传>输
>
>2026.08.11 v1.3.22 make Hysteria2 Realm and port hopping mutually exclusive with confirm prompts in install and [sb -d]; 安装与 [sb -d] 修改链路中 Realm 与端口跳跃互斥，切换前均先提示确认
>
>2026.08.11 v1.3.21 1. Pre-register a fresh WARP account during install with shared-key fallback; 2. [sb -d] Change WARP account with register / manual input, hot-reload via sing-box check + SIGHUP and exit after success; 1. 安装期后台预注册 WARP 账户，失败回退共享密钥; 2. [sb -d] 菜单新增「更换 WARP 账户」，支持重新注册 / 手动输入，sing-box check + SIGHUP 热更成功后退出
>
>2026.08.07 v1.3.20 1. Support independent (non-consecutive) ports per protocol in [sb -d], only available after installation so the install flow stays unchanged; 2. Server address accepts an IP or a domain (use DDNS for NAT VPS whose public IP changes daily); 1. [sb -d] 支持为各协议设置独立（非连续）端口，仅在安装后修改，不影响常规安装流程; 2. 服务器地址支持填写 IP 或域名（NAT VPS 公网 IP 每日变化时可用 DDNS 域名）
>
>2026.07.31 v1.3.19 Add real-time traffic stats (-n / main menu); 添加实时流量统计 (-n / 主菜单)
>
>2026.07.25 v1.3.18 Add enable/disable subscriptions option in sb -d menu 2. Change v2rayN Hysteria2 Realm config from Finalmask field to ProtoExtraObj; sb -d 菜单新增 「订阅开关」，可随时开启关闭订阅
>
>2026.07.20 v1.3.17 1. Add SIGHUP hot-reload support, replace restart sequences with reload; 2. Force base-config regeneration on upgrade to guarantee sing-box check passes;  1. 新增 SIGHUP 热更支持，用 reload 替换重启流程; 2. 升级时强制重置基础配置至新版格式，保证兼容性
>
>2026.07.16 v1.3.16 1. Add bind_interface option in sb -d menu to bind outbound traffic to a specific NIC; 2. Change v2rayN Hysteria2 Realm config from Finalmask field to ProtoExtraObj; 1. sb -d 菜单新增「指定网络出口」选项，可为出站流量绑定特定网卡; 2. v2rayN 的 Hysteria2 Realm 配置从 Finalmask 字段改为 ProtoExtraObj
>
>2026.07.01 v1.3.15 Add v2rayN Finalmask field for hysteria2 realm subscription output; v2rayN 订阅输出增加 Hysteria2 Realm 的 Finalmask 字段
>
>2026.05.29 v1.3.14 Added optional custom warp route rule management, available after installation via [sb -d] without affecting the main installation flow; 增加可选的自定义 warp 路由规则管理，不影响主程序安装流程，安装后可通过 [sb -d] 按需管理
>
>2026.05.18 v1.3.13 Added top-level http_clients configuration; 增加顶层的 http_clients 配置
>
>2026.05.14 v1.3.12 1. Add Hysteria2 Realm support for machines without public inbound access, with optional WARP-assisted hole punching for strict NAT environments; 2. Realm configuration export is supported for Clash/Mihomo and sing-box clients; 3. Hysteria2 Realm can be enabled or disabled directly via sb -d; 4. Non-interactive installs support --HY2_REALM and --HY2_WARP parameters; 1. 增加 Hysteria2 Realm 支持，适用于没有公网入口的机器，并可选 WARP 辅助打洞; 2. Realm 已支持导出 Clash/Mihomo 和 sing-box 客户端配置; 3. 修改节点配置时可直接开启或关闭 Hysteria2 Realm; 4. 无交互安装支持 --HY2_REALM 与 --HY2_WARP 参数
>
>2026.05.06 v1.3.11 1. Generate v2rayn:// dedicated links for Tuic subscriptions; 2. Generate v2rayn:// dedicated links for AnyTLS subscriptions; 3. Generate v2rayn:// dedicated links for naive http2 and quic modes. Thanks to @DHR60; 1. 为 Tuic 订阅生成 v2rayn:// 专属链接; 2. 为 AnyTLS 订阅生成 v2rayn:// 专属链接; 3. 为 naive http2 和 quic 模式生成 v2rayn:// 专属链接，感谢 @DHR60
>
>2026.04.25 v1.3.10 Added native protocol, but client support is extremely limited, with Shadowrocket offering the best compatibility. For the sing-box core, you must use the -glibc or -musl version according to the requirements; refer to the official documentation for details: https://sing-box.sagernet.org/configuration/outbound/naive/; 增加 native 协议，支持该协议的客户端极少，Shadowrocket 支持最好。sing-box 内核需要按说明使用-glibc 或者 -musl 版本，详见官方说明 https://sing-box.sagernet.org/zh/configuration/outbound/naive/
>
>2026.04.11 v1.3.9 1. remove pre-install UFW blocking logic, fallback to iptables when inactive; 2. avoid unnecessary sing-box restart for CDN / bandwidth / port hopping changes; 3. reduce redundant single-use functions; 1. 移除安装前 UFW 强制校验，inactive 自动回退 iptables; 2. 优选地址 / 带宽 / 端口跳跃修改不再重启 sing-box; 3. 清理单次调用函数，提升结构可读性
>
>2026.04.10 v1.3.8 1. Automatically detect UFW and switch rule management accordingly; 2. Merge the old -p (port change) functionality into -d (config editor), simplifying usage; 3. Remove the standalone -p / -P entry points entirely; 1. 自动检测 UFW 并切换规则管理方式; 2. 将原有 -p（修改端口）功能合并到 -d（配置修改），简化使用方式; 3. 完全移除独立的 -p / -P 入口
>
>2026.04.09 v1.3.7 1. Add support for enabling/disabling Hysteria2 port hopping and modifying port ranges after installation (sb -d); 2. Allow customization of Hysteria2 upload/download bandwidth without reinstalling; 3. Enhance client configuration with proper Hysteria2 bandwidth (up/down) and port hopping parameters; 1. 支持安装后启用/禁用 Hysteria2 端口跳跃，并可修改端口范围 (sb -d); 2. 支持自定义 Hysteria2 上下行带宽，无需重新安装; 3. 完善客户端配置，补充 Hysteria2 上传/下载速率及端口跳跃参数
>
>2026.03.22 v1.3.6 1. Refactor: Support modification after installation (CDN, Reality SNI, node name, UUID/password, server IP); 2. Perf: Rewrite text() with bash nameref and pre-scanned TEXT_NEEDS_EVAL map to eliminate per-call grep subprocesses, significantly reducing repeated string-lookup overhead; 1. 重构：支持安装后多项修改（CDN、Reality SNI、节点名、UUID/密码、服务器 IP）；2. 性能优化：用 bash nameref 和预扫描 TEXT_NEEDS_EVAL 关联数组重写 text() 函数，消除每次调用产生的 grep 子进程，大幅降低字符串查找开销
>
>2026.03.14 v1.3.5 Performance: Optimize concurrent process execution to significantly accelerate script installation. 性能优化：优化并发进程执行，大幅提升脚本安装速度
>
>2026.02.08 v1.3.4 Chore: upgrade SS encryption method to SS-2022 spec; 新装的 Shadowsocks 协议加密方式从 aes-128-gcm 改为 2022-blake3-aes-128-gcm
>
>2026.01.20 v1.3.3 1. Security: In v2rayN, add pinnedPeerCertSha256 for Hysteria2/Trojan to prevent MITM (replaces AllowInsecure); 2. Compatibility: Refactor SFM/SFI/SFA configs for sing-box v1.13.0+; 1. 安全增强：v2rayN 的 Hysteria2/Trojan 支持 pinnedPeerCertSha256 替代 跳过证书验证，防御 MITM 攻击; 2. 适配更新：重构 SFM/SFI/SFA 配置，支持 sing-box v1.13.0+
>
>2025.12.11 v1.3.2 Argo tunnel creation via API. Suitable for users with large-scale deployments, one Token for all. Automatically completed: Create tunnel > DNS configuration > Origin settings. Thanks to [zmlu] for providing the method: https://raw.githubusercontent.com/zmlu/sba/main/tunnel.sh; Argo 隧道新增通过 API 创建，适合大量部署的用户，一个 Token 走天下。自动完成：创建隧道 > DNS 配置 > 回源设置。感谢热心网友 [zmlu] 提供的方法: https://raw.githubusercontent.com/zmlu/sba/main/tunnel.sh
>
>2025.11.12 v1.3.1 1. Reality Configuration Update: In Reality configurations, the original multiplexing (multiplex) has been replaced with xtls-rprx-vision flow control, improving transmission efficiency, reducing latency, and enhancing security. The original configuration conversion script command remains fully compatible and unchanged — `bash <(curl -sSL https://raw.githubusercontent.com/fscarmen/tools/main/vision.sh)`; 2. Quick Install Mode: Added a one-click installation feature that auto-fills all parameters, simplifying the deployment process. Chinese users can use -l or -L; English users can use -k or -K. Case-insensitive support makes operations more flexible; 3. Custom Reality Key Support: In response to user feedback, you can now specify a custom Reality private key via --REALITY_PRIVATE=<privateKey>. The script will automatically compute the corresponding public key using the integrated API. If left blank, it generates a random private-public key pair in real-time; 4. Enhanced HTTP + Reality Support in Clash Clients: Added full compatibility for HTTP + Reality transport in Clash clients, improving connection stability and performance; 1. Reality 配置变更：在 Reality 配置中，将原来的多路复用（multiplex）替换为 xtls-rprx-vision 流控，提升传输效率、降低延迟并增强安全性。原配置转换脚本命令—— `bash <(curl -sSL https://raw.githubusercontent.com/fscarmen/tools/main/vision.sh)` ; 2. 极速安装模式：新增一键安装功能，所有参数自动填充，简化部署流程。中文用户使用 -l 或 -L，英文用户使用 -k 或 -K，大小写均支持，操作更灵; 3. 自定义 Reality 密钥支持：响应用户反馈，现支持通过 --REALITY_PRIVATE=<privateKey> 指定自定义 Reality 私钥，脚本将调用相关 API 自动计算对应公钥。若留空，则实时生成随机公私钥; 4. HTTP + Reality 在 Clash 客户端的增强支持：补充了对 Clash 客户端中 HTTP + Reality 传输方式的完整兼容，提升了连接稳定性和性能
>
>2025.11.10 v1.3.0 Replace multiplex with xtls-rprx-vision flow control in reality configuration. The original configuration conversion script: bash <(curl -sSL https://raw.githubusercontent.com/fscarmen/tools/main/vision.sh); 在 reality 配置中将多路复用 multiplex 替换为 xtls-rprx-vision 流控。原来的配置转换脚本: bash <(curl -sSL https://raw.githubusercontent.com/fscarmen/tools/main/vision.sh)
>
>2025.11.05 v1.2.19 Enhance security by replacing certificate skipping with certificate fingerprint verification; 增强安全性：通过使用证书指纹验证来替代跳过证书检查
>
>2025.08.27 v1.2.18 Add support for AnyTLS URI in v2rayN v7.14.3+, including subscription integration; 支持 v2rayN v7.14.3+，新增 AnyTLS URI，并支持在订阅中使用
>
>2025.04.25 v1.2.17 1. Added the ability to change CDNs online using [sb -d]; 2. Change GitHub proxy; 3. Optimize code; 1. 新增使用 [sb -d] 在线更换 CDN 功能; 2. 更改 GitHub 代理; 3. 优化代码
>
>2025.04.06 v1.2.16 Use OpenRC on Alpine to replace systemctl (Python3-compatible version); 在 Alpine 系统中使用 OpenRC 取代兼容 Python3 的 systemctl 实现
>
>2025.04.05 v1.2.15 Supports output for clients such as Shadowrocket, Clash Mihomo, and Sing-box; 支持小火箭、Clash Mihomo、Sing-box 客户端输出
>
>2025.03.23 v1.2.14 Added support for the AnyTLS protocol. Thanks to [Betterdoitnow] for providing the configuration; 新增对 AnyTLS 协议的支持，感谢 [Betterdoitnow] 提供的配置
>
>2025.03.18 v1.2.13 Compatible with Sing-box 1.12.0-alpha.18+; 适配 Sing-box 1.12.0-alpha.18+
>
>2025.01.31 v1.2.12 In order to prevent sing-box from upgrading to a certain version which may cause errors, add a mandatory version file; 以防止sing-box某个版本升级导致运行报错，增加强制指定版本号文件
>
>2025.01.28 v1.2.11 1. Add server-side time synchronization configuration; 2. Replace some CDNs; 3. Fix the bug of getting the latest version error when upgrading; 1. 添加服务端时间同步配置; 2. 替换某些 CDN; 3. 修复升级时获取最新版本错误的 bu
>
>2024.12.31 v1.2.10 Adapted v1.11.0-beta.17 to add port hopping for hysteria2 in sing-box client output; 适配 v1.11.0-beta.17，在 sing-box 客户端输出中添加 hysteria2 的端口跳跃
>
>2024.12.29 v1.2.9 Refactored the chatGPT detection method based on lmc999's detection and unlocking script; 根据 lmc999 的检测解锁脚本，重构了检测 chatGPT 方法
>
>2024.12.10 v1.2.8 Thank you to the veteran player Fan Glider Fangliding for the technical guidance on Warp's routing! 感谢资深玩家 风扇滑翔翼 Fangliding 关于 Warp 的分流的技术指导
>
>2024.12.10 v1.2.7 Compatible with Sing-box 1.11.0-beta.8+. Thanks to the PR from brother Maxrxf. I've already given up myself; 适配 Sing-box 1.11.0-beta.8+，感谢 Maxrxf 兄弟的 PR，我自己已经投降的了
>
>2024.10.28 v1.2.6 1. Fixed the bug that clash subscription failed when [-n] re-fetches the subscription; 2. vmess + ws encryption changed from none to auto; 3. Replaced a CDN; 1. 修复 [-n] 重新获取订阅时，clash 订阅失效的bug; 2. vmess + ws 加密方式从none改为auto; 3. 更换了一个 CDN
>
>2024.08.06 v1.2.5 Add detection of TCP brutal. Sing-box will not use this module if not installed. 增加 TCP brutal 的检测，如果没有安装，Sing-box 将不使用该模块
>
>2024.05.09 v1.2.4 Add hysteria2 port hopping. Supported Clients: ShadowRocket / NekoBox / Clash; 添加 hysteria2 的跳跃端口，支持客户端: ShadowRocket / NekoBox / Clash
>
>2024.05.06 v1.2.3 Automatically detects native IPv4 and IPv6 for warp-installed machines to minimize interference with warp ip; 对于已安装 warp 机器，自动识别原生的 IPv4 和 IPv6，以减少受 warp ip 的干扰
>
>2024.05.03 v1.2.2 Complete 8 non-interactive installation modes, direct output results. Suitable for mass installation scenarios. You can put the commands in the favorites of the ssh software. Please refer to the README.md description for details. 完善8种无交互安装模式，直接输出结果，适合大量装机的情景，可以把命令放在 ssh 软件的收藏夹，详细请参考README.md 说明
>
>2024.04.16 v1.2.1 1. Fix the bug of dynamically adding and removing protocols; 2. CentOS 7 add EPEL to install nginx; 1. 修复动态增加和删除协议的 bug; 2. CentOS 7 增加 EPEL 软件仓库，以便安装 Nginx
>
>2024.04.12 v1.2.0 1. Add Cloudflare Argo Tunnel, so that 10 protocols, including the transport mode of ws, no longer need to bring our own domain; 2. Cloudflare Argo Tunnel supports try, Json and Token methods. Use of [sb -t] online switching; 3. Cloudflare Argo Tunnel switch is [sb -a], and the Sing-box switch is changed from [sb -o] to [sb -s]; 4. If Json or Token Argo is used, the subscription address is the domain name; 5. For details: https://github.com/fscarmen/sing-box; 1. 增加 Cloudflare Argo Tunnel，让包括传输方式为ws在内的10个协议均不再需要自带域名; 2. Cloudflare Argo Tunnel 支持临时、Json 和 Token 方式，支持使用 [sb -t] 在线切换; 3.  Cloudflare Argo Tunnel 开关为 [sb -a]，Sing-box 开关从 [sb -o] 更换为 [sb -s]; 4. 若使用 Json 或者 Token 固定域名 Argo，则订阅地址则使用该域名; 5. 详细参考: https://github.com/fscarmen/sing-box
>
>2024.04.01 sing-box + argo container version is newly launched, for details: https://github.com/fscarmen/sing-box; sing-box 全家桶 + argo 容器版本全新上线，详细参考: https://github.com/fscarmen/sing-box
>
>2024.03.27 v1.1.11 Add two non-interactive installation modes: 1. pass parameter; 2.kv file, for details: https://github.com/fscarmen/sing-box; 增加两个的无交互安装模式: 1. 传参；2.kv 文件，详细参考: https://github.com/fscarmen/sing-box
>
>2024.03.26 v1.1.10 Thanks to UUb for the official change of the compilation, dependencies jq, qrencode from apt installation to download the binary file, reduce the installation time of about 15 seconds, the implementation of the project's positioning of lightweight, as far as possible to install the least system dependencies; 感谢 UUb 兄弟的官改编译，依赖 jq, qrencode 从 apt 安装改为下载二进制文件，缩减安装时间约15秒，贯彻项目轻量化的定位，尽最大可能安装最少的系统依赖
>
>2024.03.22 v1.1.9 1. In the Sing-box client, add the brutal field in the TCP protocol to make it effective; 2. Compatible with CentOS 7,8,9; 3. Remove default Github CDN; 1. 在 Sing-box 客户端，TCP 协议协议里加上 brutal 字段以生效; 2. 适配 CentOS 7,8,9; 3. 去掉默认的 Github 加速网
>
>2024.3.18 v1.1.8 Move nginx for subscription services to the systemd daemon, following sing-box startup and shutdown; 把用于订阅服务的 nginx 移到 systemd daemon，跟随 sing-box 启停
>
>2024.3.13 v1.1.7 Subscription made optional, no nginx and qrcode installed if not needed; 在线订阅改为可选项，如不需要，不安装 nginx 和 qrcode
>
>2024.3.11 v1.1.6 1. Subscription api too many problems not working properly, instead put template-2 on Github; 2. Use native IP if it supports unlocking chatGPT, otherwise use warp chained proxy unlocking; 1. 在线转订阅 api 太多问题不能正常使用，改为把模板2放Github; 2. 如自身支持解锁 chatGPT，则使用原生 IP，否则使用 warp 链式代理解锁
>
>2024.3.10 v1.1.5 1. To protect node data security, use fake information to fetch subscribe api; 2. Adaptive the above clients. http://\<server ip\>:\<nginx port\>/\<uuid\>/<uuid>/<auto | auto2>; 1. 为保护节点数据安全，在 api 转订阅时，使用虚假信息; 2. 自适应以上的客户端，http://\<server ip\>:\<nginx port\>/\<uuid\>/<auto | auto2>
>
>2024.3.4 v1.1.4 1. Support V2rayN / Nekobox / Clash / sing-box / Shadowrocket subscribe. http://\<server ip\>:\<nginx port\>/\<uuid\>/\<qr | clash | neko | proxies | shadowrocket | sing-box-pc | sing-box-phone | v2rayn\>. Index of all subscribes: http://\<server ip\>:\<nginx port\>/\<uuid\>/  . Reinstall is required; 2. Adaptive the above clients. http://\<server ip\>:\<nginx port\>/\<uuid\>/auto ; 1. 增加 V2rayN / Nekobox / Clash / sing-box / Shadowrocket 订阅，http://\<server ip\>:\<nginx port\>/\<uuid\>/\<qr | clash | neko | proxies | shadowrocket | sing-box-pc | sing-box-phone | v2rayn\>， 所有订阅的索引: http://\<server ip\>:\<nginx port\>/\<uuid\>/，需要重新安装; 2. 自适应以上的客户端，http://\<server ip\>:\<nginx port\>/\<uuid\>/auto
>
>2024.2.16 v1.1.3 1. Support v2rayN V6.33 Tuic and Hysteria2 protocol URLs; 2. Add DNS module to adapt Sing-box V1.9.0-alpha.8; 3. Reconstruct the installation protocol, add delete protocols and protocol export module, each parameter is more refined. ( Reinstall is required ); 4. Remove obfs obfuscation from Hysteria2; 1. 支持 v2rayN V6.33 Tuic 和 Hysteria2 协议 URL; 2. 增加 DNS 模块以适配 Sing-box V1.9.0-alpha.8; 3. 重构安装协议，增加删除协议及协议输出模块，各参数更精细 (需要重新安装); 4. 去掉 Hysteria2 的 obfs 混淆
>
>2023.12.25 v1.1.2 1. support Sing-box 1.8.0 latest Rule Set and Experimental; 2. api.openai.com routes to WARP IPv4, other openai websites routes to WARP IPv6; 3. Start port changes to 100; 1. 支持 Sing-box 1.8.0 最新的 Rule Set 和 Experimental; 2. api.openai.com 分流到 WARP IPv4， 其他 openai 网站分流到 WARP IPv6; 3. 开始端口改为 100
>
>2023.11.21 v1.1.1 1. XTLS + REALITY remove flow: xtls-reality-vision to support multiplexing and TCP brutal (requires reinstallation); 2. Clash meta add multiplexing parameter. 1. XTLS + REALITY 去掉 xtls-reality-vision 流控以支持多路复用和 TCP brutal (需要重新安装); 2. Clash meta 增加多路复用参数
>
>2023.11.17 v1.1.0 1. Add [ H2 + Reality ] and [ gRPC + Reality ]. Reinstall is required; 2. Use beta verion instead of alpha; 3. Support TCP brutal and add the official install script; 1. 增加 [ H2 + Reality ] 和 [ gRPC + Reality ]，需要重新安装; 2. 由于 Sing-box 更新极快，将使用 beta 版本替代 alpha 3. 支持 TCP brutal，并提供官方安装脚本
>
>2023.11.15 v1.0.1 1. Support TCP brutal. Reinstall is required; 2. Use alpha verion instead of latest; 3. Change the default CDN to [ cn.azhz.eu.org ]; 1. 支持 TCP brutal，需要重新安装; 2. 由于 Sing-box 更新极快，将使用 alpha 版本替代 latest; 3. 默认优选改为 [ cn.azhz.eu.org ]
>
>2023.10.29 v1.0 正式版 1. Sing-box Family bucket v1.0; 2. After installing, add [sb] shortcut; 3. Output the configuration for Sing-box Client; 1. Sing-box 全家桶 v1.0; 2. 安装后，增加 [sb] 的快捷运行方式; 3. 输出 Sing-box Client 配置
>
>2023.10.18 beta7 1. You can add and remove protocols at any time, need to reinstall script; 2. Adjusted the order of some protocols; 1. 可以随时添加和删除协议，需要重新安装脚本; 2. 调整了部分协议的先后顺序
>
>2023.10.16 beta6 1. Support Alpine; 2. Add Sing-box PID, runtime, and memory usage to the menu; 3. Remove the option of using warp on returning to China; 支持 Alpine; 2. 菜单中增加 sing-box 内存占用显示; 3. 去掉使用 warp 回国的选项
>
>2023.10.10 beta5 1. Add the option of blocking on returning to China; 2. Add a number of quality cdn's that are collected online; 1. 增加禁止归国选项; 2. 增加线上收录的若干优质 cdn
>
>2023.10.9 beta4 1. Add v2rayN client, ShadowTLS and Tuic based on sing-box kernel configuration file output; 2. Shadowsocks encryption from aes-256-gcm to aes-128-gcm; 3. Optimize the routing and dns of sing-box on the server side; 1. 补充 v2rayN 客户端中，ShadowTLS 和 Tuic 基于 sing-box 内核的配置文件输出; 2. Shadowsocks 加密从 aes-256-gcm 改为 aes-128-gcm; 3. 优化服务端 sing-box 的 路由和 dns
>
>2023.10.6 beta3 1. Add vmess + ws / vless + ws + tls protocols; 2. Hysteria2 add obfuscated verification of obfs; 1. 增加 vmess + ws / vless + ws + tls 协议; 2. Hysteria2 增加 obfs 混淆验证
>
>2023.10.3 beta2 1. Single-select, multi-select or select all the required protocols; 2. Support according to the order of selection, the definition of the corresponding protocol listen port number; 1. 可以单选、多选或全选需要的协议; 2. 支持根据选择的先后次序，定义相应协议监听端口号
>
>2023.9.30 beta1 Sing-box 全家桶一键脚本 for vps
</details>


## 2.项目特点:

* 一键部署多协议，可以单选、多选或全选 ShadowTLS v3 / XTLS Reality / Hysteria2 / Tuic V5 / ShadowSocks / Trojan / Vmess + ws / Vless + ws + tls / H2 Reality / gRPC Reality / AnyTLS / NaiveProxy / Snell v6, 总有一款适合你
* 所有协议均不需要域名，可选 Cloudflare Argo Tunnel 内网穿透以支持传统方式为 websocket 的协议
* Hysteria2 支持 Realm 模式，适用于回国、没有公网入口、住宅 NAT、CGNAT 等无法开放入站端口的机器；有公网入口时不建议使用
* 节点信息输出到 V2rayN / Clash Verge / 小火箭 / Throne / Sing-box (SFI, SFA, SFM)，自动适配客户端，一个订阅 url 走天下；另有**动态订阅**——按请求 Host 实时渲染，直连节点 server 跟随访问地址（IPv4 / IPv6 / 域名 / 固定隧道），一份订阅适配多 IP 与 IPv6 地址池，WS / CDN / Argo 节点不变，独立开关、关闭后普通订阅照常可用
* 自定义端口，适合有限开放端口的 nat 小鸡
* 安装后通过 sb -d 可修改监听端口：修改开始端口（各协议按顺序占用）或为各协议设置独立（非连续）端口，端口变更自动同步 nginx 反代并热加载
* 服务器地址支持填写 IP 或域名，NAT VPS 公网 IP 每日变化时可直接使用 DDNS 域名，新安装与 sb -d 修改均可
* 内置 warp 链式代理解锁 chatGPT
* 智能判断操作系统: Ubuntu 、Debian 、CentOS 、Alpine 、Armbian 和 Arch Linux,请务必选择 LTS 系统
* 支持硬件结构类型: AMD 和 ARM，支持 IPv4 和 IPv6
* 无交互极速安排模式: 一个回车完成 13 个协议的安装


## 3.Sing-box for VPS 运行脚本:

* 首次运行
```
bash <(wget -qO- https://raw.githubusercontent.com/fscarmen/sing-box/main/sing-box.sh)
```

* 再次运行
```
sb
```

  | Option 参数      | Remark 备注 |
  | --------------- | ------ |
  | -c              | Chinese 中文 |
  | -e              | English 英文 |
  | -l              | Quick deploy (Chinese version) 使用中文快速安装 |
  | -k              | Quick deploy (English version) 使用英文快速安装 |
  | -u              | Uninstall 卸载 |
  | -n              | Export Nodes list 显示节点信息 |
  | -d              | Change config 修改参数 |
  | -s              | Stop / Start the Sing-box service 停止/开启 Sing-box 服务 |
  | -a              | Stop / Start the Argo Tunnel service 停止/开启 Argo Tunnel 服务 |
  | -v              | Sync Sing-box and Cloudflared to the newest 同步 Sing-box 和 Cloudflared 到最新版本 |
  | -b              | Upgrade kernel, turn on BBR, change Linux system 升级内核、安装BBR、DD脚本 |
  | -r              | Add and remove protocols 添加和删除协议 |


### 交互输入快捷键

在交互终端中输入内容时，可以使用方向键、Home/End、Ctrl+A 等常用快捷键快速修改。

| 按键 | 作用 |
| --- | --- |
| `←` / `→` | 光标左移 / 右移 |
| `Home` / `End`，或 `Ctrl+A` / `Ctrl+E` | 跳到行首 / 行尾 |
| `Backspace` / `Delete` | 删除光标前 / 后一个字符 |
| `Ctrl+U` | 删除**光标到行首**的内容（光标在行尾时等同于清空当前行） |
| `Ctrl+K` | 删除**光标到行尾**的内容 |
| `Ctrl+W` | 删除光标前的**一个词**（以空格分隔） |
| `Alt+D` | 删除光标后的**一个词** |
| `Ctrl+Y` | 粘回最近一次被 `Ctrl+U` / `Ctrl+K` / `Ctrl+W` 删除的内容 |
| `Ctrl+L` | 清屏并重绘当前行 |


## 4.无交互极速安装:
### 方式1. 最快的安装方式：自动补充所有参数
#### 中文
```
bash <(wget -qO- https://raw.githubusercontent.com/fscarmen/sing-box/main/sing-box.sh) -l
```

#### 英文
```
bash <(wget -qO- https://raw.githubusercontent.com/fscarmen/sing-box/main/sing-box.sh) -k
```

### 方式2. KV 配置文件，内容参照本库里的 config.conf
```
bash <(wget -qO- https://raw.githubusercontent.com/fscarmen/sing-box/main/sing-box.sh) -f config.conf
```

### 方式3. KV 传参，举例

<details>
    <summary> 使用动态订阅（安装后立即开启）（点击即可展开或收起）</summary>
<br>

```
bash <(wget -qO- https://raw.githubusercontent.com/fscarmen/sing-box/main/sing-box.sh) \
  --LANGUAGE c \
  --CHOOSE_PROTOCOLS a \
  --SUBSCRIBE dynamic
```

</details>

<details>
    <summary> 使用 Origin Rule + 订阅（点击即可展开或收起）</summary>
<br>

```
bash <(wget -qO- https://raw.githubusercontent.com/fscarmen/sing-box/main/sing-box.sh) \
  --LANGUAGE c \
  --CHOOSE_PROTOCOLS a \
  --START_PORT 8881 \
  --PORT_NGINX 60000 \
  --SERVER_IP 123.123.123.123 \
  --CDN skk.moe \
  --VMESS_HOST_DOMAIN vmess.test.com \
  --VLESS_HOST_DOMAIN vless.test.com \
  --UUID_CONFIRM 20f7fca4-86e5-4ddf-9eed-24142073d197 \
  --SUBSCRIBE=true \
  --HY2_PORT_HOPPING_RANGE 50000:51000 \
  --HY2_REALM=true \
  --REALITY_PRIVATE=UPO3FWlg6YDJbASYi7KIESibPec_K46edTvDPbqEYFk \
  --NODE_NAME_CONFIRM bucket
```

</details>

<details>
    <summary> 使用 Origin Rule ，不要订阅（点击即可展开或收起）</summary>
<br>

```
bash <(wget -qO- https://raw.githubusercontent.com/fscarmen/sing-box/main/sing-box.sh) \
  --LANGUAGE c \
  --CHOOSE_PROTOCOLS a \
  --START_PORT 8881 \
  --SERVER_IP 123.123.123.123 \
  --CDN skk.moe \
  --VMESS_HOST_DOMAIN vmess.test.com \
  --VLESS_HOST_DOMAIN vless.test.com \
  --UUID_CONFIRM 20f7fca4-86e5-4ddf-9eed-24142073d197 \
  --SUBSCRIBE=false \
  --HY2_PORT_HOPPING_RANGE 50000:51000 \
  --HY2_REALM=true \
  --REALITY_PRIVATE=UPO3FWlg6YDJbASYi7KIESibPec_K46edTvDPbqEYFk \
  --NODE_NAME_CONFIRM bucket
```
</details>

<details>
    <summary> 使用 Argo 临时隧道 + 订阅（点击即可展开或收起）</summary>
<br>

```
bash <(wget -qO- https://raw.githubusercontent.com/fscarmen/sing-box/main/sing-box.sh) \
  --LANGUAGE c \
  --CHOOSE_PROTOCOLS a \
  --START_PORT 8881 \
  --PORT_NGINX 60000 \
  --SERVER_IP 123.123.123.123 \
  --CDN skk.moe \
  --UUID_CONFIRM 20f7fca4-86e5-4ddf-9eed-24142073d197 \
  --SUBSCRIBE=true \
  --ARGO=true \
  --HY2_PORT_HOPPING_RANGE 50000:51000 \
  --HY2_REALM=true \
  --REALITY_PRIVATE=UPO3FWlg6YDJbASYi7KIESibPec_K46edTvDPbqEYFk \
  --NODE_NAME_CONFIRM bucket
```
</details>

<details>
    <summary> 使用 Argo 临时隧道，不要订阅（点击即可展开或收起）</summary>
<br>

```
bash <(wget -qO- https://raw.githubusercontent.com/fscarmen/sing-box/main/sing-box.sh) \
  --LANGUAGE c \
  --CHOOSE_PROTOCOLS a \
  --START_PORT 8881 \
  --PORT_NGINX 60000 \
  --SERVER_IP 123.123.123.123 \
  --CDN skk.moe \
  --UUID_CONFIRM 20f7fca4-86e5-4ddf-9eed-24142073d197 \
  --SUBSCRIBE=false \
  --ARGO=true \
  --HY2_PORT_HOPPING_RANGE 50000:51000 \
  --HY2_REALM=true \
  --REALITY_PRIVATE=UPO3FWlg6YDJbASYi7KIESibPec_K46edTvDPbqEYFk \
  --NODE_NAME_CONFIRM bucket
```
</details>

<details>
    <summary> 使用 Argo Json 隧道 + 订阅（点击即可展开或收起）</summary>
<br>

```
bash <(wget -qO- https://raw.githubusercontent.com/fscarmen/sing-box/main/sing-box.sh) \
  --LANGUAGE c \
  --CHOOSE_PROTOCOLS a \
  --START_PORT 8881 \
  --PORT_NGINX 60000 \
  --SERVER_IP 123.123.123.123 \
  --CDN skk.moe \
  --UUID_CONFIRM 20f7fca4-86e5-4ddf-9eed-24142073d197 \
  --SUBSCRIBE=true \
  --ARGO=true \
  --ARGO_DOMAIN=sb.argo.com \
  --ARGO_AUTH='{"AccountTag":"9cc9e3e4d8f29d2a02e297f14f20513a","TunnelSecret":"6AYfKBOoNlPiTAuWg64ZwujsNuERpWLm6pPJ2qpN8PM=","TunnelID":"1ac55430-f4dc-47d5-a850-bdce824c4101"}' \
  --HY2_PORT_HOPPING_RANGE 50000:51000 \
  --HY2_REALM=true \
  --REALITY_PRIVATE=UPO3FWlg6YDJbASYi7KIESibPec_K46edTvDPbqEYFk \
  --NODE_NAME_CONFIRM bucket
```
</details>

<details>
    <summary> 使用 Argo Json 隧道，不要订阅（点击即可展开或收起）</summary>
<br>

```
bash <(wget -qO- https://raw.githubusercontent.com/fscarmen/sing-box/main/sing-box.sh) \
  --LANGUAGE c \
  --CHOOSE_PROTOCOLS a \
  --START_PORT 8881 \
  --PORT_NGINX 60000 \
  --SERVER_IP 123.123.123.123 \
  --CDN skk.moe \
  --UUID_CONFIRM 20f7fca4-86e5-4ddf-9eed-24142073d197 \
  --ARGO=true \
  --ARGO_DOMAIN=sb.argo.com \
  --ARGO_AUTH='{"AccountTag":"9cc9e3e4d8f29d2a02e297f14f20513a","TunnelSecret":"6AYfKBOoNlPiTAuWg64ZwujsNuERpWLm6pPJ2qpN8PM=","TunnelID":"1ac55430-f4dc-47d5-a850-bdce824c4101"}' \
  --SUBSCRIBE=false \
  --HY2_PORT_HOPPING_RANGE 50000:51000 \
  --HY2_REALM=true \
  --REALITY_PRIVATE=UPO3FWlg6YDJbASYi7KIESibPec_K46edTvDPbqEYFk \
  --NODE_NAME_CONFIRM bucket
```
</details>

<details>
    <summary> 使用 Argo Token 隧道 + 订阅（点击即可展开或收起）</summary>
<br>

```
bash <(wget -qO- https://raw.githubusercontent.com/fscarmen/sing-box/main/sing-box.sh) \
  --LANGUAGE c \
  --CHOOSE_PROTOCOLS a \
  --START_PORT 8881 \
  --PORT_NGINX 60000 \
  --SERVER_IP 123.123.123.123 \
  --CDN skk.moe \
  --UUID_CONFIRM 20f7fca4-86e5-4ddf-9eed-24142073d197 \
  --SUBSCRIBE=true \
  --ARGO=true \
  --ARGO_DOMAIN=sb.argo.com \
  --ARGO_AUTH='sudo cloudflared service install eyJhIjoiOWNjOWUzZTRkOGYyOWQyYTAyZTI5N2YxNGYyMDUxM2EiLCJ0IjoiOGNiZDA4ZjItNGM0MC00OGY1LTlmZDYtZjlmMWQ0YTcxMjUyIiwicyI6IllXWTFORGN4TW1ZdE5HTXdZUzAwT0RaakxUbGxNMkl0Wm1VMk5URTFOR0l4TkdKayJ9' \
  --HY2_PORT_HOPPING_RANGE 50000:51000 \
  --HY2_REALM=true \
  --REALITY_PRIVATE=UPO3FWlg6YDJbASYi7KIESibPec_K46edTvDPbqEYFk \
  --NODE_NAME_CONFIRM bucket
```
</details>

<details>
    <summary> 使用 Cloudflare API 创建 Argo 隧道，不要订阅（点击即可展开或收起）</summary>
<br>

```
bash <(wget -qO- https://raw.githubusercontent.com/fscarmen/sing-box/main/sing-box.sh) \
  --LANGUAGE c \
  --CHOOSE_PROTOCOLS a \
  --START_PORT 8881 \
  --PORT_NGINX 60000 \
  --SERVER_IP 123.123.123.123 \
  --CDN skk.moe \
  --UUID_CONFIRM 20f7fca4-86e5-4ddf-9eed-24142073d197 \
  --ARGO=true \
  --ARGO_DOMAIN=sb.argo.com \
  --ARGO_AUTH='gKyflo59sDb5bI_fNr2OWCDnpihMUBIbJ29YsrtS' \
  --SUBSCRIBE=false \
  --HY2_PORT_HOPPING_RANGE 50000:51000 \
  --HY2_REALM=true \
  --REALITY_PRIVATE=UPO3FWlg6YDJbASYi7KIESibPec_K46edTvDPbqEYFk \
  --NODE_NAME_CONFIRM bucket
```
</details>


### 参数说明

| Key 大小写不敏感（Case Insensitive）| Value |
| --------------- | ----------- |
| --LANGUAGE | c=中文;  e=英文 |
| --CHOOSE_PROTOCOLS | 可多选，如 bcdfk<br> a=全部<br> b=XTLS + reality<br> c=hysteria2<br> d=tuic<br> e=ShadowTLS<br> f=shadowsocks<br> g=trojan<br> h=vmess + ws<br> i=vless + ws + tls<br> j=H2 + reality<br> k=gRPC + reality<br> l=AnyTLS<br> m=NaiveProxy<br> n=Snell v6 |
| --START_PORT | 100 - 65520 |
| --PORT_NGINX | nginx 端口，100 - 65520；启用订阅或使用 Argo 回源时需要 |
| --SERVER_IP | IPv4 或 IPv6 地址，不需要中括号 |
| --CDN | 优选 IP 或者域名，如 --CHOOSE_PROTOCOLS 是 [a,h,i] 时需要 |
| --VMESS_HOST_DOMAIN | vmess sni 域名，如 --CHOOSE_PROTOCOLS 是 [a,h] 时需要 |
| --VLESS_HOST_DOMAIN | vless sni 域名，如 --CHOOSE_PROTOCOLS 是 [a,i] 时需要 |
| --UUID_CONFIRM | 全局 UUID；作为协议 UUID/password/PSK |
| --ARGO | 是否使用 Argo Tunnel，如果是填 true，如果使用 Origin rules，则可以忽略本 Key |
| --SUBSCRIBE | [true/false/dynamic] 是否启用订阅功能：true=开启（默认）、false=关闭、dynamic=开启并安装后立即开启动态订阅。安装后可在 -d 菜单调整 |
| --ARGO_DOMAIN | 固定 Argo 域名，即是 Json 或者 Token 隧道的域名 |
| --ARGO_AUTH | Json, Token 隧道的内容，或者是 Cloudflare API 密钥 |
| --HY2_PORT_HOPPING_RANGE | hysteria2 跳跃端口范围，如 50000:51000 |
| --HY2_REALM | [true, false]，是否启用 Hysteria2 Realm，true 为启用。适用于没有公网入口、住宅 NAT、CGNAT 或需要回国打洞的机器，有公网入口时不建议使用，默认为 false |
| --REALITY_PRIVATE | reality 密钥 |
| --BIND_INTERFACE | 指定网络出口，绑定到特定网卡，如 eth0<br>值为 default 或不指定则不绑定 |
| --NODE_NAME_CONFIRM | 节点名 |


## 5.Json Argo Tunnel 获取 (推荐)

### 用户可以通过 Cloudflare Json 生成网轻松获取: https://fscarmen.cloudflare.now.cc

<img width="784" alt="image" src="https://github.com/fscarmen/sba/assets/62703343/fb7c6e90-fb3e-4e77-bcd4-407e4660a33c">

如想手动，可以参考，以 Debian 为例，需要用到的命令，[Deron Cheng - CloudFlare Argo Tunnel 试用](https://zhengweidong.com/try-cloudflare-argo-tunnel)


## 6.Token Argo Tunnel 方案设置任意端口回源以使用 CDN
详细教程: [群晖套件：Cloudflare Tunnel 内网穿透中文教程 支持DSM6、7](https://imnks.com/5984.html)

<img width="1510" alt="image" src="https://github.com/fscarmen/sba/assets/62703343/bb2d9c43-3585-4abd-a35b-9cfd7404c87c">

<img width="1638" alt="image" src="https://github.com/fscarmen/sing-box/assets/62703343/a4868388-d6ab-4dc7-929c-88bc775ca851">


## 7.使用 Cloudflare API 自动创建 Argo

1. 访问 https://dash.cloudflare.com/profile/api-tokens
2. API 令牌 > 创建令牌 > 创建自定义令牌
3. 添加以下权限:
   - 帐户 > Cloudflare One连接器: Cloudflared > 编辑
   - 区域 > DNS > 编辑
4. 帐户资源 > 包括 > 所需账户
5. 区域资源 > 包括 > 特定区域 > 所需域名

<img width="1336" height="691" alt="image" src="https://github.com/user-attachments/assets/e9c6d946-02ed-48fc-81c4-0fe374461eca" />


## 8.Vmess / Vless 方案设置任意端口回源以使用 CDN
举例子 IPv6: vmess [2a01:4f8:272:3ae6:100b:ee7a:ad2f:1]:10006
<img width="1052" alt="image" src="https://github.com/fscarmen/sing-box/assets/62703343/bc2df37a-95c4-4ba0-9c84-5d9c745c3a7b">

1. 解析域名
<img width="1605" alt="image" src="https://github.com/fscarmen/sing-box/assets/62703343/8f38d555-6294-493e-b43d-ff0586c80d61">

2. 设置 Origin rule
<img width="1556" alt="image" src="https://github.com/fscarmen/sing-box/assets/62703343/164bf255-a6be-40bc-a724-56e13da7a1e6">


## 9.Docker 和 Docker compose 安装

### 说明:
* 支持三种 Argo 类型隧道: 临时 (不需要域名) / Json / Token
* 最多需要14个连续可用的端口，即 `START_PORT` 至 `START_PORT+13`

<details>
    <summary> Docker 部署（点击即可展开或收起）</summary>
<br>

```
docker run -dit \
    --pull always \
    --name sing-box \
    --network host \
    -e START_PORT=8800 \
    -e SERVER_IP=123.123.123.123 \
    -e XTLS_REALITY=true \
    -e HYSTERIA2=true \
    -e TUIC=true \
    -e SHADOWTLS=true \
    -e SHADOWSOCKS=true \
    -e TROJAN=true \
    -e VMESS_WS=true \
    -e VLESS_WS=true \
    -e H2_REALITY=true \
    -e GRPC_REALITY=true \
    -e ANYTLS=true \
    -e SNELL=true \
    -e UUID=20f7fca4-86e5-4ddf-9eed-24142073d197 \
    -e CDN=www.csgo.com \
    -e NODE_NAME=sing-box \
    -e ARGO_DOMAIN=sb.argo.com \
    -e ARGO_AUTH='{"AccountTag":"9cc9e3e4d8f29d2a02e297f14f20513a","TunnelSecret":"6AYfKBOoNlPiTAuWg64ZwujsNuERpWLm6pPJ2qpN8PM=","TunnelID":"1ac55430-f4dc-47d5-a850-bdce824c4101"}' \
    -e REALITY_PRIVATE=UPO3FWlg6YDJbASYi7KIESibPec_K46edTvDPbqEYFk \
    fscarmen/sb
```
</details>

<details>
    <summary> Docker Compose 部署（点击即可展开或收起）</summary>
<br>

```
networks:
    sing-box:
        name: sing-box
services:
    sing-box:
        image: fscarmen/sb
        pull_policy: always
        container_name: sing-box
        restart: always
        network_mode: host
        environment:
            - START_PORT=8800
            - SERVER_IP=123.123.123.123
            - XTLS_REALITY=true
            - HYSTERIA2=true
            - TUIC=true
            - SHADOWTLS=true
            - SHADOWSOCKS=true
            - TROJAN=true
            - VMESS_WS=true
            - VLESS_WS=true
            - H2_REALITY=true
            - GRPC_REALITY=true
            - ANYTLS=true
            - SNELL=true
            - UUID=20f7fca4-86e5-4ddf-9eed-24142073d197
            - CDN=www.csgo.com
            - NODE_NAME=sing-box
            - ARGO_DOMAIN=sb.argo.com
            - ARGO_AUTH=eyJhIjoiOWNjOWUzZTRkOGYyOWQyYTAyZTI5N2YxNGYyMDUxM2EiLCJ0IjoiOGNiZDA4ZjItNGM0MC00OGY1LTlmZDYtZjlmMWQ0YTcxMjUyIiwicyI6IllXWTFORGN4TW1ZdE5HTXdZUzAwT0RaakxUbGxNMkl0Wm1VMk5URTFOR0l4TkdKayJ9
            - REALITY_PRIVATE=UPO3FWlg6YDJbASYi7KIESibPec_K46edTvDPbqEYFk
```
</details>


### 常用指令
| 功能 | 指令 |
| ---- | ---- |
| 查看节点信息 | `docker exec -it sing-box cat list` |
| 查看容器日志 | `docker logs -f sing-box` |
| 更新 Sing-box 版本 | `docker exec -it sing-box bash init.sh -v` |
| 查看容器内存,CPU，网络等资源使用情况 | `docker stats sing-box` |
| 暂停容器 | docker: `docker stop sing-box`</br> compose: `docker-compose stop` |
| 停止并删除容器 | docker: `docker rm -f sing-box`</br> compose: `docker-compose down` |
| 删除镜像 | `docker rmi -f fscarmen/sb:latest` |

### 参数说明
| 参数 | 是否必须 | 说明 |
| --- | ------- | --- |
| -p /tcp | 是 | 宿主机端口范围:容器 sing-box 及 nginx 等 tcp 监听端口 |
| -p /udp | 是 | 宿主机端口范围:容器 sing-box 及 nginx 等 udp 监听端口 |
| -e START_PORT | 是 | 起始端口 ，一定要与端口映射的起始端口一致 |
| -e SERVER_IP | 是 | 服务器公网 IP |
| -e XTLS_REALITY | 是 |    true 为启用 XTLS + reality，不需要的话删除本参数或填 false |
| -e HYSTERIA2 | 是 |       true 为启用 Hysteria v2 协议，不需要的话删除本参数或填 false |
| -e TUIC | 是 |            true 为启用 TUIC 协议，不需要的话删除本参数或填 false |
| -e SHADOWTLS | 是 |       true 为启用 ShadowTLS 协议，不需要的话删除本参数或填 false |
| -e SHADOWSOCKS | 是 |     true 为启用 ShadowSocks 协议，不需要的话删除本参数或填 false |
| -e TROJAN | 是 |          true 为启用 Trojan 协议，不需要的话删除本参数或填 false |
| -e VMESS_WS | 是 |        true 为启用 VMess over WebSocket 协议，不需要的话删除本参数或填 false |
| -e VLESS_WS | 是 |        true 为启用 VLess over WebSocket 协议，不需要的话删除本参数或填 false |
| -e H2_REALITY | 是 |      true 为启用 H2 over reality 协议，不需要的话删除本参数或填 false |
| -e GRPC_REALITY | 是 |    true 为启用 gRPC over reality 协议，不需要的话删除本参数或填 false |
| -e ANYTLS | 是 |          true 为启用 AnyTLS 协议，不需要的话删除本参数或填 false |
| -e SNELL | 是 |           true 为启用 Snell v6 协议，不需要的话删除本参数或填 false |
| -e UUID | 否 | 不指定的话 UUID 将默认随机生成 |
| -e CDN | 否 | 优选域名，不指定的话将使用 skk.moe |
| -e NODE_NAME | 否 | 节点名称，不指定的话将使用 sing-box |
| -e ARGO_DOMAIN | 否 | Argo 固定隧道域名 , 与 ARGO_DOMAIN 一并使用才能生效 |
| -e ARGO_AUTH | 否 | Argo 认证信息，可以是 Json， Token 或者 Cloudflare API，与 ARGO_DOMAIN 一并使用才能生效，不指定的话将使用临时隧道 |


## 10.Throne 设置 shadowTLS 方法
1. 复制脚本输出的两个 Throne links 进去
<img width="630" alt="image" src="https://github.com/fscarmen/sing-box/assets/62703343/db5960f3-63b1-4145-90a5-b01066dd39be">

2. 设置链式代理，并启用
右键 -> 手动输入配置 -> 类型选择为 "链式代理"。

点击 "选择配置" 后，给节点起个名字，先后选 1-tls-not-use 和 2-ss-not-use，按 enter 或 双击 使用这个服务器。一定要注意顺序不能反了，逻辑为 ShadowTLS -> ShadowSocks。

<img width="408" alt="image" src="https://github.com/fscarmen/sing-box/assets/62703343/753e7159-92f9-4c88-91b5-867fdc8cca47">


## 11.主体目录文件及说明

```
/etc/sing-box/                               # 项目主体目录
|-- cert                                     # 存放证书文件目录
|   |-- cert.pem                             # SSL/TLS 安全证书文件（用于大部分协议）
|   |-- cert_200.pem                         # SSL/TLS 安全证书文件（专用于 NaiveProxy 协议）
|   `-- private.key                          # SSL/TLS 证书的私钥信息
|-- conf                                     # sing-box server 配置文件目录
|   |-- 00_log.json                          # 日志配置文件
|   |-- 01_outbounds.json                    # 服务端出站配置文件
|   |-- 02_endpoints.json                    # 配置 endpoints，添加 warp 账户信息配置文件
|   |-- 03_route.json                        # 路由配置文件，chatGPT 使用 warp ipv6 链式代理出站
|   |-- 04_experimental.json                 # 缓存配置文件
|   |-- 05_dns.json                          # DNS 规则文件
|   |-- 06_ntp.json                          # 服务端时间同步配置文件
|   |-- 07_http_clients.json                 # 专门给 sing-box 内部组件发 HTTP 请求配置文件
|   |-- 08_custom_route.json                 # 用户自定义 warp-ep 出站路由规则文件，支持 domain_suffix / rule_set 分流
|   |-- 11_xtls-reality_inbounds.json        # Reality vision 协议配置文件
|   |-- 12_hysteria2_inbounds.json           # Hysteria2 协议配置文件
|   |-- 13_tuic_inbounds.json                # Tuic V5 协议配置文件 # Hysteria2 协议配置文件
|   |-- 14_ShadowTLS_inbounds.json           # ShadowTLS 协议配置文件     # Tuic V5 协议配置文件
|   |-- 15_shadowsocks_inbounds.json         # Shadowsocks 协议配置文件
|   |-- 16_trojan_inbounds.json              # Trojan 协议配置文件
|   |-- 17_vmess-ws_inbounds.json            # vmess + ws 协议配置文件
|   |-- 18_vless-ws-tls_inbounds.json        # vless + ws + tls 协议配置文件
|   |-- 19_h2-reality_inbounds.json          # Reality http2 协议配置文件
|   |-- 20_grpc-reality_inbounds.json        # Reality gRPC 协议配置文件
|   |-- 21_anytls_inbounds.json              # AnyTLS 协议配置文件
|   |-- 22_naive_inbounds.json               # NaiveProxy 协议配置文件
|   `-- 23_snell-v6_inbounds.json            # Snell v6 协议配置文件
|-- logs
|   `-- box.log                              # sing-box 运行日志文件
|-- subscribe                                # sing-box server 配置文件目录
|   |-- qr                                   # Throne / V2rayN / Shadowrock 订阅二维码
|   |-- shadowrocket                         # Shadowrock 订阅文件
|   |-- proxies                              # Clash proxy provider 订阅文件
|   |-- clash                                # Clash 订阅文件1
|   |-- clash2                               # Clash 订阅文件2
|   |-- sing-box-pc                          # SFM 订阅文件1
|   |-- sing-box-phone                       # SFI / SFA 订阅文件1
|   |-- sing-box2                            # SFI / SFA / SFM 订阅文件2
|   |-- v2rayn                               # V2rayN 订阅文件
|   |-- throne                               # Throne 订阅文件
|   `-- dynamic                              # 动态订阅目录（sb -d 开启动态订阅后生成）
|       |-- render.sh                        # CGI 渲染脚本，按请求 Host 实时生成订阅（主脚本现场生成）
|       |-- fcgiwrap-start                   # fcgiwrap 幂等启动脚本
|       |-- fcgiwrap.sock                    # FastCGI 通信 socket
|       |-- fcgiwrap.pid                     # fcgiwrap 进程 PID 文件
|       |-- meta.env                         # 渲染元数据：固定隧道域名 / 公网 WAN4 / WAN6
|       `-- templates                        # 只读订阅模板目录（占位符版，动态请求不回写）
|           |-- proxies                      # Clash proxy provider 节点模板
|           |-- clash                        # Clash 完整配置模板
|           |-- clash2                       # Clash 内联节点模板
|           |-- shadowrocket                 # ShadowRocket 订阅模板
|           |-- v2rayn                        # V2rayN 订阅模板
|           |-- throne                       # Throne 订阅模板
|           |-- sing-box                     # sing-box 客户端配置模板
|           `-- src                          # clash / clash2 / sing-box 原始模板源文件
|-- cache.db                                 # sing-box 缓存文件
|-- nginx.conf                               # 用于订阅服务的 nginx 配置文件
|-- language                                 # 存放脚本语言文件，E 为英文，C 为中文
|-- list                                     # 节点信息列表
|-- sing-box                                 # sing-box 主程序
|-- cloudflared                              # Argo tunnel 主程序
|-- argo-watch.sh                            # 临时隧道域名守护脚本（临时隧道安装时生成）
|-- tunnel.json                              # Argo tunnel Json 信息文件
|-- tunnel.yml                               # Argo tunnel 配置文件
|-- sb.sh                                    # 快捷方式脚本文件
|-- jq                                       # 命令行 json 处理器二进制文件
`-- qrencode                                 # QR 码编码二进制文件
```


## 12.自签证书在不同客户端中的处理方式对比

| 客户端 / 工具 | 使用的证书验证方式 | SNI 是否必须匹配 SAN | 是否依赖完整证书链 | 使用的 Hash / 指纹类型 | SNI 用途说明 |
|---------------|---------------------|------------------------|------------------------|--------------------------|----------------------|
| **V2RayN** | 标准 X.509 证书链验证 | **是**（必须匹配） | ✔ 是 | 不使用指纹 | 用于 TLS Hostname 验证（必须与 SAN 一致） |
| **Throne** | 标准 X.509 证书链验证 | **是**（必须匹配） | ✔ 是 | 不使用指纹 | 用于 TLS Hostname 验证（必须与 SAN 一致） |
| **ShadowRocket** | 对证书 **DER 全内容** 做 SHA-256 | ✖ 不需要匹配 | ✖ 不依赖证书链 | **SHA-256(DER)** | 仅用于伪装，可为空或任意域名 |
| **Clash Verge / Meta** | 对证书 **DER 全内容** 做 SHA-256 | ✖ 不需要匹配 | ✖ 不依赖证书链 | **SHA-256(DER)** | 仅用于伪装，可为空或任意域名 |
| **Sing-box** | 仅验证 SPKI 公钥（SPKI pin） | ✖ 不需要匹配 | ✖ 不依赖证书链 | **SHA-256(SPKI Base64)** | 仅用于伪装，可为空或任意域名 |


### 结论：
 - **V2RayN、Throne 必须要 SAN = SNI**，否则“x509: cannot validate certificate because it doesn't contain IP SAN”。
 - **ShadowRocket、Clash、Sing-box、HY2、TUIC 完全不需要 SAN**，因为用的是指纹机制。

---

### X.509 自签证书结构与不同指纹方式包含内容对比

| 证书字段 / 内容 | X.509 完整证书（TBSCert + Sig） | DER 指纹（SHA-256(DER)） | 公钥 SPKI（Subject Public Key Info） |
|----------------|---------------------------------|----------------------------|-------------------------------------|
| Version | ✔ 包含 | ✔ 包含 | ✖ 不包含 |
| Serial Number | ✔ | ✔ | ✖ |
| Issuer | ✔ | ✔ | ✖ |
| Validity (Not Before / Not After) | ✔ | ✔ | ✖ |
| Subject（CN） | ✔ | ✔ | ✖ |
| **SAN（Subject Alternative Name）** | ✔ | ✔ | ✖ |
| Extensions | ✔ | ✔ | ✖ |
| **Public Key** | ✔ | ✔ | ✔ |
| 公钥算法（ECC/P256 等） | ✔ | ✔ | ✔ |
| EC 曲线参数 | ✔ | ✔ | ✔ |
| Signature Algorithm | ✔ | ✔ | ✖ |
| Signature Value | ✔ | ✔ | ✖ |
| 用途场景 | V2RayN / Throne | ShadowRocket / Clash | Sing-box / Hysteria2 / TUIC |

---

### 指纹方式说明

#### **1. X.509 证书链验证**
- 完整验证 CA → Leaf 证书
- **必须要求：SNI = SAN 中的一个 DNS 名称**
- 不允许 SAN 不匹配或缺失
- 用于：**V2RayN / Throne**

#### **2. SHA-256(DER) 指纹**
- 对证书 **整体 DER（二进制）内容** 计算 SHA-256
- 包含所有字段（版本、序列号、Subject、SAN、扩展、公钥、签名等）
- **任意字段变化 → 指纹都会改变**
- 用于：**ShadowRocket / Clash Mihomo**

#### **3. SHA-256(SPKI) 指纹**
- 只包含 **公钥 SPKI（Subject Public Key Info）**
- 证书重新签发、变更 Issuer、Subject、SAN **都不会改变**
- 更稳定、更适合自签证书
- 用于：**Sing-box**


## 13.鸣谢下列作者的文章和项目:
千歌 sing-box 模板: https://github.com/chika0801/sing-box-examples
zmlu 的 Cloudflare Tunnel 管理脚本: https://raw.githubusercontent.com/zmlu/sba/main/tunnel.sh

## 14.感谢赞助商


## 15.免责声明
* 本程序仅供学习了解, 非盈利目的，请于下载后 24 小时内删除, 不得用作任何商业用途, 文字、数据及图片均有所属版权, 如转载须注明来源。
* 使用本程序必循遵守部署免责声明。使用本程序必循遵守部署服务器所在地、所在国家和用户所在国家的法律法规, 程序作者不对使用者任何不当行为负责。


## 16.开源证书
* 本项目严格遵守 GNU GPL v3 许可证 [LICENSE](LICENSE)。
* 任何形式的复制、分发、修改或衍生使用，必须完整保留原版权声明、许可证文本，并以相同许可证开源发布。违反此条款（如闭源使用、商业独占或未开源修改版）将被视为抄袭，作者保留追究法律责任的权利。
* 鼓励社区贡献，但请通过 Pull Request 提交。
