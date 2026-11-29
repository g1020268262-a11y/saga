# SAGA authorization workflow — final figure

## Integration
- `saga_authorization_protocol.tikz`: native TikZ source; use with `amsmath` and `\usetikzlibrary{arrows.meta}`.
- `saga_authorization_protocol.tex`: standalone XeLaTeX entry point.
- `saga_authorization_protocol.pdf`: vector figure; `saga_authorization_protocol.png`: 300 dpi preview.
- Native source size: 160 × 124 mm. The supplied package was designed for a two-column figure. At the user's request on 2026-11-29, the manuscript instead uses a scaled single-column figure; the standalone assets retain their native size.
- Suggested English caption: `Authorization workflow of SAGA, showing initial ACT issuance and reuse on a new connection. All checks must succeed.`
- Suggested Chinese caption: `SAGA 授权流程：ACT 的初次签发及跨连接复用。各项检查均须通过。`

## Minimal notation needed in Section 2.1
- `ACP_A^P` and `ACP_A^A` denote the copies of A's contact policy evaluated by P and A, respectively. `Match` denotes policy evaluation, not a claim that the reference matcher always selects the correct rule.
- `Pool_A^P` contains A's available signed public OTKs. `D_A` maps A's unused OTK public keys to their corresponding private keys. `Pop` returns and removes an available signed OTK; a missing entry aborts the successful path. A retrieves and deletes the corresponding unused-key record under its OTK lock.
- `VerifyIdentity` abstracts the role-specific certificate, signature, and registered-identity checks. The OTK signature is verified with the public signing key of A's owner (`pk_{u_A}`). The identity material sent to A includes the sender's public access-control key and its registered credentials.
- `q_P[A,B]` is P's remaining OTK retrieval quota for B contacting A, initialized from the matched budget if no counter exists. The figure abstracts the guarded issuance/update operation, not the database implementation.
- `PAC_B`, `SAC_B` are B's access-control public/private keys. `OTK_A^i`, `SOTK_A^i` are A's corresponding one-time public/private keys. `SDHK` denotes the locally derived shared key. `N` is a fresh nonce; `T_i`, `T_e`, `Q_max` are issuance time, expiration time, and initial request quota. `Enc` and `Dec` abstract authenticated encryption and nonce handling. `t` is the original ACT ciphertext (including its authentication material and transport encoding).
- `Store` records the ciphertext and metadata; each party initializes its own mutable per-token quota to `Q_max`. `Valid_B(t)` checks local token presence, expiration, and remaining quota. `Valid_A(t,PAC_B)` checks active token presence, expiration, and bound PAC; the receiver's remaining quota check is shown separately. The receiver's validation and debit are distinct steps, without an atomicity claim.
- The dashed inset is the alternative connection-establishment path when B already has a locally valid ACT: it skips fresh OTK retrieval and ACT issuance, authenticates the new connection, and A echoes the accepted token. It is not repeated before each request on an existing connection. Both paths lead to the request processing shown at right. Only ordinary successful application requests are shown; failure and conversation termination branches are omitted.

## Scope
The figure is a protocol-level abstraction of the SAGA specification and reference implementation, not a new protocol or a formal proof. It has been compiled and visually inspected as a standalone figure. This describes the supplied standalone package before repository integration. The integration and manuscript compilation record is appended below.

## Repository integration 2026-11-28

- Integrated in both Chinese and English Section 2.1 as Fig. 1, using native TikZ in `figure*[!t]` at 160 x 124 mm. The figure appears at the top of page 2 in both manuscripts.
- The renamed `.tikz`, supplied `.pdf`, and supplied `.png` retain the archive bytes. The standalone `.tex` changes only its input filename. Existing compact, detailed, and overview assets are retained.
- Both standalone entries and both complete manuscripts compile without errors, undefined references, or layout warnings. All nine manuscript pages and the standalone rendering were visually inspected. No additional drawing packages or template changes were needed.
- Chinese total pages: 3 -> 4; body ends on page 4, left column. English total pages: 4 -> 5; body ends on page 5, left column. The current English body therefore exceeds the project's four-page body target; no other content was deleted or scaled to compensate.
- Section 2.2, other sections, formal models, implementation, experiments, and historical evidence are unchanged. No Git staging, commit, or push was performed.
- Full build and verification records: `../../draft_zh/build/final_integration_20261128/` (from this figures directory).


## Single-column placement 2026-11-29

- Current manuscript inclusion uses `figure[tb]` and `\resizebox{\columnwidth}{!}{...}` around the unchanged TikZ input. The caption keeps the normal template size. This supersedes the two-column placement recorded above.
- The vector content in the manuscript measures approximately 83.5 x 64.7 mm. Main figure text is approximately 3.9 pt and mathematical scripts are smaller; normal-size print readability is reduced.
- Chinese total pages: 4 -> 3. English total pages: 5 -> 4. Fig. 1 is on page 1 in both versions.
- Both builds complete without errors or undefined references. All seven final pages were inspected. Manuscript prose, original figure assets, template settings, models, and experiments are unchanged. No Git commit or push was performed.
