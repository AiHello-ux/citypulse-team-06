# Team Charter — CityPulse Team 06

## Squad

| Member | ID | Role |
|---|---|---|
| Melvin Jacob | AU25UG034 | Owner / Tech Lead |
| Aryan Rao | AU25UG006 | — |
| Naidile D | AU25UG038 | — |
| Gokul Reddy M | AU25UG017 | — |

Roles are confirmed in the LMS squad sheet (Y2-T02); this charter records the
working agreement, not role assignments.

## Problem and domain

In-store checkout & terminal analytics for a retail POS dataset: one year of
receipt logs (2025) for five Indian cities, plus a 70,000-row scale-check file
with the identical schema. The team builds a reproducible Bronze → Silver →
Gold → BI pandas pipeline that cleans the raw export, enriches it, computes
store KPIs, and produces leadership charts. See `README.md` for the full
architecture, cleaning rules, and findings.

- **Data source:** provided POS exports in `data/raw_data.csv` and
  `scale_check/raw_data_70k.csv` (committed with the repo; no API key needed
  to run the pipeline).

## Success metric

By **2026-12-20**, the pipeline processes a fresh POS export end-to-end
(Bronze → Silver → Gold → BI) in **≤ 10 minutes**, finishing with **0 null
cells** and unique `Receipt_ID`s, and regenerates all **14 gold KPI tables**
and **11 BI charts** — byte-identical on the committed 1,235-row dataset
(net sales $295,301.62, 914 settled receipts).

## Process controls

Adopted from the GitLab 2017 incident lessons:

1. **Async by default, documented in the open** — decisions, status, and
   blockers go in issues/docs in this repo, not in chat-only threads, so any
   member (or the trainer) can reconstruct them asynchronously.
2. **Blameless postmortems** — failures (bad data, broken runs) get a written,
   blame-free retrospective: what happened, impact, root cause, fix, and a
   guardrail (check, test, or gate) so it cannot recur silently.
3. **Transparent incident communication** — during a demo or deadline crunch,
   post status at fixed intervals in the open (what is broken, what is being
   done, next update time), even when the update is "no change".
4. **Small, reviewed changes** — short-lived branches and PRs with a
   squad-mate review; main stays runnable (pipeline green on the committed
   dataset) at all times.

## Working agreement

- Commit under your own git identity; never commit secrets (`.env` is ignored,
  see `.env.example`).
- Raw data is never overwritten; every generated file must be reproducible by
  re-running the documented pipeline commands.
- If a step fails, stop and write it down in the PR/issue before improvising
  around it.

## Signatures

Signed by committing your own line below from your own git identity
(template: `Signed: <full name> (@<login>), <date>`):

- Signed: Aryan Rao (@aryannvrao), 2026-12-13
- _Pending: Melvin Jacob — sign with your own commit_
- _Pending: Naidile D — sign with your own commit_
- _Pending: Gokul Reddy M — sign with your own commit_
