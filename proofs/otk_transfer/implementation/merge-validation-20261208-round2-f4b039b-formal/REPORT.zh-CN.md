# OTK 模型合并第二轮正式验收报告

**验收通过。新版模型满足替代旧版 OTK 模型的条件。** 本轮在独立 Git worktree 从正式模型重新解析了 8 组配置，121 项查询均取得终局结果。E1 的 69 项及 E2 的 79 项历史查询与本轮的类型、结论逐项一致。旧版模型和历史证据继续保留。

## 提交与工具

本轮受验提交为 `f4b039b236936a40bdce7c5cb45d3f02d109d4d1`，位于 `otk-model-consolidation`。其父提交为首轮候选 `5470267acc71f751f41f5be09edccdd3554d168e`。两者之间仅有 `saga_otk_source.spthy` 第 93 行的一处改动，将括号内的预处理否定展开为 `#ifdef not DENY_C & not DENY_C_BOTH`。正式模型、归档的输入快照和首轮诊断模型逐字节一致。 [提交差异](candidate.diff) · [来源及历史核对](source-and-history.json)

- 模型 SHA-256 为 `9ca6268e7e7f3e1f4c3af3036d09150057ae0f21a0ff417738c13bf8847ff9eb`。
- 运行环境为 WSL `TamarinVerify`，Tamarin **1.12.0**，Maude **3.5.1**，Python **3.14.5**。Tamarin 和 Maude 的版本输出、命令及二进制哈希随结果归档。 [环境记录](environment.txt) · [原生摘要](summary.json)

实际命令从独立 worktree 的仓库根目录执行。解析和证明各有 180 秒的单进程上限。

```bash
python3 -B proofs/otk_transfer/implementation/verify_model.py \
  --model proofs/otk_transfer/implementation/saga_otk_source.spthy \
  --output proofs/otk_transfer/implementation/merge-validation-20261208-round2-f4b039b-formal --timeout 180
python3 -B proofs/otk_transfer/implementation/check_merge_results.py \
  proofs/otk_transfer/implementation/merge-validation-20261208-round2-f4b039b-formal/summary.json
```

## 原生证明与逐项回归

| 配置 | 终局查询 | verified | falsified | JSON／DOT 图 |
| --- | ---: | ---: | ---: | ---: |
| scenario_A_budget1 | 13 | 11 | 2 | 5 |
| scenario_B_budget0 | 16 | 12 | 4 | 4 |
| control_no_forward | 16 | 13 | 3 | 1 |
| control_receiver_denies | 16 | 13 | 3 | 1 |
| control_ACT_quota0 | 18 | 14 | 4 | 1 |
| control_no_forward_budget1 | 13 | 12 | 1 | 2 |
| control_both_deny_budget1 | 13 | 11 | 2 | 1 |
| control_both_deny_budget0 | 16 | 13 | 3 | 1 |

各组均成功解析和证明，原生 stderr 与证明文本通过良构性检查，无超时或未完成证明。独立审计逐组对照原生 stdout、`proof.spthy`、结果 JSON 和命令记录，并核验 **16** 张图的 JSON、DOT 对应关系及 DOT 语法。其中 **12** 张为存在性见证，**4** 张为全称查询反例。`falsified` 包括全称性质的反例及存在性查询的不可达结论。 [独立审计](independent-audit.stdout.json) · [原有回归检查](regression.stdout.json) · [148 项逐项对照](query-comparison.tsv)

原有 18 条引理的类型及公式保持一致，唯一 restriction 仍为 `UniqueSetup`。五组原有配置的解析输出与 E2 历史归档逐字节一致，保留原密码学抽象与 ACT 首次应用配额建模。重点控制结果如下。

- 正预算禁转交时，B、C 正常通信均可达，耗尽后的转交不可达。
- 正预算和零预算双端拒绝时，B 正常通信可达，C 的正常通信和经转交使用均不可达。模型中的显式负预算拒绝先于领取配额分支，Provider 记录 HTTP 403。仅接收方拒绝控制仍保留 C 的 Provider 策略允许事实。
- 正、零预算允许转交的配置均保留 OTK 领取者与使用者不一致的反例。检查了同一枚 OTK 在原生图中与异身份的发放、受理事件对应。
- ACT 配额为零的反事实控制保留令牌解密和应用拒绝见证，后端执行不可达。正配额控制保留首次应用配额从 50 扣至 49 的建模。

## 历史证据与投稿仓库处理

- 首轮 `merge-validation` 归档通过其原有 `SHA256SUMS` 复核。本轮还将三个历史目录的 416 个受跟踪文件与 Git blob 逐字节核对。E1、E2 历史快照及 manifest 均保留原字节。
- E1 五份源码快照 `agent.py`、`contact_policy.py`、`crypto.py`、`config.py`、`provider.py` 在原研究工作区使用 CRLF，原始字节的 SHA-256 与历史 manifest 相同。独立 worktree 中对应 Git 版本使用 LF。仅转换 CRLF 为 LF 后，五份文件均逐字节相同。清单逐份记录了两种原始字节哈希、换行计数和规范化 SHA-256。 [换行与原始哈希核对](source-and-history.json)
- E2 本地原始 `mongodb.log` 的 SHA-256 为 `1d0d87d9f5e6bb3d6629ffd41fe426147f50057bc04f11670aeb8ea6b562a98b`，与历史 manifest 完全一致。结构化审查覆盖全部 115 条 JSON 记录，识别出主机名、本地路径、网络端点、运行标识和数据库命名空间。检查的字段和文本模式中未发现明显的凭据、账户字段或业务记录。原件保留在本地，未来投稿仓库保留历史 manifest、哈希及审查摘要，原始日志不纳入投稿。如果需要逐行公开证据，应另行生成脱敏副本并保留源文件哈希。 [日志审查摘要](e2-log-review.json)

## 执行异常与归档范围

本轮第一次复跑的原生结果留在独立 worktree 的单独目录。运行结束后，外层日志复制因该 WSL 的 `cp` 不支持 `--update=none-fail` 而失败，临时日志在恢复时已不可用。本报告使用随后从同一正式提交发起的新一轮完整运行，外层日志写入持久目录并逐字节复制入档。两次运行的输出目录分别保留。独立审计首次启动时未加载 Graphviz 所在的 PATH，随后使用 WSL 登录 shell 完成全部检查。

本轮提交仅新增正式归档。归档包括实际运行的模型和脚本快照、原始输出、命令、工具版本及哈希、原生证明和图、历史检查及本报告。逐文件清单与哈希见 [SHA256SUMS](SHA256SUMS)。旧模型、历史归档、生产代码和论文均保留原状。