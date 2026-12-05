# GPU 实例获取与远程实验执行（`agent-browser` + `iroh-ssh`）

> 本文件把 `agent-browser`（浏览器接管）与 `remote-p2p-compute`（P2P 直连）两个技能
> 串成一条可执行链路，服务于 `autoresearch-authoring` 阶段的「Agent 双轨自迭代」与
> 「Baseline/Reference 正式成对跑分」。
>
> **只写通用模式**：不绑定具体云厂商页面元素，也不预设 GPU 型号——每次按实际控制台
> `snapshot` 现找元素，按实际可用卡型填写 `gpu_types`。

---

## 一、职责边界

| 环节 | 用哪个工具 | 说明 |
|---|---|---|
| 登录云控制台 | `agent-browser` | 复用已保存的授权状态，避免每次扫码 |
| **选择并创建实例** | `agent-browser` | 选规格、选镜像、设时长、点创建、等就绪 |
| 读 Web 终端 | `agent-browser` | 单行 Base64 注入 + 无障碍模式回读 |
| 部署 P2P 服务 | `remote-p2p-compute`（容器内） | `iroh-ssh server --persist` |
| **传文件** | `remote-p2p-compute`（本机） | `rsync` 增量或 `tar` 管道 |
| **控制实例运行** | `remote-p2p-compute`（本机） | `iroh-ssh` 远程执行命令 |
| 产物回收校验 | 本 Skill 的 `check_artifact_recovery.py` | 跑完把结果拉回来并核验 |

---

## 二、阶段 A：浏览器接管与实例创建

### A.1 建立独立会话（**不可跳过**）

`agent-browser` 的默认会话是**全机共享**的，多个 agent 会互相抢页面。每个任务必须用
自己的稳定 session 名：

```bash
SESSION="$(agent-browser session id --scope worktree --prefix ar-authoring)"
echo "$SESSION"   # 例如 ar-authoring-be5442ae6b6b
```

之后**每条命令都要带** `--session "$SESSION"`。shell 之间不保留 `export`，别依赖环境变量。

### A.2 复用登录态

优先用已保存的授权状态，避免每次手动登录：

```bash
# 若已有 state 文件
agent-browser --session "$SESSION" --state ~/.agent-browser/<site>-auth.json \
  open https://<console-url>

# 若没有，先手动登录一次再保存
agent-browser --session "$SESSION" open https://<console-url>
# （人工扫码/输入）→ 保存
agent-browser --session "$SESSION" state save ~/.agent-browser/<site>-auth.json
```

> **安全**：state 文件含明文会话令牌，必须加进 `.gitignore`，用完即删。

### A.3 找到并创建实例（通用流程，不写死元素）

```bash
# 1. 看当前页面有什么可点
agent-browser --session "$SESSION" snapshot -i -c

# 2. 按快照里的 @eN 操作，例如：
agent-browser --session "$SESSION" click @e12     # 「新建实例」/「创建」
agent-browser --session "$SESSION" snapshot -i    # 每次页面变化后必须重新快照

# 3. 选规格：先用 snapshot 看清有哪些可选项，不要猜下拉框的值
agent-browser --session "$SESSION" snapshot -i -c
agent-browser --session "$SESSION" select @e5 "<规格值>" --by label

# 4. 填时长/数量等
agent-browser --session "$SESSION" fill @e8 "4"

# 5. 点创建
agent-browser --session "$SESSION" click @e20

# 6. 等就绪（不要用固定 sleep，用页面文本等待）
agent-browser --session "$SESSION" wait --text "运行中" --timeout 300000
```

**通用原则**：

| 原则 | 原因 |
|---|---|
| 每次页面变化后重新 `snapshot` | ref 绑定文档，导航后旧 ref 失效 |
| 用 `wait --text` / `wait --url` 等条件等待 | 固定 `sleep` 既慢又不稳 |
| 不要猜元素 ref | 不同账号/不同时间页面结构可能不同 |
| 创建前先核对显存、核数、时长、价格 | 选错规格会白烧钱 |
| 记录实例标识（ID/名称/Endpoint） | 后续 iroh 连接与账目都要用 |

### A.4 规格选择的判断依据（不预设型号）

创建实例时按以下顺序确认，**不假设具体卡型**：

1. **显存**：题目要求的最小显存 × 安全系数（建议 ≥1.5×）。
2. **核数**：题目声明的 CPU 上限（内场 ≤64 核）。
3. **时长**：单轮 ≤7200 秒，但双轨自迭代要 ≥10 小时，选能覆盖的时长。
4. **价格**：按小时计费，长时间跑要算总价。
5. **卡型**：记录实际拿到的型号，**这个值要回填到 `task.toml` 的 `gpu_types[1]`**。

> ⚠️ `gpu_types = ["H20", "<实际运行卡>"]` 的第二项必须与正式 B/R `result.json` 的
> `hardware.nvidia_smi_gpu_names` 一致。若实例卡型与内场期望不符，先确认平台是否接受，
> 不要先跑完再发现配置对不上。

---

## 三、阶段 B：Web 终端接管（部署 P2P 服务的入口）

创建好实例后，通常要在网页终端里做一次部署。有两条硬规则（来自 `remote-p2p-compute`）：

### B.1 单行 Base64 注入（防多行截断）

xterm.js / Web VS Code 终端对多行 `heredoc` 粘贴极易截断或卡住：

```bash
B64=$(base64 -w0 <<'EOF'
# 你的多行部署脚本
EOF
)
agent-browser --session "$SESSION" focus "@$TERM_REF"
agent-browser --session "$SESSION" keyboard inserttext "echo '$B64' | base64 -d > /tmp/run.sh && bash /tmp/run.sh"
agent-browser --session "$SESSION" press Enter
```

### B.2 无损回读终端输出

Web VS Code 终端默认走 Canvas，DOM 不暴露历史输出。回读时：

```
按 F1 → 切换「切换屏幕阅读器辅助功能模式」
→ agent-browser snapshot -c 提取 StaticText 行
→ 读完立即切回普通模式（否则键盘输入被只读视图吞掉）
```

---

## 四、阶段 C：iroh-ssh 部署与连接

> 完整规则见 `remote-p2p-compute` 技能；这里只列出与出题流程相关的关键点。

### C.1 多机防撞（**最容易踩**）

多台实例共享同一持久盘时：

- 公共二进制可共用：`/mnt/workspace/.iroh/iroh-ssh`
- **密钥目录必须按机器隔离**：`/mnt/workspace/.iroh/<machine_tag>/root_ssh/`
- **严禁**两台在线机器共用同一个 `irohssh_ed25519`——会导致 Endpoint ID 冲突

建议 `<machine_tag>` 用「题号-用途-序号」，如 `0340-baseline-1`、`0340-reference-1`。

### C.2 部署脚本模板

```bash
# 容器内执行（经 Web 终端 Base64 注入）
mkdir -p /root/.ssh && chmod 700 /root/.ssh
echo "<本机公钥>" >> /root/.ssh/authorized_keys && chmod 600 /root/.ssh/authorized_keys
mkdir -p /mnt/workspace/.iroh/<machine_tag>
cp -r /root/.ssh/* /mnt/workspace/.iroh/<machine_tag>/root_ssh/
nohup /mnt/workspace/.iroh/iroh-ssh server --persist > /tmp/iroh_server.log 2>&1 &
sleep 2 && grep -oE '[0-9a-f]{64}' /tmp/iroh_server.log | head -1   # Endpoint ID
```

### C.3 生成本机恢复脚本（实例重启后秒级重连）

```bash
# 在持久盘生成 start_<machine_tag>.sh，内容就是上面那段部署脚本
# 实例重启后，网页终端只需跑：bash /mnt/workspace/.iroh/start_<machine_tag>.sh
```

### C.4 本机连接

```bash
~/.local/bin/iroh-ssh -i ~/.ssh/id_ed25519_baimo_server \
  -o StrictHostKeyChecking=accept-new root@<ENDPOINT_ID> '<命令>'
```

> 密钥路径按实际调整。`iroh-ssh` 没有 `--version`，版本自查只能看二进制大小或重下。

---

## 五、阶段 D：传文件与控制运行

### D.1 传文件（两种方式按体积选）

```bash
# 方式 A：rsync 增量（推荐，适合反复迭代）
rsync -avz -e "$HOME/.local/bin/iroh-ssh -i $HOME/.ssh/id_ed25519_baimo_server" \
  ./local_dir/ root@<ENDPOINT_ID>:/mnt/workspace/work/

# 方式 B：tar 管道（适合小中体积单次传输）
tar -czf - ./local_dir | ~/.local/bin/iroh-ssh -i ~/.ssh/id_ed25519_baimo_server \
  root@<ENDPOINT_ID> 'mkdir -p /mnt/workspace/work && tar -xzf - -C /mnt/workspace/work'
```

### D.2 跑实验前必检

```bash
# 1. 硬件与剩余时长
~/.local/bin/iroh-ssh ... root@<ENDPOINT_ID> 'nvidia-smi; df -h /mnt/workspace; nproc'

# 2. 线程环境变量（防线程膨胀拖慢/崩溃）
~/.local/bin/iroh-ssh ... root@<ENDPOINT_ID> \
  'export OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=8 MKL_NUM_THREADS=8; <训练命令>'

# 3. 长任务后台跑并写日志到持久盘
~/.local/bin/iroh-ssh ... root@<ENDPOINT_ID> \
  'nohup bash /mnt/workspace/work/run.sh > /mnt/workspace/logs/run_$(date +%s).log 2>&1 &'
```

### D.3 产物回传与校验

跑完后把 `optimization_evidence/` 拉回本地，然后用本 Skill 的校验器核验：

```bash
rsync -avz -e "$HOME/.local/bin/iroh-ssh -i $HOME/.ssh/id_ed25519_baimo_server" \
  root@<ENDPOINT_ID>:/mnt/workspace/work/optimization_evidence/ ./optimization_evidence/

python3 scripts/check_artifact_recovery.py <题包目录>
python3 scripts/check_quality_gates.py <题包目录>
```

---

## 六、与出题流程的对应关系

| 出题阶段 | 本文件覆盖的部分 |
|---|---|
| 阶段 1 领题设计 | 不涉及（纯本地判断） |
| 阶段 2 构建题包 | 不涉及（本地写代码） |
| **阶段 3 双轨自迭代** | **A（创建实例）→ B（Web 终端）→ C（P2P）→ D（跑实验）** |
| 阶段 4 整理交付 | D.3（产物回传 + 两个校验器） |

---

## 七、故障速查

| 症状 | 原因 | 处理 |
|---|---|---|
| `snapshot` 里找不到元素 | 页面还在加载 | `wait --text "<期望文本>"` 后重新 snapshot |
| ref 报「no longer loaded」 | 页面导航了 | 重新 snapshot 拿新 ref |
| 多行粘贴卡住 | Web 终端截断 | 改用单行 Base64 注入 |
| 终端输出读不到 | Canvas 渲染 | F1 切无障碍模式，读完切回 |
| Endpoint ID 冲突 | 两台机器共用了密钥 | 按 `<machine_tag>` 隔离密钥目录 |
| rsync 断连 | 实例重启或网络抖动 | 跑 `start_<machine_tag>.sh` 重连后重试 |
| `nvidia-smi` 卡型与预期不符 | 选错规格 | 记录实际卡型，回填 `gpu_types[1]`；必要时重建 |
