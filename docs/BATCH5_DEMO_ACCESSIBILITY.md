# Batch 5H — Demonstration and accessibility

## Scope

The authenticated Demo guide links to existing Stratum workspaces. It contains
instructions and a source-code map, not simulated results. It never creates
documents, executes retrieval, calls hosted generation or approves an action.
The guide uses the existing navigation and query-only handoff. No API, role
or privacy policy changes.

## Nine-minute walkthrough

Start the local stack and sign in to a dedicated organization containing
ready fictional supplier agreements and a three-column worksheet with at
least 40 rows (the existing workflow demo CSV is suitable). Do not show
credentials, private identifiers or personal documents. Use only authorized
fixtures. If they are absent, load your own fictional data manually.

1. Open Document library; inspect an actual version, source locator and chunk.
2. Prepare the question "Which supplier contracts require security audits?"
   from Demo guide. Run investigation explicitly. Inspect lexical, dense,
   RRF and reranked stages, and evidence allocation. Pin a baseline and
   compare another strategy with the same query and filters.
3. In Financial intelligence select the fictional worksheet; inspect rows
   1–40, columns 1–3. Review the 120-cell action, approve only if intended,
   then open the exact execution record. A failed run must be shown as such.
4. In Model registry inspect the classifier's recorded test confusion
   matrix and per-class metrics. Explain actual-row normalization.
5. In Evaluation evidence select K=10 and compare Recall, MRR and nDCG.
   Explain the quality/latency trade-off. The current published snapshot is
   historical and synthetic; RAGAS remains 16/20 with unresolved G003
   evaluator disagreement. Do not claim retrieval hit rate is answer accuracy.
6. In Operational diagnostics inspect the authorized read-only snapshots
   and privacy policy; configuration does not establish provider connectivity.

Optional: explicitly open Knowledge assistant for generation using fictional
data and applicable consent, then inspect actual citations. Skip if privacy
policy or provider capacity prevents generation. No generated answer is
required for the six-step demonstration.

## Technical walkthrough and interview preparation

Use the guide's code map to trace one real request end to end. Start at
`frontend/app/knowledge.tsx` (explicit retrieval submit), follow the
FastAPI route in `backend/app/main.py`, inspect `retrieval.py`,
`reranking.py` and `context_selection.py` in the backend, and explain
the authorized source-version navigation in `frontend/app/page.tsx`.
Then trace the approval path through `business.tsx`, `agent_api.py`,
`agent_policy.py`, `agent_graph.py` and the workflow inspector. Locate
and run the relevant tests. Explain an actual failure and correction
(e.g. worksheet range bounds) and one model/evaluation limitation.

Describe AI-assisted development honestly: distinguish the design decisions,
integration, debugging, verification and code changes you personally made
from generated implementation. Do not memorise a scripted ownership claim.
Do not rewrite repository history to obscure AI assistance. Practise making
one small change and explaining its test without assistance.

## Accessibility changes and acceptance

- Main landmark is named by the active workspace and focused after a view
  change. Skip link focuses the main landmark without altering route hash.
- Collapsed navigation has explicit accessible names. Command search exposes
  keyboard instructions and a live current-selection announcement.
- Guide wraps into one column in narrow content containers; existing themes,
  visible focus and reduced-motion styles are retained.
- Run `bash scripts/batch5h.sh` in WSL to rebuild the frontend and check
  TypeScript, snapshot integrity and nine data-test suites.
- Run `python scripts/frontend_demo_browser.py` in the Playwright environment
  against the local frontend. This uses fictional intercepted API responses.
  Separately check real desktop/mobile navigation, light/dark theme,
  Ctrl+K, skip link, and prefilled (not executed) retrieval.
- This is targeted accessibility work, not WCAG certification. Full
  browser regression, contrast audit and assistive-technology testing
  remain outstanding until independently verified.


## Live acceptance checkpoint — 2027-01-01

- WSL Docker frontend build passed.
- Frontend HTTP 200 and TypeScript passed.
- All nine automated data-test suites passed.
- Evaluation snapshot consistency passed.
- All six recruiter walkthrough stages displayed.
- All six navigation destinations verified manually.
- Prepared retrieval question displayed.
- Architecture and source-code map displayed.
- Command palette search verified.
- Desktop, tablet and mobile layouts verified manually.
- No overlapping or missing elements reported.
- Full automated browser regression and comprehensive
  accessibility testing remain pending.
