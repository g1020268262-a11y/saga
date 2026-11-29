# Single-column SAGA authorization diagram V5
80 x 178 mm, 8 pt nominal body font. Normal initial authorization path only; ACT reuse is described in Section 2.1 prose.

Based on SAGA v2, IV-D/IV-E and reference implementation commit 125518d60e56f87ed0afbe3177b9a9f6a512ecab. OTK signature verification follows the implementation (OTK bytes, receiver owner's public key), rather than the original paper's AID/OTK tuple. Sender OTK signature verification and DH timing follow the implementation.

All predicates and verification operations must succeed. VerifyIdentity abstracts registration/credential checks appropriate to each party; at A it includes verification of the Provider stamp on B's card. ID_B denotes B's identity material including card and user certificate; sigma_B^Prov is the separate Provider stamp. Pop fails on an empty pool; issuance and counter update represent a successful database update. OTK membership, lookup and deletion at A occur under the same lock. Enc is authenticated encryption using N as nonce, including the information needed for decryption. T_i and T_e are issuance and expiry times; local quota states are initialized from Q_max when tokens are stored. Valid_B includes presence, expiry and positive remaining quota. Active_A is the receiver's token store; T_e and PAC(t) refer to stored metadata. Receiver check and debit are separate operations. No new security guarantees are implied.

Compile with xelatex saga_authorization_protocol.tex. Include the TikZ source in a single-column figure without scaling. This describes the supplied package; repository integration and pagination results are recorded below.

V5: centered stage headings; local computations framed; receiver issuance split into two boxes. Protocol formulas and message order unchanged.

## Repository integration 2026-11-29

- Active filenames are `saga_authorization_protocol.tikz/.tex/.pdf/.png`. Native TikZ is included directly in a single-column `figure[!t]`; there is no resizebox. The main manuscripts already provide the required commands, so no packages or template settings were changed.
- The `.tikz`, supplied `.pdf`, and supplied `.png` preserve the archive bytes. Only the standalone input filename is changed. Previous active assets are backed up under `../../draft_zh/build/single_v5_20261129/previous_zh_assets/` and `previous_en_assets/`.
- The caption describes initial authorization and request processing. It no longer claims that this version draws the new-connection reuse path; reuse remains explained in the unchanged Section 2.1 prose.
- Chinese total pages: 3 -> 4; the body ends on page 3 and references begin on page 4. English total pages: 4 -> 5; the body ends on page 5. Fig. 1 is on page 1 in Chinese and page 2 in English.
- Both standalone figures and both complete manuscripts compile successfully without undefined references or layout warnings. All nine final manuscript pages and the standalone rendering were visually inspected. No research models or experiments were rerun. No Git commit or push was performed.
