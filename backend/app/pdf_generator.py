"""
pdf_generator.py – Professional PDF evidence report generator for RoadGuard AI.
Uses ReportLab to generate server-side municipal evidence reports.
"""
from __future__ import annotations

import html
import json
import math
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any, Optional

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

UPLOAD_DIR = (Path(__file__).resolve().parent.parent / "uploads").resolve()


def _escape(val: Any, default: str = "Not provided") -> str:
    """Safely escape text for ReportLab XML flowables."""
    if val is None or str(val).strip() == "":
        return default
    return html.escape(str(val).strip())


def _resolve_evidence_image(image_path: Optional[str]) -> Optional[Path]:
    """Safely resolve an evidence image path, preventing directory traversal."""
    if not image_path:
        return None
    clean = image_path.replace("\\", "/").strip().lstrip("/")
    backend_dir = Path(__file__).resolve().parent.parent
    candidate = (backend_dir / clean).resolve()
    try:
        if candidate.is_relative_to(UPLOAD_DIR) and candidate.is_file():
            return candidate
    except Exception:
        return None
    return None


def _get_scaled_image(img_path: Path, max_w: float = 460.0, max_h: float = 230.0) -> Optional[Image]:
    """Load image, maintain aspect ratio, and return a ReportLab Image flowable."""
    try:
        with PILImage.open(img_path) as pil_img:
            orig_w, orig_h = pil_img.size
            if orig_w <= 0 or orig_h <= 0:
                return None
            scale = min(max_w / orig_w, max_h / orig_h, 1.0)
            new_w = orig_w * scale
            new_h = orig_h * scale
            return Image(str(img_path), width=new_w, height=new_h)
    except Exception:
        return None


def generate_complaint_pdf(complaint: dict[str, Any]) -> bytes:
    """
    Generate a clean, high-fidelity PDF evidence report for a complaint.
    Returns the binary PDF bytes.
    """
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=36,
    )

    styles = getSampleStyleSheet()

    # ── Custom styles ─────────────────────────────────────────────
    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#111827"),
    )
    subtitle_style = ParagraphStyle(
        "DocSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#6b7280"),
    )
    section_heading = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=14,
        textColor=colors.HexColor("#1f2937"),
        spaceBefore=8,
        spaceAfter=4,
    )
    cell_bold = ParagraphStyle(
        "CellBold",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#374151"),
    )
    cell_regular = ParagraphStyle(
        "CellRegular",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#111827"),
    )
    cell_table_header = ParagraphStyle(
        "CellTH",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#111827"),
    )
    disclaimer_style = ParagraphStyle(
        "Disclaimer",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7,
        leading=9.5,
        textColor=colors.HexColor("#6b7280"),
        alignment=1,  # Center
    )

    story: list[Any] = []

    # ── A. Header & Branding ──────────────────────────────────────
    comp_num = _escape(complaint.get("complaint_number"), "RG-UNKNOWN")
    status = (complaint.get("status") or "SUBMITTED").upper()

    status_color_map = {
        "SUBMITTED": colors.HexColor("#0284c7"),
        "ACKNOWLEDGED": colors.HexColor("#d97706"),
        "IN_PROGRESS": colors.HexColor("#ea580c"),
        "RESOLVED": colors.HexColor("#16a34a"),
        "REJECTED": colors.HexColor("#dc2626"),
    }
    status_color = status_color_map.get(status, colors.HexColor("#4b5563"))

    gen_time_str = datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M:%S UTC")

    header_data = [
        [
            Paragraph("<b>ROADGUARD AI</b>", title_style),
            Paragraph(f"<b>STATUS: {status}</b>", ParagraphStyle("StatusBadge", parent=cell_bold, fontSize=11, textColor=status_color, alignment=2)),
        ],
        [
            Paragraph("Civic Road Infrastructure Damage Evidence Report", subtitle_style),
            Paragraph(f"Tracking #: <b>{comp_num}</b>", ParagraphStyle("TrackNum", parent=cell_regular, alignment=2)),
        ],
        [
            Paragraph("Automated Computer Vision & Municipal Intake Verification", subtitle_style),
            Paragraph(f"Generated: {gen_time_str}", ParagraphStyle("GenDate", parent=subtitle_style, alignment=2)),
        ],
    ]
    t_header = Table(header_data, colWidths=[320, 220])
    t_header.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(t_header)
    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#facc15"), spaceBefore=2, spaceAfter=8))

    # ── B. Incident and Citizen Details ───────────────────────────
    story.append(Paragraph("<b>1. Incident & Filing Details</b>", section_heading))

    # Format GPS Coordinates
    lat = complaint.get("latitude")
    lon = complaint.get("longitude")
    if lat is not None and lon is not None and isinstance(lat, (int, float)) and isinstance(lon, (int, float)) and not (math.isnan(lat) or math.isnan(lon)):
        coords_str = f"{lat:.5f}, {lon:.5f} (WGS84 GPS)"
    else:
        coords_str = "Location unavailable (No GPS recorded)"

    cit_name = _escape(complaint.get("citizen_name") or complaint.get("citizen_email"), "Citizen")
    filed_date = _escape(complaint.get("created_at"), "Unavailable")
    address_str = _escape(complaint.get("address"), "Address not provided")
    authority_str = _escape(complaint.get("authority"), "Authority needs manual verification")
    desc_str = _escape(complaint.get("description"), "No citizen remarks provided.")

    details_data = [
        [
            Paragraph("<b>Filing Citizen:</b>", cell_bold),
            Paragraph(cit_name, cell_regular),
            Paragraph("<b>Date Submitted:</b>", cell_bold),
            Paragraph(filed_date, cell_regular),
        ],
        [
            Paragraph("<b>Incident Location:</b>", cell_bold),
            Paragraph(address_str, cell_regular),
            Paragraph("<b>GPS Coordinates:</b>", cell_bold),
            Paragraph(coords_str, cell_regular),
        ],
        [
            Paragraph("<b>Responsible Body:</b>", cell_bold),
            Paragraph(authority_str, cell_regular),
            Paragraph("<b>Severity Level:</b>", cell_bold),
            Paragraph((complaint.get("severity") or "low").upper(), cell_regular),
        ],
        [
            Paragraph("<b>Citizen Remarks:</b>", cell_bold),
            Paragraph(desc_str, cell_regular),
            Paragraph("", cell_bold),
            Paragraph("", cell_regular),
        ],
    ]
    t_details = Table(details_data, colWidths=[95, 185, 95, 165])
    t_details.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("SPAN", (1, 3), (3, 3)),  # Description spans across 3 columns
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t_details)
    story.append(Spacer(1, 8))

    # ── C. AI Detection Analysis ──────────────────────────────────
    story.append(Paragraph("<b>2. AI Computer Vision Detection Analysis</b>", section_heading))

    det_count = complaint.get("detection_count", 0)
    det_data_raw = complaint.get("detection_data")
    det_dict: dict[str, Any] = {}
    if isinstance(det_data_raw, str):
        try:
            det_dict = json.loads(det_data_raw)
        except Exception:
            det_dict = {}
    elif isinstance(det_data_raw, dict):
        det_dict = det_data_raw

    detections = det_dict.get("detections", [])
    counts_summary = det_dict.get("hazard_counts", {})

    summary_parts = []
    if counts_summary:
        for k, v in counts_summary.items():
            if k != "total_hazards" and v > 0:
                clean_k = k.replace("_", " ").title()
                summary_parts.append(f"{clean_k}: {v}")
    summary_line = ", ".join(summary_parts) if summary_parts else f"Total hazards detected: {det_count}"

    p_summary = Paragraph(
        f"<b>Model:</b> YOLO11 nano (RDD2022 India Fine-Tuned) &nbsp;|&nbsp; <b>Total Hazards:</b> {det_count} &nbsp;|&nbsp; <b>Counts:</b> {html.escape(summary_line)}",
        cell_regular,
    )
    story.append(p_summary)
    story.append(Spacer(1, 4))

    # Detection breakdown table
    det_rows = [
        [
            Paragraph("<b>#</b>", cell_table_header),
            Paragraph("<b>Hazard Classification</b>", cell_table_header),
            Paragraph("<b>Confidence</b>", cell_table_header),
            Paragraph("<b>Bounding Box [X1, Y1, X2, Y2]</b>", cell_table_header),
        ]
    ]

    if detections and isinstance(detections, list):
        for idx, d in enumerate(detections[:8], 1):  # Display up to 8 boxes cleanly
            cls_name = _escape(d.get("class", "Hazard")).title()
            conf_val = d.get("confidence", 0)
            conf_str = f"{round(conf_val * 100)}%" if isinstance(conf_val, (int, float)) else str(conf_val)
            box_val = d.get("box", [])
            box_str = str(box_val) if box_val else "Coordinates embedded in image"
            det_rows.append([
                Paragraph(str(idx), cell_regular),
                Paragraph(cls_name, cell_regular),
                Paragraph(conf_str, cell_regular),
                Paragraph(box_str, cell_regular),
            ])
        if len(detections) > 8:
            det_rows.append([
                Paragraph("...", cell_regular),
                Paragraph(f"+ {len(detections) - 8} additional detected hazard(s)", cell_regular),
                Paragraph("—", cell_regular),
                Paragraph("—", cell_regular),
            ])
    else:
        det_rows.append([
            Paragraph("1", cell_regular),
            Paragraph(f"Road Hazard(s) ({det_count} total)", cell_regular),
            Paragraph("Verified via model", cell_regular),
            Paragraph("Recorded in evidence snapshot", cell_regular),
        ])

    t_dets = Table(det_rows, colWidths=[30, 180, 90, 240])
    t_dets.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t_dets)
    story.append(Spacer(1, 8))

    # ── D. Photographic Evidence ──────────────────────────────────
    story.append(Paragraph("<b>3. Photographic Evidence Snapshot</b>", section_heading))

    img_file = _resolve_evidence_image(complaint.get("image_path"))
    img_flowable: Optional[Image] = None
    if img_file:
        img_flowable = _get_scaled_image(img_file, max_w=480.0, max_h=210.0)

    if img_flowable:
        t_img = Table([[img_flowable]], colWidths=[540])
        t_img.setStyle(TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#0f172a")),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(t_img)
    else:
        p_no_img = Paragraph(
            "<i>No photographic evidence attached or image file unavailable.</i>",
            cell_regular,
        )
        t_no_img = Table([[p_no_img]], colWidths=[540])
        t_no_img.setStyle(TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
            ("TOPPADDING", (0, 0), (-1, -1), 16),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 16),
        ]))
        story.append(t_no_img)

    story.append(Spacer(1, 8))

    # ── E. Latest Municipal Tracking & Admin Notes ────────────────
    story.append(Paragraph("<b>4. Latest Municipal Status & Action Notes</b>", section_heading))

    updated_date = _escape(complaint.get("updated_at"), "Unavailable")
    admin_notes = _escape(complaint.get("admin_notes"), "No municipal work orders or administrator notes recorded.")

    tracking_data = [
        [
            Paragraph("<b>Current Status:</b>", cell_bold),
            Paragraph(f"<b>{status}</b>", ParagraphStyle("StatusTxt", parent=cell_bold, textColor=status_color)),
            Paragraph("<b>Last Updated:</b>", cell_bold),
            Paragraph(updated_date, cell_regular),
        ],
        [
            Paragraph("<b>Latest Notes:</b>", cell_bold),
            Paragraph(admin_notes, cell_regular),
            Paragraph("", cell_bold),
            Paragraph("", cell_regular),
        ],
    ]
    t_track = Table(tracking_data, colWidths=[95, 185, 95, 165])
    t_track.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("SPAN", (1, 1), (3, 1)),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t_track)
    story.append(Spacer(1, 10))

    # ── F. Legal & Administrative Disclaimer ──────────────────────
    disclaimer_text = (
        "<b>DISCLAIMER:</b> This evidence report was generated automatically by RoadGuard AI. It records citizen-submitted "
        "photographic evidence, computer vision analysis, and municipal tracking notes. This document provides assisted civic "
        "routing and does not itself constitute a certified government work order or official municipal repair certification."
    )
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#cbd5e1"), spaceBefore=2, spaceAfter=4))
    story.append(Paragraph(disclaimer_text, disclaimer_style))

    # Build document
    doc.build(story)
    return buf.getvalue()
