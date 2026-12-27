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
