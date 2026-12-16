import csv
import io
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models.domain import AnalyticsRecord, Building, EvacuationSession, Exit, Hazard, Person


def generate_csv_report(db: Session, building_id: int) -> str:
    building = db.query(Building).filter(Building.id == building_id).first()
    people = db.query(Person).filter(Person.building_id == building_id).all()
    exits = {e.id: e.name for e in db.query(Exit).filter(Exit.building_id == building_id).all()}

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["AI-Powered Emergency Evacuation System - Evacuation Report", building.name if building else building_id, datetime.now(timezone.utc).isoformat()])
    writer.writerow([])
    writer.writerow(["Person Code", "Name", "Category", "Priority Tier", "Priority Score", "Status", "Assigned Exit", "Est. Time (s)", "Row", "Col"])
    for p in people:
        writer.writerow([
            p.person_code,
            p.name,
            p.mobility_category,
            p.priority_tier,
            p.priority_score,
            p.evacuation_status,
            exits.get(p.assigned_exit_id, "Unassigned"),
            p.estimated_evac_time,
            p.row,
            p.col,
        ])
    return buf.getvalue()


def generate_pdf_report(db: Session, building_id: int) -> bytes:
    building = db.query(Building).filter(Building.id == building_id).first()
    people = db.query(Person).filter(Person.building_id == building_id).all()
    hazards = db.query(Hazard).filter(Hazard.building_id == building_id, Hazard.is_active == True).all()
    exits = db.query(Exit).filter(Exit.building_id == building_id).all()
    session = (
        db.query(EvacuationSession)
        .filter(EvacuationSession.building_id == building_id)
        .order_by(EvacuationSession.id.desc())
        .first()
    )
    records = (
        db.query(AnalyticsRecord)
        .filter(AnalyticsRecord.building_id == building_id)
        .order_by(AnalyticsRecord.id.desc())
        .limit(5)
        .all()
    )

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter)
    styles = getSampleStyleSheet()
    elements = []

    bname = building.name if building else f"Building #{building_id}"
    elements.append(Paragraph(f"<b>AI-Powered Emergency Evacuation System - Report</b>", styles["Title"]))
    elements.append(Paragraph(f"Facility: {bname} | Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}", styles["Normal"]))
    elements.append(Spacer(1, 12))

    evacuated = sum(1 for p in people if p.evacuation_status == "evacuated")
    summary_data = [
        ["Metric", "Value"],
        ["Total Occupants", str(len(people))],
        ["Evacuated", str(evacuated)],
        ["Remaining", str(len(people) - evacuated)],
        ["Active Hazards", str(len(hazards))],
        ["Open Exits", str(sum(1 for e in exits if not e.is_blocked))],
        ["Latest Session Algorithm", session.algorithm.upper() if session else "N/A"],
        ["Performance Score", f"{session.performance_score}/100" if session else "N/A"],
    ]
    t1 = Table(summary_data, colWidths=[220, 260])
    t1.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#101936")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ]))
    elements.append(t1)
    elements.append(Spacer(1, 16))

    elements.append(Paragraph("<b>Occupant Evacuation Manifest</b>", styles["Heading2"]))
    occ_rows = [["Code", "Name", "Category", "Tier", "Status", "Est. Time"]]
    for p in people[:25]:
        occ_rows.append([p.person_code, p.name, p.mobility_category, str(p.priority_tier), p.evacuation_status, f"{p.estimated_evac_time}s"])
    t2 = Table(occ_rows, colWidths=[70, 120, 80, 40, 85, 65])
    t2.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#19264d")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
    ]))
    elements.append(t2)

    if records:
        elements.append(Spacer(1, 16))
        elements.append(Paragraph("<b>Recent Algorithm Benchmarks</b>", styles["Heading2"]))
        rec_rows = [["Algorithm", "Avg Time (s)", "Avg Risk", "Nodes Explored", "Exec (ms)"]]
        for r in records:
            rec_rows.append([r.algorithm.upper(), str(r.avg_evac_time), str(r.avg_risk_score), str(r.nodes_explored), str(r.execution_time_ms)])
        t3 = Table(rec_rows, colWidths=[90, 95, 95, 100, 90])
        t3.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#19264d")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
        ]))
        elements.append(t3)

    doc.build(elements)
    return buf.getvalue()
