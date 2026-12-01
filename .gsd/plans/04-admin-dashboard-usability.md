# Plan 4.1 — Municipal Admin Dashboard Usability

## Goal
Extend the current admin dashboard with high-priority triage, safe export of the currently filtered view, quick confirmed status actions, severity summary, and explicit loading/error/empty feedback.

## Tasks
1. Add a priority queue for loaded SUBMITTED/high complaints and severity distribution from loaded records.
2. Centralize the existing confirmed status PATCH behavior for the editor and quick actions.
3. Export only the currently server-filtered and locally searched records to safely encoded CSV.
4. Make refresh and error/empty states clear and guard against stale concurrent responses.
5. Add focused checks and run existing admin and backend regressions.

## Constraints
- Preserve current admin authentication and `require_admin` backend enforcement.
- Reuse `/api/admin/complaints` and `/api/admin/complaints/{id}/status`.
- No schema/API/YOLO/frontend-auth changes, dependencies, unrelated cleanup, or commits.

## Verification
- Run `backend/test_admin_dashboard.py`, focused frontend helper tests, and relevant backend regression tests.
- Validate JavaScript syntax and capture a dashboard screenshot if the current browser surface is available.
- Review diff and `git status` to ensure pre-existing modifications remain present.
