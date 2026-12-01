# RoadGuard AI — Citizen Road Hazard Dataset Guidelines

**Document Purpose:** Practical checklist, annotation manual, and quality assurance specification for collecting, curating, and validating citizen-contributed smartphone road hazard images for fine-tuning the RoadGuard AI YOLO11n detector.  
**Audience:** Field collectors, civic volunteers, annotators, dataset curators, and computer vision QA engineers.  
**Target Model:** Ultralytics YOLO11n (`imgsz=640`, 4-class taxonomy).

---

## 1. Image Collection Guidelines

To bridge the domain gap between vehicle dashcams and citizen smartphones, field images must capture diverse real-world perspectives, environmental conditions, and road surfaces.

### A. Distance Tiers (Capture Variety)
For every reported road hazard incident, capture images across three distinct distance tiers:
1. **Close-Up / Detail Tier (0.5m – 1.5m):**
   * Taken standing directly near or kneeling beside the hazard.
   * Focuses on the structural crater, depth, crack connectivity, and lip erosion.
   * *Purpose:* Enables the model to recognize large bounding boxes occupying 40%–80% of the frame without failing on missing road context.
2. **Medium Distance / Context Tier (2.0m – 5.0m):**
   * Taken standing 2 to 3 paces back.
   * Shows the hazard along with immediate road surroundings (lane markings, asphalt patch boundary, curb).
   * *Purpose:* Represents pedestrian and two-wheeler hazard awareness viewpoints.
3. **Approaching Distance / Driving Tier (5.0m – 15.0m):**
   * Taken looking down the street or approach trajectory.
   * Captures the hazard within full road perspective lines.
   * *Purpose:* Maintains compatibility with dashcams and forward-facing vehicle cameras.

### B. Camera Angles & Orientations
* **Viewing Angles:**
  * **Oblique Angle (45° – 60°):** Natural angle when a standing citizen points their phone down at a pothole ahead.
  * **Top-Down / Orthogonal (75° – 90°):** Directly overlooking the pothole or crack cluster to capture geometric circumference.
  * **Low-Angle / Grazing (20° – 30°):** Taken from bumper or knee height looking across the road surface.
* **Orientation:**
  * Collect both **Portrait (9:16)** and **Landscape (16:9 or 4:3)** orientations.
  * Allow natural handheld tilt ($\pm 10^\circ$ to $\pm 15^\circ$); do not require rigid tripod leveling.

### C. Lighting & Weather Conditions
* **Direct Midday Sunlight:** Harsh overhead illumination, strong shadows within craters.
* **Overcast / Diffuse Daylight:** Flat contrast, reduced asphalt glare.
* **Golden Hour / Low Sun:** Long shadows across road surfaces casting deep shadows into potholes.
* **Wet / Post-Rain Conditions:** Damp or glistening asphalt, sky reflections in water surfaces.
* **Dappled Tree Canopy Shadows:** Intermittent shade that often causes false positives on cracked asphalt.

### D. Hazard Surface States
* **Dry Pothole:** Distinct gravel edge, exposed road bed aggregate, clean shadow gradient inside.
* **Water-Filled Pothole:** Submerged crater filled with muddy, turbid, or clear water reflecting the sky.
* **Mud / Silt Slurry:** Partially silted pothole after monsoon rains.
* **Repaired / Degraded Patch:** Asphalt patch whose seam has cracked open or sunken.

### E. Road Surfaces & Environments
* Paved national/state highway asphalt (bituminous concrete).
* Urban arterial streets with painted white/yellow lane markings.
* Residential / colony streets with uneven asphalt and utility cuts.
* Concrete slab roads (PQC) with expansion joints.
* Transition edges between asphalt pavement and dirt/gravel shoulders.

### F. Clean-Road Negative Samples
* **Planning Target:** Collect approximately **10% to 15% clean-road images** showing unblemished road surfaces under varying lighting (direct sun, shadows, wet tarmac).
* *Purpose:* Teaches the network what undamaged asphalt looks like under smartphone perspectives, preventing hallucinated bounding boxes.

---

## 2. Annotation Guidelines & Taxonomy

### A. Exact Four-Class Taxonomy
Annotations must strictly map to RoadGuard AI's established 4-class taxonomy:

| Class ID | Class Name | RDD Code | Definition & Visual Indicators |
| :---: | :--- | :---: | :--- |
| **`0`** | `longitudinal_crack` | `D00` | Linear crack running roughly parallel to the direction of vehicular travel / road axis. |
| **`1`** | `transverse_crack` | `D10` | Linear crack running across the road, perpendicular to vehicular travel. |
| **`2`** | `alligator_crack` | `D20` | Interconnected fatigue cracking resembling chicken wire, crocodile skin, or spiderwebs. |
| **`3`** | `pothole` | `D40` | Bowl-shaped structural depression, bowl cavity, or broken road crater with distinct depth. |

### B. Consistent Bounding Box Rules
1. **Tight Boundary:** Draw the box strictly enclosing the outermost perimeter of the hazard. Do not pad the box with clean road surface.
2. **Water-Filled Potholes:** Draw the bounding box around the **entire water-filled crater**, including the submerged boundary and the broken asphalt rim surrounding the pool.
3. **Clustered / Overlapping Potholes:**
   * If two potholes have distinctly separated crater rims (even if only 5 cm apart), annotate them as **two separate `pothole` boxes**.
   * If potholes have structurally merged into a single continuous broken trench, annotate as **one single large `pothole` box**.
4. **Alligator Cracking Clusters:**
   * Enclose the entire interconnected polygon network in a single `alligator_crack` box.
   * If a pothole has formed inside an alligator cracking zone, annotate **both**: the large box for `alligator_crack`, and a distinct inner box for the `pothole` crater.
5. **Partially Visible / Edge-Truncated Hazards:**
   * If at least 50% of the hazard is inside the camera frame, box up to the frame edge ($x=0, y=0, x=W, \text{ or } y=H$).
   * If less than 20% of the hazard is visible at the very edge of the image, do not annotate it.

### C. Objects that Must NOT Be Annotated (Negative Filters)
To avoid polluting the model's feature representations, **never annotate**:
* ❌ **Manholes & Utility Covers:** Metal drain grates, circular sewer lids, water meter covers (RDD `D50`).
* ❌ **Road Markings & Paint Wear:** Faded zebra crossings, chipped lane stripes (RDD `D43`, `D44`).
* ❌ **Speed Breakers & Rumble Strips:** Concrete humps, rubber speed bumps, yellow-striped bumps.
* ❌ **Bitumen Seam Sealers:** Fresh black tar poured over old cracks to seal them.
* ❌ **Surface Shadows:** Tree branch shadows, electric pole shadows, vehicle shadows.
* ❌ **Temporary Debris:** Fallen tree leaves, gravel piles, loose sand, trash, discarded bricks.
* ❌ **Expansion Joints:** Straight structural gap seams on bridges or concrete flyovers.

### D. Common Annotation Mistakes to Avoid
1. **The "Lazy Oversized Box":** Enclosing a 20 cm pothole inside a 1-meter square box that is 90% clean asphalt.
2. **Confusing Longitudinal vs. Transverse Cracks:** Always evaluate crack direction relative to the road alignment, not relative to the smartphone screen orientation.
3. **Labeling Standing Water as Potholes:** A flat puddle of rainwater resting on an undamaged road surface is *not* a pothole. There must be an actual broken depression or crater.
4. **Zero-Pixel or Single-Line Boxes:** Bounding boxes must have width $\ge 4\text{ px}$ and height $\ge 4\text{ px}$.

---

## 3. Dataset Quality & Hygiene Checklist

Before any contributed batch is passed to dataset preparation, it must clear the following QA gate:

* [ ] **Minimum Resolution:** Images must be at least **$1280 \times 720$ pixels** (720p). Preferred: $1920 \times 1080$ (1080p) or native smartphone capture (12 MP).
* [ ] **No Artificial Watermarks or Filters:** No beauty mode, vignette, artificial bokeh/portrait blur, or embedded date/time stamps burning text into the pixel matrix.
* [ ] **Motion Blur Threshold:** Reject images where severe camera shake makes asphalt texture indistinguishable.
* [ ] **Digital Zoom Check:** Reject images taken with extreme digital zoom ($>3\times$) showing excessive noise or pixelation.
* [ ] **Image Pair Verification:** Every image file must have exactly one corresponding annotation file, and vice versa.
* [ ] **Coordinate Boundary Assertion:** Verify all normalized coordinates satisfy:
  $$0 < c_x, c_y < 1, \quad 0 < w, h \le 1, \quad c_x \pm \frac{w}{2} \in [0, 1], \quad c_y \pm \frac{h}{2} \in [0, 1]$$
* [ ] **Zero-Area Check:** Assert no box has $w \le 0$ or $h \le 0$.
* [ ] **Class Index Assertion:** Assert all label class indices are strictly in $\{0, 1, 2, 3\}$.

---

## 4. Collection Strategy, Metadata & Privacy / PII

### A. Recommended Pilot Collection Volume
* **Pilot Phase (Phase 1):**
  * **Target Size:** **500 to 800 high-quality images**.
  * **Incident Count:** ~150 to 200 distinct road hazard locations (averaging 3–4 photos per incident across close/medium/far distances).
  * **Negative Images:** 50 to 80 clean road images.
* **Full Benchmark Phase (Phase 2):**
  * Scale to 1,500 – 2,500 images across multiple seasons (dry summer and monsoon post-rain).

### B. Anti-Burst Collection Protocol
* Do **not** hold down burst mode to capture 30 nearly identical photos in 3 seconds.
* For any single hazard incident, capture a maximum of **3 to 5 images**:
  * 1 close-up shot.
  * 1 or 2 medium-distance shots from different vantage points.
  * 1 approaching context shot.

### C. Privacy, PII & Anonymization
To ensure research safety, ethics compliance, and public release suitability:
* **Pedestrian Faces:** Avoid photographing people. If pedestrians appear in background context, their faces must be blurred before ingestion.
* **Vehicle License Plates:** Ensure vehicle number plates in the background are blurred or framed out of view.
* **Private Property:** Frame photos focused downward on public roads, avoiding private residential doorways, house numbers, or commercial signage where possible.

---

## 5. Evaluation Readiness & Anti-Leakage Protocol

### A. Incident Cluster Identifier
Every physical road hazard must be assigned a unique **Incident Cluster ID** (e.g., `INC-20261120-PUN-001`).
* All photos capturing that specific pothole—regardless of angle, distance, or photographer—share the identical Incident ID.

### B. Anti-Leakage Partitioning Rule
* **Cluster-Level Partitioning:** The dataset is split across **Incident IDs**, never across individual image files.
* **Target Split:** Approximately **70% Train / 15% Validation / 15% Test**.
* **Zero-Leakage Assertion:**
  $$\text{IncidentIDs}_{\text{train}} \cap \text{IncidentIDs}_{\text{val}} = \emptyset$$
  $$\text{IncidentIDs}_{\text{train}} \cap \text{IncidentIDs}_{\text{test}} = \emptyset$$
  $$\text{IncidentIDs}_{\text{val}} \cap \text{IncidentIDs}_{\text{test}} = \emptyset$$
* Different angles of the same physical pothole must **never** appear in both training and test sets.

---

## 6. Sample Dataset Manifest Format

All contributed image batches must be accompanied by a standardized `manifest.csv` file mapping image files to incidents and capture metadata:

```csv
filename,incident_id,distance_tier,surface_type,hazard_state,latitude,longitude,capture_date,is_negative
ctz_pun_001_a.jpg,INC-20261120-PUN-001,close_up,asphalt,water_filled,18.52043,73.85674,2026-11-20T10:15:00Z,false
ctz_pun_001_b.jpg,INC-20261120-PUN-001,medium,asphalt,water_filled,18.52041,73.85672,2026-11-20T10:15:22Z,false
ctz_pun_001_c.jpg,INC-20261120-PUN-001,far,asphalt,water_filled,18.52038,73.85669,2026-11-20T10:16:05Z,false
ctz_pun_002_a.jpg,INC-20261120-PUN-002,close_up,asphalt,dry,18.53120,73.84451,2026-11-20T11:02:14Z,false
ctz_pun_002_b.jpg,INC-20261120-PUN-002,medium,asphalt,dry,18.53118,73.84448,2026-11-20T11:02:40Z,false
ctz_pun_neg_01.jpg,INC-20261120-PUN-NEG01,medium,asphalt,clean,18.53500,73.84100,2026-11-20T11:20:00Z,true
```

### Manifest Fields
* `filename`: Namespaced image filename.
* `incident_id`: Unique cluster identifier for the physical hazard location.
* `distance_tier`: One of `close_up`, `medium`, `far`.
* `surface_type`: One of `asphalt`, `concrete`, `composite`, `unpaved`.
* `hazard_state`: One of `dry`, `water_filled`, `mud_slurry`, `clean`.
* `latitude`, `longitude`: Decimal WGS84 GPS coordinates (optional or extracted from EXIF).
* `capture_date`: ISO 8601 UTC timestamp.
* `is_negative`: `true` for clean road images with 0 hazards, `false` otherwise.

---

## 7. Sample Annotation Review Checklist (QA Rubric)

Use this rubric when reviewing annotated batches prior to accepting them into the dataset pipeline.

| Checkpoint | QA Acceptance Criteria | Status |
| :--- | :--- | :---: |
| **1. File Pairing** | Total image count equals total annotation count; no orphaned files. | Pass / Fail |
| **2. Bounding Box Tightness** | Boxes tightly bound hazard perimeter without excessive clean tarmac padding ($<15\%$ margin). | Pass / Fail |
| **3. Water Pothole Integrity** | Water-filled potholes are boxed completely across the outer crater rim, not just the water reflection. | Pass / Fail |
| **4. Negative Object Rejection** | Zero annotations present on manholes, drain covers, paint strips, shadows, or speed humps. | Pass / Fail |
| **5. Class Alignment** | `0` = longitudinal, `1` = transverse, `2` = alligator, `3` = pothole. No out-of-index classes. | Pass / Fail |
| **6. Overlapping Annotation** | Merged potholes annotated correctly; nested pothole inside alligator crack has both classes marked. | Pass / Fail |
| **7. Clean Road Verification** | Negative samples have confirmed empty 0-byte `.txt` label files. | Pass / Fail |
| **8. Resolution & Blur** | All images $\ge 1280 \times 720$; no unreadable motion blur or digital zoom pixelation. | Pass / Fail |
| **9. Privacy / PII** | Zero visible faces or vehicle number plates. | Pass / Fail |
| **10. Cluster Anti-Leakage** | All photos sharing an `incident_id` are grouped into the same split. | Pass / Fail |
