SAGA English manuscript in the complete IEICE Letter template
Date: 2026-11-29 (native single-column V5 diagram replacement)

Source: ../draft_zh
Chinese source for this synchronization: 3433f4c (缩减), plus the current working-tree simplifications to the Summary and Subsection 4.3 on 2026-11-26.
Main source: main.tex
Preview: main.pdf
Layout: bundled official IEICE Transactions v2.3 class, with the letter option.
Includes the LETTER heading, working title, author list, affiliation footnote, and IEICE running headers.
Author and affiliation details are reused from ../main.tex.
Working title: Formal and Empirical Analysis of SAGA's Authorization Mechanism.

Current page count: 5 pages including the title block, summary, five sections, and references.
The English body and references end in the left column of page 5. Replacing the scaled diagram with the native 80 x 178 mm V5 diagram changes the English total from 4 to 5 pages and the Chinese total from 3 to 4 pages. The Chinese body ends on page 3, with references on page 4. No prose was changed to offset the figure height.
Publication identifiers, volume/issue, and publication year retain the class's default placeholders.
No manuscript receipt or revision dates have been invented.

Build from the repository root in PowerShell:
  & './paper_letter/draft_en/build.ps1'

The build reuses ../ieice_template and ../references.bib.
The summary and all five sections are translated from the current Chinese source.
The updated ACP Tamarin analysis and the second-stage Chinese revisions are included.
Subsection 2.1 includes the V5 diagram in figure[!t], directly inputting figures/saga_authorization_protocol.tikz without resizebox. It shows normal initial authorization and request processing; ACT reuse remains described in the unchanged Section 2.1 prose. The caption has been updated to remove the former reuse-inset claim.
The new source figure is 80 x 178 mm with 8 pt nominal body text; it is no longer scaled to about 3.9 pt. The .tikz/.pdf/.png files retain the supplied SAGA_single_v5.zip bytes. Only the input filename is changed in the standalone .tex. The former active assets are backed up in ../draft_zh/build/single_v5_20261129/previous_zh_assets and previous_en_assets; compact and other historical figures remain unchanged. Main.tex and template settings are unchanged.
Subsection 3.1 follows SAGA_Letter_3.1中英文定点压缩方案.docx and displays only policy_budget_agreement; the other properties remain described in prose.
The displayed Tamarin lemmas and TLA+ quota invariant match the current Chinese manuscript. The full Clamp, ACheck, and ADebit definitions are omitted from both versions; their behavior is described in prose.
The complete title/author/affiliation block and the template's default typography and margins are retained.
The current synchronization follows the Chinese simplifications to the Summary, introduction, workflow, ACT model, and results. It retains independent abbreviation expansions in the Summary and main text, along with the template typography and margins.
The reference implementation, formal models, and historical evidence are unchanged.
Layout refinement: raggedbottom keeps normal heading and paragraph spacing instead of stretching it to align column bottoms. The xurl package permits line breaks in long AIDs without altering their characters. Column widths, fonts, font sizes, margins, and body leading are unchanged.
Verification (2026-11-29 V5): both standalone entries and both complete manuscripts compile without errors, undefined references, or layout warnings. All four Chinese and five English pages plus the standalone rendering were inspected; no clipping or overlaps were observed. Fig. 1 is on page 1 in Chinese and page 2 in English. The Chinese body ends on page 3, right column, 259.15 mm from the top; references start on page 4, left column, at 32.71 mm. The English body ends on page 5, left column, at 85.96 mm; references start there at 90.46 mm. Prose, Section 2.2, other sections, models, experiments, and the template are unchanged. The English body still extends beyond four pages.
Word counts (unchanged by this layout-only update): English Subsection 2.1 has 308 text words; Sections 1-5 have 2612. These counts exclude Summary, headings, captions, mathematics, bibliography, and verbatim. The 2026-11-28 integration record is retained in the previous build folder.

Academic language revision report: ../academic_expression_review_20261126.txt

Original translation baseline hashes and structural verification (predating the above revisions):
  build/translation_20261125/translation-check.json
