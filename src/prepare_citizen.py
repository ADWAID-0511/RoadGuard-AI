"""Prepare a citizen-photo dataset without modifying the frozen RDD dataset.

No data are downloaded. Every format and source directory is explicit. An
image is either accepted in full or written to the quarantine report. Only
normalized edge excess within NORMALIZED_COORDINATE_TOLERANCE is corrected,
and each such correction is recorded in correction_report.csv.

Example:
  python -m src.prepare_citizen --images citizen/images --annotations citizen/labels \
      --format voc --rdd-root data/raw/India --baseline-yolo data/yolo
  python -m src.prepare_citizen --images citizen/images --annotations citizen/coco.json \
      --format coco --rdd-root data/raw/India --baseline-yolo data/yolo
  python -m src.prepare_citizen --images citizen/images --annotations citizen/labels \
      --format yolo --yolo-classes longitudinal_crack,transverse_crack,alligator_crack,pothole \
      --rdd-root data/raw/India --baseline-yolo data/yolo
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from PIL import ExifTags, Image

ROOT = Path(__file__).resolve().parent.parent
DATA_ROOT = ROOT / "data"
DEFAULT_RDD_ROOT = DATA_ROOT / "raw" / "India"
DEFAULT_BASELINE = DATA_ROOT / "yolo"
OUT_CITIZEN = DATA_ROOT / "yolo_citizen"
OUT_COMBINED = DATA_ROOT / "yolo_combined"

CLASSES = ("longitudinal_crack", "transverse_crack", "alligator_crack", "pothole")
RDD_CODES = ("D00", "D10", "D20", "D40")
CLASS_TO_ID = {name: i for i, name in enumerate(CLASSES)}
CODE_TO_ID = {code.casefold(): i for i, code in enumerate(RDD_CODES)}
LABEL_TO_ID = {**CLASS_TO_ID, **CODE_TO_ID}
SPLIT_TARGETS = {"train": 0.70, "val": 0.15, "test": 0.15}
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
MAX_IMAGE_BYTES = 50 * 1024 * 1024
MAX_IMAGE_PIXELS = 40_000_000
PHASH_REVIEW_DISTANCE = 8
# Normalized edge coordinates may exceed the image by this amount only when
# correcting serialization rounding at an image boundary.
NORMALIZED_COORDINATE_TOLERANCE = 1e-5


class PipelineError(RuntimeError):
    """Safe, actionable input or output error for the CLI."""


@dataclass
class PreparedImage:
    source: Path
    relative_path: str
    filename: str
    sha256: str
    width: int
    height: int
    labels: list[str]
    counts: dict[str, int]
    exif: dict[str, Any]
    phash: int
    incident_id: str | None
    cluster_id: str
    split: str = ""


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _normalize_relative(path: Path) -> str:
    return path.as_posix().replace("\\", "/").lstrip("./")


def _stable_id(text: str, length: int = 64) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:length]


def namespaced_filename(relative_path: str, digest: str, suffix: str) -> str:
    """Derive a path-and-content namespace, independent of the source basename."""
    normalized = _normalize_relative(Path(relative_path)).casefold()
    # 128-bit visible ID keeps paths usable on Windows; collisions are checked
    # explicitly during ingestion and abort the whole build.
    return f"citizen_{_stable_id(normalized + chr(0) + digest, 32)}{suffix.lower()}"


def _class_id(label: Any) -> int:
    if not isinstance(label, str) or not label.strip():
        raise ValueError("missing class label")
    key = label.strip().casefold()
    try:
        return LABEL_TO_ID[key]
    except KeyError as exc:
        raise ValueError(f"unsupported class label: {label!r}") from exc


def _finite_number(value: Any, field: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{field} is not numeric")
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} is not numeric") from exc
    if not math.isfinite(result):
        raise ValueError(f"{field} is not finite")
    return result


def _yolo_line(class_id: int, cx: float, cy: float, width: float, height: float,
               corrections: list[dict[str, str]] | None = None, source_filename: str = "",
               annotation_index: int = 0) -> str:
    values = (cx, cy, width, height)
    if any(not math.isfinite(v) for v in values):
        raise ValueError("box contains a non-finite coordinate")
    if width <= 0 or height <= 0:
        raise ValueError("box has zero or negative area")
    x1, y1, x2, y2 = cx - width / 2, cy - height / 2, cx + width / 2, cy + height / 2
    original = (x1, y1, x2, y2)
    if any(value < -NORMALIZED_COORDINATE_TOLERANCE or value > 1 + NORMALIZED_COORDINATE_TOLERANCE
           for value in original):
        raise ValueError("box is outside image bounds")
    corrected = tuple(0.0 if value < 0 else 1.0 if value > 1 else value for value in original)
    x1, y1, x2, y2 = corrected
    if x1 >= x2 or y1 >= y2:
        raise ValueError("box is degenerate or outside image bounds")
    if corrected != original and corrections is not None:
        corrections.append({
            "source_filename": source_filename,
            "annotation_index": str(annotation_index),
            "original_normalized_xyxy": ",".join(f"{value:.12g}" for value in original),
            "corrected_normalized_xyxy": ",".join(f"{value:.12g}" for value in corrected),
        })
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    width, height = x2 - x1, y2 - y1
    line = f"{class_id} {cx:.10f} {cy:.10f} {width:.10f} {height:.10f}"
    _, out_cx, out_cy, out_width, out_height = line.split()
    round_trip = tuple(float(value) for value in (out_cx, out_cy, out_width, out_height))
    if (round_trip[2] <= 0 or round_trip[3] <= 0
            or round_trip[0] - round_trip[2] / 2 < 0
            or round_trip[1] - round_trip[3] / 2 < 0
            or round_trip[0] + round_trip[2] / 2 > 1
            or round_trip[1] + round_trip[3] / 2 > 1):
        raise ValueError("box cannot be represented without violating normalized bounds")
    return line


def _xyxy_line(class_id: int, box: Iterable[Any], image_width: int, image_height: int,
               corrections: list[dict[str, str]] | None = None, source_filename: str = "",
               annotation_index: int = 0) -> str:
    if image_width <= 0 or image_height <= 0:
        raise ValueError("image dimensions must be positive")
    values = list(box)
    if len(values) != 4:
        raise ValueError("box must contain four coordinates")
    x1, y1, x2, y2 = (_finite_number(v, "box coordinate") for v in values)
    if not (x1 < x2 and y1 < y2):
        raise ValueError("box is degenerate or outside image bounds")
    return _yolo_line(class_id, (x1 + x2) / (2 * image_width), (y1 + y2) / (2 * image_height),
                      (x2 - x1) / image_width, (y2 - y1) / image_height,
                      corrections, source_filename, annotation_index)


def _read_voc(xml_path: Path, width: int, height: int,
              corrections: list[dict[str, str]] | None = None) -> list[str]:
    try:
        root = ET.parse(xml_path).getroot()
    except (ET.ParseError, OSError) as exc:
        raise ValueError(f"malformed VOC XML: {exc.__class__.__name__}") from exc
    size = root.find("size")
    try:
        xml_width = int(size.findtext("width")) if size is not None else 0
        xml_height = int(size.findtext("height")) if size is not None else 0
    except (TypeError, ValueError) as exc:
        raise ValueError("VOC XML is missing valid image dimensions") from exc
    if (xml_width, xml_height) != (width, height):
        raise ValueError(f"VOC dimensions {xml_width}x{xml_height} do not match image {width}x{height}")
    lines: list[str] = []
    for index, obj in enumerate(root.findall("object"), 1):
        class_id = _class_id(obj.findtext("name"))
        box = obj.find("bndbox")
        if box is None:
            raise ValueError(f"VOC object {index} is missing bndbox")
        lines.append(_xyxy_line(class_id, [box.findtext(k) for k in ("xmin", "ymin", "xmax", "ymax")],
                                width, height, corrections, xml_path.name, index))
    return lines


def _read_coco(annotation_json: Path) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
    try:
        document = json.loads(annotation_json.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PipelineError(f"Cannot read COCO JSON ({exc.__class__.__name__}).") from exc
    if not isinstance(document, dict) or not isinstance(document.get("images"), list) or not isinstance(document.get("annotations"), list):
        raise PipelineError("COCO JSON must contain images and annotations arrays.")
    categories = document.get("categories")
    if not isinstance(categories, list):
        raise PipelineError("COCO JSON must contain a categories array.")
    category_ids: dict[Any, int] = {}
    for category in categories:
        if not isinstance(category, dict) or "id" not in category:
            raise PipelineError("COCO category entries must include an id and name.")
        if not isinstance(category["id"], (int, str)) or isinstance(category["id"], bool):
            raise PipelineError("COCO category IDs must be strings or integers.")
        if category["id"] in category_ids:
            raise PipelineError("COCO category IDs must be unique.")
        try:
            category_ids[category["id"]] = _class_id(category.get("name"))
        except ValueError:
            # Unknown categories are rejected per image so they are included
            # in quarantine.csv rather than silently ignored.
            category_ids[category["id"]] = None
    images: dict[str, Any] = {}
    for image in document["images"]:
        if not isinstance(image, dict) or "id" not in image or not isinstance(image.get("file_name"), str):
            raise PipelineError("COCO image entries must include id and file_name.")
        if not isinstance(image["id"], (int, str)) or isinstance(image["id"], bool):
            raise PipelineError("COCO image IDs must be strings or integers.")
        if image["id"] in images:
            raise PipelineError("COCO image IDs must be unique.")
        images[image["id"]] = image
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for annotation in document["annotations"]:
        image_id = annotation.get("image_id") if isinstance(annotation, dict) else None
        if (not isinstance(image_id, (int, str)) or isinstance(image_id, bool)
                or image_id not in images):
            raise PipelineError("COCO annotation references an unknown image_id.")
        grouped[str(annotation["image_id"])].append(annotation)
    return {key: value for key, value in grouped.items()}, {"images": images, "category_ids": category_ids}


def _read_coco_image_annotations(image: dict[str, Any], annotations: list[dict[str, Any]],
                                 category_ids: dict[Any, int], width: int, height: int,
                                 corrections: list[dict[str, str]] | None = None,
                                 source_filename: str = "") -> list[str]:
    try:
        declared_w, declared_h = int(image["width"]), int(image["height"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("COCO image is missing valid dimensions") from exc
    if (declared_w, declared_h) != (width, height):
        raise ValueError(f"COCO dimensions {declared_w}x{declared_h} do not match image {width}x{height}")
    lines = []
    for index, annotation in enumerate(annotations, 1):
        category = annotation.get("category_id")
        if (not isinstance(category, (int, str)) or isinstance(category, bool)
                or category not in category_ids or category_ids[category] is None):
            raise ValueError(f"COCO annotation {index} has an unknown category_id or unsupported class label")
        bbox = annotation.get("bbox")
        if not isinstance(bbox, list) or len(bbox) != 4:
            raise ValueError(f"COCO annotation {index} bbox must be [x,y,width,height]")
        x, y, w, h = (_finite_number(v, "COCO bbox value") for v in bbox)
        lines.append(_xyxy_line(category_ids[category], (x, y, x + w, y + h), width, height,
                                corrections, source_filename, index))
    return lines


def _parse_yolo_class_order(value: str | None) -> list[int]:
    if not value:
        raise PipelineError("YOLO TXT input requires --yolo-classes with the four class names in file ID order.")
    names = [part.strip() for part in value.split(",")]
    try:
        mapped = [_class_id(name) for name in names]
    except ValueError as exc:
        raise PipelineError(f"Invalid --yolo-classes mapping: {exc}") from exc
    if len(mapped) != 4 or set(mapped) != set(range(4)):
        raise PipelineError("--yolo-classes must map each of the four taxonomy classes exactly once.")
    return mapped


def _read_yolo(txt_path: Path, width: int, height: int, id_to_class: list[int],
               corrections: list[dict[str, str]] | None = None) -> list[str]:
    try:
        lines = txt_path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise ValueError("YOLO TXT file cannot be read") from exc
    output = []
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) != 5:
            raise ValueError(f"YOLO row {number} must have exactly five values")
        try:
            raw_class = int(parts[0])
        except ValueError as exc:
            raise ValueError(f"YOLO row {number} class ID must be an integer") from exc
        if raw_class < 0 or raw_class >= len(id_to_class):
            raise ValueError(f"YOLO row {number} class ID is outside the supplied class map")
        cx, cy, bw, bh = (_finite_number(v, f"YOLO row {number} coordinate") for v in parts[1:])
        output.append(_yolo_line(id_to_class[raw_class], cx, cy, bw, bh,
                                 corrections, txt_path.name, number))
    return output


def _rational(value: Any) -> float:
    return float(value[0]) / float(value[1]) if isinstance(value, tuple) else float(value)


def _gps_coordinates(exif: Any) -> tuple[float, float] | None:
    try:
        gps = exif.get_ifd(ExifTags.IFD.GPSInfo)
        tags = {ExifTags.GPSTAGS.get(k, k): v for k, v in gps.items()}
        lat, lon = tags["GPSLatitude"], tags["GPSLongitude"]
        latitude = sum(_rational(v) / (60 ** i) for i, v in enumerate(lat))
        longitude = sum(_rational(v) / (60 ** i) for i, v in enumerate(lon))
        if tags.get("GPSLatitudeRef") == "S": latitude = -latitude
        if tags.get("GPSLongitudeRef") == "W": longitude = -longitude
        if math.isfinite(latitude) and math.isfinite(longitude) and -90 <= latitude <= 90 and -180 <= longitude <= 180:
            return round(latitude, 7), round(longitude, 7)
    except (AttributeError, KeyError, TypeError, ValueError, ZeroDivisionError):
        pass
    return None


def _image_info(path: Path) -> tuple[int, int, str, dict[str, Any]]:
    if path.stat().st_size > MAX_IMAGE_BYTES:
        raise ValueError(f"image exceeds {MAX_IMAGE_BYTES} byte safety limit")
    try:
        with Image.open(path) as image:
            fmt = (image.format or "").upper()
            if fmt not in {"JPEG", "PNG", "WEBP", "BMP"}:
                raise ValueError(f"unsupported image content format: {fmt or 'unknown'}")
            width, height = image.size
            if width <= 0 or height <= 0 or width * height > MAX_IMAGE_PIXELS:
                raise ValueError(f"image dimensions exceed {MAX_IMAGE_PIXELS} pixel safety limit")
            image.verify()
        with Image.open(path) as decoded:
            exif_raw = decoded.getexif()
            exif: dict[str, Any] = {}
            date_value = exif_raw.get(ExifTags.Base.DateTimeOriginal) or exif_raw.get(ExifTags.Base.DateTime)
            if date_value:
                exif["captured_at"] = str(date_value)
            offset = exif_raw.get(ExifTags.Base.OffsetTimeOriginal)
            if offset:
                exif["capture_offset"] = str(offset)
            gps = _gps_coordinates(exif_raw)
            if gps:
                exif["gps"] = {"latitude": gps[0], "longitude": gps[1]}
            decoded.load()
        suffix = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp", "BMP": ".bmp"}[fmt]
        return width, height, suffix, exif
    except (OSError, ValueError) as exc:
        if isinstance(exc, ValueError):
            raise
        raise ValueError("image file is malformed or cannot be decoded") from exc


def perceptual_hash(path: Path) -> int:
    """Return a deterministic 64-bit low-frequency DCT image hash."""
    try:
        import cv2
        import numpy as np
    except ImportError as exc:  # pragma: no cover - project requirements include OpenCV/numpy
        raise PipelineError("Perceptual duplicate review requires the existing OpenCV and NumPy dependencies.") from exc
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise ValueError("image file is malformed or cannot be decoded")
    resized = cv2.resize(image, (32, 32), interpolation=cv2.INTER_AREA).astype("float32")
    dct = cv2.dct(resized)[:8, :8]
    coefficients = dct.flatten()
    median = float(np.median(coefficients[1:]))
    bits = 0
    for value in coefficients:
        bits = (bits << 1) | int(value > median)
    return bits


def hamming_distance(left: int, right: int) -> int:
    return (left ^ right).bit_count()


class BKTree:
    """Small dependency-free metric index for 64-bit perceptual hashes."""

    def __init__(self) -> None:
        self.root: tuple[int, Any, dict[int, Any]] | None = None

    def add(self, value: int, payload: Any) -> None:
        if self.root is None:
            self.root = (value, [payload], {})
            return
        node = self.root
        while True:
            distance = hamming_distance(value, node[0])
            if distance == 0:
                node[1].append(payload)
                return
            child = node[2].get(distance)
            if child is None:
                node[2][distance] = (value, [payload], {})
                return
            node = child

    def search(self, value: int, radius: int) -> list[tuple[int, Any]]:
        if self.root is None:
            return []
        matches = []
        pending = [self.root]
        while pending:
            node = pending.pop()
            distance = hamming_distance(value, node[0])
            if distance <= radius:
                matches.extend((distance, payload) for payload in node[1])
            pending.extend(child for edge, child in node[2].items() if distance - radius <= edge <= distance + radius)
        return sorted(matches, key=lambda item: (item[0], str(item[1])))


def _read_manifest(path: Path | None) -> dict[str, str]:
    if path is None:
        return {}
    result = {}
    try:
        with path.open("r", newline="", encoding="utf-8-sig") as stream:
            reader = csv.DictReader(stream)
            if not {"image", "incident_id"}.issubset(reader.fieldnames or []):
                raise PipelineError("Manifest CSV must have image and incident_id columns.")
            for row in reader:
                image_value = row.get("image")
                incident_value = row.get("incident_id")
                if image_value is None or incident_value is None:
                    raise PipelineError("Manifest rows must include image and incident_id values.")
                key = _normalize_relative(Path(image_value.strip()))
                if not key or key in result:
                    raise PipelineError("Manifest image paths must be non-empty and unique.")
                result[key] = incident_value.strip()
    except OSError as exc:
        raise PipelineError("Manifest CSV could not be read.") from exc
    return result


def _read_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for record in records:
            stream.write(json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n")


def _write_csv(path: Path, fieldnames: list[str], records: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(records)


def _source_images(root: Path) -> list[Path]:
    return sorted((p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES),
                  key=lambda p: (_normalize_relative(p.relative_to(root)).casefold(),
                                 _normalize_relative(p.relative_to(root))))


def _freeze_test_checksums(dataset: Path) -> dict[str, str]:
    image_dir, label_dir = dataset / "images" / "test", dataset / "labels" / "test"
    if not image_dir.is_dir() or not label_dir.is_dir():
        raise PipelineError(f"Frozen baseline must include {image_dir} and {label_dir}.")
    files = sorted([*image_dir.rglob("*") , *label_dir.rglob("*")], key=lambda p: p.relative_to(dataset).as_posix())
    checksums = {_normalize_relative(p.relative_to(dataset)): _sha256_file(p) for p in files if p.is_file()}
    image_stems = {Path(k.removeprefix("images/test/")).with_suffix("").as_posix()
                   for k in checksums if k.startswith("images/test/")}
    label_stems = {Path(k.removeprefix("labels/test/")).with_suffix("").as_posix()
                   for k in checksums if k.startswith("labels/test/")}
    if not image_stems or image_stems != label_stems:
        raise PipelineError("Frozen baseline test split must have paired image and label files.")
    return checksums


def _dataset_names(yaml_path: Path) -> dict[int, str]:
    try:
        import yaml
        data = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    except (OSError, ImportError, ValueError) as exc:
        raise PipelineError("Frozen baseline data.yaml could not be read.") from exc
    names = data.get("names") if isinstance(data, dict) else None
    if isinstance(names, list):
        mapping = {i: name for i, name in enumerate(names)}
    elif isinstance(names, dict):
        try:
            mapping = {int(k): v for k, v in names.items()}
        except (TypeError, ValueError) as exc:
            raise PipelineError("Baseline class IDs must be integers.") from exc
    else:
        raise PipelineError("Baseline data.yaml must define class names as an ordered list or ID mapping.")
    if mapping != dict(enumerate(CLASSES)):
        raise PipelineError("Frozen baseline class names/order do not match the four-class citizen taxonomy.")
    return mapping


def _validate_baseline(dataset: Path) -> dict[str, str]:
    if not dataset.is_dir():
        raise PipelineError(f"Frozen RDD YOLO dataset not found: {dataset}")
    _dataset_names(dataset / "data.yaml")
    checksums = _freeze_test_checksums(dataset)
    for split in SPLIT_TARGETS:
        if not (dataset / "images" / split).is_dir() or not (dataset / "labels" / split).is_dir():
            raise PipelineError(f"Frozen baseline is missing the {split} image/label folders.")
    return checksums


def _test_checksums_from_dataset(dataset: Path) -> dict[str, str]:
    return _freeze_test_checksums(dataset)


def _rdd_hash_index(root: Path) -> tuple[dict[str, str], list[Path]]:
    if not root.is_dir():
        raise PipelineError(f"Complete RDD2022 reference image root not found: {root}")
    files = _source_images(root)
    if not files:
        raise PipelineError(f"No supported RDD2022 images were found under: {root}")
    hashes = {_sha256_file(path): path for path in files}
    return hashes, files


def _annotation_map(fmt: str, coco_json: Path | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    if fmt == "coco":
        if coco_json is None or not coco_json.is_file():
            raise PipelineError("COCO format requires an existing --annotations JSON file.")
        grouped, coco = _read_coco(coco_json)
        return grouped, coco
    return {}, {}


def _assign_splits(records: list[PreparedImage]) -> dict[str, list[PreparedImage]]:
    clusters: dict[str, list[PreparedImage]] = defaultdict(list)
    for record in records:
        clusters[record.cluster_id].append(record)
    ordered = sorted(clusters.items(), key=lambda pair: (-len(pair[1]), _stable_id(pair[0])))
    assigned: dict[str, list[PreparedImage]] = {split: [] for split in SPLIT_TARGETS}
    counts = Counter()
    total = len(records)
    for cluster_id, members in ordered:
        split = max(SPLIT_TARGETS, key=lambda name: ((SPLIT_TARGETS[name] * total - counts[name]) / SPLIT_TARGETS[name],
                                                    -list(SPLIT_TARGETS).index(name)))
        for record in members:
            record.split = split
            assigned[split].append(record)
        counts[split] += len(members)
    for values in assigned.values():
        values.sort(key=lambda item: item.filename)
    return assigned


def _datetime_parse(value: Any) -> datetime | None:
    if not value:
        return None
    text = str(value).strip()
    for fmt in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d %H:%M:%S"):
        try:
            parsed = datetime.strptime(text, fmt)
            return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
        except ValueError:
            continue
    return None


def _exif_datetime(exif: dict[str, Any]) -> datetime | None:
    value = exif.get("captured_at")
    offset = exif.get("capture_offset")
    if value and offset:
        try:
            return datetime.strptime(f"{value} {offset}", "%Y:%m:%d %H:%M:%S %z").astimezone(timezone.utc)
        except ValueError:
            pass
    return _datetime_parse(value)


def _haversine_meters(a: dict[str, Any], b: dict[str, Any]) -> float | None:
    if "gps" not in a or "gps" not in b:
        return None
    lat1, lon1 = a["gps"]["latitude"], a["gps"]["longitude"]
    lat2, lon2 = b["gps"]["latitude"], b["gps"]["longitude"]
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi, dlambda = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    hav = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 6_371_000 * 2 * math.asin(math.sqrt(min(1, hav)))


def _review_candidates(records: list[PreparedImage], rdd_files: list[Path], rdd_root: Path,
                       previous_citizen: BKTree) -> list[dict[str, Any]]:
    # One BK tree covers the complete caller-supplied RDD image root. Hashes are
    # computed once per source image and candidate matches never auto-merge.
    rdd_tree = BKTree()
    rdd_metadata: list[tuple[str, dict[str, Any]]] = []
    for path in rdd_files:
        try:
            value = perceptual_hash(path)
        except (ValueError, OSError):
            value = None
        relative = _normalize_relative(path.relative_to(rdd_root))
        if value is not None:
            rdd_tree.add(value, relative)
        try:
            _, _, _, exif = _image_info(path)
            if "gps" in exif and _exif_datetime(exif):
                rdd_metadata.append((relative, exif))
        except (ValueError, OSError):
            continue
    review: list[dict[str, Any]] = []
    for record in records:
        comparisons = [(distance, f"RDD2022:{candidate}") for distance, candidate in rdd_tree.search(record.phash, PHASH_REVIEW_DISTANCE)]
        comparisons.extend((distance, f"citizen:{candidate}") for distance, candidate in previous_citizen.search(record.phash, PHASH_REVIEW_DISTANCE))
        citizen_time = _exif_datetime(record.exif)
        if citizen_time and "gps" in record.exif:
            for candidate, candidate_exif in rdd_metadata:
                candidate_time = _exif_datetime(candidate_exif)
                distance_m = _haversine_meters(record.exif, candidate_exif)
                if (candidate_time and distance_m is not None
                        and abs((citizen_time - candidate_time).total_seconds()) <= 3600 and distance_m <= 100):
                    comparisons.append((0, f"RDD2022-metadata:{candidate}"))
        for candidate_record in records:
            if candidate_record.filename <= record.filename:
                continue
            candidate_time = _exif_datetime(candidate_record.exif)
            distance_m = _haversine_meters(record.exif, candidate_record.exif)
            if (citizen_time and candidate_time and distance_m is not None
                    and abs((citizen_time - candidate_time).total_seconds()) <= 3600 and distance_m <= 100):
                comparisons.append((0, f"citizen-metadata:{candidate_record.relative_path}"))
        for distance, candidate in sorted(comparisons, key=lambda item: (item[0], item[1]))[:5]:
            review.append({
                "image": record.relative_path,
                "candidate": candidate,
                "phash_hamming_distance": distance,
                "metadata_proximity": "review_only",
                "note": "Visual similarity is not proof of a shared incident; no automatic merge or discard.",
            })
    return review


def _cluster_records(records: list[PreparedImage]) -> None:
    for record in records:
        record.cluster_id = ("incident:" + _stable_id(record.incident_id)) if record.incident_id else "image:" + record.filename


def _prepare_records(images_root: Path, annotations: Path, fmt: str, rdd_hashes: dict[str, Path],
                     yolo_classes: str | None, manifest: dict[str, str]) -> tuple[list[PreparedImage], list[dict[str, str]], list[dict[str, Any]]]:
    images = _source_images(images_root)
    if not images:
        raise PipelineError(f"No supported citizen images were found under: {images_root}")
    by_basename: dict[str, list[Path]] = defaultdict(list)
    for path in images:
        by_basename[path.stem.casefold()].append(path)

    voc_by_relative_stem: dict[str, list[Path]] = defaultdict(list)
    voc_by_basename: dict[str, list[Path]] = defaultdict(list)
    yolo_by_relative_stem: dict[str, list[Path]] = defaultdict(list)
    yolo_by_basename: dict[str, list[Path]] = defaultdict(list)
    if fmt == "voc":
        for candidate in annotations.rglob("*.xml"):
            voc_by_relative_stem[_normalize_relative(candidate.relative_to(annotations).with_suffix("")).casefold()].append(candidate)
            voc_by_basename[candidate.stem.casefold()].append(candidate)
    elif fmt == "yolo":
        for candidate in annotations.rglob("*.txt"):
            yolo_by_relative_stem[_normalize_relative(candidate.relative_to(annotations).with_suffix("")).casefold()].append(candidate)
            yolo_by_basename[candidate.stem.casefold()].append(candidate)

    coco_grouped: dict[str, Any] = {}
    coco_meta: dict[str, Any] = {}
    if fmt == "coco":
        coco_grouped, coco_meta = _annotation_map(fmt, annotations)
    elif not annotations.is_dir():
        raise PipelineError(f"Annotation directory not found: {annotations}")

    yolo_order = _parse_yolo_class_order(yolo_classes) if fmt == "yolo" else None
    quarantine: list[dict[str, str]] = []
    corrections: list[dict[str, Any]] = []
    records: list[PreparedImage] = []
    seen_output_names: set[str] = set()
    seen_source_hash: dict[str, str] = {}
    for path in images:
        relative = _normalize_relative(path.relative_to(images_root))
        try:
            image_corrections: list[dict[str, str]] = []
            width, height, suffix, exif = _image_info(path)
            digest = _sha256_file(path)
            if digest in rdd_hashes:
                raise ValueError(f"exact duplicate of RDD2022 image: {_normalize_relative(rdd_hashes[digest])}")
            if digest in seen_source_hash:
                raise ValueError(f"exact duplicate of citizen image: {seen_source_hash[digest]}")
            # The first decodable path is the deterministic duplicate reference
            # even if its annotation later fails validation.
            seen_source_hash[digest] = relative
            lines: list[str]
            if fmt == "voc":
                rel_stem = _normalize_relative(path.relative_to(images_root).with_suffix("")).casefold()
                candidates = voc_by_relative_stem.get(rel_stem, [])
                if not candidates:
                    candidates = voc_by_basename.get(path.stem.casefold(), [])
                xml_path = candidates[0] if len(candidates) == 1 else None
                if xml_path is None:
                    raise ValueError("missing or ambiguous VOC XML annotation")
                lines = _read_voc(xml_path, width, height, image_corrections)
            elif fmt == "yolo":
                rel_stem = _normalize_relative(path.relative_to(images_root).with_suffix("")).casefold()
                candidates = yolo_by_relative_stem.get(rel_stem, [])
                if not candidates:
                    candidates = yolo_by_basename.get(path.stem.casefold(), [])
                txt_path = candidates[0] if len(candidates) == 1 else None
                if txt_path is None:
                    raise ValueError("missing or ambiguous YOLO TXT annotation")
                lines = _read_yolo(txt_path, width, height, yolo_order or [], image_corrections)
            else:
                relative = _normalize_relative(path.relative_to(images_root)).casefold()
                matches = [entry for entry in coco_meta["images"].values()
                           if _normalize_relative(Path(str(entry["file_name"]))).casefold() == relative]
                if not matches:
                    matches = [entry for entry in coco_meta["images"].values()
                               if Path(str(entry["file_name"])).name.casefold() == path.name.casefold()]
                image_entry = matches[0] if len(matches) == 1 else None
                if image_entry is None:
                    raise ValueError("COCO JSON has no image entry matching this image basename")
                image_id = str(image_entry["id"])
                lines = _read_coco_image_annotations(image_entry, coco_grouped.get(image_id, []),
                                                     coco_meta["category_ids"], width, height,
                                                     image_corrections, path.name)

            filename = namespaced_filename(relative, digest, suffix)
            if filename in seen_output_names:
                raise PipelineError("Namespaced image identifier collision detected; refusing output creation.")
            incident_id = manifest.get(relative, "") or None
            counts = Counter(int(line.split()[0]) for line in lines)
            record = PreparedImage(path, relative, filename, digest, width, height, lines,
                                   {CLASSES[i]: counts[i] for i in range(4)}, exif, perceptual_hash(path), incident_id,
                                   "")
            records.append(record)
            corrections.extend({"image": relative, **correction} for correction in image_corrections)
            seen_output_names.add(filename)
        except (OSError, ValueError, ET.ParseError) as exc:
            quarantine.append({"image": relative, "reason": str(exc)})
    _cluster_records(records)
    return records, quarantine, corrections


def _validate_manifest_references(manifest: dict[str, str], images_root: Path) -> None:
    actual = {_normalize_relative(p.relative_to(images_root)) for p in _source_images(images_root)}
    missing = sorted(set(manifest) - actual)
    if missing:
        raise PipelineError(f"Manifest references {len(missing)} image path(s) not present in --images.")


def _path_is_within(path: Path, directory: Path) -> bool:
    try:
        path.relative_to(directory)
        return True
    except ValueError:
        return False


def _write_yolo_yaml(root: Path) -> None:
    root = root.resolve()
    body = f"path: {root.as_posix()}\ntrain: images/train\nval: images/val\ntest: images/test\nnames:\n"
    body += "".join(f"  {index}: {name}\n" for index, name in enumerate(CLASSES))
    (root / "data.yaml").write_text(body, encoding="utf-8", newline="\n")


def _copy_baseline(baseline: Path, target: Path) -> None:
    shutil.copytree(baseline, target)
    _write_yolo_yaml(target)


def _make_dirs(root: Path) -> None:
    for split in SPLIT_TARGETS:
        (root / "images" / split).mkdir(parents=True)
        (root / "labels" / split).mkdir(parents=True)


def build_datasets(images: Path, annotations: Path, fmt: str, rdd_root: Path,
                   baseline_yolo: Path = DEFAULT_BASELINE, manifest_path: Path | None = None,
                   yolo_classes: str | None = None, output_citizen: Path = OUT_CITIZEN,
                   output_combined: Path = OUT_COMBINED) -> dict[str, Any]:
    """Validate inputs, then stage both fresh datasets without overwriting any source."""
    images, annotations = images.resolve(), annotations.resolve()
    rdd_root, baseline_yolo = rdd_root.resolve(), baseline_yolo.resolve()
    output_citizen, output_combined = output_citizen.resolve(), output_combined.resolve()
    if fmt not in {"voc", "coco", "yolo"}:
        raise PipelineError("--format must be one of: voc, coco, yolo.")
    if not images.is_dir():
        raise PipelineError(f"Citizen image directory not found: {images}")
    for destination in (output_citizen, output_combined):
        if destination.exists():
            raise PipelineError(f"Output already exists; refusing to overwrite: {destination}")
    if output_citizen == output_combined or output_citizen == baseline_yolo or output_combined == baseline_yolo:
        raise PipelineError("Output paths must be distinct from each other and from the frozen baseline.")
    protected_roots = (images, annotations if annotations.is_dir() else annotations.parent, rdd_root, baseline_yolo)
    for destination in (output_citizen, output_combined):
        if any(_path_is_within(destination, protected) for protected in protected_roots):
            raise PipelineError(f"Output path must not be inside any source or frozen dataset: {destination}")
    if fmt == "coco":
        if not annotations.is_file():
            raise PipelineError(f"COCO annotation JSON not found: {annotations}")
    elif not annotations.is_dir():
        raise PipelineError(f"Annotation directory not found: {annotations}")

    manifest = _read_manifest(manifest_path.resolve() if manifest_path else None)
    _validate_manifest_references(manifest, images)
    baseline_before = _validate_baseline(baseline_yolo)
    rdd_hashes, rdd_files = _rdd_hash_index(rdd_root)
    records, quarantine, corrections = _prepare_records(images, annotations, fmt, rdd_hashes, yolo_classes, manifest)
    assigned = _assign_splits(records)

    # Resolve optional EXIF near-time/location candidates for review only. No
    # metadata or visual similarity alone can place images in one cluster.
    review = _review_candidates(records, rdd_files, rdd_root, BKTree())
    citizen_hash_tree = BKTree()
    # Add citizen-to-citizen candidate pairs without altering grouping/splits.
    for record in records:
        for distance, candidate in citizen_hash_tree.search(record.phash, PHASH_REVIEW_DISTANCE):
            review.append({"image": record.relative_path, "candidate": f"citizen:{candidate}",
                           "phash_hamming_distance": distance, "metadata_proximity": "review_only",
                           "note": "Visual similarity is not proof of a shared incident; no automatic merge or discard."})
        citizen_hash_tree.add(record.phash, record.relative_path)

    data_root = output_citizen.parent
    if output_combined.parent != data_root:
        raise PipelineError("Citizen and combined outputs must share the same parent directory for atomic staging.")
    data_root.mkdir(parents=True, exist_ok=True)
    # Keep staging paths short for Windows MAX_PATH compatibility, including
    # when pytest or a caller uses a deeply nested temporary directory.
    stage_parent = Path(tempfile.mkdtemp(prefix=".rc-", dir=data_root))
    stage_citizen, stage_combined = stage_parent / "c", stage_parent / "m"
    moved_citizen = moved_combined = False
    try:
        _make_dirs(stage_citizen)
        _copy_baseline(baseline_yolo, stage_combined)
        for split, members in assigned.items():
            for record in members:
                citizen_image = stage_citizen / "images" / split / record.filename
                citizen_label = stage_citizen / "labels" / split / f"{Path(record.filename).stem}.txt"
                shutil.copy2(record.source, citizen_image)
                citizen_label.write_text("\n".join(record.labels) + ("\n" if record.labels else ""), encoding="utf-8", newline="\n")
                combined_image_dir = stage_combined / "images" / split
                combined_label_dir = stage_combined / "labels" / split
                if (combined_image_dir / record.filename).exists() or (combined_label_dir / citizen_label.name).exists():
                    raise PipelineError(f"Output filename collision with baseline in split {split}: {record.filename}")
                shutil.copy2(citizen_image, combined_image_dir / record.filename)
                shutil.copy2(citizen_label, combined_label_dir / citizen_label.name)

        _write_yolo_yaml(stage_citizen)
        records_out = []
        for record in sorted(records, key=lambda item: item.filename):
            records_out.append({
                "image": record.filename,
                "source": record.relative_path,
                "sha256": record.sha256,
                "width": record.width,
                "height": record.height,
                "exif": record.exif,
                "incident_id": record.incident_id,
                "cluster_id": record.cluster_id,
                "split": record.split,
                "class_counts": record.counts,
            })
        _read_jsonl(stage_citizen / "manifest.jsonl", records_out)
        _write_csv(stage_citizen / "quarantine.csv", ["image", "reason"], sorted(quarantine, key=lambda row: row["image"]))
        _write_csv(stage_citizen / "correction_report.csv",
                   ["image", "source_filename", "annotation_index", "original_normalized_xyxy",
                    "corrected_normalized_xyxy"],
                   sorted(corrections, key=lambda row: (row["image"], row["annotation_index"])))
        review.sort(key=lambda row: (row["image"], row["phash_hamming_distance"], row["candidate"]))
        _write_csv(stage_citizen / "duplicate_review.csv",
                   ["image", "candidate", "phash_hamming_distance", "metadata_proximity", "note"], review)

        baseline_after = _test_checksums_from_dataset(baseline_yolo)
        combined_test = _test_checksums_from_dataset(stage_combined)
        if baseline_before != baseline_after:
            raise PipelineError("Frozen baseline test images or labels changed during assembly; staged output discarded.")
        if any(combined_test.get(relative) != digest for relative, digest in baseline_before.items()):
            raise PipelineError("Combined test split does not preserve every frozen baseline test checksum.")
        integrity = {
            "baseline_test_files": len(baseline_before),
            "baseline_test_sha256": baseline_before,
            "baseline_unchanged": True,
            "combined_test_preserves_baseline_files": True,
            "combined_test_added_files": len(combined_test) - len(baseline_before),
            "rdd_reference_images_hashed": len(rdd_files),
        }
        (stage_citizen / "integrity_report.json").write_text(json.dumps(integrity, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        (stage_combined / "integrity_report.json").write_text(json.dumps(integrity, indent=2, sort_keys=True) + "\n", encoding="utf-8")

        os.replace(stage_citizen, output_citizen)
        moved_citizen = True
        os.replace(stage_combined, output_combined)
        moved_combined = True
    except Exception:
        if moved_combined and output_combined.exists():
            shutil.rmtree(output_combined)
        if moved_citizen and output_citizen.exists():
            shutil.rmtree(output_citizen)
        raise
    finally:
        shutil.rmtree(stage_parent, ignore_errors=True)

    return {
        "citizen_images": len(records),
        "quarantined_images": len(quarantine),
        "review_candidates": len(review),
        "splits": {split: len(rows) for split, rows in assigned.items()},
        "rdd_reference_images_hashed": len(rdd_files),
        "baseline_test_files_checksummed": len(baseline_before),
        "output_citizen": str(output_citizen),
        "output_combined": str(output_combined),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", type=Path, required=True, help="Citizen source image directory (recursive).")
    parser.add_argument("--annotations", type=Path, required=True, help="VOC/YOLO annotation directory or COCO JSON file.")
    parser.add_argument("--format", choices=("voc", "coco", "yolo"), required=True, help="Explicit annotation format.")
    parser.add_argument("--rdd-root", type=Path, default=DEFAULT_RDD_ROOT,
                        help="Complete local RDD2022 image root used for exact/perceptual duplicate checks.")
    parser.add_argument("--baseline-yolo", type=Path, default=DEFAULT_BASELINE,
                        help="Frozen data/yolo source; read-only and required for combined data and checksums.")
    parser.add_argument("--manifest", type=Path, help="Optional CSV with image,incident_id columns.")
    parser.add_argument("--yolo-classes", help="YOLO TXT class names in source ID order (required for --format yolo).")
    parser.add_argument("--output-citizen", type=Path, default=OUT_CITIZEN)
    parser.add_argument("--output-combined", type=Path, default=OUT_COMBINED)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = build_datasets(args.images, args.annotations, args.format, args.rdd_root,
                                args.baseline_yolo, args.manifest, args.yolo_classes,
                                args.output_citizen, args.output_combined)
    except (PipelineError, OSError, ValueError) as exc:
        print(f"citizen dataset preparation stopped: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
