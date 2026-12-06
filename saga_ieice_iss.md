# SAGA 论文修改与优化任务清单（目标：IEICE Trans. Inf. & Syst. Letter）

> **使用说明**：本清单整合了编辑部形式初审（Desk Check）、领域审稿大修意见（Major）与排版技术细节（Minor）。勾选任务框即可追踪进度，点击每条任务末尾的 **`[修改指南]`** 可直接跳转至对应的具体改法。

---

## 一、 模板形式与编辑部初审红线（必改）

- [x] **T1**：将 LaTeX 模板从 Section A（Fundamentals）切换为 Section D（Information and Systems） — [修改指南](#t1)
- [ ] **T2**：压缩英文 Summary 篇幅至 55–60 词左右（符合 Letter 约 50 词指南） — [修改指南](#t2)
- [ ] **T3**：严格控制全文最终排版不超过 4 页硬性上限，并确认版面费/会员状态 — [修改指南](#t3)
- [x] **T4**：将通讯作者邮箱更换为高校机构邮箱（`.edu.cn`） — [修改指南](#t4)

---

## 二、 核心技术与审稿大修任务（Major Revisions）

### 2.1 方法论与工具选型
- [ ] **T5**：在引言或第 3 节开篇补充工具选型论证（为何弃用 ProVerif，而结合 Tamarin 与 TLA+） — [修改指南](#t5)

### 2.2 问题一（ACP 接触策略匹配）
- [x] **T6**：重塑 3.1/4.1 节叙事重心，突出“局部策略偏差的端到端协议级传播效应” — [修改指南](#t6)
- [x] **T7**：补充 `scores` 计分与规则特异性的对应说明，并交代 `budget = 0` 的边界语义 — [修改指南](#t7)

### 2.3 问题二（OTK 未与领取者身份绑定）
- [x] **T8**：补做问题二（OTK 转交）在 SAGA 参考实现上的复现实验，补齐三项实证闭环 — [修改指南](#t8)
- [ ] **T9**：补强威胁模型辩护，正面回应“OTK 转交 vs. 代理共谋”的本质区别与单次转交限制 — [修改指南](#t9)

### 2.4 问题三（ACT 并发请求额度超限）
- [ ] **T10**：补充并发超额的线性放大效应分析（并建议补测高并发组如 4/8 连接） — [修改指南](#t10)
- [ ] **T11**：补充线程屏障（thread barrier）插桩的合理性辩护 — [修改指南](#t11)
- [ ] **T12**：补全实验环境、并发模型、初始额度 50 依据及 Tamarin/TLC 验证开销数据 — [修改指南](#t12)
- [ ] **T13**：厘清 TLA+ 中 `Accepted` 计数与参考实现后端业务调用之间的映射关系 — [修改指南](#t13)

### 2.5 修复设计、重验证与呈现优化
- [ ] **T14**：重写第 5 节，给出三条具体可落地的工程修复方案（含不阻塞业务处理的原子准入锁设计） — [修改指南](#t14)
- [ ] **T15**：在 Tamarin 与 TLA+ 模型中实施修复并完成形式化重验证（Re-verification） — [修改指南](#t15)
- [ ] **T16**：补充开源产物仓库链接（`.spthy`/`.tla`/复现脚本）与负责任披露（Responsible Disclosure）声明 — [修改指南](#t16)
- [ ] **T17**：压缩 4.1–4.3 节冗余模板句，并新增 1 张高信息密度的验证与实证结果汇总表 — [修改指南](#t17)

---

## 三、 前后衔接、符号排版与引用核查（Minor & Technical Errors）

- [ ] **T18**：修复第 2.1 节与第 3.3 节关于“发送方本地请求额度”的前后衔接断层 — [修改指南](#t18)
- [ ] **T19**：恢复第 2.1 节关于保存和携带 ACT 密文（`ciphertext`）的精确表述 — [修改指南](#t19)
- [x] **T20**：修复第 3.3 节 TLA+ 安全不变量中的严重符号渲染错误（`==` 与 `<=`） — [修改指南](#t20)
- [x] **T21**：修复第 3.1 节与第 3.2 节 Tamarin 引理代码块中的漏符号、粘连与空格问题 — [修改指南](#t21)
- [x] **T22**：补全第 4.1 节规则模式字符串（修复 `alice@example.com:*` 并写出全通配模式如 `*:*`） — [修改指南](#t22)
- [x] **T23**：清理英文稿与中文稿中遗留的细微拼写、标点及空格瑕疵 — [修改指南](#t23)
- [ ] **T24**：规范参考文献 `[1]`/`[3]` 同源引用说明，并补全 `[4]` 的源码仓库 URL — [修改指南](#t24)

---

# 详细修改指南

<a id="t1"></a>
### T1：切换 LaTeX 模板至 IEICE Section D (ISS)
* **问题**：当前英文 PDF 页眉为 `IEICE TRANS. FUNDAMENTALS`，DOI 为 `transfun.E0.A.1`，属于 Section A 模板。
* **怎么改**：在 `ieicej.cls` / `ieice.cls` 的 `\documentclass[...]{ieice}` 选项中，将分区参数修改为 `iss`（或按 IEICE ISS 最新官方模板包替换），确保编译后页眉显示为 `IEICE TRANS. INF. & SYST., VOL.Exx-D, NO.xx XXXX 20xx`。

<a id="t2"></a>
### T2：压缩英文 Summary 篇幅至 55–60 词
* **问题**：IEICE ISS 规定 Letter 的 Summary 约为 50 词，当前版本约 86 词。
* **怎么改**：精简句式结构，合并重复主语。注意 IEICE 要求 Summary 中首次出现的缩写仍需展开，但可将修饰语压到最简。例如：
  > *"Using Tamarin, TLA+ (Temporal Logic of Actions), and reference-implementation experiments, we analyze authorization in SAGA (Security Architecture for Governing Agentic Systems) for AI (artificial intelligence) agents. We show that denied senders can obtain ACTs (access control tokens), quota-exhausted senders can reuse forwarded OTKs (one-time public keys), and concurrent ACT reuse allows requests beyond authorized quotas."*

<a id="t3"></a>
### T3：控制总页数不超过 4 页并确认 APC/会员状态
* **问题**：ISS Letter 标准页数为 2 页，初稿硬性上限为 4 页；当前已达 3.8 页。
* **怎么改**：在新增表格与扩写第 5 节的同时，通过 T17 的文字压缩将总页数死守在 **4 页以内**（绝不能溢出至第 5 页）。此外，所有作者目前标注 `Nonmembers`，建议投稿前核对实验室是否能承担 4 页非会员超页费，或考虑注册 IEICE 学生会员。

<a id="t4"></a>
### T4：更换通讯作者邮箱
* **问题**：当前首页脚注通讯邮箱为 QQ 邮箱。
* **怎么改**：在 `\mail{...}` 中替换为华南师范大学官方机构邮箱（如 `xxx@m.scnu.edu.cn` 或 `@scnu.edu.cn`），提升国际期刊第一印象。

---

<a id="t5"></a>
### T5：补充形式化工具选型论证
* **问题**：未解释为何不直接扩展 SAGA 原论文的 ProVerif 模型，而另行混用 Tamarin 与 TLA+。
* **怎么改**：在第 1 节末段或第 3 节开篇增加 2–3 句话：
  1. 说明 ProVerif 基于单调 Horn 子句抽象，难以精确建模非单调的可变全局状态（如一次性 OTK 消费池、严格递减的配额与有序规则遍历）；
  2. Tamarin 的多集重写线性事实（linear facts）天然适合在密码学符号模型下刻画状态化资源消耗与身份绑定；
  3. ACT 并发配额超限本质上是多线程共享内存的锁交错竞态，而非密码学攻击，因此采用 TLA+ 的显式交错状态机建模更为恰当。

<a id="t6"></a>
### T6：重塑问题一（ACP 匹配）的叙事重心
* **问题**：直接照着参考实现的单行 Bug 写 Tamarin 规则再让 Tamarin 报错，容易被审稿人质疑“杀鸡用牛刀”。
* **怎么改**：在 3.1 节与 4.1 节弱化“用 Tamarin 找代码 Bug”的口吻，强调 **Tamarin 的核心价值在于验证端到端协议级传播效应**——即形式化证明“即便认证与 ACT 机密性完全成立，Provider 与接收方两侧的局部策略求值偏差仍会跨阶段穿透 OTK 发放、ACT 签发直至应用请求被合法接纳”。

<a id="t7"></a>
### T7：补充 `scores` 计分说明与 `budget = 0` 边界语义
* **问题**：3.1 节直接引入 `scores` 未解释其如何量化特异性；同时写出了 Provider 要求 `budget > 0` 而接收方仅拒绝 `budget < 0`，却未说明 `budget = 0` 的含义。
* **怎么改**：
  1. 在 3.1 节首次出现 `scores` 时补半句：分值按规则中固定字段与通配符的匹配层级计算，用于量化规则特异性（specificity）。
  2. 简要补充一句关于 `budget = 0` 的说明（例如：本文聚焦于明确拒绝 `-1` 与允许 `10` 的冲突，或指出 `budget = 0` 时 Provider 拒绝发放 OTK 但接收方不拒绝，在存在 OTK 转交时亦可能构成潜在绕过边界）。

<a id="t8"></a>
### T8：补做问题二（OTK 转交）的参考实现复现实验
* **问题**：4.1 节和 4.3 节均有参考实现实证，唯独最具协议代表性的 4.2 节没有任何代码复现数据。
* **怎么改**：在 SAGA 参考实现（Revision `7372111`）上搭建 1 个 Provider、1 个 Receiver $A$ 和 2 个已授权 Sender $B, C$（配额均为 1）：
  1. $C$ 消耗完自身 OTK 并成功通信，再次向 $P$ 申请被拒；
  2. $B$ 向 $P$ 领取 1 枚 OTK 后，将其公钥材料直接转交给 $C$；
  3. $C$ 使用自己的身份、PAC 与私钥携带该 OTK 向 $A$ 申请 ACT，记录 $A$ 是否成功签发第 2 个 ACT 并正常处理后续请求。
  4. 将复现结果用 3–4 句话写入 4.2 节末尾，并同步填入结果汇总表。

<a id="t9"></a>
### T9：补强问题二威胁模型辩护
* **问题**：审稿人会问“既然 $B$ 和 $C$ 共谋，为什么 $B$ 不直接帮 $C$ 代理转发请求？OTK 转交多出了什么危害？”
* **怎么改**：在 3.2 节明确定义威胁模型为**共谋的已授权发送方（colluding authorized senders）**，并在 4.2 节补上 2 句话点明与代理转发的本质差异：
  1. **脱离共谋者独立通信**：$C$ 获得了绑定自身身份与 PAC 的独立 ACT，后续无需 $B$ 在线代理即可直接与 $A$ 通信；
  2. **破坏配额隔离与审计归因**：Provider 账本记录 $C$ 仅领取 1 枚 OTK，但接收方实际为 $C$ 签发了 2 个绑定 $C$ 身份的 ACT，使按发送方隔离的配额策略失效。
  3. 顺带说明“每枚 OTK 至多转交一次”是为保持模型有限状态收敛，链式多次转交只会进一步放大配额绕过，不改变结论。

<a id="t10"></a>
### T10：补充并发额度超限的线性放大效应分析
* **问题**：4.3 节仅展示“初始额度 50 → 实际调用 51”，多执行 1 次显得危害较轻。
* **怎么改**：在 4.3 节明确指出该竞态具有**随并发度线性放大的特性**——当剩余额度为 1 且有 $N$ 个并发连接同时进入校验阶段时，理论上最多可放行 $N$ 次后端调用（超额 $N-1$ 次）；2 连接仅为最小复现配置。若时间允许，建议在参考实现中顺手补测一组 $N=4$ 或 $N=8$ 的并发实验（如触发 53 或 57 次调用）写进正文或表格。

<a id="t11"></a>
### T11：补充线程屏障（thread barrier）插桩的合理性辩护
* **问题**：在代码中人工插入线程屏障容易被质疑“制造真实场景不存在的故障”。
* **怎么改**：在 3.3 节末尾补充 1 句话：线程屏障仅用于**确定性地复现** TLA+ 反例揭示的交错窗口，并未修改参考实现中原有的锁粒度、加解锁顺序或校验逻辑；在真实高并发或网络调度抖动下，两个独立锁临界区天然暴露同一竞争窗口。

<a id="t12"></a>
### T12：补全实验环境、初始额度依据及验证开销数据
* **问题**：缺少参考实现语言/并发模型、为什么选 50 作为初始额度，以及 Tamarin/TLC 的状态数与耗时。
* **怎么改**：
  1. 在第 3 节或 3.3 节用 1–2 句话交代参考实现的基础信息（如编程语言、锁机制）以及初始额度 50 为 SAGA 参考实现的默认配置（TLA+ 设为 1 是为在不失一般性的前提下最小化状态空间）。
  2. 记录 Tamarin 两个模型与 TLC 的验证时间（秒级）和探索状态数，直接放入 T17 的结果汇总表中，不额外占用正文篇幅。

<a id="t13"></a>
### T13：厘清 `Accepted` 与后端调用的映射关系
* **问题**：3.3 节声明 `Accepted` 不等同于后端调用次数，但 4.3 节实证测的是后端调用次数，两者衔接略显跳跃。
* **怎么改**：在 3.3 节补充半句话说明：在参考实现中，一旦请求通过校验并进入扣减步骤，即便余额被 `Clamp` 截断为 0，控制流仍会继续触发后端业务调用，因此 `Accepted` 超过 `InitialQuota` 直接对应于后端超额调用。

<a id="t14"></a>
### T14：扩写第 5 节，给出可落地的工程修复方案
* **问题**：目前第 5 节只有一段抽象原则，缺乏系统工程设计。
* **怎么改**：将第 5 节改写为 **5. Remediation, Re-verification, and Conclusion**，针对三个问题分别给出具体修复方案：
  1. **ACP 匹配**：在匹配循环更新最高分预算时同步更新 `best_pattern`；
  2. **OTK 身份绑定**：Provider 签发 OTK 时对 `(OTK, sender_AID)` 联合签名，接收方在签发 ACT 前核验签名中的 `sender_AID` 与当前认证发送方一致（简评：仅增加极小签名校验开销，不引入额外通信轮次）；
  3. **ACT 并发准入**：将“ACT 有效性检查 + 余额非零检查 + 余额扣减”合并至**同一个锁临界区**内原子执行，同时将耗时的应用请求处理（`Process request`）保留在锁外，避免阻塞同一 ACT 的正常并发业务处理。

<a id="t15"></a>
### T15：在模型中实施修复并完成形式化重验证
* **问题**：论文目前仅停留在“发现漏洞”，未验证修复方案的有效性。
* **怎么改**：在现有的两个 Tamarin 模型与 TLA+ 模型中分别加入 T14 的三项修复，重新运行 Tamarin 与 TLC，确认此前所有 `falsified` / violated 的安全引理与不变量全部变为 `verified` / satisfied，且正常通信的可达性（liveness）保持不变。将“修复前 vs. 修复后”结果写入汇总表，并在第 5 节用 2 句话总结。

<a id="t16"></a>
### T16：补充开源产物链接与负责任披露声明
* **问题**：形式化分析论文缺少模型与实验复现代码链接，且未说明是否披露给原作者。
* **怎么改**：将 Tamarin `.spthy` 文件、TLA+ `.tla` 文件与实验复现脚本打包上传至公开或匿名仓库（如 Anonymous GitHub / Zenodo），在第 3 节或第 5 节提供链接；若已向 SAGA 原作者提交 Issue 或邮件反馈，在第 5 节末尾加一句负责任披露说明。

<a id="t17"></a>
### T17：新增结果汇总表并压缩冗余文字
* **问题**：删去图 1 后全文 4 页无图无表，审稿人阅读负担重。
* **怎么改**：
  1. **压缩文字**：精简 4.1–4.3 节中与第 3 节重复的配置说明，去掉反复出现的 `Tamarin verifies the correspondence property linking request acceptance to prior ACT issuance and decryption` 模板句（合并到表格或第 3 节统一说明）。
  2. **新增 Table 1**：设计一张紧凑的汇总表，列明：`Stage`（ACP / OTK / ACT）、`Issue Type`（Implementation / Protocol）、`Tool & Cost`（Tamarin / TLC + 耗时或状态数）、`Key Property`、`Before Fix`、`After Fix`、`Empirical Result`（HTTP 200 / 2nd ACT / 51 calls）。

---

<a id="t18"></a>
### T18：修复 2.1 节与 3.3 节的衔接断层
* **问题**：新版 2.1 节删去了“发送方与接收方各自维护本地请求额度”的描述，但 3.3 节首段仍提到 `both quotas` 和 `The sender's balance`。
* **怎么改**：在 2.1 节最后一段补回半句，明确说明发送方与接收方各自维护本地请求额度，而接收方的剩余额度由使用同一 ACT 的多个连接共享。

<a id="t19"></a>
### T19：恢复 2.1 节关于 ACT 密文的精确表述
* **问题**：新版 2.1 节将 ACT 存储与发送简化为 `stores it` / `accompanied by the ACT`，丢失了“保留并携带密文（ciphertext）”的精确语义。
* **怎么改**：改回 `retains the ACT ciphertext and metadata` 以及 `sends requests accompanied by the ACT ciphertext`，与第 3 节的密码学建模保持严格一致。

<a id="t20"></a>
### T20：修复 3.3 节 TLA+ 不变量的严重符号错误
* **问题**：PDF 中渲染为 `ReceiverQuotaSafety Accepted < InitialQuota`，丢失了 `==` 且将 `<=` 错印为严格小于 `<`（会导致合法请求也被判违规）。
* **怎么改**：检查 LaTeX 代码块环境（如 `verbatim` 或 `lstlisting`），确保准确渲染为：
  ```tla
  ReceiverQuotaSafety == Accepted <= InitialQuota
  ```

<a id="t21"></a>
### T21：修复 3.1/3.2 节 Tamarin 引理排版错误
* **问题**：
  * 3.1 节：`==> expected actual` 漏掉了等号 `=`；
  * 3.2 节：`All askt pac #i.` 字母粘连（应为 `All a s k t pac #i.`）；`Provider Issue(a, s, k)` 中间多了空格（应为 `ProviderIssue`）；末尾 `$j<i)$` 存在数学模式定界符误渲染。
* **怎么改**：统一使用 `verbatim` 或配置好 `columns=fullflexible` 的 `lstlisting` 环境排版 Tamarin 代码，逐字符核对编译后的 PDF。

<a id="t22"></a>
### T22：补全 4.1 节规则模式字符串
* **问题**：`alice@example.com:` 后疑似漏印通配符 `*`，且全文未写出全通配规则的具体模式字符串。
* **怎么改**：使用 `\texttt{alice@example.com:*}` 确保 `*` 正常显示，并在首次提及 `universal wildcard rule` 时括注其具体模式（如 `\texttt{*:*}`）。

<a id="t23"></a>
### T23：清理中英文稿细微拼写与标点瑕疵
* **英文稿**：
  * Summary 第 1 行：`TLA (Temporal Logic of Actions)` 补上 `+` 号，改为 `TLA+`；
  * 3.2 节第 1 句：`Provider P receiver A` 中 `P` 后补逗号；
  * 4.1 节第 4 页顶部：`responded to/access` 在 `to` 与 `/access` 之间补空格。
* **中文稿**（若同步维护）：
  * 第 1 节第 2 段：“SAGA A原有研究”删去多余的 `A`；
  * 第 3 节首段：“TLA 模型检查器 TLC”补上 `+` 号；
  * 检查中文 PDF 第 1 页底端与第 2 页右下角栏边是否存在文字截断。

<a id="t24"></a>
### T24：规范参考文献 `[1]`/`[3]` 同源说明并补全 `[4]` 链接
* **问题**：`[1]`（NDSS 2026）与 `[3]`（arXiv 2025）为同一篇论文的两个版本，直接混引易被误判为重复引用；`[4]` 缺少源码仓库 URL。
* **怎么改**：
  1. 在正文首次引用 `[3]` 时明确标注为完整扩展版（如 `the extended specification [3]`）；
  2. 在参考文献 `[4]` 中补全 SAGA 官方开源仓库的 URL 及访问日期（如 `Available: https://github.com/..., Revision 7372111`）。