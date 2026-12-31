# Batch 5C — Knowledge assistant and citation workspace

Baseline: GitHub main 44092e6. This is a targeted continuation of 5X.6, not a
replacement of its claim, passage, execution, citation preview or retrieval
canvas features. The source-backed graph, workflow observatory, library and
other studios are retained. Current work addresses missing chat controls and
source navigation; original requirements beyond the tracked broad group
description are not independently inferred as completed.

## Changes

- Conversation title search over the existing latest-100 list (not a
  corpus-wide conversation search). Loading and failed-history states prevent
  sending against unresolved context; reload explicit authorized history
  before retrying a failed existing-conversation request.
- Department, format and top-K controls use the existing ChatQuery contract
  for baseline and advanced retrieval. All retrieval branches retain the
  existing server-side ACL and filters. Top K is the requested evidence
  retrieval setting, not a promise of a fixed number of supplied passages.
  Explicit use-history checkbox preserves the prior default for existing
  conversations. Filters affect new retrieval, not older recorded turns.
- Switching conversations clears the draft and per-request external consent.
  Consent remains mandatory under hosted organization policy; no model change,
  hosted bypass, new provider call or automatic request.
- Streaming decoder handles fragmented UTF-8, CRLF/LF, multiline JSON and
  keepalive; bounded individual event frames; rejects incomplete and duplicate
  completion events. Only strictly validated deltas render; a completed
  response is required. Cancellation does not assert that the server did not
  persist a turn. No raw tokens, internal thoughts or unvalidated model output.
- An exact recorded privacy-sensitive-data failure is displayed as a hosted
  privacy block, rather than an apparent provider outage. Other statuses remain
  separate. No sensitivity detector, grounding or generation policy modified.
- After authenticated citation preview and identity comparison, open the exact
  document version in the library by ID, even outside the current list page.
  The inspector independently revalidates current document access. Returning
  to the assistant reopens the selected conversation via its history API.
  This does not automatically scroll to a PDF page or infer source coordinates.
- Existing copy, report creation, approved source inspection, retrieval handoff
  and policy controls retained. Copy feedback is turn-specific.

## Acceptance

Local: production frontend build, TypeScript, chat-stream and existing
answer-evidence data tests, Python fixture syntax. Automated browser fixture
extended with scope request, history control, consent reset, privacy status,
unvalidated delta suppression, conversation filtering and exact-version
handoff; Chromium unavailable in preparation workspace. WSL build, TypeScript and data tests passed; core interface acceptance observed. The fixture intercepts all API calls; no hosted provider
is invoked. Live successful cited generation remains to be verified; prefer
opening a previously recorded successful cited answer without spending quota.

Manual acceptance: search conversation titles; open an existing cited answer,
select a citation and open its exact source version, then return to the
assistant. Inspect history and retrieval scope controls. Confirm a previous
privacy-blocked answer is correctly labeled. Keep hosted consent disabled
unless the user explicitly chooses to send fictional non-confidential data.
No production-readiness claim. Remaining 5D/5E reconciliation, 5F–5I, Batch 4
and 6 are open.


## Live acceptance checkpoint — 2026-12-31

- WSL frontend Docker build passed.
- Frontend HTTP 200 passed.
- TypeScript passed.
- Claim and citation identity tests passed.
- SSE framing, validation and error handling tests passed.
- Conversation search interface visually verified.
- Department, format and Top K controls displayed.
- Insufficient-evidence response correctly displayed.
- Recorded privacy-blocked generation correctly distinguished.
- No privacy safeguards disabled or bypassed.
- Obsidian/Copper design preserved.

Remaining acceptance:
- Successful live grounded answer generation.
- Exact-version source navigation from a live citation.
- Manual scoped retrieval and history-control behavior.
- Full automated browser regression.
