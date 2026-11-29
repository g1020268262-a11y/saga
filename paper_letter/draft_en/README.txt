SAGA English manuscript in the complete IEICE Letter template
Date: 2026-11-29 (single-column placement of the protocol figure)

Source: ../draft_zh
Chinese source for this synchronization: 3433f4c (缩减), plus the current working-tree simplifications to the Summary and Subsection 4.3 on 2026-11-26.
Main source: main.tex
Preview: main.pdf
Layout: bundled official IEICE Transactions v2.3 class, with the letter option.
Includes the LETTER heading, working title, author list, affiliation footnote, and IEICE running headers.
Author and affiliation details are reused from ../main.tex.
Working title: Formal and Empirical Analysis of SAGA's Authorization Mechanism.

Current page count: 4 pages including the title block, summary, five sections, and references.
The body and references end in the right column of page 4. Scaling the figure into one column on 2026-11-29 changes the English total from 5 to 4 pages and the Chinese total from 4 to 3 pages. No manuscript prose was deleted or changed.
Publication identifiers, volume/issue, and publication year retain the class's default placeholders.
No manuscript receipt or revision dates have been invented.

Build from the repository root in PowerShell:
  & './paper_letter/draft_en/build.ps1'

The build reuses ../ieice_template and ../references.bib.
The summary and all five sections are translated from the current Chinese source.
The updated ACP Tamarin analysis and the second-stage Chinese revisions are included.
Subsection 2.1 includes Fig. 1 using figure[tb] and resizebox{columnwidth}{!} around the native TikZ input. Both manuscripts use the same source. The caption remains outside the resizebox at the normal template size. The figure shows initial ACT issuance and the alternative new-connection reuse path; its protocol content is unchanged.
The source figure's native size remains 160 x 124 mm. Per the user's request, the article now scales it to one column (vector content approximately 83.5 x 64.7 mm). Main figure text is approximately 3.9 pt, with smaller mathematical scripts, so print readability is reduced. The full-size .tikz/.tex/.pdf/.png assets and all older figures are preserved. Main.tex, packages, and template settings are unchanged.
Subsection 3.1 follows SAGA_Letter_3.1中英文定点压缩方案.docx and displays only policy_budget_agreement; the other properties remain described in prose.
The displayed Tamarin lemmas and TLA+ quota invariant match the current Chinese manuscript. The full Clamp, ACheck, and ADebit definitions are omitted from both versions; their behavior is described in prose.
The complete title/author/affiliation block and the template's default typography and margins are retained.
The current synchronization follows the Chinese simplifications to the Summary, introduction, workflow, ACT model, and results. It retains independent abbreviation expansions in the Summary and main text, along with the template typography and margins.
The reference implementation, formal models, and historical evidence are unchanged.
Layout refinement: raggedbottom keeps normal heading and paragraph spacing instead of stretching it to align column bottoms. The xurl package permits line breaks in long AIDs without altering their characters. Column widths, fonts, font sizes, margins, and body leading are unchanged.
Verification (2026-11-29 single-column update): both manuscripts compile successfully without unresolved references or layout warnings. All three Chinese and four English pages were visually inspected. Fig. 1 is on page 1 in both manuscripts; there is no clipping or overlap, but its reduced text is visibly small. The English body ends in the right column of page 4 at 184.91 mm from the page top; references begin at 189.40 mm. The Chinese body ends in the right column of page 3 at 151.90 mm; references begin at 156.46 mm. All manuscript prose, Section 2.2, other sections, formal definitions, models, experiments, and original figure assets are unchanged.
Word counts (unchanged by this layout-only update): English Subsection 2.1 has 308 text words; Sections 1-5 have 2612. These counts exclude Summary, headings, captions, mathematics, bibliography, and verbatim. The 2026-11-28 integration record is retained in the previous build folder.

Academic language revision report: ../academic_expression_review_20261126.txt

Original translation baseline hashes and structural verification (predating the above revisions):
  build/translation_20261125/translation-check.json
