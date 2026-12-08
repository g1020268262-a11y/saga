# E2：源码对齐的 OTK 转交复现

参考版本固定为 `7372111bea150e32cee390a616849316d2780bfc`。本目录包括独立的源码对齐 Tamarin 模型和实际实现复现；上级目录的 E1 模型、脚本和历史证据保留。

## OTK 统一模型（已完成原生验证）

`saga_otk_source.spthy` 正式替代上级目录的旧版 E1 模型，保留原有 18 条引理的名称、类型和公式。旧版模型及其历史证据暂时保留在研究开发仓库中，后续正式维护统一模型。

`DENY_C` 保留仅接收方 A 拒绝 C 的含义。`DENY_C_BOTH` 表示 Provider 与 A 双端负预算拒绝。统一模型补齐正预算禁止转交、正预算双端拒绝和零预算双端拒绝三组历史控制。

使用 WSL `TamarinVerify` 中的 Tamarin 1.12.0 与 Maude 3.5.1 完成了 8 组配置、121 项原生查询。E1 的 69 项及 E2 的 79 项历史查询类型与结论全部一致。本轮复验范围为形式化模型。下文的 E2 五组、79 项查询以及实现层实验均为合并前的历史结果。

正式验证证据保存在 `merge-validation-20261208-round2-f4b039b-formal/`。

- [正式验收报告](merge-validation-20261208-round2-f4b039b-formal/REPORT.zh-CN.md)
- [原生验证摘要](merge-validation-20261208-round2-f4b039b-formal/summary.json)
- [逐项回归记录](merge-validation-20261208-round2-f4b039b-formal/query-comparison.tsv)
- [独立审计结果](merge-validation-20261208-round2-f4b039b-formal/independent-audit.stdout.json)
- [归档文件与 SHA-256 清单](merge-validation-20261208-round2-f4b039b-formal/SHA256SUMS)

如需复验，在 Tamarin/Maude 环境中从仓库根目录执行以下命令。每次运行使用新的输出目录。

```bash
validation_dir="proofs/otk_transfer/implementation/merge-validation-$(date -u +%Y%m%dT%H%M%S%NZ)"
python3 -B proofs/otk_transfer/implementation/verify_model.py --model proofs/otk_transfer/implementation/saga_otk_source.spthy --output "$validation_dir" --timeout 180
python3 -B proofs/otk_transfer/implementation/check_merge_results.py "$validation_dir/summary.json"
```

`check_merge_results.py` 按历史证据逐项比较原生查询的类型与结果。完整实现验证与独立审计使用新的归档。核对历史归档时使用对应提交的审计代码和历史快照。

## 合并前 E2 验证与实现实验结果

合并前 E2 运行归档为 `evidence/20261204T071700532503Z/`。

[综合结果与独立核对报告](audit/20261204T071700532503Z/REPORT.zh-CN.md) 汇总实现数据、五组模型查询及两份原生见证投影。独立审计核对了原始 115 个产物、31 个参考源码绑定和全部 79 项查询，完整性检查通过；原始证据保持原样。

| 检查 | 场景 A：C 初始领取额度 1 | 场景 B：C 初始领取额度 0 |
|---|---|---|
| C 正常领取 | HTTP 200，完成一次应用请求 | 首次领取即拒绝 |
| C 无额度时 `/access` 的精确状态 | **404**，此时 Provider 池仍剩 1 枚 OTK | **403**，此时 Provider 池仍有 2 枚 OTK |
| B 领取并转交 | HTTP 200；公有 OTK 在 A 处尚未消费 | HTTP 200；公有 OTK 在 A 处尚未消费 |
| C 使用转交 OTK 的结果 | 第二个 ACT 和第二次应用请求成功 | 第一个 ACT 和首次应用请求成功 |
| Provider 向 B/C 的发放次数 | 1 / 1 | 1 / 0 |
| C 成功使用的不同 OTK 数 | 2 | 1 |
| ACT 解密内容与 A 初始存储记录 | 两枚均完全一致，绑定 C 的 PAC | 完全一致，绑定 C 的 PAC |
| 每枚 ACT 初始额度 → A 处理一次请求后的额度 | 50 → 49 | 50 → 49 |
| 实际后端调用计数 | 2，每次请求增加 1 | 1 |

额度耗尽的 HTTP 404 是源码的通用错误分支，不能误记为 403 或 429。Provider 发放次数仍遵守各自领取额度；观察到的是领取者与使用者可以不同。

接收方单变量对照仅把 A 对 C 的本地策略改为 −1，Provider 仍给 C 配置 0：C 未收到 ACT，A 未消费该 OTK，后端调用计数为 0。

## 实际执行范围

`experiment.py` 使用生产 Provider/Agent 构造、真实独立 MongoDB 更新管线、回环 HTTPS/mTLS、TLS 1.3 Agent 连接，以及未替换的 `handle_i_agent_connection`、认证检查、DH/HKDF、ACT 加解密、`token_is_valid`、`receive_conversation` 和额度扣减。Provider 证书获取同样使用生产方法访问本地 HTTPS `/certificate`。

CA、已注册身份及其有效签名证书是本地预置夹具；不执行在线 CA 下载和完整注册。一次性 listener 与脚本客户端控制实验顺序，客户端沿用生产帧格式并持有 C 自身证书、card、stamp、PAC 与私钥；没有调用完整 `Agent.connect` 生命周期。B 到 C 只共享领取的公有 OTK。

后端采用 `LocalAgent` 接口的确定性计数实现，实际由生产会话处理路径调用并返回 ACK。它用于证明请求通过检查进入后端，不调用外部 LLM 或工具。ACT 初始解密／存储一致性在应用发送前检查；发送一帧后检查 A 的额度扣减，未验证后续全部 50 次通信或双端一般计账一致性。

本地 X.509 夹具显式给出 UTC 有效期与 CA 约束，以便真实 TLS 验证；没有跳过 TLS 或协议认证。所有夹具边界均记录在每个案例结果和 manifest 中。

## 合并前的源码对齐模型

`saga_otk_source.spthy` 从已有 OTK 转交小模型扩展为一个新文件，显式加入：

- 初始零预算 403、正额度耗尽 404 及领取与转交的事件顺序；
- 与领取预算独立的 ACT 初始额度 `q50`，首次请求的正额度检查与 `q50→q49`；
- 首次普通应用请求的后端调用观察事件；
- 移除转交、仅 A 本地拒绝 C，以及 ACT 初始额度为 0 的反事实对照。

合并前 E2 的五组配置共 79 条查询，全部取得终局结果。场景 A 的“耗尽后转交完成第二次请求”和场景 B 的“未向 C 发放但首次请求成功”存在性查询均为 `verified`；同人领取安全性质在两主配置中均为 `falsified`。移除转交或 A 本地拒绝时，零预算首次成功的存在性查询为 `falsified`。

ACT 零额度仅是模型反事实对照：可签发和解密，但应用被拒绝，后端不可达。真实实现主实验始终保留源码 `Q_MAX=50`。

模型只观察每枚 ACT 首次应用，将受理、扣减和正常返回的后端调用压缩在同一步；相应同一步对应引理来自该抽象，不证明 Python 中的原子性、任意后端可用性或完整模型／实现精化。源码映射和全部取舍见 [SOURCE_MAP.zh-CN.md](SOURCE_MAP.zh-CN.md)。

## 复现与证据

本机已有依赖环境与 MongoDB，可从仓库根目录运行：

```powershell
& '.\proofs\consumer_validation\.runtime\venv\Scripts\python.exe' -B '.\proofs\otk_transfer\implementation\run_experiment.py'
```

脚本会启动自己的回环 MongoDB，核对唯一数据目录及子进程，逐案例启动、关闭本地 HTTPS/TLS 服务，并清理临时数据库和密钥。它不连接已有数据库。`--mongod` 可指定本地 MongoDB 可执行文件，`--skip-model` 只运行实现部分。完整运行需要 WSL `TamarinVerify` 中的 Python、Tamarin 和 Maude。

沙箱若阻止回环套接字，需要授予该具体命令运行权限。首次沙箱运行及随后 Windows MongoDB `serverStatus` 本地化元数据编码错误的准备运行均已保留，未进入案例；完成结果应读取上面指定的运行目录。

每次创建新的证据目录，保存固定 Git 版本的源码字节、工作文件哈希、加载模块绑定、实验脚本与模型快照、依赖版本、命令／退出码、HTTP 结果、事件流、ACT 元数据、后端调用以及 Tamarin 原生 proof/JSON/DOT。`all_completed` 与 `all_conclusive` 仅表示执行和证据完整，均不要求安全引理必须成立或失败。

- [合并前实现与模型运行报告](evidence/20261204T071700532503Z/REPORT.zh-CN.md)
- [综合独立核对报告及原生见证](audit/20261204T071700532503Z/REPORT.zh-CN.md)
- [场景 A 原始观察](evidence/20261204T071700532503Z/cases/scenario_A_budget1/result.json)
- [场景 B 原始观察](evidence/20261204T071700532503Z/cases/scenario_B_budget0/result.json)
- [合并前 E2 模型查询结果](evidence/20261204T071700532503Z/model/summary.json)
- [源码与产物清单](evidence/20261204T071700532503Z/manifest.json)

这些结果支持该固定版本和本地夹具下的实现复现，以及相应有限符号模型的结论；没有进行真实部署攻击或完整在线注册验证。
