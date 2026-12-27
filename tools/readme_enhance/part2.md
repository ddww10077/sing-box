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
