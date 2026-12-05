---
name: remote-p2p-compute
description: 云端无公网 GPU/CPU 算力容器浏览器接管与 P2P 直连（iroh-ssh）技能。当用户提到「连魔搭」「连 DSW」「连 GPU」「连算力」「看我的浏览器里的实例」「网页终端跑实验」「无公网 IP 内网穿透」「P2P 直连远端」「iroh-ssh」「同步本地代码到云端容器跑实验」（覆盖 ModelScope DSW、AutoDL、Colab、Kaggle 等）时必须主动激活并按本协议执行。
---

# 云端无公网算力浏览器接管与 P2P 直连 (`remote-p2p-compute`)

本 Skill 将 **「`agent-browser` 网页控制台接管 → `iroh-ssh` 纯用户态 P2P 组网持久化 → 高速 `rsync`/实验远程执行」** 固化为标准三步工作流，适用于魔搭（ModelScope DSW）、AutoDL、Colab 等无公网 IP、无 `/dev/net/tun`、且出站受限（常封锁非 `443` 端口与海外 VPN 控制面）的免费/按量算力容器。

> **安全红线**：**严禁**在未获用户明确授权前擅自改动用户的公网生产服务器（如 `nginx`、`systemd`）充当跳板机。优先使用本协议的零自有服务器 P2P 方案。

---

## 阶段一：通过 `agent-browser` 接管云端控制台与 Web 终端

1. **检查与定位浏览器会话**：
   ```bash
   agent-browser tab
   agent-browser snapshot -i -c
   ```
   - 若已在魔搭（`https://modelscope.cn/my/mynotebook`）等控制台页面，直接用 `@eN` 点击「启动」/「查看」进入实例工作台（如 DSW Web VS Code）。
   - 若未登录，优先使用 `~/.agent-browser/` 下已保存的授权状态（`--state`），或引导用户扫码/登录后继续。

2. **Web VS Code 终端交互铁律（防坑必读）**：
   - **单行 Base64 注入**：xterm.js/Web 终端对多行 `heredoc` 粘贴极易截断或卡在待输入态。向网页终端写入多行脚本时，**必须**在本地编码为单行 Base64 后注入：
     ```bash
     B64=$(base64 -w0 <<'EOF'
     # 你的多行脚本
     EOF
     )
     agent-browser focus "@$TERM_REF"
     agent-browser keyboard inserttext "echo '$B64' | base64 -d > /tmp/run.sh && bash /tmp/run.sh"
     agent-browser press Enter
     ```
   - **无损回读终端输出**：Web VS Code 终端默认走 Canvas/WebGL 渲染，DOM 不直接暴露历史输出。回读时按 `F1` 切换「`切换屏幕阅读器辅助功能模式`」，从 `agent-browser snapshot -c` 提取 `listitem [level=1]` 的 `StaticText` 行，**读完后必须立即再切回普通模式**，避免键盘输入被只读视图吞掉。

---

## 阶段二：在容器内建立零跳板 P2P 直连（`iroh-ssh`）

`rustonbsd/iroh-ssh` 基于 `n0-computer/iroh` QUIC 协议栈：**不需要 `/dev/net/tun`**，通过标准 `443` 端口完成信令与 UDP P2P 打洞（打洞失败自动降级加密 QUIC 中继），认证仍走容器内标准 OpenSSH 公钥。

1. **确认本机客户端就绪**：
   - 检查 `~/.local/bin/iroh-ssh` 是否存在；若缺失则从 `https://github.com/rustonbsd/iroh-ssh/releases/latest/download/iroh-ssh.linux` 拉取并 `chmod +x`。

2. **容器侧一键部署与按实例隔离持久化**（经阶段一 Web 终端执行）：
   - **多机防撞 ID 铁律**：若多台 GPU/CPU 实例共享同一 NAS 持久盘（如 `/mnt/workspace`），公共二进制可共用 `/mnt/workspace/.iroh/iroh-ssh`，但每台机器的密钥备份目录**必须按 `<machine_tag>` 隔离**（例如 `/mnt/workspace/.iroh/gpu1/root_ssh`），严禁两台在线机器共用同一个 `irohssh_ed25519`（否则 Endpoint ID 冲突）。
   - 国内容器可通过 `https://ghfast.top/https://github.com/rustonbsd/iroh-ssh/releases/download/0.2.12/iroh-ssh.linux` 拉取二进制。
   - 写入本机公钥至 `/root/.ssh/authorized_keys`（`chmod 600`），拉起 `sshd`，启动 `/mnt/workspace/.iroh/iroh-ssh server --persist`，并将 `/root/.ssh/*` 备份到持久盘 `/mnt/workspace/.iroh/<machine_tag>/root_ssh/` 与生成 `start_<machine_tag>.sh`：
     ```bash
     # 容器重启后仅需在网页终端跑这一行，即可按原 Endpoint ID 秒级恢复直连：
     bash /mnt/workspace/.iroh/start_<machine_tag>.sh
     ```
   - 从 `/tmp/iroh_server.log` 读取 64 位 `Endpoint ID`（如 `ebff980c...`）。

---

## 阶段三：本机直连、高速传输与实验运行

拿到 `Endpoint ID` 后即可彻底脱离网页端慢速粘贴，在本机 Shell 直接高性能操作：

1. **免交互远程执行**：
   ```bash
   ~/.local/bin/iroh-ssh -i ~/.ssh/id_ed25519_baimo_server -o StrictHostKeyChecking=accept-new root@<ENDPOINT_ID> '<命令>'
   ```
2. **代码与数据高速同步**（支持 `tar` 管道或 `rsync`）：
   ```bash
   # 方式 A：tar 管道打包直传（适合小中体积源码/资产）
   cat /tmp/bundle.tar.gz | ~/.local/bin/iroh-ssh -i ~/.ssh/id_ed25519_baimo_server root@<ENDPOINT_ID> 'mkdir -p /mnt/workspace/work && tar -xzf - -C /mnt/workspace/work'

   # 方式 B：rsync 增量同步
   rsync -avz -e "$HOME/.local/bin/iroh-ssh -i $HOME/.ssh/id_ed25519_baimo_server" ./local_dir/ root@<ENDPOINT_ID>:/mnt/workspace/work/
   ```
3. **跑实验前必检**：
   - 核对 CPU 核数 / GPU 显存（`nvidia-smi`）与剩余时长；
   - 按目标核心数设置 `OMP_NUM_THREADS` / `OPENBLAS_NUM_THREADS` / `MKL_NUM_THREADS` 防线程膨胀；
   - 长时训练建议输出重定向至持久盘日志并通过后台异步任务追踪。

---

## 与 `autoresearch-authoring` 的协作

本技能是通用算力通道。若任务属于 **AutoResearch / Harbor 题包出题**（创建实例 → 跑 Baseline/Reference → 回收产物），出题侧的整合流程见：

- `skills/autoresearch-authoring/references/gpu-provisioning.md`

那份文档把「`agent-browser` 选并创建实例」与「本技能的 iroh-ssh 传输/控制」串成一条链，并补充了出题场景特有的要求（`gpu_types` 按实际卡型回填、产物回收校验器接续等）。本技能保持通用，不复制出题逻辑。
