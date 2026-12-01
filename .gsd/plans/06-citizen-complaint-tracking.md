# Plan 6.1 — Citizen Complaint Tracking

## Goal
Improve citizen complaint details with truthful status progress, private nearby-match summaries, and additional owner-uploaded evidence.

## Tasks
1. Add a progress timeline that marks the current state only and show created/updated dates and admin notes.
2. Add an authenticated nearby complaint endpoint with owner access to the subject complaint, valid GPS matching, a bounded radius, and privacy-minimized results.
3. Add an additive complaint evidence table and owner-only validated upload, listing, and image retrieval endpoints.
4. Add citizen UI for additional evidence, nearby matches, status/loading/error/empty states.
5. Add focused frontend/backend tests and run existing upload, evidence, map, admin, and general regressions.

## Constraints
- Citizens may not change complaint status or municipal notes.
- Reuse existing upload validators, UUID storage, auth, ownership, and evidence path checks.
- Do not claim historical status changes; schema currently stores only current status and `updated_at`.
- No unrelated refactor or commit.

## Verification
- Run `backend/test_complaint_tracking.py`, upload/evidence security tests, frontend tests, and backend regressions.
- Validate inline JavaScript syntax and inspect UI in browser if an authorized app session is available.
