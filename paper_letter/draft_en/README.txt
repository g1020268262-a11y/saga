SAGA English manuscript in the IEICE Transactions D Letter template
Date: 2026-12-03 (target journal switched to Information and Systems / ISS)

Target journal: IEICE Transactions on Information and Systems (Section D / ISS).
Both current manuscript entries use the shared official IEICE class with the letter option and field D. The English running header is INF. & SYST.; the Chinese draft retains its existing plain page style. No manuscript text or template layout parameters were changed for this switch.
For ordinary D Letter initial submission, the complete manuscript, including references, must fit within four pages. The historical body-only threshold mentioned in the restoration record below is not the D submission criterion.

Authorization-figure removal and text-only Section 2.1 restoration record (2026-11-29):

Source: ../draft_zh
Section 2.1 restoration source (both languages): ae1a4f54837e6e8e4f08124972a5653a79f47620 (缩减-final). Only its four prose paragraphs are restored; other sections retain the current working-tree versions. No new translation or rewriting was performed.
Main source: main.tex
Preview: main.pdf
Layout: bundled official IEICE Transactions v2.3 class, with the letter option.
Includes the LETTER heading, working title, author list, affiliation footnote, and IEICE running headers.
Author and affiliation details are reused from ../main.tex.
Working title: Formal and Empirical Analysis of SAGA's Authorization Mechanism.

Current page count: 4 pages including the title block, summary, five sections, and references.
The English body ends on page 4, right column, 94.21 mm from the page top; references begin there at 98.71 mm. The total changes from 5 to 4 pages. Chinese total pages change from 4 to 3; the body ends on page 3, right column, at 77.65 mm and references begin there at 82.21 mm. Under the four-page body threshold specified for this task, the restored English body fits; it still enters the right column of page 4 and is slightly longer than a strict 3.5-page endpoint. No other content was shortened.
Publication identifiers, volume/issue, and publication year retain the class's default placeholders.
No manuscript receipt or revision dates have been invented.

Build from the repository root in PowerShell:
  & './paper_letter/draft_en/build.ps1'

The build reuses ../ieice_template and ../references.bib.
The summary and all five sections are translated from the current Chinese source.
The updated ACP Tamarin analysis and the second-stage Chinese revisions are included.
Subsection 2.1 now contains the exact text-only paragraphs from the specified historical commit. Its authorization figure environment, caption, label, input command and in-text references are no longer present. No figure-only Pop/Store/Valid or state-mapping explanations remain in the current prose.
All detailed, compact, wide and single-column V1-V6 figure sources, PDFs, PNGs, standalone entries, historical explanations and validation records are retained as historical designs and possible alternatives. The current Letter does not include an authorization workflow figure. No drawing asset was deleted or overwritten; figures/README.md has a current-status note above the unchanged historical V6 record.
Subsection 3.1 follows SAGA_Letter_3.1中英文定点压缩方案.docx and displays only policy_budget_agreement; the other properties remain described in prose.
The displayed Tamarin lemmas and TLA+ quota invariant match the current Chinese manuscript. The full Clamp, ACheck, and ADebit definitions are omitted from both versions; their behavior is described in prose.
The complete title/author/affiliation block and the template's default typography and margins are retained.
The current synchronization follows the Chinese simplifications to the Summary, introduction, workflow, ACT model, and results. It retains independent abbreviation expansions in the Summary and main text, along with the template typography and margins.
The reference implementation, formal models, and historical evidence are unchanged.
Layout refinement: raggedbottom keeps normal heading and paragraph spacing instead of stretching it to align column bottoms. The xurl package permits line breaks in long AIDs without altering their characters. Column widths, fonts, font sizes, margins, and body leading are unchanged.
Verification (2026-11-29 text restoration): both complete manuscripts compile successfully with no LaTeX/BibTeX errors, undefined citations/references, missing glyphs, Overfull or Underfull warnings. All three Chinese and four English pages were visually inspected. The text-only workflow remains semantically complete; Section 2.2, all other sections, main.tex, templates, reference data, formal definitions, models, implementation, experiments and evidence retain their restoration-baseline bytes. Historical citation keys and bibliography numbering are preserved. Research models and experiments were not rerun.
Word counts (TeXcount text words; excludes Summary, headings, captions, mathematics, bibliography and verbatim): English Section 2.1 changes from 246 to 318 words, and Sections 1-5 from 2550 to 2622. Chinese mixed character/word counts change from 448 to 522 in Section 2.1 and from 4427 to 4501 in Sections 1-5. The increase restores the previously approved full prose; no new wording was added.

Academic language revision report: ../academic_expression_review_20261126.txt

Original translation baseline hashes and structural verification (predating the above revisions):
  build/translation_20261125/translation-check.json

Pre-existing workspace state: the 79 historical planning/reference-study deletions already present before restoration are preserved without restoration or further deletion. Earlier uncommitted V6 changes outside the permitted restoration paths are also preserved. No Git staging, commit, push, checkout or repository-wide rollback was performed.
