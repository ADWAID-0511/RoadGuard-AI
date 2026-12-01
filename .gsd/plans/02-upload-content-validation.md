---
phase: 2
plan: 1
wave: 1
gap_closure: false
---

# Plan 2.1: Secure complaint evidence validation

## Objective
Validate multipart evidence using Pillow's actual format detection and full decode before storing files or inserting complaints, while preserving the current authentication and storage flow.

## Context
Load these files for context:
- .gsd/SPEC.md
- backend/app/routes/complaints.py
- backend/app/main.py
- backend/test_evidence_security.py
- backend/requirements.txt

## Tasks

<task type="auto">
  <name>Validate image bytes, type, dimensions, and size</name>
  <files>
    backend/app/routes/complaints.py
    backend/requirements.txt
  </files>
  <action>
    Read upload bytes in bounded chunks and reject once they exceed the existing 20 MiB limit. Use Pillow to identify actual JPEG, PNG, or WebP format, require the declared MIME type to match, reject malformed or animated images and dimensions above 25 megapixels, and store with a UUID filename and canonical actual-format extension. Preserve existing auth, optional image behavior, upload directory, and complaint schema. Pillow is already used by the backend PDF generator; declare it as a backend direct dependency.
  </action>
  <verify>
    Run focused upload validation tests and backend evidence-security regression tests.
  </verify>
  <done>
    Invalid uploads produce safe client errors before file creation or complaint insertion; supported valid formats continue to submit.
  </done>
</task>

<task type="auto">
  <name>Add focused upload validation coverage</name>
  <files>backend/test_upload_validation.py</files>
  <action>
    Cover valid JPEG/PNG/WebP, MIME mismatch, filename-extension mismatch, unsupported/malformed and animated content, byte-size overflow, pixel limit, and complaint submission without evidence. Assert rejected uploads create no evidence file or complaint record.
  </action>
  <verify>
    python -m pytest backend/test_upload_validation.py -q
  </verify>
  <done>
    Focused tests verify acceptance and all required rejection paths.
  </done>
</task>

## Must-Haves
- [x] Only decodable single-frame JPEG, PNG, and WebP evidence is stored.
- [x] Size and decoded pixel limits are enforced before storage.
- [x] Complaint authentication, ownership, and UUID-based evidence paths remain intact.

## Success Criteria
- [x] Focused upload tests pass.
- [x] Existing evidence-security regression tests pass.
- [x] No frontend, YOLO, or database schema files are changed.
