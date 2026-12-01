from __future__ import annotations

import csv
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from PIL import Image

from src import prepare_citizen as pc
from src.evaluate_dual import _metrics_report, evaluate_dual, validate_test_split


def write_image(path: Path, color=(50, 90, 130), size=(32, 24)) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(path, format="PNG")
    return path


def make_baseline(root: Path) -> Path:
    root.mkdir(parents=True)
    (root / "data.yaml").write_text(
        "path: .\ntrain: images/train\nval: images/val\ntest: images/test\nnames:\n"
        + "".join(f"  {i}: {name}\n" for i, name in enumerate(pc.CLASSES)), encoding="utf-8"
    )
    for split in ("train", "val", "test"):
        write_image(root / "images" / split / f"rdd-{split}.png")
        label = root / "labels" / split / f"rdd-{split}.txt"
        label.parent.mkdir(parents=True, exist_ok=True)
        label.write_text("3 0.5 0.5 0.25 0.25\n", encoding="utf-8")
    return root


def make_inputs(root: Path, fmt: str = "voc", count: int = 1):
    images = root / "citizen" / "images"
    annotations = root / "citizen" / ("annotations.json" if fmt == "coco" else "labels")
    images.mkdir(parents=True)
    if fmt != "coco":
        annotations.mkdir(parents=True)
    image_paths = []
    for i in range(count):
        path = write_image(images / f"photo-{i}.png", color=(50 + i, 90, 130))
        image_paths.append(path)
        if fmt == "voc":
            (annotations / f"photo-{i}.xml").write_text(
                f'<annotation><filename>photo-{i}.png</filename><size><width>32</width><height>24</height></size>'
                '<object><name>D40</name><bndbox><xmin>2</xmin><ymin>3</ymin><xmax>18</xmax><ymax>17</ymax>'
                '</bndbox></object></annotation>', encoding="utf-8"
            )
        elif fmt == "yolo":
            (annotations / f"photo-{i}.txt").write_text("0 0.5 0.5 0.25 0.5\n", encoding="utf-8")
    if fmt == "coco":
        document = {
            "images": [{"id": i + 1, "file_name": f"photo-{i}.png", "width": 32, "height": 24} for i in range(count)],
            "categories": [{"id": 1, "name": "D40"}],
            "annotations": [{"id": i + 1, "image_id": i + 1, "category_id": 1, "bbox": [2, 3, 16, 14]} for i in range(count)],
        }
        annotations.write_text(json.dumps(document), encoding="utf-8")
    return images, annotations, image_paths


def rdd_root(root: Path, source: Path | None = None) -> Path:
    result = root / "rdd-all"
    result.mkdir(parents=True)
    write_image(result / "rdd-reference.png", color=(11, 21, 31))
    if source:
        import shutil
        shutil.copyfile(source, result / "exact-copy.png")
    return result


def run_pipeline(root: Path, fmt="voc", count=1, *, manifest=None, yolo_classes=None, rdd_source=None):
    images, annotations, sources = make_inputs(root, fmt, count)
    baseline = make_baseline(root / "frozen-yolo")
    rdd = rdd_root(root, rdd_source)
    out_citizen, out_combined = root / "outputs" / "yolo_citizen", root / "outputs" / "yolo_combined"
    report = pc.build_datasets(images, annotations, fmt, rdd, baseline, manifest, yolo_classes,
                               out_citizen, out_combined)
    return report, out_citizen, out_combined, baseline, rdd, sources


def file_hashes(root: Path) -> dict[str, str]:
    return {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(root.rglob("*")) if path.is_file()}


def test_voc_format_manifest_namespace_metadata_and_integrity(tmp_path):
    images, annotations, _ = make_inputs(tmp_path, "voc")
    baseline = make_baseline(tmp_path / "baseline")
    baseline_before = file_hashes(baseline)
    rdd = rdd_root(tmp_path)
    manifest = tmp_path / "incidents.csv"
    manifest.write_text("image,incident_id\nphoto-0.png,incident-27\n", encoding="utf-8")
    out1, combined1 = tmp_path / "out1" / "yolo_citizen", tmp_path / "out1" / "yolo_combined"
    report = pc.build_datasets(images, annotations, "voc", rdd, baseline, manifest, None, out1, combined1)
    assert report["citizen_images"] == 1
    record = json.loads((out1 / "manifest.jsonl").read_text(encoding="utf-8"))
    assert record["incident_id"] == "incident-27"
    assert record["cluster_id"].startswith("incident:")
    assert record["image"].startswith("citizen_")
    assert record["class_counts"]["pothole"] == 1
    assert (out1 / "images" / record["split"] / record["image"]).is_file()
    label = (out1 / "labels" / record["split"] / f"{Path(record['image']).stem}.txt").read_text().strip()
    assert label.startswith("3 ")
    integrity = json.loads((combined1 / "integrity_report.json").read_text())
    assert integrity["baseline_unchanged"] is True
    assert integrity["combined_test_preserves_baseline_files"] is True
    assert integrity["baseline_test_sha256"] == pc._freeze_test_checksums(baseline)
    assert file_hashes(baseline) == baseline_before


def test_exif_capture_time_and_offset_are_extracted(tmp_path):
    photo = tmp_path / "photo.jpg"
    exif = Image.Exif()
    exif[36867] = "2026:11:20 10:15:00"
    exif[36881] = "+05:30"
    Image.new("RGB", (16, 12), (1, 2, 3)).save(photo, exif=exif)
    _, _, _, metadata = pc._image_info(photo)
    assert metadata["captured_at"] == "2026:11:20 10:15:00"
    assert metadata["capture_offset"] == "+05:30"
    assert pc._exif_datetime(metadata).isoformat() == "2026-11-20T04:45:00+00:00"


def test_citizen_test_additions_do_not_break_frozen_baseline_test_checksums(tmp_path):
    images, annotations, sources = make_inputs(tmp_path, "voc", count=20)
    baseline, rdd = make_baseline(tmp_path / "baseline"), rdd_root(tmp_path)
    manifest = tmp_path / "incidents.csv"
    manifest.write_text("image,incident_id\n" + "".join(
        f"photo-{index}.png,incident-{index}\n" for index in range(len(sources))
    ), encoding="utf-8")
    out, combined = tmp_path / "out" / "yolo_citizen", tmp_path / "out" / "yolo_combined"
    report = pc.build_datasets(images, annotations, "voc", rdd, baseline, manifest, None, out, combined)
    assert report["splits"]["test"] > 0
    integrity = json.loads((combined / "integrity_report.json").read_text())
    assert integrity["combined_test_preserves_baseline_files"] is True
    assert integrity["combined_test_added_files"] > 0
    baseline_checksums = pc._freeze_test_checksums(baseline)
    combined_checksums = pc._freeze_test_checksums(combined)
    assert all(combined_checksums.get(path) == digest for path, digest in baseline_checksums.items())


def test_coco_format_uses_strict_category_mapping(tmp_path):
    images, annotations, _ = make_inputs(tmp_path, "coco", count=2)
    doc = json.loads(annotations.read_text())
    doc["categories"].append({"id": 2, "name": "debris"})
    doc["annotations"].append({"id": 3, "image_id": 2, "category_id": 2, "bbox": [0, 0, 4, 4]})
    annotations.write_text(json.dumps(doc), encoding="utf-8")
    baseline = make_baseline(tmp_path / "baseline")
    rdd = rdd_root(tmp_path)
    out, combined = tmp_path / "out" / "yolo_citizen", tmp_path / "out" / "yolo_combined"
    report = pc.build_datasets(images, annotations, "coco", rdd, baseline, None, None, out, combined)
    assert report["citizen_images"] == 1
    quarantined = list(csv.DictReader((out / "quarantine.csv").open(encoding="utf-8")))
    assert quarantined[0]["image"] == "photo-1.png"
    assert "unsupported class" in quarantined[0]["reason"]


def test_yolo_txt_requires_and_applies_explicit_class_order(tmp_path):
    report, out, _, _, _, _ = run_pipeline(
        tmp_path, "yolo", yolo_classes="pothole,transverse_crack,longitudinal_crack,alligator_crack"
    )
    record = json.loads((out / "manifest.jsonl").read_text())
    label = (out / "labels" / record["split"] / f"{Path(record['image']).stem}.txt").read_text().strip()
    assert label.startswith("3 ")
    assert record["class_counts"]["pothole"] == 1
    assert report["citizen_images"] == 1
    with pytest.raises(pc.PipelineError, match="requires --yolo-classes"):
        pc._parse_yolo_class_order(None)


def test_invalid_annotation_is_quarantined_without_clamping_or_repair(tmp_path):
    images, annotations, _ = make_inputs(tmp_path, "voc")
    xml = annotations / "photo-0.xml"
    xml.write_text(xml.read_text().replace("<xmin>2</xmin>", "<xmin>-1</xmin>"), encoding="utf-8")
    baseline = make_baseline(tmp_path / "baseline")
    rdd = rdd_root(tmp_path)
    out, combined = tmp_path / "out" / "yolo_citizen", tmp_path / "out" / "yolo_combined"
    report = pc.build_datasets(images, annotations, "voc", rdd, baseline, None, None, out, combined)
    assert report["citizen_images"] == 0
    rows = list(csv.DictReader((out / "quarantine.csv").open(encoding="utf-8")))
    assert rows[0]["image"] == "photo-0.png"
    assert rows[0]["reason"] == "box is outside image bounds"
    assert not list((out / "labels").rglob("*.txt"))


def test_normalized_boundary_rounding_is_corrected_and_reported(tmp_path):
    images, annotations, _ = make_inputs(tmp_path, "yolo")
    # These boxes have right and left edges at 1.000001 and -0.000001.
    (annotations / "photo-0.txt").write_text("3 0.8000005 0.5 0.400001 0.5\n", encoding="utf-8")
    (images / "photo-1.png").write_bytes((images / "photo-0.png").read_bytes())
    # Give the second image distinct pixels so it is not deduplicated.
    write_image(images / "photo-1.png", color=(8, 90, 11))
    (annotations / "photo-1.txt").write_text("3 0.1999995 0.5 0.400001 0.5\n", encoding="utf-8")
    baseline, rdd = make_baseline(tmp_path / "baseline"), rdd_root(tmp_path)
    out, combined = tmp_path / "out" / "yolo_citizen", tmp_path / "out" / "yolo_combined"
    report = pc.build_datasets(images, annotations, "yolo", rdd, baseline, None,
                               "longitudinal_crack,transverse_crack,alligator_crack,pothole", out, combined)
    assert report["citizen_images"] == 2
    rows = list(csv.DictReader((out / "correction_report.csv").open(encoding="utf-8")))
    assert {row["image"] for row in rows} == {"photo-0.png", "photo-1.png"}
    assert all(row["source_filename"].endswith(".txt") for row in rows)
    for record in json.loads((out / "manifest.jsonl").read_text().splitlines()[0]), json.loads((out / "manifest.jsonl").read_text().splitlines()[1]):
        label_path = next((out / "labels").rglob(f"{Path(record['image']).stem}.txt"))
        _, cx, cy, bw, bh = map(float, label_path.read_text().split())
        assert 0 <= cx - bw / 2 < cx + bw / 2 <= 1
        assert 0 <= cy - bh / 2 < cy + bh / 2 <= 1


def test_boundary_tolerance_rejects_larger_excess():
    correction_rows = []
    with pytest.raises(ValueError, match="outside image bounds"):
        pc._yolo_line(3, 0.80001, 0.5, 0.40002, 0.5, correction_rows, "rounding.txt", 1)
    assert correction_rows == []


def test_mendeley_rounding_examples_match_xml_and_corrupt_files_stay_invalid():
    root = Path(__file__).resolve().parents[1] / "staging" / "mendeley_potholes_source" / \
        "An Annotated Water-Filled, and Dry Potholes Dataset for Deep Learning Applications"
    rounding_stems = ("016", "025", "056", "059", "172", "186", "194", "440", "465", "540",
                      "552", "601", "606", "608", "625")
    xml_edge_matches = 0
    for stem in rounding_stems:
        txt = root / "TXT" / f"Pothole-{stem}.txt"
        xml = root / "XML" / f"Pothole-{stem}.xml"
        assert txt.is_file() and xml.is_file()
        size = ET.parse(xml).getroot().find("size")
        width, height = int(size.findtext("width")), int(size.findtext("height"))
        corrections = []
        output = pc._read_yolo(txt, width, height, [3], corrections)
        assert output and corrections
        boxes = ET.parse(xml).getroot().findall("object/bndbox")
        xml_edge_matches += any(float(box.findtext("xmax")) == width or float(box.findtext("ymax")) == height
                                for box in boxes)
    # The staged XMLs are available for comparison; a few have dimensions or
    # boxes that do not match the six-decimal TXT serialization (see report).
    assert xml_edge_matches >= 10
    for stem in ("261", "262", "268", "271"):
        txt = root / "TXT" / f"Pothole-{stem}.txt"
        xml = root / "XML" / f"Pothole-{stem}.xml"
        assert txt.is_file() and xml.is_file()
        size = ET.parse(xml).getroot().find("size")
        with pytest.raises(ValueError, match="outside image bounds"):
            pc._read_yolo(txt, int(size.findtext("width")), int(size.findtext("height")), [3])


def test_exact_rdd_and_internal_duplicates_are_quarantined(tmp_path):
    images = tmp_path / "images"
    ann = tmp_path / "labels"
    ann.mkdir()
    write_image(images / "rdd-copy.png", color=(3, 4, 5))
    write_image(images / "kept.png", color=(90, 40, 20))
    (images / "repeat.png").parent.mkdir(parents=True, exist_ok=True)
    (images / "repeat.png").write_bytes((images / "kept.png").read_bytes())
    for name in ("rdd-copy", "kept", "repeat"):
        (ann / f"{name}.xml").write_text(
            '<annotation><size><width>32</width><height>24</height></size></annotation>', encoding="utf-8"
        )
    baseline = make_baseline(tmp_path / "baseline")
    rdd = tmp_path / "rdd"
    rdd.mkdir()
    (rdd / "duplicate.png").write_bytes((images / "rdd-copy.png").read_bytes())
    write_image(rdd / "other.png", color=(200, 11, 13))
    out, combined = tmp_path / "out" / "yolo_citizen", tmp_path / "out" / "yolo_combined"
    report = pc.build_datasets(images, ann, "voc", rdd, baseline, None, None, out, combined)
    assert report["citizen_images"] == 1
    reasons = {row["image"]: row["reason"] for row in csv.DictReader((out / "quarantine.csv").open(encoding="utf-8"))}
    assert "exact duplicate of RDD2022 image" in reasons["rdd-copy.png"]
    assert "exact duplicate of citizen image" in reasons["repeat.png"]


def test_internal_duplicate_after_invalid_first_annotation_is_still_quarantined(tmp_path):
    images, annotations, _ = make_inputs(tmp_path, "voc", count=2)
    (images / "photo-1.png").write_bytes((images / "photo-0.png").read_bytes())
    (annotations / "photo-0.xml").write_text("broken xml", encoding="utf-8")
    baseline, rdd = make_baseline(tmp_path / "baseline"), rdd_root(tmp_path)
    out, combined = tmp_path / "out" / "yolo_citizen", tmp_path / "out" / "yolo_combined"
    report = pc.build_datasets(images, annotations, "voc", rdd, baseline, None, None, out, combined)
    assert report["citizen_images"] == 0
    reasons = {row["image"]: row["reason"] for row in csv.DictReader((out / "quarantine.csv").open(encoding="utf-8"))}
    assert "malformed VOC XML" in reasons["photo-0.png"]
    assert "exact duplicate of citizen image: photo-0.png" == reasons["photo-1.png"]


def test_namespaces_are_deterministic_and_distinguish_same_basename(tmp_path, monkeypatch):
    first = pc.namespaced_filename("ward-a/road.png", "a" * 64, ".png")
    second = pc.namespaced_filename("ward-b/road.png", "a" * 64, ".png")
    assert first == pc.namespaced_filename("ward-a/road.png", "a" * 64, ".png")
    assert first != second
    assert first.endswith(".png")
    monkeypatch.setattr(pc, "_stable_id", lambda text, length=64: "c" * length)
    assert pc.namespaced_filename("a.png", "1", ".png") == pc.namespaced_filename("b.png", "2", ".png")


def test_namespace_collision_aborts_before_output_creation(tmp_path, monkeypatch):
    images, annotations, _ = make_inputs(tmp_path, "voc", count=2)
    baseline = make_baseline(tmp_path / "baseline")
    rdd = rdd_root(tmp_path)
    out, combined = tmp_path / "out" / "yolo_citizen", tmp_path / "out" / "yolo_combined"
    monkeypatch.setattr(pc, "namespaced_filename", lambda relative, digest, suffix: "citizen_collision.png")
    with pytest.raises(pc.PipelineError, match="identifier collision"):
        pc.build_datasets(images, annotations, "voc", rdd, baseline, None, None, out, combined)
    assert not out.exists() and not combined.exists()


def test_only_explicit_incident_ids_cluster_and_splits_never_leak(tmp_path):
    records = []
    for index, incident in enumerate(["a", "a", "b", "b", "c", "c", "d", "d", "e", "e", "f", "f", "g", "g", "h", "h", "i", "i", "j", "j"]):
        records.append(pc.PreparedImage(tmp_path / f"{index}.png", f"{index}.png", f"citizen_{index}.png",
                                        str(index), 10, 10, [], {}, {}, index, incident if index % 2 == 0 else incident, ""))
    # Two records with one declared incident share a cluster, but pHash equality
    # on unrelated incidents never merges them.
    records[2].incident_id = None
    records[2].phash = records[0].phash
    pc._cluster_records(records)
    assert records[0].cluster_id == records[1].cluster_id
    assert records[0].cluster_id != records[2].cluster_id
    first = pc._assign_splits(records)
    second = pc._assign_splits(records)
    assert {key: [r.filename for r in val] for key, val in first.items()} == {
        key: [r.filename for r in val] for key, val in second.items()
    }
    membership = {record.cluster_id: split for split, rows in first.items() for record in rows}
    for record in records:
        assert membership[record.cluster_id] == record.split
    assert sum(map(len, first.values())) == len(records)


def test_perceptual_similarity_is_reviewed_not_merged_or_discarded(tmp_path):
    images, annotations, _ = make_inputs(tmp_path, "voc", count=2)
    second = images / "photo-1.png"
    # A small visual perturbation yields distinct file bytes while retaining
    # near-identical low-frequency image structure.
    perturbed = Image.new("RGB", (32, 24), (50, 90, 130))
    perturbed.putpixel((0, 0), (51, 90, 130))
    perturbed.save(second)
    baseline, rdd = make_baseline(tmp_path / "baseline"), rdd_root(tmp_path)
    out, combined = tmp_path / "out" / "yolo_citizen", tmp_path / "out" / "yolo_combined"
    pc.build_datasets(images, annotations, "voc", rdd, baseline, None, None, out, combined)
    rows = list(csv.DictReader((out / "duplicate_review.csv").open(encoding="utf-8")))
    citizen_pairs = [row for row in rows if row["candidate"].startswith("citizen:")]
    assert citizen_pairs
    entries = [json.loads(line) for line in (out / "manifest.jsonl").read_text().splitlines()]
    assert len({entry["cluster_id"] for entry in entries}) == 2
    assert len(list((out / "images").rglob("*.png"))) == 2


def test_missing_required_inputs_fail_without_output_creation(tmp_path):
    images = tmp_path / "missing-images"
    annotations = tmp_path / "labels"
    annotations.mkdir()
    baseline = make_baseline(tmp_path / "baseline")
    out, combined = tmp_path / "new-data" / "yolo_citizen", tmp_path / "new-data" / "yolo_combined"
    with pytest.raises(pc.PipelineError, match="Citizen image directory not found"):
        pc.build_datasets(images, annotations, "voc", tmp_path / "missing-rdd", baseline,
                          None, None, out, combined)
    assert not out.exists() and not combined.exists()
    assert not out.parent.exists()


def test_existing_outputs_are_refused_and_baseline_stays_unchanged(tmp_path):
    images, annotations, _ = make_inputs(tmp_path, "voc")
    baseline, rdd = make_baseline(tmp_path / "baseline"), rdd_root(tmp_path)
    before = file_hashes(baseline)
    out, combined = tmp_path / "out" / "yolo_citizen", tmp_path / "out" / "yolo_combined"
    out.mkdir(parents=True)
    (out / "sentinel").write_text("preserve", encoding="utf-8")
    with pytest.raises(pc.PipelineError, match="refusing to overwrite"):
        pc.build_datasets(images, annotations, "voc", rdd, baseline, None, None, out, combined)
    assert (out / "sentinel").read_text() == "preserve"
    assert file_hashes(baseline) == before
    assert not combined.exists()


def test_output_paths_inside_source_or_frozen_dataset_are_refused(tmp_path):
    images, annotations, _ = make_inputs(tmp_path, "voc")
    baseline, rdd = make_baseline(tmp_path / "baseline"), rdd_root(tmp_path)
    with pytest.raises(pc.PipelineError, match="inside any source or frozen dataset"):
        pc.build_datasets(images, annotations, "voc", rdd, baseline, None, None,
                          images / "yolo_citizen", tmp_path / "combined")
    with pytest.raises(pc.PipelineError, match="inside any source or frozen dataset"):
        pc.build_datasets(images, annotations, "voc", rdd, baseline, None, None,
                          tmp_path / "new-citizen", baseline / "combined")


def test_evaluator_runs_two_independent_validation_passes_and_reports_per_class(tmp_path):
    baseline = make_baseline(tmp_path / "rdd-yolo")
    citizen = make_baseline(tmp_path / "citizen-yolo")
    checkpoint = tmp_path / "best.pt"
    checkpoint.write_bytes(b"synthetic checkpoint placeholder")
    output = tmp_path / "metrics.json"

    class Box:
        ap_class_index = [0, 2]
        p, r, ap50 = [0.8, 0.6], [0.7, 0.5], [0.75, 0.55]
        ap = [0.6, 0.4]
        mp, mr, map50, map = 0.7, 0.6, 0.65, 0.5

    class Model:
        names = list(pc.CLASSES)
        def __init__(self): self.calls = []
        def val(self, **kwargs):
            self.calls.append(kwargs)
            return type("Metrics", (), {"box": Box()})()

    model = Model()
    report = evaluate_dual(checkpoint, baseline / "data.yaml", citizen / "data.yaml", output,
                           yolo_factory=lambda path: model)
    assert len(model.calls) == 2
    assert [call["data"] for call in model.calls] == [str((baseline / "data.yaml").resolve()), str((citizen / "data.yaml").resolve())]
    assert all(call["split"] == "test" for call in model.calls)
    assert all("train" not in call and call["plots"] is True for call in model.calls)
    assert all(call["save"] is False for call in model.calls)
    assert report["datasets"]["rdd2022"]["global"]["AP50"] == 0.65
    assert report["datasets"]["citizen"]["per_class"]["transverse_crack"]["AP50"] is None
    assert json.loads(output.read_text())["evaluation_mode"].endswith("no training")
    with pytest.raises(pc.PipelineError, match="refusing to overwrite"):
        evaluate_dual(checkpoint, baseline / "data.yaml", citizen / "data.yaml", output,
                      yolo_factory=lambda path: model)


def test_evaluator_rejects_missing_test_label_pair_and_nulls_nonfinite_metrics(tmp_path):
    dataset = make_baseline(tmp_path / "dataset")
    (dataset / "labels" / "test" / "rdd-test.txt").unlink()
    with pytest.raises(pc.PipelineError, match="not paired"):
        validate_test_split(dataset / "data.yaml")
    class Box:
        ap_class_index = [0]
        p, r, ap50, ap = [float("nan")], [0.0], [float("nan")], [float("nan")]
        mp, mr, map50, map = float("nan"), 0.0, float("nan"), float("nan")
    metrics = _metrics_report(type("Metrics", (), {"box": Box()})(), list(pc.CLASSES))
    assert metrics["global"]["AP50"] is None
    assert metrics["per_class"]["longitudinal_crack"]["precision"] is None
    assert metrics["per_class"]["transverse_crack"]["AP50"] is None


def test_evaluator_rejects_class_order_mismatch(tmp_path):
    baseline = make_baseline(tmp_path / "rdd-yolo")
    citizen = make_baseline(tmp_path / "citizen-yolo")
    yaml = citizen / "data.yaml"
    yaml.write_text(yaml.read_text().replace("0: longitudinal_crack", "0: pothole"), encoding="utf-8")
    checkpoint = tmp_path / "best.pt"
    checkpoint.touch()
    with pytest.raises(pc.PipelineError, match="class order"):
        evaluate_dual(checkpoint, baseline / "data.yaml", yaml, tmp_path / "report.json",
                      yolo_factory=lambda path: pytest.fail("must reject before loading checkpoint"))


def test_evaluator_rejects_checkpoint_with_incompatible_class_names(tmp_path):
    baseline = make_baseline(tmp_path / "rdd-yolo")
    citizen = make_baseline(tmp_path / "citizen-yolo")
    checkpoint = tmp_path / "best.pt"
    checkpoint.touch()
    class IncompatibleModel:
        names = {0: "pothole", 1: "transverse_crack", 2: "alligator_crack", 3: "longitudinal_crack"}
    output = tmp_path / "report.json"
    with pytest.raises(pc.PipelineError, match="Checkpoint class names/order"):
        evaluate_dual(checkpoint, baseline / "data.yaml", citizen / "data.yaml", output,
                      yolo_factory=lambda path: IncompatibleModel())
    assert not output.exists()
