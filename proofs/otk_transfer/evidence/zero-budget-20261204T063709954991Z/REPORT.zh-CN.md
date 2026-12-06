# 零预算 OTK 模型：本次 Tamarin 结果

证据目录：`zero-budget-20261204T063709954991Z`。

本报告依据本次原生输出生成，没有预置任何引理必须成立或失败。`verified`／`falsified` 均是可记录的终局结果；运行完整性另行检查。

零预算配置仅将 C 的 Provider 领取额度设为 0；B 仍有一次领取机会，A 仍有两个 OTK。普通零预算配置中 A 的本地策略允许 C，对应仅拒绝负值的策略抽象。禁止转交和两端明确拒绝 C 是另外的对照配置。

| 引理／检查 | 零预算＋转交 | 零预算＋禁止转交 | 零预算＋明确拒绝 C | 原预算 1＋转交 | 原预算 1＋禁止转交 | 原预算 1＋明确拒绝 C |
|---|---|---|---|---|---|---|
| B 自行领取后完成请求（存在性）<br>`normal_B_completes` | `verified`（找到见证） | `verified`（找到见证） | `verified`（找到见证） | `verified`（找到见证） | `verified`（找到见证） | `verified`（找到见证） |
| C 自行领取后完成请求（存在性）<br>`normal_C_completes` | `falsified`（无此轨迹） | `falsified`（无此轨迹） | `falsified`（无此轨迹） | `verified`（找到见证） | `verified`（找到见证） | `falsified`（无此轨迹） |
| C 自行使用并耗尽后通过转交完成第二次请求（存在性）<br>`transfer_after_C_exhaustion_completes` | `falsified`（无此轨迹） | `falsified`（无此轨迹） | `falsified`（无此轨迹） | `verified`（找到见证） | `falsified`（无此轨迹） | `falsified`（无此轨迹） |
| Provider 对每方最多发放一次<br>`provider_per_sender_issuance_limit` | `verified`（成立） | `verified`（成立） | `verified`（成立） | `verified`（成立） | `verified`（成立） | `verified`（成立） |
| Provider 对每个 OTK 最多发放一次<br>`provider_issues_each_OTK_once` | `verified`（成立） | `verified`（成立） | `verified`（成立） | `verified`（成立） | `verified`（成立） | `verified`（成立） |
| A 对每个 OTK 最多消费一次<br>`receiver_consumes_each_OTK_once` | `verified`（成立） | `verified`（成立） | `verified`（成立） | `verified`（成立） | `verified`（成立） | `verified`（成立） |
| 受理前有匹配的 ACT 签发与客户端解密<br>`accepted_request_has_matching_token_and_decryption` | `verified`（成立） | `verified`（成立） | `verified`（成立） | `verified`（成立） | `verified`（成立） | `verified`（成立） |
| 长期私钥未公开<br>`long_term_keys_not_disclosed` | `verified`（成立） | `verified`（成立） | `verified`（成立） | `verified`（成立） | `verified`（成立） | `verified`（成立） |
| 成功使用要求此前向同一发送方发放该 OTK<br>`successful_use_requires_issue_to_same_sender` | `falsified`（存在反例） | `verified`（成立） | `verified`（成立） | `falsified`（存在反例） | `verified`（成立） | `verified`（成立） |
| 每方最多使用一个不同 OTK（原预算 1 候选界限）<br>`sender_uses_at_most_one_distinct_OTK` | `verified`（成立） | `verified`（成立） | `verified`（成立） | `falsified`（存在反例） | `verified`（成立） | `verified`（成立） |
| Provider 从未向零预算 C 发放 OTK<br>`zero_budget_C_never_issued` | `verified`（成立） | `verified`（成立） | `verified`（成立） | 不适用（未编入该配置） | 不适用（未编入该配置） | 不适用（未编入该配置） |
| 零预算 C 成功使用的 OTK 数为 0<br>`zero_budget_C_uses_zero_OTKs` | `falsified`（存在反例） | `verified`（成立） | `verified`（成立） | 不适用（未编入该配置） | 不适用（未编入该配置） | 不适用（未编入该配置） |
| 未向 C 发放而 C 通过转交完成首次请求（存在性）<br>`zero_budget_C_first_request_without_issue` | `verified`（找到见证） | `falsified`（无此轨迹） | `falsified`（无此轨迹） | 不适用（未编入该配置） | 不适用（未编入该配置） | 不适用（未编入该配置） |

## E1 所需结果的实际判读

- 成功使用要求此前向同一发送方发放该 OTK：`falsified`（存在反例）。
- 零预算 C 成功使用的 OTK 数为 0：`falsified`（存在反例）。
- Provider 从未向零预算 C 发放 OTK：`verified`（成立）。
- 未向 C 发放而 C 通过转交完成首次请求（存在性）：`verified`（找到见证）。
- 受理前有匹配的 ACT 签发与客户端解密：`verified`（成立）。

## 语义与证据边界

存在性查询的 `verified` 表示存在满足公式的执行；其 `falsified` 表示该模型配置中不存在这种执行。全轨迹安全查询的 `falsified` 表示找到反例，`verified` 表示该模型配置下成立。不能把两类查询的同一输出词解释成同一研究结论。

原有 `normal_C_completes` 要求 C 自行从 Provider 领取，原有耗尽后转交见证还要求C 先自行领取并使用。这些公式在零预算配置下的结果不能代替新引理对转交首次使用的检查。原有“最多使用一个不同 OTK”仍是预算 1 的界限，不表示预算 0 的使用界限。

领取次数、OTK 单次消费、ACT 与实际 PAC 的绑定，以及领取者／使用者一致性是不同性质。单个性质的验证结果不自动推出其他性质。对 C 不可达的对照中，针对 C 的全称性质可能空成立；应同时读取存在性查询及 B 正常路径结果。

模型仅覆盖固定 A/B/C、单次初始化、固定策略和额度、两个 OTK、理想身份绑定与 mTLS、B 主动共享领取到的公有 OTK、C 使用自己的私钥完成 DH、每个 ACT 的首次应用请求。没有展开完整注册、策略更新、撤销、任意整数预算、ACT 过期／复用、线程竞态或任意恶意实体行为。本次不运行真实服务，不是 Python 到 Tamarin 的形式化精化证明，也不据此宣称原协议承诺了所有候选强性质。

## 运行完整性与证据

本次请求 69 项查询，取得 69 项类型匹配且结果终局的查询。
完整性状态：`all_conclusive: true`。此状态不要求任何特定 verified／falsified 组合。

- [机器结果](summary.json)
- [输入、源码、工具与产物哈希清单](manifest.json)
- 每个配置目录保留解析／证明命令、退出码、stdout、stderr、证明文件及 JSON/DOT 图。
- 零预算＋转交：[原生首次使用见证](zero_budget/witness.zh-CN.md)，[机器核对及原始 JSON 哈希](zero_budget/witness.json)。
- 零预算＋禁止转交：首次使用存在性查询返回 `falsified`，不生成见证。
- 零预算＋明确拒绝 C：首次使用存在性查询返回 `falsified`，不生成见证。
