# Plan 5.1 — Road Damage Heatmap

## Goal
Add an admin-only hotspot visualization backed by existing protected complaint records.

## Tasks
1. Place a dedicated responsive Leaflet heatmap panel and date/severity controls in the municipal dashboard.
2. Validate GPS coordinates, apply date/severity filters, and aggregate nearby complaints into cells.
3. Display intensity and aggregate count/severity summaries without citizen information.
4. Add focused coordinate, aggregation, date/severity, and authorization tests.
5. Run map, admin, and backend regression checks and inspect the diff.

## Constraints
- Reuse Leaflet, OSM tiles, `isValidCoordinates`, and `/api/admin/complaints`.
- No new endpoint, dependency, schema change, coordinate inference, model work, unrelated refactor, or commit.
- Keep the existing complaint marker map and its inspection behavior intact.

## Verification
- Run focused Node tests plus `backend/test_task5a_map_and_routing.py`, `backend/test_admin_dashboard.py`, and `backend/test_backend.py`.
- Run inline script syntax checks and capture a dashboard screenshot if an app session is available.
