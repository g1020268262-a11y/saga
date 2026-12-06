# 零预算 C 首次请求：原生见证投影

来源：Tamarin `zero_budget_C_first_request_without_issue` 的原生 `exists-trace` 图。

本表从 `traces.json` 提取，不手工替换轨迹。它是一种满足原图依赖的拓扑顺序，不表示唯一的全局执行顺序。

机器核对：本见证没有向 C 发放的事件；B 恰好领取一个 OTK 并明确转交 C；C 收取该 OTK；ACT 签发、C 解密和受理绑定相同的 C 身份、OTK、ACT 与 PAC；本见证只有一次 C 受理，因而此前没有 C 受理。

全配置从未向 C 发放的性质，由独立的 `zero_budget_C_never_issued` 引理检查；这里的事件缺失核对本身只涉及这一条见证。

| 节点 | 规则 | 原生观察事件 |
|---|---|---|
| `#vr.1` | `Setup` | `Setup( )`<br>`LongTermKey( 'B', ~bsk )`<br>`LongTermKey( 'C', ~csk )` |
| `#vr` | `Sender_Requests_Access` | `AccessRequested( 'A', 'C', ~request )` |
| `#vr.2` | `Initialize_C_Policy` | 初始化／内部状态步骤 |
| `#vr.4` | `Sender_Requests_Access` | `AccessRequested( 'A', 'B', ~request.1 )` |
| `#deny` | `Provider_Rejects_Exhausted_Request` | `ProviderRejectExhausted( 'A', 'C' )` |
| `#ib` | `Provider_Issues_OTK` | `ProviderIssue( 'A', 'B', 'g'^~otk1 )`<br>`ProviderQuotaExhausted( 'A', 'B' )` |
| `#vr.5` | `Sender_Receives_OTK` | `OTKReceived( 'A', 'B', 'g'^~otk1 )` |
| `#f` | `B_Forwards_OTK_To_C` | `ForwardOTK( 'A', 'B', 'C', 'g'^~otk1 )` |
| `#r` | `C_Receives_Forwarded_OTK` | `ForwardReceived( 'A', 'B', 'C', 'g'^~otk1 )` |
| `#vr.6` | `Sender_Requests_Token` | `TokenRequested( 'A', 'C', 'g'^~otk1, ~sid )` |
| `#ti` | `Receiver_Issues_Token` | `ReceiverTokenIssued( 'A', 'C', 'g'^~otk1, ~token, 'g'^~csk )` |
| `#dec` | `Sender_Decrypts_Token` | `ClientDecryptedToken( 'A', 'C', 'g'^~otk1, ~token, 'g'^~csk )` |
| `#vr.7` | `Sender_Sends_Application_Request` | `ClientSendsRequest( 'A', 'C', 'g'^~otk1, ~token, 'g'^~csk )` |
| `#accepted` | `Receiver_Accepts_Application_Request` | `RequestAccepted( 'A', 'C', 'g'^~otk1, ~token, 'g'^~csk )` |

边界：固定 A/B/C、两个 OTK、B 领取预算 1、C 领取预算 0、理想 mTLS、明确主动转交和每个 ACT 首次应用请求的符号轨迹；未运行 SAGA 服务或真实网络。
