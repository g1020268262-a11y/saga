# E2：基于参考源码的 OTK 转交模型与本地复现

固定参考版本为 `7372111bea150e32cee390a616849316d2780bfc`。本目录的 `saga_otk_source.spthy` 是从已有 OTK 转交小模型扩展的新模型文件，专门显式表示源码中的 HTTP 拒绝分支、独立 ACT 请求额度和首次后端执行。它不替换上级目录中已经验证过的模型或历史证据。

以下行号对应该参考版本的生产源码。当前工作区生产 Python、`config.yaml` 和 `requirements.txt` 与该版本无 Git 内容差异；运行时仍须保存实际输入快照并重新核对版本和哈希，不能以本文代替验证。模型与 Python 之间没有建立形式化精化证明。

## 两种额度必须分开

| 数量 | 参考源码 | 本模型的表示 |
|---|---|---|
| 发送方对 A 的 OTK 领取额度 | `saga/provider/provider.py:444–451,458–469,499–517` | B 一个线性 `ProviderCredit`；C 默认一个，`ZERO_BUDGET` 时没有；单次初始化，无补充规则 |
| A 的 ACT 初始应用请求额度 | `saga/agent.py:321–328`；`saga/config.py:75` | `ConfiguredACTQuota('q50')`，ACT 加密元数据包含独立额度 `q50` |
| A 已签发 ACT 的可用次数 | `saga/agent.py:337–381,598–605` | 首次应用必须满足 `PositiveACTQuota` 与 `ACTDebit('q50','q49')`；随后只保存 `SpentObservedToken(...,'q49')`，不再展开后续应用 |

`Q_MAX=50` 是固定参考源码中的常量。联系预算为 0 不会将 ACT 请求额度自动变为 0。`ACT_ZERO_QUOTA` 是单独的反事实对照，不代表参考源码的默认配置；该开关将符号 ACT 初值设为 `q0`，仍允许签发、解密，但应用请求被实际额度守卫对应的规则拒绝。

模型未展开 50 次请求、客户端发送后扣减、并发扣减、时间或额度更新。`q50→q49` 只保留一次普通应用请求所涉及的具体比较与扣减，不是任意整数算术模型。

## 源码到规则的对应

| 模型事实、规则或事件 | 参考源码 | 保留的含义与抽象 |
|---|---|---|
| `Setup`、`Registered`、`Client` | `saga/agent.py:99–237,958–1045`；`saga/provider/provider.py:409–427` | B/C 是不同身份，PAC 与真实 TLS 对端、注册材料正确绑定。证书、Provider stamp 和用户签名已通过的状态直接初始化；模型不展开注册、证书链、签名验证或 TLS 握手 |
| `UniqueSetup`、`CQuotaInitialization` | 具体实验的固定初始状态 | 至多初始化一次；线性初始化事实只能消费一次，不能通过重复初始化补充 C 额度。此限制用于表示固定实验，不排除任何针对安全结论的轨迹 |
| `Sender_Requests_Access` | `saga/agent.py:280–293` | 发送方以自己的认证身份向 Provider 请求 A 的 OTK |
| `Provider_Issues_OTK` | `saga/provider/provider.py:458–554,563–576` | Provider 检查发送方额度和 OTK 池，Mongo 原子更新消费一枚额度和一枚 OTK，响应 HTTP 200。模型分离 Provider 发放状态与 A 本地消费状态 |
| `Provider_Rejects_Initial_Zero_Request` | `saga/provider/provider.py:444–451` | 匹配联系策略初值为 0 时在 Mongo 更新之前拒绝；记录 `ProviderHTTPStatus(...,'403','initial_zero_budget')` |
| `Provider_Rejects_Exhausted_Request` | `saga/provider/provider.py:458–469,558–560` | 正预算领取后 `counter[aid].budget` 为 0，Mongo 过滤器不匹配，`None` 被统一映射为 HTTP 404；记录 `ProviderHTTPStatus(...,'404','depleted_positive_budget')`。这不是 HTTP 429，也不是初始零预算的 HTTP 403 分支 |
| `ProviderRejectExhausted` | 上述两个无额度分支的共同观察 | 保留原模型中的共同事件名供原引理使用；精确状态码由同一步的 `ProviderHTTPStatus` 区分，不能据事件名推断 C 曾经领取过 OTK |
| `Sender_Receives_OTK` | `saga/agent.py:280–293` | Provider 响应通过私有、带端点身份的消息到达领取者后，才产生持有状态和一次转交许可 |
| `B_Forwards_OTK_To_C`、`C_Receives_Forwarded_OTK` | 研究威胁模型新增行为 | B 主动共享已经领取但尚未在 A 处消费的公有 OTK；不是诚实客户端现有函数。没有共享 B 的长期私钥、PAC 私钥或已有 ACT |
| `Sender_Requests_Token`、`LocalAllows` | `saga/agent.py:794–836,940–974,1021–1045` | C 用 C 自身 card、stamp、证书和 PAC 提交来自 B 的 OTK。A 仅在联系策略匹配值 `<0` 时拒绝（第 951 行），因此默认零预算配置仍有 C 的本地允许状态。Provider 的非负策略状态与实际领取额度守卫分开表示 |
| `Receiver_Rejects_Local_Policy` | `saga/agent.py:951–955` | 单变量拒绝对照只把 A 对 C 的本地策略设为 −1，Provider 的 C 领取策略不变。拒绝发生在 OTK 查找、删除之前；规则不消费 A 的 OTK |
| `ReceiverUnusedOTK`、`Receiver_Issues_Token` | `saga/agent.py:1062–1076` | OTK 必须存在于 A 的本地字典，并在锁内删除。没有加入源码中不存在的“提交者等于原领取者”检查 |
| DH、KDF | `saga/agent.py:849–872,1078–1094` | A 用 `PAC_sender^SOTK`，发送方用 `OTK^SAC_sender`，共同采用 `access-control-shdk-exchange` 域标签。X25519、HKDF 和字节编码抽象为理想 DH 与哈希 |
| ACT 内容、`ACTInitialQuota` | `saga/agent.py:295–335,1093–1103`；`saga/common/crypto.py:447–512` | 新随机 ACT 绑定实际发送方 PAC，初始应用额度来自独立 Q_MAX；理想对称加密替代 AES-GCM，省略具体 nonce 和时间字段，仅选取未过期的执行 |
| `Sender_Decrypts_Token`、`ClientDecryptedACTQuota` | `saga/agent.py:849–874` | 正确 DH 密钥解密出相同 ACT、PAC 和初始额度后，脚本才进入应用阶段。此客户端路径约束不是 A 端能够单独证明客户端已解密的守卫 |
| `Sender_Sends_Application_Request` | `saga/agent.py:447–481,483–529` 的帧格式；主动 C 的实验驱动 | 沿用真实帧格式。为观察接收端拒绝，反事实 ACT=0 对照也可以主动提交应用帧；诚实 `initiate_conversation` 自身另有 `received_token_is_valid` 检查，不在该主动发送规则中强制执行 |
| `Receiver_Accepts_Application_Request`、`AcceptedACTQuota` | `saga/agent.py:337–381,594–605` | 活动 token、PAC 和正应用额度必须匹配；选取未过期、普通非任务完成消息。保留 `50→49` 扣减，但只观察每枚 ACT 的第一次应用 |
| `BackendExecuted` | `saga/agent.py:608–631` | 在前述检查与扣减通过后选取正常返回的 `local_agent.run`。模型将受理、扣减和后端执行压缩在同一规则，同一步事件对应不是 Python 原子性或任意后端可用性的证明 |
| `Receiver_Rejects_Zero_ACT_Quota` | `saga/agent.py:363–366,598–601` | ACT 存在且可解密仍不等于应用可受理；请求额度为 0 时不进入后端。用于反事实对照验证模型是否包含该检查点 |

## 场景及开关

默认配置对应场景 A：A 有两个 OTK，B/C 初始领取预算各 1，两端非负策略允许 B/C，B 可以主动转交。`transfer_after_C_exhaustion_completes` 明确要求 C 已自行领取并完成一次应用、再次领取遭 HTTP 404 拒绝、B 的另一枚 OTK 随后转交、C 再获一次应用受理。

`ZERO_BUDGET` 对应场景 B：C 没有任何 Provider 领取机会，A 的本地策略仍允许 C，B 有一个机会。`zero_budget_C_first_request_without_issue` 明确要求 C 首次领取遭 HTTP 403 拒绝，B 领取并主动转交，C 完成 ACT 签发、解密和首次应用，且整条轨迹无向 C 发放的事件。

`NO_FORWARD` 只移除 B→C 主动转交。此新模型中的 `DENY_C` 是单变量对照：只将 A 对 C 的本地策略设为负预算 −1，Provider 的 C 领取策略保持原样；因此与 `ZERO_BUDGET` 组合时，Provider 仍因初始零预算返回 403，A 则独立拒绝 C 的 token 请求。它的含义与上级旧模型中“两端同时拒绝”的同名开关不同。统一模型包含独立的 `DENY_C_BOTH` 开关：双端负预算拒绝，Provider 明确产生 HTTP 403，且不产生 C 的 ProviderAllows；即使初始化正领取额度也不能越过策略检查。原 `DENY_C` 单变量对照不变。该控制已在正预算和零预算两组配置中完成原生验证，结果与旧版双端拒绝控制一致。`ACT_ZERO_QUOTA` 单独改变符号 ACT 初值为 0，是区别“拿到 ACT”和“实际后端调用”的反事实对照。开关可以组合；不能将对照结果当作默认参考源码的运行结果。

## 引理清单和判读

基础配置保留原有十条引理，并始终加入三条，总计 13 条：

- `accepted_application_has_positive_ACT_quota`：每次受理都有同一步的 `q50→q49` 观察；反事实零 ACT 额度配置中的成立可能为空成立，需要同时读取存在性查询。
- `accepted_application_has_backend_execution`：所选正常返回后端抽象中的同一步事件对应；不是独立证明 Python 后端调用必然成功。
- `backend_requires_matching_token_decryption`：每次模型中的后端执行之前已有同 ACT／PAC／OTK 的签发和客户端解密。

`ZERO_BUDGET` 另外加入原有的 `zero_budget_C_never_issued`、`zero_budget_C_uses_zero_OTKs`、`zero_budget_C_first_request_without_issue`，总计 16 条。零预算下“成功使用的不同 OTK 数为 0”恰好等价于没有任何成功使用事件；原有“最多使用一个”不能代替零上限。

`ACT_ZERO_QUOTA` 另外加入 `zero_ACT_quota_C_token_decrypted_and_application_rejected`（存在性）和 `zero_ACT_quota_prevents_backend_execution`（全轨迹），因此单独启用共 15 条，与 `ZERO_BUDGET` 组合共 18 条。前者检查可签发并解密却被应用额度守卫拒绝的路径；后者检查后端执行不可达。

所有查询均记录原生实际结果，不把任何 `verified`／`falsified` 组合作为实验成功的预设条件。`exists-trace: verified` 表示找到见证；`exists-trace: falsified` 表示该配置无满足公式的轨迹。`all-traces: falsified` 才表示对应全称安全性质存在反例。模型的原生轨迹和实现的执行日志是不同证据，不互相替代。

## 实现复现需要核对的数据

两个场景应分别记录 C 的 Provider 请求 HTTP 状态与正文、拒绝时 Provider OTK 池和计数器、B 领取及转交的 OTK 指纹、C 自身身份/PAC/证书、A 的本地 OTK 消费、新 ACT 的初始额度和 PAC、C 解密与 A 初始存储是否一致，以及普通应用响应、A 的额度变化和实际 `local_agent.run` 调用计数。动态随机量以实际值或明确的哈希关联，不手工编造执行步骤。

可以使用本地生成的真实证书签名和预置注册记录，但应列明这些初始化替代，不声称运行了完整注册流程。确定性的计数 `LocalAgent` 是 SAGA 抽象后端接口的本地实现，用于观察实际调用点；这不等于调用外部模型或业务服务。为检查参考实现的实际应用守卫，不能像旧 `consumer_validation` 第一阶段实验那样截断 `receive_conversation` 或禁止后端运行。

这些固定配置结果不能推出任意预算或完整 SAGA 生命周期的定理，也不能证明在任意时间、并发、撤销、真实部署配置或任意恶意角色下的行为。
