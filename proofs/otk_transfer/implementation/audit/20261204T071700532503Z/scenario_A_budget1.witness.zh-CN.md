# 原生 Tamarin 见证投影：scenario_A_budget1

引理：`transfer_after_C_exhaustion_completes`；原生结果：`verified`。

下表直接投影原生 JSON 图，为一种合法拓扑顺序，不表示唯一的全局执行顺序。HTTP、ACT 额度与后端事件属于符号模型；Python 的实际后端调用须读取单独的实现日志。

| 节点 | 规则 | 原生动作事件 |
|---|---|---|
| `#vr.1` | `Setup` | `Setup( )`<br>`LongTermKey( 'B', ~bsk )`<br>`LongTermKey( 'C', ~csk )` |
| `#vr` | `Sender_Requests_Access` | `AccessRequested( 'A', 'C', ~request.2 )` |
| `#vr.10` | `Sender_Requests_Access` | `AccessRequested( 'A', 'C', ~request )` |
| `#vr.11` | `Sender_Requests_Access` | `AccessRequested( 'A', 'B', ~request.1 )` |
| `#vr.2` | `Initialize_C_Policy` | 内部状态步骤 |
| `#vr.3` | `Initialize_C_Quota` | 内部状态步骤 |
| `#vr.9` | `Initialize_ACT_Quota` | 内部状态步骤 |
| `#ic` | `Provider_Issues_OTK` | `ProviderIssue( 'A', 'C', 'g'^~otk1 )`<br>`ProviderQuotaExhausted( 'A', 'C' )`<br>`ProviderHTTPStatus( 'A', 'C', '200', 'issued' )` |
| `#vr.8` | `Sender_Receives_OTK` | `OTKReceived( 'A', 'C', 'g'^~otk1 )` |
| `#vr.6` | `Sender_Requests_Token` | `TokenRequested( 'A', 'C', 'g'^~otk1, ~sid )` |
| `#vr.7` | `Receiver_Issues_Token` | `ReceiverTokenIssued( 'A', 'C', 'g'^~otk1, ~token.1, 'g'^~csk )`<br>`ACTInitialQuota( 'A', 'C', 'g'^~otk1, ~token.1, 'g'^~csk, 'q50' )` |
| `#vr.5` | `Sender_Decrypts_Token` | `ClientDecryptedToken( 'A', 'C', 'g'^~otk1, ~token.1, 'g'^~csk )`<br>`ClientDecryptedACTQuota( 'A', 'C', 'g'^~otk1, ~token.1, 'g'^~csk, 'q50')` |
| `#vr.4` | `Sender_Sends_Application_Request` | `ClientSendsRequest( 'A', 'C', 'g'^~otk1, ~token.1, 'g'^~csk )` |
| `#ac` | `Receiver_Accepts_Application_Request` | `RequestAccepted( 'A', 'C', 'g'^~otk1, ~token.1, 'g'^~csk )`<br>`AcceptedACTQuota( 'A', 'C', 'g'^~otk1, ~token.1, 'g'^~csk, 'q50', 'q49')`<br>`BackendExecuted( 'A', 'C', 'g'^~otk1, ~token.1, 'g'^~csk )` |
| `#deny` | `Provider_Rejects_Exhausted_Request` | `ProviderRejectExhausted( 'A', 'C' )`<br>`ProviderHTTPStatus( 'A', 'C', '404', 'depleted_positive_budget' )` |
| `#ib` | `Provider_Issues_OTK` | `ProviderIssue( 'A', 'B', 'g'^~otk2 )`<br>`ProviderQuotaExhausted( 'A', 'B' )`<br>`ProviderHTTPStatus( 'A', 'B', '200', 'issued' )` |
| `#vr.12` | `Sender_Receives_OTK` | `OTKReceived( 'A', 'B', 'g'^~otk2 )` |
| `#f` | `B_Forwards_OTK_To_C` | `ForwardOTK( 'A', 'B', 'C', 'g'^~otk2 )` |
| `#r` | `C_Receives_Forwarded_OTK` | `ForwardReceived( 'A', 'B', 'C', 'g'^~otk2 )` |
| `#vr.15` | `Sender_Requests_Token` | `TokenRequested( 'A', 'C', 'g'^~otk2, ~sid.1 )` |
| `#vr.16` | `Receiver_Issues_Token` | `ReceiverTokenIssued( 'A', 'C', 'g'^~otk2, ~token, 'g'^~csk )`<br>`ACTInitialQuota( 'A', 'C', 'g'^~otk2, ~token, 'g'^~csk, 'q50' )` |
| `#vr.14` | `Sender_Decrypts_Token` | `ClientDecryptedToken( 'A', 'C', 'g'^~otk2, ~token, 'g'^~csk )`<br>`ClientDecryptedACTQuota( 'A', 'C', 'g'^~otk2, ~token, 'g'^~csk, 'q50')` |
| `#vr.13` | `Sender_Sends_Application_Request` | `ClientSendsRequest( 'A', 'C', 'g'^~otk2, ~token, 'g'^~csk )` |
| `#ab` | `Receiver_Accepts_Application_Request` | `RequestAccepted( 'A', 'C', 'g'^~otk2, ~token, 'g'^~csk )`<br>`AcceptedACTQuota( 'A', 'C', 'g'^~otk2, ~token, 'g'^~csk, 'q50', 'q49')`<br>`BackendExecuted( 'A', 'C', 'g'^~otk2, ~token, 'g'^~csk )` |
