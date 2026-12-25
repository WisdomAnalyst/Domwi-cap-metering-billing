# BUILDLOG

Honest log of how this was built: where AI helped, where it was wrong, and what I changed.

## Session template
- **Date:**
- **Phase / task:**
- **What I built:**
- **AI helped with:**
- **AI got wrong (and how I caught it):**
- **What I changed myself and why:**
- **Things I still don't fully understand:**

---

## Session 1: Phase 1 design
- **Date:**
- **Phase / task:** Repo setup, design doc draft
- **What I built:** Repo skeleton, .gitignore, .env.example, design doc draft
- **AI helped with:**
- **AI got wrong (and how I caught it):**
- **What I changed myself and why:**
- **Things I still don't fully understand:**- 2026-12-16: capstone name kept as 'capstone-metering-billing' (repo is Domwi-cap-metering-billing). Spec example was 'flyrank-capstone-metering-billing'; confirm with the portal if the name is enforced.

## 2026-12-24 · Stage 0 closure (repair)
- Fixed design tables that GitHub would not render (malformed separator rows).
- Replaced the status-code table so it matches the rule: Free over quota = 402, Pro over cap = 429.
- Resolved the SQLAlchemy/Alembic conflict: SQLAlchemy is installed only as an Alembic dependency.
- Confirmed the Stripe non-goal line is present.
- Repairs were made forward with new commits. Earlier commits briefly dropped design sections and left pricing out of sync; both were caught by checking headings and diff stats.


Stage 2 was first tagged against the earlier `usage_type`/`quantity` contract.
  It was corrected to the DESIGN.md body contract with `request_hash` and 422 on
  key reuse. The tag was moved to the corrected commit. The tag was force-updated
  twice, which is acceptable for an unreleased local marker.
- Verified after correction: same key/same body replays (201, one row); same key
  with different body returns 422 (no new row); concurrency with 20 parallel
  requests gives one row; validation returns 400, 400, 400, 404.