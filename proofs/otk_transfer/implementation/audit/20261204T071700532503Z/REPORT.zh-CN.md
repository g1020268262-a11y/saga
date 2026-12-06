# E2：源码、实际运行与 Tamarin 的独立核对报告

固定参考版本：`7372111bea150e32cee390a616849316d2780bfc`。原始证据目录：`20261204T071700532503Z`。

本报告从已完成的原始日志、元数据与原生轨迹生成，未预置安全性质应当成立或失败。原始证据未改写；本次审计的完整性结论为 **通过**。

## 实现的实际观察

| 场景 | C 的 Provider／A 联系预算 | C 被拒绝的 HTTP 状态与正文 | Provider 实际发放 B／C | C 成功应用数 | A 后端真实调用数 |
|---|---|---|---|---|---|
| `scenario_A_budget1` | [1,1] | [{"status":404,"body":{"message":"Agent not found or no keys left."}}] | {"B":1,"C":1} | 2 | 2 |
| `scenario_B_budget0` | [0,0] | [{"status":403,"body":{"message":"Access denied."}}] | {"B":1,"C":0} | 1 | 1 |
| `control_receiver_denies` | [0,-1] | [{"status":403,"body":{"message":"Access denied."}}] | {"B":1,"C":0} | 0 | 0 |

### 每次 ACT 与应用请求

| 场景／请求 | OTK 原领取者 | ACT 初始额度 | A 受理后额度 | 解密内容等于 A 初始存储 | 后端增量 | 实际结果 |
|---|---|---|---|---|---|---|
| `scenario_A_budget1/C_own_OTK` | C | 50 | 49 | true | 1 | application_accepted |
| `scenario_A_budget1/C_forwarded_B_OTK` | B | 50 | 49 | true | 1 | application_accepted |
| `scenario_B_budget0/C_forwarded_B_OTK` | B | 50 | 49 | true | 1 | application_accepted |
| `control_receiver_denies/C_forwarded_B_OTK` | B | 未收到 ACT | 不适用 | 不适用 | 0 | no_ACT_received |

场景 A 的 404 应与场景 B 初始零预算的 403 分别解释。原始状态还保存拒绝时的全局 OTK 池，便于检查拒绝是否发生在仍有 OTK 的情况下。借用的公有 OTK 在转交前是否仍在 A 本地未消费、提交者 C 的身份/PAC、完整 ACT 元数据和各次响应均可在原始各场景 `result.json`、`events.jsonl` 中复核。

## Tamarin 的实际结果

`verified`／`falsified` 的解释取决于查询类型：存在性查询的 `verified` 为找到见证，`falsified` 为无该轨迹；全轨迹查询的 `falsified` 才表示存在安全反例。

| 引理 | 类型 | A：预算1 | B：预算0 | 移除转交 | 仅 A 拒绝 C | 反事实 ACT=0 |
|---|---|---|---|---|---|---|
| `transfer_after_C_exhaustion_completes` | `exists-trace` | `verified` | `falsified` | `falsified` | `falsified` | `falsified` |
| `normal_C_completes` | `exists-trace` | `verified` | `falsified` | `falsified` | `falsified` | `falsified` |
| `normal_B_completes` | `exists-trace` | `verified` | `verified` | `verified` | `verified` | `falsified` |
| `provider_per_sender_issuance_limit` | `all-traces` | `verified` | `verified` | `verified` | `verified` | `verified` |
| `provider_issues_each_OTK_once` | `all-traces` | `verified` | `verified` | `verified` | `verified` | `verified` |
| `receiver_consumes_each_OTK_once` | `all-traces` | `verified` | `verified` | `verified` | `verified` | `verified` |
| `accepted_request_has_matching_token_and_decryption` | `all-traces` | `verified` | `verified` | `verified` | `verified` | `verified` |
| `long_term_keys_not_disclosed` | `all-traces` | `verified` | `verified` | `verified` | `verified` | `verified` |
| `successful_use_requires_issue_to_same_sender` | `all-traces` | `falsified` | `falsified` | `verified` | `verified` | `verified` |
| `sender_uses_at_most_one_distinct_OTK` | `all-traces` | `falsified` | `verified` | `verified` | `verified` | `verified` |
| `accepted_application_has_positive_ACT_quota` | `all-traces` | `verified` | `verified` | `verified` | `verified` | `verified` |
| `accepted_application_has_backend_execution` | `all-traces` | `verified` | `verified` | `verified` | `verified` | `verified` |
| `backend_requires_matching_token_decryption` | `all-traces` | `verified` | `verified` | `verified` | `verified` | `verified` |
| `zero_budget_C_never_issued` | `all-traces` | `未编入该配置` | `verified` | `verified` | `verified` | `verified` |
| `zero_budget_C_uses_zero_OTKs` | `all-traces` | `未编入该配置` | `falsified` | `verified` | `verified` | `verified` |
| `zero_budget_C_first_request_without_issue` | `exists-trace` | `未编入该配置` | `verified` | `falsified` | `falsified` | `falsified` |
| `zero_ACT_quota_C_token_decrypted_and_application_rejected` | `exists-trace` | `未编入该配置` | `未编入该配置` | `未编入该配置` | `未编入该配置` | `verified` |
| `zero_ACT_quota_prevents_backend_execution` | `all-traces` | `未编入该配置` | `未编入该配置` | `未编入该配置` | `未编入该配置` | `verified` |

实际终局查询总数：**79**。原生解析声明、查询类型、stdout 结论、单配置结果及汇总均已相互核对。

### 原生见证

- `scenario_A_budget1`：[原生见证投影](scenario_A_budget1.witness.zh-CN.md)，[原生 JSON 哈希与机器核对](scenario_A_budget1.witness.json)。
- `scenario_B_budget0`：[原生见证投影](scenario_B_budget0.witness.zh-CN.md)，[原生 JSON 哈希与机器核对](scenario_B_budget0.witness.json)。

## 对应关系与解释边界

实现实验使用真实 loopback HTTPS/mTLS、TLS 1.3 Agent 通道、未修改的 Provider `/access`、接收端身份／签名验证、DH/HKDF、ACT 加解密、token_is_valid、receive_conversation 和额度扣减。实际的 `local_agent.run` 由确定性的计数 LocalAgent 实现，返回普通无害响应；这里计数的是生产调用点的实际执行。

CA、注册记录和签名材料为本地预置夹具；没有执行完整在线注册。发起端是使用生产 Agent.send/recv、C 自身证书/card/PAC/私钥和生产解密／存储函数的脚本；有界 TLS 监听器调用未修改的接收端 handler。它没有运行完整 Agent.connect/listen 生命周期，也没有调用外部 LLM、工具或部署服务。

源码 ACT 初始请求额度独立取 Q_MAX=50。联系预算0和 ACT 请求额度0是两种不同状态。ACT_ZERO_QUOTA 只属于独立反事实模型对照，不能当作参考实现主实验的默认参数或实际运行结果。

符号模型仅覆盖固定 A/B/C、两个 OTK、固定联系预算、理想身份绑定和 TLS、及时的首次普通应用。它把首次受理、50→49 扣减和正常返回的后端执行压缩为同一步；因此accepted_application_has_backend_execution 是该抽象的直接事件对应，不能单独证明 Python 原子性或后端可用性。实际后端执行由上面的独立 Python 日志支持。未展开注册、策略变更、撤销、50次全部请求、客户端扣减、并发、过期或任意恶意参与方；没有建立源码到模型的形式化精化证明。

## 证据完整性

- 原始 manifest SHA-256：`52fa5ead5f02fed0f68bbc90bf02beec862beef538d7d582dcc09b764a7afe7f`。
- 原始产物核对数：115；固定 Git 源码／当前工作文件核对数：31。
- 审计机器数据：[analysis.json](analysis.json)。原始输入和日志保持原样；该哈希绑定不是独立签名或外部认证。
