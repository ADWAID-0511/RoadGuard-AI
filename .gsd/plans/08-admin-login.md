---
phase: 8
plan: 1
wave: 1
gap_closure: false
---

# Plan 8.1: Separate Admin Login Section

## Objective
Provide a dedicated admin entry point and login panel while keeping the existing citizen authentication flow and backend authorization unchanged.

## Context
Load these files for context:
- `.gsd/SPEC.md`
- `.gsd/ROADMAP.md`
- `web/index.html`
- `web/test-admin-dashboard.js`
- `backend/app/routes/users.py`
- `backend/app/auth.py`

## Tasks

<task type="auto">
  <name>Add role-gated admin login panel and header entry</name>
  <files>
    `web/index.html`
  </files>
  <action>
    Add a distinct Admin Login header control and dedicated dialog with email/password fields. Submit to the existing `/api/auth/login` route. Reject non-admin user responses before writing either token or cached user to sessionStorage; show API credential failures and a clear admin-role error using textContent. On valid admin response, reuse existing session keys, update existing auth UI, close the panel, and open `loadAdminDashboard()`. Preserve the existing citizen login, registration, dashboard guard, and logout handlers.
  </action>
  <verify>
    Run focused Node tests and existing admin/browser helper tests; run relevant backend auth/RBAC regressions.
  </verify>
  <done>
    A successful admin response opens the existing dashboard; citizens cannot gain an admin session through this form; existing citizen flow and RBAC remain unchanged.
  </done>
</task>

<task type="auto">
  <name>Add focused admin login regression tests</name>
  <files>
    `web/test-admin-login.js`
  </files>
  <action>
    Exercise the extracted admin API/role validation helper for admin success, invalid credentials, and citizen rejection. Cover the existing logout session-clearing and dashboard citizen guard, and assert citizen registration/login UI/API remains present and separate.
  </action>
  <verify>
    `node --test web/test-admin-login.js web/test-admin-dashboard.js`
  </verify>
  <done>
    Focused auth boundary checks pass without modifying backend routes, schema, or dependencies.
  </done>
</task>

## Must-Haves
- [x] Admin login is visibly separate and has no registration path.
- [x] The existing login API is used and only admin role responses are stored.
- [x] Existing dashboard gate, backend authorization, citizen auth, and logout remain intact.

## Success Criteria
- [x] Focused tests pass.
- [x] Relevant backend auth/RBAC regression tests pass.
- [x] No unrelated source files or user changes are overwritten.
