---
phase: 1
plan: 1
wave: 1
gap_closure: false
---

# Plan 1.1: Environment aware JWT secret and focused tests

## Objective
Make production startup require an explicit strong JWT secret while keeping a development-only default, and verify the configuration in isolated focused tests.

## Context
Load these files for context:
- .gsd/SPEC.md
- backend/app/auth.py
- backend/app/main.py
- backend/requirements.txt

## Tasks

<task type="auto">
  <name>Implement environment-aware JWT secret configuration</name>
  <files>
    backend/app/config.py
    backend/app/auth.py
  </files>
  <action>
    Add a small configuration helper that defaults ROADGUARD_ENV to development, uses a development-only fallback in that mode, and requires ROADGUARD_SECRET_KEY in production with a minimum length of 32 characters. Reject the fallback and low-diversity placeholders. Raise a generic startup error for invalid production configuration. Keep JWT use in auth.py otherwise unchanged.
  </action>
  <verify>
    Run focused production/development configuration tests and existing backend auth tests.
  </verify>
  <done>
    Missing or short production keys fail safely; valid production keys and development startup work; no secret value appears in error output.
  </done>
</task>

<task type="auto">
  <name>Add isolated configuration tests</name>
  <files>backend/test_jwt_configuration.py</files>
  <action>
    Test config behavior for default development, explicit development key, missing/short/fallback/low-diversity production keys, and a valid production key. Assert errors do not contain supplied secret values. Do not mutate process environment globally between tests.
  </action>
  <verify>
    python -m pytest backend/test_jwt_configuration.py -q
  </verify>
  <done>
    All configuration cases pass independently of the application module import order.
  </done>
</task>

## Must-Haves
- [x] Production startup fails closed for missing or short keys.
- [x] Local development retains a usable default key.
- [x] CORS and auth behavior remain unchanged.

## Success Criteria
- [x] Focused tests pass.
- [x] Existing backend authentication and evidence security tests pass.
- [x] No unrelated files are modified.
