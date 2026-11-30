## 当前 Letter 状态 / Current Letter status — 2026-11-29

当前中英文 Letter 正文已取消授权流程图。2.1 仅恢复提交 `ae1a4f54837e6e8e4f08124972a5653a79f47620` 中的四段纯文字，未重新撰写或翻译。

All authorization workflow figures are retained as historical designs and alternative illustrations. The current manuscripts do not input these figures or reference their figure label. No TikZ, LaTeX, PDF or PNG drawing asset has been deleted or overwritten.

历史图题、图源、V1–V6 设计及既有验证记录继续保留。下方原有 V6 说明作为历史记录原样保留，其中关于启用插图和分页的描述不再代表当前论文状态。

The unmodified V6 design/integration record follows; its former active-figure instructions are historical. Current build results and restoration checks are recorded in `../../draft_zh/build/restore_text_20261129/`.

---

# Single-column SAGA authorization diagram V6

## Source and inclusion

The figure and the replacement Chinese/English Section 2.1 paragraphs come from `SAGA_single_v6_integration.zip`, whose integration note identifies baseline commit `87d9c64` on `my-modification`.

- Native size: 80 x 149 mm. Nominal body text: 8 pt; mathematical scripts keep their native sizes. The figure is not scaled.
- Active source: `saga_authorization_protocol.tikz`. Standalone entry: `saga_authorization_protocol.tex`; compile with `xelatex saga_authorization_protocol.tex`.
- The `.tikz`, supplied `.pdf`, and supplied `.png` are copied unchanged. Only the standalone input filename is renamed.
- Both manuscripts keep the existing `figure[!t]`, caption and `fig:saga-authorization-workflow` label. The figure remains after the first paragraph in the source; normal floating places it on Chinese page 1 and English page 2.
- The diagram shows the normal initial authorization path. ACT reuse is explained in Section 2.1 rather than drawn as a separate branch.

## Interpretation

All predicates and verification operations must succeed. The Provider retrieval quota defaults to the evaluated budget on first issuance. `Pop` retrieves and removes an available record and fails when no such record exists. Provider issuance and quota update correspond to one database update; receiver OTK lookup and removal share the OTK lock.

`VerifyIdentity` abstracts the role-specific identity and credential checks, including the Provider stamp check at the receiver. The nonce is fresh; `Enc` abstracts authenticated encryption including nonce handling. `Store` saves the token and metadata and initializes each party's local quota. Receiver ACT checking and quota deduction remain separate; grouping other computations in one box does not claim atomicity. Detailed symbol definitions are supplied in the accompanying Section 2.1 prose.

## Verification on 2026-11-29

Both standalone figures and both complete manuscripts compile without errors, unresolved references or layout warnings. All nine final manuscript pages and the standalone rendering were visually inspected, including mathematical scripts, borders and arrow labels. No clipping or overlaps were found.

Chinese total pages remain 4: the body ends on page 3, right column, at 222.03 mm from the page top; references begin there at 226.59 mm and continue onto page 4. English total pages remain 5: the body now ends on page 4, right column, at 255.09 mm; page 5 contains only references, starting at 32.71 mm in the left column.

The supplied Section 2.1 paragraphs are used verbatim. Section 2.2, other sections, main.tex, the template, research models, implementation, experiments and evidence are unchanged. No Git staging, commit or push was performed.

Previous active assets, original archive files, build logs, counts and verification records are retained under `../../draft_zh/build/single_v6_20261129/`.

## Concurrent workspace changes

During this integration, 79 baseline-tracked files in historical planning/reference-study directories were removed by a parallel workspace operation. This task did not perform those deletions or restore the files. The separate missing-file list is retained in `../../draft_zh/build/single_v6_20261129/concurrent-missing-files.json`; those deletions are not included in the V6 edit list.
