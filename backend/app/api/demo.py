import os
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.database.models import Machine, MaintenanceRecord, Document, AuditLog
from app.core.security import require_admin
from app.core.config import settings
from app.services.ingestion_service import IngestionService

router = APIRouter(prefix="/api/demo", tags=["Demo Data Seeding"])

@router.post("/seed")
def seed_industrial_demo_data(user_payload: dict = Depends(require_admin), db: Session = Depends(get_db)):
    """Load the demo machines, manual and telemetry (DEMO_MODE and ADMIN only). Creates no accounts."""
    if not settings.DEMO_MODE:
        raise HTTPException(status_code=403, detail="Demo data is disabled. Set DEMO_MODE=true on the server to allow it.")
    return seed_demo_data(db, owner_id=user_payload["user_id"])

def seed_demo_data(db: Session, owner_id: str) -> dict:
    # 1. Machines
    m1 = db.query(Machine).filter(Machine.machine_code == "MACHINE-001").first()
    if not m1:
        m1 = Machine(
            machine_code="MACHINE-001",
            name="Gas Turbine Generator Unit-1 (demo)",
            category="Gas Turbine",
            department="Power Generation",
            location="Building A - Sector 4"
        )
        db.add(m1)

    m2 = db.query(Machine).filter(Machine.machine_code == "TURBINE-002").first()
    if not m2:
        m2 = Machine(
            machine_code="TURBINE-002",
            name="High-Pressure Feed Pump (demo)",
            category="Feed Pump",
            department="Water Treatment",
            location="Building B - Sector 1"
        )
        db.add(m2)

    m3 = db.query(Machine).filter(Machine.machine_code == "COMPRESSOR-003").first()
    if not m3:
        m3 = Machine(
            machine_code="COMPRESSOR-003",
            name="Air Intake Centrifugal Compressor (demo)",
            category="Compressor",
            department="Pneumatics",
            location="Building C - Outdoor Bay"
        )
        db.add(m3)

    db.commit()
    db.refresh(m1)

    # 3. Seed Maintenance Records for MACHINE-001
    maint_count = db.query(MaintenanceRecord).filter(MaintenanceRecord.machine_id == m1.id).count()
    if maint_count == 0:
        rec1 = MaintenanceRecord(
            machine_id=m1.id,
            date="2025-11-10",
            technician="R. Sharma (Senior Mech. Eng)",
            issue="Elevated vibration (5.8 mm/s) reported on drive shaft coupling",
            action_taken="Rebalanced shaft coupling, replaced seal rings, verified alignment",
            status="CLOSED"
        )
        rec2 = MaintenanceRecord(
            machine_id=m1.id,
            date="2025-08-22",
            technician="A. Verma (Lube Specialist)",
            issue="Scheduled 180-day bearing lubrication cycle",
            action_taken="Applied ISO VG 320 synthetic lubricant to drive-end roller bearings",
            status="CLOSED"
        )
        db.add(rec1)
        db.add(rec2)

    # 5. Create synthetic sample manual PDF file and ingest into RAG
    sample_pdf_path = os.path.join(settings.STORAGE_PATH, "Gas_Turbine_MACHINE-001_Maintenance_Manual.pdf")
    if not os.path.exists(sample_pdf_path):
        sample_manual_text = """GAS TURBINE GENERATOR (MACHINE-001) TECHNICAL MANUAL

SECTION 1: OPERATIONAL SPECIFICATIONS
- Nominal Operating Speed: 3,600 RPM
- Continuous Maximum Thermal Rating: 85.0°C
- Critical Thermal Limit (Shutdown Required): 95.0°C
- Nominal Vibration Range: 1.2 to 4.5 mm/s
- Warning Vibration Limit: 6.0 mm/s
- Critical Vibration Limit: 8.5 mm/s

SECTION 2: BEARING ASSEMBLY & LUBRICATION
- Drive End Bearing Type: Double-Row Heavy Duty Cylindrical Roller Bearing
- Required Lubricant Grade: ISO VG 320 Synthetic Turbine Oil
- Lubrication Cycle Frequency: Every 180 Days or 4,000 Operating Hours
- Warning Indicators: Surface pitting, localized thermal hotspots (>90°C), micro-spalling on outer race.

SECTION 3: TROUBLESHOOTING & EMERGENCY PROTOCOLS
- Symptom: Temperature spike above 85°C accompanied by elevated vibration.
- Cause: Degraded lubrication viscosity, roller race friction, or shaft misalignment.
- Recommended Action: Reduce turbine load by 20%, inspect lube oil pressure, execute emergency grease injection, schedule inspection within 48 hours.
"""
        import pymupdf as fitz
        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((50, 50), sample_manual_text, fontsize=10)
        doc.save(sample_pdf_path)
        doc.close()

    # Ingest separately from file creation: the PDF can exist before the database does
    manual_name = os.path.basename(sample_pdf_path)
    manual = db.query(Document).filter(Document.filename == manual_name).first()
    if not manual:
        manual = Document(
            filename=manual_name,
            filepath=sample_pdf_path,
            mime_type="application/pdf",
            size_bytes=os.path.getsize(sample_pdf_path),
            department="Power Generation",
            security_classification="CONFIDENTIAL",
            owner_id=owner_id
        )
        db.add(manual)
        db.commit()
    if manual.status != "INDEXED" or not manual.chunk_count:
        IngestionService.process_document(db, manual)

    # 6. Create synthetic sensor telemetry CSV
    sample_csv_path = os.path.join(settings.STORAGE_PATH, "MACHINE-001_Sensor_Telemetry.csv")
    if not os.path.exists(sample_csv_path):
        csv_header = "timestamp,temperature_c,vibration_mms,pressure_psi,rpm,power_kw\n"
        csv_rows = []
        for i in range(100):
            t = f"2026-08-23 14:{i:02d}:00"
            temp = round(75.0 + (i * 0.2) + (5.0 if i > 70 else 0.0), 2)
            vib = round(3.1 + (i * 0.05) + (2.5 if i > 70 else 0.0), 2)
            press = round(110.0 + (i * 0.1), 2)
            rpm = 3600
            power = 1250.0
            csv_rows.append(f"{t},{temp},{vib},{press},{rpm},{power}")
        with open(sample_csv_path, "w", encoding="utf-8") as f:
            f.write(csv_header + "\n".join(csv_rows))

    # Audit log
    db.add(AuditLog(
        user_id=owner_id,
        action="SYSTEM_SEED_DEMO",
        resource="DemoDataset",
        details="Loaded SIH 2026 industrial demo dataset (Machines, Manuals, Telemetry CSV)"
    ))
    db.commit()

    return {
        "status": "SUCCESS",
        "message": "Demo data loaded.",
        "seeded_items": {
            "machines": ["MACHINE-001 (Gas Turbine)", "TURBINE-002 (Feed Pump)", "COMPRESSOR-003"],
            "documents": ["Gas_Turbine_MACHINE-001_Maintenance_Manual.pdf"],
            "telemetry": ["MACHINE-001_Sensor_Telemetry.csv"],
        }
    }
