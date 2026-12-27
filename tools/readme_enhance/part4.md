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
