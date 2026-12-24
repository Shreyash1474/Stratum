# Batch 5X.6 — Interactive Evidence Investigation

Baseline: 4e02f6e. Status: local production build, TypeScript and answer-evidence
data tests passed. Browser fixture authored and syntax-checked; local Chromium
executable missing; WSL build and partial live acceptance passed.

## Behavior

The Knowledge Assistant retains existing conversations, SSE, validated deltas,
copy, follow-ups, save report, approval/consent and external-generation policy.
The evidence sidebar now has three views:

- Claims: exact server-recorded claims and their citation numbers, with missing,
  duplicate or unresolved references handled without inventing mappings.
  Older responses without claims have an explicit citation-list fallback.
  Empty claims (including abstentions) remain empty.
- Passages: all supplied snapshot passages, distinguishing exact linked
  citation evidence ID/document/version from passages not linked. No
  semantic correctness score. Citation previews still require the existing
  authenticated backend endpoint and use its returned quote and content.
  Literal substring highlighting only; whitespace-normalized quotes that
  cannot be highlighted literally remain separate. Passage retrieval scores
  are method-specific, not confidence.
- Execution: recorded model/provider, token usage when reported, attempts,
  prompt/citation metadata, validation errors, timing entries, query plan and
  coverage heuristic. Missing metadata is not presented as zero. The optional
  canvas handoff prefills the selected turn's original question and does not
  run retrieval or generation. A subsequent explicitly initiated search is a
  new retrieval against current authorized sources, not a historical replay.

User-provided and model/source content rendered as text via React. Per-citation
GET requests are abortable and scoped to the current selected turn; switching
turns, closing a preview, new generation and unmount clear it. Response
identity (citation ID, number, evidence ID, document/version and quote) checked
before displaying preview. Denied/not-found/scope-conflict previews clear
conversation content and require reopening to revalidate. This is not
continuous revalidation; stored conversation snapshots are initially
authorized by the history endpoint; supplied snapshots are not a new document
read. No new backend API, dependencies, privacy-policy changes or automatic
external requests. No semantic entailment claims.

## Verification

scripts/batch5x6.sh: WSL frontend build, HTTP 200, TypeScript and pure data test
inside frontend container. Data checks: exact claim-number mappings, duplicates
and unresolved numbers, missing/empty claim metadata, strict passage identity
and version, literal quote match, preview identity. The browser fixture covers
history, older response selection, abstention/redacted state, preview, uncited
passage, execution metadata, consent policy, canvas handoff without POST,
revoked access, theme and responsive layout; Chromium launch failed before
execution here. Previous verified signature functionality retained.

Live: open an existing conversation with a cited answer (no hosted request
needed). Select Evidence for that answer. Inspect a claim and citation,
Passages tab and Execution tab; open the canvas handoff and confirm no search
runs until requested. Check an existing abstention if available. Confirm
external policy/consent controls remain. Full Batch 5 remains open: return to
original 5B.2/5C–5I requirements before deployment. Batch 4B.4B 16/20 metrics
and remaining hardening still pending.


## Live acceptance checkpoint — 2026-12-25

- WSL Docker frontend build passed.
- Frontend HTTP 200 and TypeScript passed.
- Answer-evidence data unit tests passed.
- Evidence investigation panel verified visually.
- Retrieved passage identities and ranking metadata displayed.
- Privacy-sensitive generation was correctly blocked.
- Zero claims and citations correctly displayed for blocked generation.
- Five retrieved passages remained available for authorized inspection.
- Matching investigation query observed in Intelligence Canvas.
- No privacy safeguards disabled or bypassed.

### Remaining verification

- Successful live answer claim-to-citation navigation.
- Exact source quotation highlighting in a successful response.
- Automated browser regression with working Chromium.
- Explicit verification that canvas handoff does not auto-execute.
- Improve privacy-blocked status wording in the frontend.

These checks remain pending for final integration acceptance.
