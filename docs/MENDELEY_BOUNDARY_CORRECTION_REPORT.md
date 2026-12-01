# Mendeley Boundary Rounding Correction Report

## Implementation

`src/prepare_citizen.py` defines a documented normalized-coordinate tolerance of
`1e-5`. For a box whose normalized edge is just outside `[0, 1]` by no more than
that tolerance, the boundary edge is corrected to exactly `0` or `1`, then the
YOLO center and dimensions are recomputed. The box must still have positive
width and height. Non-finite coordinates, invalid image dimensions, inverted or
zero-area boxes, and coordinates beyond the tolerance remain rejected.

Every correction is written to the dedicated `correction_report.csv` in the
generated citizen dataset. It records the source image, annotation filename,
annotation index, and original and corrected normalized `xyxy` coordinates.
No source image, annotation, or RDD2022 baseline file was changed. Dataset
generation was not run for this correction.

## Regression results

Command run:

```text
python -m pytest tests/test_prepare.py tests/test_prepare_citizen.py -q
```

Result:

```text
24 passed in 8.64s
```

Coverage includes positive and negative boundary rounding, rejection beyond
the tolerance, output bounds and positive area, correction report contents,
the 15 listed Mendeley TXT examples, and continued rejection of the four known
gross-coordinate files.

## Corrected Mendeley rounding cases

The staged TXT files for all 15 cases produce normalized edges within the
`1e-5` tolerance and are accepted by the corrected validator:

`Pothole-016`, `Pothole-025`, `Pothole-056`, `Pothole-059`, `Pothole-172`,
`Pothole-186`, `Pothole-194`, `Pothole-440`, `Pothole-465`, `Pothole-540`,
`Pothole-552`, `Pothole-601`, `Pothole-606`, `Pothole-608`, and
`Pothole-625`.

The corresponding staged XML annotations were checked where available. Exact
image-edge boxes were confirmed for 12 files: 016, 025, 056, 059, 172, 186,
194, 440, 465, 601, 606, and 625. The XML files for 540, 552, and 608 do not
show an exact-edge box under their declared XML dimensions, despite the TXT
rounding behavior. These three are accepted by the generic tolerance rule but
are not independently confirmed by the staged XML comparison; this mismatch
should be reviewed before dataset generation.

## Quarantined corrupt files

The four gross-coordinate files remain rejected by the ordinary out-of-bounds
check and are not clamped:

| File | YOLO TXT `cx` | Recorded context |
|---|---:|---|
| `Pothole-261.txt` | 5.525510 | Unscaled coordinates on a 392-pixel-wide image |
| `Pothole-262.txt` | 6.331633 | Unscaled coordinates on a 392-pixel-wide image |
| `Pothole-268.txt` | 5.295918 | Unscaled coordinates on a 392-pixel-wide image |
| `Pothole-271.txt` | 5.132653 | Unscaled coordinates on a 392-pixel-wide image |

Regression tests read each corresponding staged XML and TXT file and verify
that the TXT annotation still raises an out-of-bounds error.
