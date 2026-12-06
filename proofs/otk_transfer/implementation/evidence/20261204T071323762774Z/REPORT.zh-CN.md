# E2：参考实现 OTK 转交与源码对齐模型

固定源码版本：`7372111bea150e32cee390a616849316d2780bfc`。实际观察与执行完整性分别记录，未要求某个安全结论必须出现。

实现采用独立 loopback MongoDB、真实 HTTPS/mTLS、Agent TLS 1.3、生产签名检查、DH/HKDF、ACT 加解密、完整 receive_conversation 和确定性的计数 LocalAgent 后端。

CA 和已注册身份材料是本地预置夹具；不执行完整在线注册。后端返回固定无害响应，不调用 LLM 或外部工具。

| 场景 | 执行状态 | 原始结果 |
|---|---|---|

每份结果保存精确 HTTP 状态、OTK 来源及消费状态、ACT 解密／存储对照、初始与剩余额度、后端计数及响应。

[模型机器结果](model/summary.json)中的 verified/falsified 按查询类型解释；exists-trace 的 verified 表示找到见证，all-traces 的 falsified 表示存在反例。ACT_ZERO_QUOTA 是单独的反事实模型对照，真实实现主实验保留源码 Q_MAX。

[清单](manifest.json)绑定参考源码、实际工作文件、实验脚本、模型、依赖和原生证据。

完整性问题：见下表。
- ServerSelectionTimeoutError: 127.0.0.1:60017: [WinError 10013] 以一种访问权限不允许的方式做了一个访问套接字的尝试。 (configured timeouts: socketTimeoutMS: 20000.0ms, connectTimeoutMS: 20000.0ms), Timeout: 0.5s, Topology Description: <TopologyDescription id: 6b126815d4232b17769df9fb, topology_type: Unknown, servers: [<ServerDescription ('127.0.0.1', 60017) server_type: Unknown, rtt: None, error=AutoReconnect('127.0.0.1:60017: [WinError 10013] 以一种访问权限不允许的方式做了一个访问套接字的尝试。 (configured timeouts: socketTimeoutMS: 20000.0ms, connectTimeoutMS: 20000.0ms)')>]>
