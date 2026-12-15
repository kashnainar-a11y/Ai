"""
SQLite Database Layer for CAA NZ Compliance & Regulatory Reporting Portal.
Handles persistence for Airline submissions (Profile 1), CAA NZ Regulatory
Analysis & Surveillance Reviews (Profile 2), and multi-profile user accounts.
"""

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from caa_rules import (
    compute_risk_matrix,
    evaluate_part12_timelines,
)

DB_PATH = os.environ.get(
    "CAA_DB_PATH",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "caa_compliance.db"),
)


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS operators (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            aoc_number TEXT NOT NULL,
            iata_icao TEXT NOT NULL,
            cert_parts TEXT NOT NULL,
            fleet_summary TEXT NOT NULL,
            chief_executive TEXT NOT NULL,
            safety_manager TEXT NOT NULL,
            maintenance_controller TEXT NOT NULL,
            base_aerodrome TEXT NOT NULL,
            sms_maturity_tier TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS occurrences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            caa_ref TEXT NOT NULL,
            operator_id TEXT NOT NULL,
            form_type TEXT NOT NULL,
            occurrence_date TEXT NOT NULL,
            submitted_at TEXT NOT NULL,
            aircraft_reg TEXT NOT NULL,
            aircraft_type TEXT NOT NULL,
            aerodrome TEXT NOT NULL,
            phase_of_flight TEXT NOT NULL,
            rule_part TEXT NOT NULL,
            category TEXT NOT NULL,
            severity TEXT NOT NULL,
            ata_chapter TEXT DEFAULT '',
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            immediate_action TEXT DEFAULT '',
            sms_hazard_id TEXT DEFAULT '',
            component_retained_14d INTEGER DEFAULT 0,
            wreckage_preserved INTEGER DEFAULT 0,
            days_to_submit INTEGER DEFAULT 0,
            rule_12_57_due TEXT NOT NULL,
            rule_12_59_due TEXT NOT NULL,
            on_time_12_57 INTEGER DEFAULT 1,
            compliance_flags TEXT DEFAULT '[]',
            status TEXT NOT NULL DEFAULT 'Submitted - Pending CAA Triage',
            likelihood INTEGER DEFAULT 2,
            severity_score INTEGER DEFAULT 2,
            risk_score INTEGER DEFAULT 4,
            risk_band TEXT DEFAULT 'Low',
            inspector_name TEXT DEFAULT '',
            inspector_notes TEXT DEFAULT '',
            finding_issued INTEGER DEFAULT 0,
            corrective_action_due TEXT DEFAULT '',
            reviewed_at TEXT DEFAULT '',
            FOREIGN KEY (operator_id) REFERENCES operators(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS operating_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            stat_ref TEXT NOT NULL,
            operator_id TEXT NOT NULL,
            reporting_period TEXT NOT NULL,
            return_schedule TEXT NOT NULL,
            rule_part TEXT NOT NULL,
            hours_flown REAL NOT NULL,
            flights_a_to_b INTEGER NOT NULL,
            flights_same_aerodrome INTEGER NOT NULL,
            passengers_carried INTEGER NOT NULL,
            freight_only_flights INTEGER DEFAULT 0,
            freight_tonnes REAL DEFAULT 0.0,
            submitted_at TEXT NOT NULL,
            due_date TEXT NOT NULL,
            on_time INTEGER DEFAULT 1,
            status TEXT NOT NULL DEFAULT 'Submitted',
            verified_by TEXT DEFAULT '',
            inspector_notes TEXT DEFAULT '',
            FOREIGN KEY (operator_id) REFERENCES operators(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS sms_declarations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            decl_ref TEXT NOT NULL,
            operator_id TEXT NOT NULL,
            submission_type TEXT NOT NULL,
            rule_part TEXT NOT NULL,
            senior_person TEXT NOT NULL,
            summary TEXT NOT NULL,
            audit_score INTEGER DEFAULT 95,
            open_cars INTEGER DEFAULT 0,
            submitted_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Under CAA Assessment',
            inspector_name TEXT DEFAULT '',
            inspector_notes TEXT DEFAULT '',
            FOREIGN KEY (operator_id) REFERENCES operators(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            actor_profile TEXT NOT NULL,
            actor_name TEXT NOT NULL,
            action TEXT NOT NULL,
            target_ref TEXT NOT NULL,
            details TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE COLLATE NOCASE,
            full_name TEXT NOT NULL,
            role_title TEXT NOT NULL,
            profile_type TEXT NOT NULL CHECK (profile_type IN ('AIRLINE', 'CAA_ANALYST')),
            operator_id TEXT DEFAULT '',
            password_salt TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            token TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    conn.commit()
    seed_initial_data(conn)
    seed_default_users(conn)
    conn.close()


def _date_offset(days: int) -> str:
    return (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")


def seed_initial_data(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM operators")
    if cur.fetchone()[0] > 0:
        return

    operators = [
        (
            "airnz",
            "Air New Zealand Ltd",
            "AOC-119-001",
            "NZ / ANZ",
            "Part 119 / Part 121 / Part 100 / Part 145",
            "B787-9, B777-300ER, A321neo, A320ceo, ATR 72-600, Q300",
            "Greg Foran",
            "Capt. D. Morgan (VP Safety & Risk)",
            "R. Kensington (Part 119 Maint. Controller)",
            "NZAA",
            "Tier 1 — High Maturity SMS",
        ),
        (
            "jetstar_nz",
            "Jetstar Airways Pty Ltd (NZ Domestic Ops)",
            "FAOC-129-014",
            "JQ / JST",
            "Part 129 / Part 121 / Part 100",
            "Airbus A320-232 (NZ Based Fleet)",
            "S. Tully",
            "M. Callahan (NZ Safety Lead)",
            "K. Burgess (Continuing Airworthiness Mgr)",
            "NZAA",
            "Tier 1 — Surveillance Compliant",
        ),
        (
            "sounds_air",
            "Sounds Air Ltd",
            "AOC-119-042",
            "S8 / SDA",
            "Part 119 / Part 125 / Part 135 / Part 100",
            "Pilatus PC-12, Cessna 208B Caravan",
            "A. Crawford",
            "J. Petherick (SMS Manager)",
            "L. McAllister (Maintenance Controller)",
            "NZWB",
            "Tier 2 — Active Surveillance",
        ),
        (
            "air_chathams",
            "Air Chathams Ltd",
            "AOC-119-019",
            "3C / CVA",
            "Part 119 / Part 121 / Part 125 / Part 100",
            "ATR 72-500, Saab 340A, Convair 580, DC-3",
            "D. Emeny",
            "T. Riwai (Safety & Compliance Manager)",
            "B. Hargreaves (Chief Engineer)",
            "NZCI",
            "Tier 2 — Active Surveillance",
        ),
    ]

    cur.executemany(
        """
        INSERT INTO operators (
            id, name, aoc_number, iata_icao, cert_parts, fleet_summary,
            chief_executive, safety_manager, maintenance_controller,
            base_aerodrome, sms_maturity_tier
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        operators,
    )

    seeded_occurrences = [
        {
            "caa_ref": "CAA-2026-1042",
            "operator_id": "airnz",
            "form_type": "CA005",
            "occurrence_date": _date_offset(-12),
            "submitted_at": _date_offset(-11),
            "aircraft_reg": "ZK-NZQ",
            "aircraft_type": "Boeing 787-9",
            "aerodrome": "NZAA",
            "phase_of_flight": "Take-off / Initial Climb",
            "rule_part": "CAR Part 121",
            "category": "Bird / Wildlife Strike",
            "severity": "Incident",
            "ata_chapter": "ATA 71/72 — Powerplant / Turbine Engine",
            "title": "Suspected bird strike on Runway 23L rotation — engine #2 borescope inspection",
            "description": "During initial climb passing 400 ft AGL ex-NZAA RWY 23L, flight crew observed flock of gulls. Slight vibration noted briefly on ENG 2; normal parameters maintained. Returned to NZAA per QRH, borescope found minor fan blade leading-edge scuffing within limits.",
            "immediate_action": "Precautionary air turnback, NZAA wildlife control notified, Part 145 borescope check completed.",
            "sms_hazard_id": "SMS-ANZ-2026-884",
            "component_retained_14d": 0,
            "wreckage_preserved": 0,
            "status": "Under CAA Investigation (Rule 12.59)",
            "likelihood": 3,
            "severity_score": 3,
            "inspector_name": "H. Thompson (Principal Ops Inspector)",
            "inspector_notes": "Rule 12.57 filed in 1 day. Coordinate with NZAA Part 139 wildlife hazard committee; awaiting Part 100 risk review within 90-day Rule 12.59 window.",
            "finding_issued": 0,
            "corrective_action_due": "",
            "reviewed_at": _date_offset(-9),
        },
        {
            "caa_ref": "CAA-2026-1051",
            "operator_id": "sounds_air",
            "form_type": "CA005D",
            "occurrence_date": _date_offset(-7),
            "submitted_at": _date_offset(-5),
            "aircraft_reg": "ZK-PLT",
            "aircraft_type": "Pilatus PC-12/47E",
            "aerodrome": "NZWN",
            "phase_of_flight": "Approach / Landing",
            "rule_part": "CAR Part 43 / 125",
            "category": "Technical / Component Defect",
            "severity": "Serious Incident",
            "ata_chapter": "ATA 32 — Landing Gear & Brakes",
            "title": "Flap & nose landing gear actuator hydraulic pressure drop on NZWN approach",
            "description": "On final RWY 34 at Wellington in moderate crosswind, primary hydraulic warning illuminated. Manual extension check completed, three greens verified, uneventful landing. Inspection revealed hairline seal fracture in selector manifold.",
            "immediate_action": "Aircraft grounded AOG, manifold quarantined in locked bonded store for >14 days under CAR 12.57.",
            "sms_hazard_id": "SMS-SDA-2026-119",
            "component_retained_14d": 1,
            "wreckage_preserved": 0,
            "status": "Corrective Action Issued (Part 100)",
            "likelihood": 3,
            "severity_score": 4,
            "inspector_name": "R. Te Whare (Senior Airworthiness Inspector)",
            "inspector_notes": "Rule 12.55 immediate phone notification verified. Component held under 14-day retention rule. Part 43 fleet-wide seal inspection requested via SMS.",
            "finding_issued": 1,
            "corrective_action_due": _date_offset(21),
            "reviewed_at": _date_offset(-4),
        },
        {
            "caa_ref": "CAA-2026-1063",
            "operator_id": "jetstar_nz",
            "form_type": "CA005",
            "occurrence_date": _date_offset(-20),
            "submitted_at": _date_offset(-4),
            "aircraft_reg": "VH-VQA",
            "aircraft_type": "Airbus A320-232",
            "aerodrome": "NZQN",
            "phase_of_flight": "Descent / RNP-AR Approach",
            "rule_part": "CAR Part 129",
            "category": "Airspace / TCAS / Go-Around",
            "severity": "Incident",
            "ata_chapter": "ATA 34 — Navigation / Avionics",
            "title": "TCAS RA during Queenstown RNP-AR approach with VFR traffic near basin",
            "description": "Crew received TCAS TA followed by brief Climb RA at 4,200 ft QNH on RNP Z RWY 05 approach due to uncoordinated VFR rotorcraft crossing sector boundary. Crew complied immediately and executed missed approach.",
            "immediate_action": "Airways NZ radar tape requested; crew debriefed and FOQA data extracted.",
            "sms_hazard_id": "SMS-JST-2026-309",
            "component_retained_14d": 0,
            "wreckage_preserved": 0,
            "status": "RFI Sent to Operator",
            "likelihood": 3,
            "severity_score": 4,
            "inspector_name": "K. Patel (Airspace & Part 129 Inspector)",
            "inspector_notes": "CAR 12.57 late filing flag: submitted 16 days after event (+2 days past 14-day limit). Formal reminder issued to Part 129 Safety Lead.",
            "finding_issued": 1,
            "corrective_action_due": _date_offset(10),
            "reviewed_at": _date_offset(-2),
        },
        {
            "caa_ref": "CAA-2026-1070",
            "operator_id": "air_chathams",
            "form_type": "CA005D",
            "occurrence_date": _date_offset(-3),
            "submitted_at": _date_offset(-2),
            "aircraft_reg": "ZK-CIB",
            "aircraft_type": "ATR 72-500",
            "aerodrome": "NZCI",
            "phase_of_flight": "Preflight / Ground Check",
            "rule_part": "CAR Part 43 / 121",
            "category": "Technical / Component Defect",
            "severity": "Incident",
            "ata_chapter": "ATA 61 — Propellers / Rotors",
            "title": "Propeller de-ice boot delamination discovered during daily inspection at Tuuta",
            "description": "Left propeller blade #3 de-ice boot edge lifted 40mm on pre-departure walkaround. Aircraft removed from service prior to boarding.",
            "immediate_action": "Blade assembly replaced by Part 145 LAME; failed boot retained for 14-day CA005D inspection.",
            "sms_hazard_id": "SMS-CVA-2026-045",
            "component_retained_14d": 1,
            "wreckage_preserved": 0,
            "status": "Closed - Compliant",
            "likelihood": 2,
            "severity_score": 2,
            "inspector_name": "R. Te Whare (Senior Airworthiness Inspector)",
            "inspector_notes": "Proactive preflight catch demonstrates healthy Part 100 safety culture. CA005D compliant within 1 day.",
            "finding_issued": 0,
            "corrective_action_due": "",
            "reviewed_at": _date_offset(-1),
        },
        {
            "caa_ref": "CAA-2026-1078",
            "operator_id": "airnz",
            "form_type": "CA005",
            "occurrence_date": _date_offset(-2),
            "submitted_at": _date_offset(-1),
            "aircraft_reg": "ZK-MVD",
            "aircraft_type": "ATR 72-600",
            "aerodrome": "NZWN",
            "phase_of_flight": "Landing Roll",
            "rule_part": "CAR Part 121",
            "category": "Weather / Wind Shear / Turbulence",
            "severity": "Incident",
            "ata_chapter": "Other / General Airframe",
            "title": "Severe low-level windshear gust 48 kt on NZWN RWY 16 flare — hard landing check",
            "description": "Sudden northerly rotor shear below 200 ft AGL caused firm touchdown (1.92G). Overweight/hard landing inspection triggered under Boeing/ATR AMM.",
            "immediate_action": "QAR/FDM readout pulled; Part 145 Phase 1 hard-landing structural check passed nil defects.",
            "sms_hazard_id": "SMS-ANZ-2026-901",
            "component_retained_14d": 0,
            "wreckage_preserved": 0,
            "status": "Submitted - Pending CAA Triage",
            "likelihood": 3,
            "severity_score": 3,
            "inspector_name": "",
            "inspector_notes": "",
            "finding_issued": 0,
            "corrective_action_due": "",
            "reviewed_at": "",
        },
    ]

    for row in seeded_occurrences:
        eval_res = evaluate_part12_timelines(
            row["form_type"],
            row["severity"],
            row["occurrence_date"],
            row["submitted_at"],
            bool(row["component_retained_14d"]),
            bool(row["wreckage_preserved"]),
        )
        risk_score, risk_band = compute_risk_matrix(row["likelihood"], row["severity_score"])
        cur.execute(
            """
            INSERT INTO occurrences (
                caa_ref, operator_id, form_type, occurrence_date, submitted_at,
                aircraft_reg, aircraft_type, aerodrome, phase_of_flight, rule_part,
                category, severity, ata_chapter, title, description, immediate_action,
                sms_hazard_id, component_retained_14d, wreckage_preserved,
                days_to_submit, rule_12_57_due, rule_12_59_due, on_time_12_57,
                compliance_flags, status, likelihood, severity_score, risk_score,
                risk_band, inspector_name, inspector_notes, finding_issued,
                corrective_action_due, reviewed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row["caa_ref"],
                row["operator_id"],
                row["form_type"],
                row["occurrence_date"],
                row["submitted_at"],
                row["aircraft_reg"],
                row["aircraft_type"],
                row["aerodrome"],
                row["phase_of_flight"],
                row["rule_part"],
                row["category"],
                row["severity"],
                row["ata_chapter"],
                row["title"],
                row["description"],
                row["immediate_action"],
                row["sms_hazard_id"],
                row["component_retained_14d"],
                row["wreckage_preserved"],
                eval_res["days_to_submit"],
                eval_res["rule_12_57_due_date"],
                eval_res["rule_12_59_due_date"],
                1 if eval_res["on_time_12_57"] else 0,
                json.dumps(eval_res["compliance_flags"]),
                row["status"],
                row["likelihood"],
                row["severity_score"],
                risk_score,
                risk_band,
                row["inspector_name"],
                row["inspector_notes"],
                row["finding_issued"],
                row["corrective_action_due"],
                row["reviewed_at"],
            ),
        )

    stats_seed = [
        ("STAT-2026-Q3-ANZ", "airnz", "2026 Q3 (Jul–Sep)", "Quarterly (Table 2: Hire or Reward)", "CAR Part 12.151 / 121", 58420.5, 34210, 420, 3895000, 1420, 18450.2, _date_offset(-40), _date_offset(-35), 1, "Verified by CAA", "H. Thompson", "Consistent with Airways NZ movement logs."),
        ("STAT-2026-Q3-JST", "jetstar_nz", "2026 Q3 (Jul–Sep)", "Quarterly (Table 2: Hire or Reward)", "CAR Part 12.151 / 129", 11240.0, 7450, 0, 1142000, 0, 620.5, _date_offset(-32), _date_offset(-35), 0, "Verified (Late Filing)", "K. Patel", "Submitted 3 days past quarterly deadline; figures reconciled."),
        ("STAT-2026-Q3-SDA", "sounds_air", "2026 Q3 (Jul–Sep)", "Quarterly (Table 2: Hire or Reward)", "CAR Part 12.151 / 125 & 135", 3410.8, 4120, 185, 31400, 45, 28.4, _date_offset(-38), _date_offset(-35), 1, "Verified by CAA", "H. Thompson", "Scenic same-aerodrome vs A-to-B split verified."),
        ("STAT-2026-Q3-CVA", "air_chathams", "2026 Q3 (Jul–Sep)", "Quarterly (Table 2: Hire or Reward)", "CAR Part 12.151 / 121 & 125", 2185.0, 1690, 64, 24800, 190, 415.0, _date_offset(-36), _date_offset(-35), 1, "Verified by CAA", "R. Te Whare", "Chatham Islands freight tonnage verified."),
    ]
    cur.executemany(
        """
        INSERT INTO operating_stats (
            stat_ref, operator_id, reporting_period, return_schedule, rule_part,
            hours_flown, flights_a_to_b, flights_same_aerodrome, passengers_carried,
            freight_only_flights, freight_tonnes, submitted_at, due_date, on_time,
            status, verified_by, inspector_notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        stats_seed,
    )

    sms_seed = [
        ("SMS-2026-011", "airnz", "Part 100 Quarterly Safety Assurance Attestation", "CAR Part 100 / 119", "Capt. D. Morgan (VP Safety & Risk)", "All 4 SMS pillars audited across Part 121/145 bases. FOQA exceedance trends stable; 2 minor internal findings closed on schedule.", 98, 0, _date_offset(-15), "Accepted — Compliant", "H. Thompson", "Strong SPI alignment with Part 12 submissions."),
        ("SMS-2026-019", "sounds_air", "Part 119 Exposition Amendment (Rev 14.2) & SMS Review", "CAR Part 119 / 100", "J. Petherick (SMS Manager)", "Updated PC-12 crosswind limits and NZWB Maintenance Control procedures following Part 100 internal audit.", 89, 1, _date_offset(-6), "Under CAA Assessment", "", ""),
        ("SMS-2026-024", "jetstar_nz", "Part 129 Foreign AOC Operations Specification Renewal", "CAR Part 129 / 100", "M. Callahan (NZ Safety Lead)", "Updated CASA/NZ reciprocal safety assurance addendum and NZQN RNP-AR crew currency attestation.", 91, 1, _date_offset(-3), "Under CAA Assessment", "", ""),
    ]
    cur.executemany(
        """
        INSERT INTO sms_declarations (
            decl_ref, operator_id, submission_type, rule_part, senior_person,
            summary, audit_score, open_cars, submitted_at, status,
            inspector_name, inspector_notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        sms_seed,
    )

    cur.execute(
        """
        INSERT INTO audit_log (timestamp, actor_profile, actor_name, action, target_ref, details)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            datetime.now().strftime("%Y-%m-%d %H:%M"),
            "CAA_ANALYST",
            "CAA Safety Intelligence Engine",
            "SYSTEM_SEED",
            "NZCAR_BASELINE",
            "Initialized NZ Civil Aviation Act 2023 & Part 12/100/119/121/125/129/43 compliance dataset.",
        ),
    )

    conn.commit()


# ==========================================
# USER & SESSION AUTHENTICATION MANAGEMENT
# ==========================================

def _hash_password(password: str, salt: Optional[str] = None) -> Tuple[str, str]:
    """Hashes a password using salted PBKDF2-HMAC-SHA256."""
    use_salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        use_salt.encode("utf-8"),
        100_000,
    ).hex()
    return use_salt, digest


def _verify_password(password: str, salt: str, expected_hash: str) -> bool:
    _, candidate = _hash_password(password, salt)
    return hmac.compare_digest(candidate, expected_hash)


def _safe_user_dict(row: sqlite3.Row, op_map: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Any]:
    d = {
        "id": row["id"],
        "username": row["username"],
        "full_name": row["full_name"],
        "role_title": row["role_title"],
        "profile_type": row["profile_type"],
        "operator_id": row["operator_id"] or "",
        "is_active": bool(row["is_active"]),
        "created_at": row["created_at"],
    }
    if op_map and d["operator_id"] in op_map:
        d["operator_name"] = op_map[d["operator_id"]]["name"]
        d["aoc_number"] = op_map[d["operator_id"]]["aoc_number"]
    else:
        d["operator_name"] = (
            "Civil Aviation Authority of NZ" if d["profile_type"] == "CAA_ANALYST" else d["operator_id"]
        )
        d["aoc_number"] = "CAA-NZ-AUTH" if d["profile_type"] == "CAA_ANALYST" else ""
    return d


def seed_default_users(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM users")
    if cur.fetchone()[0] > 0:
        return

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    default_accounts = [
        ("airnz.safety", "Capt. D. Morgan", "VP Safety & Risk (CAR 119)", "AIRLINE", "airnz", "CAA-AirNZ-2026"),
        ("sounds.sms", "J. Petherick", "SMS Manager (Part 100/125)", "AIRLINE", "sounds_air", "CAA-Sounds-2026"),
        ("jetstar.nz", "M. Callahan", "NZ Safety Lead (CAR Part 129)", "AIRLINE", "jetstar_nz", "CAA-Jetstar-2026"),
        ("chathams.ops", "T. Riwai", "Safety & Compliance Manager", "AIRLINE", "air_chathams", "CAA-Chathams-2026"),
        ("h.thompson", "H. Thompson", "Principal Operations Inspector (Part 121)", "CAA_ANALYST", "", "CAA-Inspector-2026"),
        ("r.tewhare", "R. Te Whare", "Senior Airworthiness Inspector (Part 43/145)", "CAA_ANALYST", "", "CAA-Inspector-2026"),
        ("a.ngata", "Dr. A. Ngata", "Safety Intelligence & Part 100 Analyst", "CAA_ANALYST", "", "CAA-Inspector-2026"),
    ]

    rows = []
    for username, full_name, role_title, profile_type, operator_id, plain_pw in default_accounts:
        salt, pw_hash = _hash_password(plain_pw)
        rows.append((username, full_name, role_title, profile_type, operator_id, salt, pw_hash, 1, now_str))

    cur.executemany(
        """
        INSERT INTO users (
            username, full_name, role_title, profile_type, operator_id,
            password_salt, password_hash, is_active, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    conn.commit()


def fetch_public_operators() -> List[Dict[str, Any]]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, name, aoc_number, cert_parts, base_aerodrome FROM operators ORDER BY name"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def list_users(operator_id: Optional[str] = None) -> List[Dict[str, Any]]:
    conn = get_connection()
    op_map = {r["id"]: dict(r) for r in conn.execute("SELECT id, name, aoc_number FROM operators").fetchall()}
    if operator_id:
        rows = conn.execute(
            "SELECT * FROM users WHERE profile_type = 'AIRLINE' AND operator_id = ? ORDER BY profile_type, full_name",
            (operator_id,),
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM users ORDER BY profile_type, full_name").fetchall()
    conn.close()
    return [_safe_user_dict(r, op_map) for r in rows]


def create_user(payload: Dict[str, Any], actor_name: str = "Self Registration") -> Tuple[Optional[Dict[str, Any]], str]:
    username = str(payload.get("username", "")).strip().lower()
    full_name = str(payload.get("full_name", "")).strip()
    role_title = str(payload.get("role_title", "")).strip()
    profile_type = str(payload.get("profile_type", "")).strip().upper()
    operator_id = str(payload.get("operator_id", "")).strip()
    password = str(payload.get("password", ""))

    if len(username) < 3 or " " in username:
        return None, "Username must be at least 3 characters with no spaces."
    if not full_name:
        return None, "Full name is required."
    if not role_title:
        return None, "Role / position title is required."
    if profile_type not in ("AIRLINE", "CAA_ANALYST"):
        return None, "profile_type must be AIRLINE or CAA_ANALYST."
    if len(password) < 6:
        return None, "Password must be at least 6 characters."

    conn = get_connection()
    cur = conn.cursor()

    op_map = {r["id"]: dict(r) for r in cur.execute("SELECT id, name, aoc_number FROM operators").fetchall()}
    if profile_type == "AIRLINE":
        if operator_id not in op_map:
            conn.close()
            return None, "Please select a valid Airline AOC operator for Profile 1."
    else:
        operator_id = ""

    existing = cur.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
    if existing:
        conn.close()
        return None, f"Username '{username}' is already registered."

    salt, pw_hash = _hash_password(password)
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    cur.execute(
        """
        INSERT INTO users (
            username, full_name, role_title, profile_type, operator_id,
            password_salt, password_hash, is_active, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
        """,
        (username, full_name, role_title, profile_type, operator_id, salt, pw_hash, now_str),
    )
    new_id = cur.lastrowid

    cur.execute(
        """
        INSERT INTO audit_log (timestamp, actor_profile, actor_name, action, target_ref, details)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            now_str,
            profile_type,
            actor_name,
            "CREATE_USER",
            username,
            f"Registered new {profile_type} user '{full_name}' ({role_title})"
            + (f" for {op_map[operator_id]['name']}." if operator_id else " in CAA NZ Directorate."),
        ),
    )

    conn.commit()
    row = cur.execute("SELECT * FROM users WHERE id = ?", (new_id,)).fetchone()
    conn.close()
    return _safe_user_dict(row, op_map), "User created"


def toggle_user_status(user_id: int, is_active: bool, actor_name: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cur = conn.cursor()
    row = cur.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        conn.close()
        return None

    cur.execute("UPDATE users SET is_active = ? WHERE id = ?", (1 if is_active else 0, user_id))
    if not is_active:
        cur.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))

    cur.execute(
        """
        INSERT INTO audit_log (timestamp, actor_profile, actor_name, action, target_ref, details)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            datetime.now().strftime("%Y-%m-%d %H:%M"),
            "CAA_ANALYST",
            actor_name,
            "UPDATE_USER_STATUS",
            row["username"],
            f"Account {'activated' if is_active else 'deactivated'}.",
        ),
    )
    conn.commit()
    op_map = {r["id"]: dict(r) for r in cur.execute("SELECT id, name, aoc_number FROM operators").fetchall()}
    updated = cur.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return _safe_user_dict(updated, op_map)


def create_session_for_user(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.now()
    expires = now + timedelta(days=7)
    conn = get_connection()
    conn.execute(
        "INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (token, user_id, now.strftime("%Y-%m-%d %H:%M"), expires.strftime("%Y-%m-%d %H:%M")),
    )
    conn.commit()
    conn.close()
    return token


def authenticate_user(
    username: str, password: str, expected_profile: Optional[str] = None
) -> Tuple[Optional[str], Optional[Dict[str, Any]], str]:
    clean_user = (username or "").strip().lower()
    if not clean_user or not password:
        return None, None, "Username and password are required."

    conn = get_connection()
    cur = conn.cursor()
    row = cur.execute("SELECT * FROM users WHERE username = ?", (clean_user,)).fetchone()
    if not row:
        conn.close()
        return None, None, "Invalid username or password."

    if not row["is_active"]:
        conn.close()
        return None, None, "This user account has been deactivated by CAA NZ."

    if not _verify_password(password, row["password_salt"], row["password_hash"]):
        conn.close()
        return None, None, "Invalid username or password."

    if expected_profile and row["profile_type"] != expected_profile:
        expected_label = (
            "Airline / Air Operator (Profile 1)"
            if expected_profile == "AIRLINE"
            else "CAA NZ Analyst (Profile 2)"
        )
        conn.close()
        return (
            None,
            None,
            f"Account '{clean_user}' belongs to the other profile, not {expected_label}. Switch the profile selector to sign in.",
        )

    op_map = {r["id"]: dict(r) for r in cur.execute("SELECT id, name, aoc_number FROM operators").fetchall()}
    user_dict = _safe_user_dict(row, op_map)

    cur.execute(
        """
        INSERT INTO audit_log (timestamp, actor_profile, actor_name, action, target_ref, details)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            datetime.now().strftime("%Y-%m-%d %H:%M"),
            user_dict["profile_type"],
            user_dict["full_name"],
            "USER_LOGIN",
            user_dict["username"],
            f"Signed into {user_dict['profile_type']} portal.",
        ),
    )
    conn.commit()
    conn.close()

    token = create_session_for_user(user_dict["id"])
    return token, user_dict, "Authenticated"


def get_user_by_token(token: str) -> Optional[Dict[str, Any]]:
    if not token:
        return None
    conn = get_connection()
    cur = conn.cursor()
    sess = cur.execute("SELECT * FROM sessions WHERE token = ?", (token,)).fetchone()
    if not sess:
        conn.close()
        return None
    if sess["expires_at"] < datetime.now().strftime("%Y-%m-%d %H:%M"):
        cur.execute("DELETE FROM sessions WHERE token = ?", (token,))
        conn.commit()
        conn.close()
        return None

    row = cur.execute("SELECT * FROM users WHERE id = ? AND is_active = 1", (sess["user_id"],)).fetchone()
    if not row:
        conn.close()
        return None
    op_map = {r["id"]: dict(r) for r in cur.execute("SELECT id, name, aoc_number FROM operators").fetchall()}
    user_dict = _safe_user_dict(row, op_map)
    conn.close()
    return user_dict


def delete_session(token: str) -> None:
    if not token:
        return
    conn = get_connection()
    conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
    conn.commit()
    conn.close()


# ==========================================
# COMPLIANCE DATA QUERIES & ANALYTICS
# ==========================================

def _row_to_occurrence(row: sqlite3.Row) -> Dict[str, Any]:
    d = dict(row)
    try:
        d["compliance_flags"] = json.loads(d.get("compliance_flags") or "[]")
    except json.JSONDecodeError:
        d["compliance_flags"] = []
    d["component_retained_14d"] = bool(d.get("component_retained_14d"))
    d["wreckage_preserved"] = bool(d.get("wreckage_preserved"))
    d["on_time_12_57"] = bool(d.get("on_time_12_57"))
    d["finding_issued"] = bool(d.get("finding_issued"))

    try:
        due90 = datetime.strptime(d["rule_12_59_due"], "%Y-%m-%d").date()
        d["days_remaining_90d"] = (due90 - datetime.now().date()).days
    except Exception:
        d["days_remaining_90d"] = 90
    return d


def fetch_bootstrap_data(user: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    conn = get_connection()
    cur = conn.cursor()

    operators = [dict(r) for r in cur.execute("SELECT * FROM operators ORDER BY name").fetchall()]
    op_map = {op["id"]: op for op in operators}

    is_airline = bool(user and user.get("profile_type") == "AIRLINE")
    scoped_op_id = user.get("operator_id") if is_airline else None

    if is_airline and scoped_op_id:
        occ_rows = cur.execute(
            "SELECT * FROM occurrences WHERE operator_id = ? ORDER BY occurrence_date DESC, id DESC",
            (scoped_op_id,),
        ).fetchall()
        stat_rows = cur.execute(
            "SELECT * FROM operating_stats WHERE operator_id = ? ORDER BY submitted_at DESC, id DESC",
            (scoped_op_id,),
        ).fetchall()
        sms_rows = cur.execute(
            "SELECT * FROM sms_declarations WHERE operator_id = ? ORDER BY submitted_at DESC, id DESC",
            (scoped_op_id,),
        ).fetchall()
    else:
        occ_rows = cur.execute(
            "SELECT * FROM occurrences ORDER BY occurrence_date DESC, id DESC"
        ).fetchall()
        stat_rows = cur.execute(
            "SELECT * FROM operating_stats ORDER BY submitted_at DESC, id DESC"
        ).fetchall()
        sms_rows = cur.execute(
            "SELECT * FROM sms_declarations ORDER BY submitted_at DESC, id DESC"
        ).fetchall()

    occurrences = []
    for r in occ_rows:
        item = _row_to_occurrence(r)
        op = op_map.get(item["operator_id"], {})
        item["operator_name"] = op.get("name", item["operator_id"])
        item["aoc_number"] = op.get("aoc_number", "")
        occurrences.append(item)

    operating_stats = []
    for r in stat_rows:
        item = dict(r)
        item["on_time"] = bool(item.get("on_time"))
        op = op_map.get(item["operator_id"], {})
        item["operator_name"] = op.get("name", item["operator_id"])
        item["aoc_number"] = op.get("aoc_number", "")
        operating_stats.append(item)

    sms_declarations = []
    for r in sms_rows:
        item = dict(r)
        op = op_map.get(item["operator_id"], {})
        item["operator_name"] = op.get("name", item["operator_id"])
        item["aoc_number"] = op.get("aoc_number", "")
        sms_declarations.append(item)

    logs = [
        dict(r)
        for r in cur.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT 30").fetchall()
    ]

    analytics = compute_caa_analytics(operators, occurrences, operating_stats, sms_declarations)
    conn.close()

    users_list = list_users(scoped_op_id if is_airline else None)

    return {
        "operators": operators,
        "occurrences": occurrences,
        "operating_stats": operating_stats,
        "sms_declarations": sms_declarations,
        "audit_log": logs,
        "analytics": analytics,
        "users": users_list,
    }


def compute_caa_analytics(
    operators: List[Dict[str, Any]],
    occurrences: List[Dict[str, Any]],
    operating_stats: List[Dict[str, Any]],
    sms_declarations: List[Dict[str, Any]],
) -> Dict[str, Any]:
    total_occ = len(occurrences)
    open_occ = sum(1 for o in occurrences if "Closed" not in o["status"])
    pending_triage = sum(1 for o in occurrences if "Pending" in o["status"])
    high_risk_count = sum(1 for o in occurrences if o["risk_band"] in ("High", "Critical"))
    on_time_12_57_count = sum(1 for o in occurrences if o["on_time_12_57"])
    on_time_rate = round((on_time_12_57_count / total_occ) * 100, 1) if total_occ else 100.0
    active_findings = sum(1 for o in occurrences if o["finding_issued"] and "Closed" not in o["status"])

    total_hours = round(sum(float(s["hours_flown"]) for s in operating_stats), 1)
    total_passengers = sum(int(s["passengers_carried"]) for s in operating_stats)
    total_freight = round(sum(float(s["freight_tonnes"]) for s in operating_stats), 1)
    occ_per_10k_hrs = round((total_occ / total_hours) * 10000, 2) if total_hours > 0 else 0.0

    by_category: Dict[str, int] = {}
    by_severity: Dict[str, int] = {"Accident": 0, "Serious Incident": 0, "Incident": 0}
    by_rule_part: Dict[str, int] = {}
    by_risk_band: Dict[str, int] = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0}

    for o in occurrences:
        by_category[o["category"]] = by_category.get(o["category"], 0) + 1
        by_severity[o["severity"]] = by_severity.get(o["severity"], 0) + 1
        by_rule_part[o["rule_part"]] = by_rule_part.get(o["rule_part"], 0) + 1
        by_risk_band[o["risk_band"]] = by_risk_band.get(o["risk_band"], 0) + 1

    scorecards: List[Dict[str, Any]] = []
    for op in operators:
        oid = op["id"]
        op_occ = [o for o in occurrences if o["operator_id"] == oid]
        op_stats = [s for s in operating_stats if s["operator_id"] == oid]
        op_sms = [d for d in sms_declarations if d["operator_id"] == oid]

        op_hours = round(sum(float(s["hours_flown"]) for s in op_stats), 1)
        op_rate = round((len(op_occ) / op_hours) * 10000, 2) if op_hours > 0 else 0.0

        op_on_time_12_57 = (
            round((sum(1 for o in op_occ if o["on_time_12_57"]) / len(op_occ)) * 100, 1)
            if op_occ
            else 100.0
        )
        op_stats_on_time = (
            round((sum(1 for s in op_stats if s["on_time"]) / len(op_stats)) * 100, 1)
            if op_stats
            else 100.0
        )
        latest_sms_score = op_sms[0]["audit_score"] if op_sms else 92
        open_cars = sum(1 for o in op_occ if o["finding_issued"] and "Closed" not in o["status"])
        avg_risk = round(sum(o["risk_score"] for o in op_occ) / len(op_occ), 1) if op_occ else 0.0

        compliance_index = round(
            (op_on_time_12_57 * 0.35) + (op_stats_on_time * 0.25) + (latest_sms_score * 0.40) - (open_cars * 4),
            1,
        )
        compliance_index = max(0.0, min(100.0, compliance_index))

        surveillance_posture = (
            "Routine Surveillance"
            if compliance_index >= 90 and open_cars == 0
            else ("Enhanced Surveillance" if compliance_index < 82 or open_cars >= 2 else "Targeted Monitoring")
        )

        scorecards.append({
            "operator_id": oid,
            "operator_name": op["name"],
            "aoc_number": op["aoc_number"],
            "cert_parts": op["cert_parts"],
            "total_occurrences": len(op_occ),
            "hours_flown": op_hours,
            "rate_per_10k_hrs": op_rate,
            "on_time_12_57_pct": op_on_time_12_57,
            "stats_on_time_pct": op_stats_on_time,
            "sms_audit_score": latest_sms_score,
            "open_findings": open_cars,
            "avg_risk_score": avg_risk,
            "compliance_index": compliance_index,
            "surveillance_posture": surveillance_posture,
        })

    return {
        "kpis": {
            "total_occurrences": total_occ,
            "open_occurrences": open_occ,
            "pending_triage": pending_triage,
            "high_risk_count": high_risk_count,
            "rule_12_57_on_time_pct": on_time_rate,
            "active_findings": active_findings,
            "total_hours_flown": total_hours,
            "total_passengers": total_passengers,
            "total_freight_tonnes": total_freight,
            "occurrence_rate_per_10k_hrs": occ_per_10k_hrs,
        },
        "by_category": by_category,
        "by_severity": by_severity,
        "by_rule_part": by_rule_part,
        "by_risk_band": by_risk_band,
        "operator_scorecards": scorecards,
    }


def create_occurrence(payload: Dict[str, Any]) -> Dict[str, Any]:
    conn = get_connection()
    cur = conn.cursor()

    submitted_at = datetime.now().strftime("%Y-%m-%d")
    eval_res = evaluate_part12_timelines(
        payload["form_type"],
        payload["severity"],
        payload["occurrence_date"],
        submitted_at,
        bool(payload.get("component_retained_14d")),
        bool(payload.get("wreckage_preserved")),
    )

    sev_map = {"Accident": 5, "Serious Incident": 4, "Incident": 2}
    s_score = sev_map.get(payload["severity"], 2)
    l_score = 3 if payload["severity"] in ("Accident", "Serious Incident") else 2
    risk_score, risk_band = compute_risk_matrix(l_score, s_score)

    next_num = (cur.execute("SELECT COALESCE(MAX(id), 0) FROM occurrences").fetchone()[0] or 0) + 1080
    caa_ref = f"CAA-{datetime.now().year}-{next_num}"

    cur.execute(
        """
        INSERT INTO occurrences (
            caa_ref, operator_id, form_type, occurrence_date, submitted_at,
            aircraft_reg, aircraft_type, aerodrome, phase_of_flight, rule_part,
            category, severity, ata_chapter, title, description, immediate_action,
            sms_hazard_id, component_retained_14d, wreckage_preserved,
            days_to_submit, rule_12_57_due, rule_12_59_due, on_time_12_57,
            compliance_flags, status, likelihood, severity_score, risk_score, risk_band
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            caa_ref,
            payload["operator_id"],
            payload["form_type"],
            payload["occurrence_date"],
            submitted_at,
            payload["aircraft_reg"].strip().upper(),
            payload.get("aircraft_type", "Unspecified").strip(),
            payload["aerodrome"].strip().upper(),
            payload.get("phase_of_flight", "Cruise / En-Route").strip(),
            payload.get("rule_part", "CAR Part 121").strip(),
            payload["category"].strip(),
            payload["severity"].strip(),
            payload.get("ata_chapter", "").strip(),
            payload["title"].strip(),
            payload["description"].strip(),
            payload.get("immediate_action", "").strip(),
            payload.get("sms_hazard_id", "").strip(),
            1 if payload.get("component_retained_14d") else 0,
            1 if payload.get("wreckage_preserved") else 0,
            eval_res["days_to_submit"],
            eval_res["rule_12_57_due_date"],
            eval_res["rule_12_59_due_date"],
            1 if eval_res["on_time_12_57"] else 0,
            json.dumps(eval_res["compliance_flags"]),
            "Submitted - Pending CAA Triage",
            l_score,
            s_score,
            risk_score,
            risk_band,
        ),
    )
    new_id = cur.lastrowid

    cur.execute(
        """
        INSERT INTO audit_log (timestamp, actor_profile, actor_name, action, target_ref, details)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            datetime.now().strftime("%Y-%m-%d %H:%M"),
            "AIRLINE_OPERATOR",
            payload.get("submitted_by", payload["operator_id"]),
            f"SUBMIT_{payload['form_type']}",
            caa_ref,
            f"Filed {payload['form_type']} ({payload['severity']}) for {payload['aircraft_reg'].upper()} at {payload['aerodrome']}. Rule 12.57 status: {eval_res['timeliness_status']}",
        ),
    )

    conn.commit()
    row = cur.execute("SELECT * FROM occurrences WHERE id = ?", (new_id,)).fetchone()
    conn.close()
    return _row_to_occurrence(row)


def review_occurrence(occ_id: int, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cur = conn.cursor()
    existing = cur.execute("SELECT * FROM occurrences WHERE id = ?", (occ_id,)).fetchone()
    if not existing:
        conn.close()
        return None

    l_val = int(payload.get("likelihood", existing["likelihood"]))
    s_val = int(payload.get("severity_score", existing["severity_score"]))
    risk_score, risk_band = compute_risk_matrix(l_val, s_val)
    status = payload.get("status", existing["status"]).strip()
    inspector_name = payload.get("inspector_name", "CAA Duty Inspector").strip()
    inspector_notes = payload.get("inspector_notes", "").strip()
    finding_issued = 1 if payload.get("finding_issued") else 0
    car_due = payload.get("corrective_action_due", "").strip()
    reviewed_at = datetime.now().strftime("%Y-%m-%d")

    cur.execute(
        """
        UPDATE occurrences
        SET status = ?, likelihood = ?, severity_score = ?, risk_score = ?,
            risk_band = ?, inspector_name = ?, inspector_notes = ?,
            finding_issued = ?, corrective_action_due = ?, reviewed_at = ?
        WHERE id = ?
        """,
        (
            status,
            l_val,
            s_val,
            risk_score,
            risk_band,
            inspector_name,
            inspector_notes,
            finding_issued,
            car_due,
            reviewed_at,
            occ_id,
        ),
    )

    cur.execute(
        """
        INSERT INTO audit_log (timestamp, actor_profile, actor_name, action, target_ref, details)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            datetime.now().strftime("%Y-%m-%d %H:%M"),
            "CAA_ANALYST",
            inspector_name,
            "CAA_SURVEILLANCE_REVIEW",
            existing["caa_ref"],
            f"Updated status to '{status}' | Risk: {risk_band} ({risk_score}/25) | CAR Finding: {'Yes' if finding_issued else 'No'}",
        ),
    )

    conn.commit()
    updated = cur.execute("SELECT * FROM occurrences WHERE id = ?", (occ_id,)).fetchone()
    conn.close()
    return _row_to_occurrence(updated)


def create_operating_stats(payload: Dict[str, Any]) -> Dict[str, Any]:
    conn = get_connection()
    cur = conn.cursor()

    submitted_at = datetime.now().strftime("%Y-%m-%d")
    due_date = payload.get("due_date") or (datetime.now() + timedelta(days=20)).strftime("%Y-%m-%d")
    on_time = 1 if submitted_at <= due_date else 0

    next_num = (cur.execute("SELECT COALESCE(MAX(id), 0) FROM operating_stats").fetchone()[0] or 0) + 101
    stat_ref = f"STAT-{datetime.now().year}-{next_num}"

    cur.execute(
        """
        INSERT INTO operating_stats (
            stat_ref, operator_id, reporting_period, return_schedule, rule_part,
            hours_flown, flights_a_to_b, flights_same_aerodrome, passengers_carried,
            freight_only_flights, freight_tonnes, submitted_at, due_date, on_time, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            stat_ref,
            payload["operator_id"],
            payload["reporting_period"].strip(),
            payload["return_schedule"].strip(),
            payload.get("rule_part", "CAR Part 12.151").strip(),
            float(payload["hours_flown"]),
            int(payload["flights_a_to_b"]),
            int(payload["flights_same_aerodrome"]),
            int(payload.get("passengers_carried", 0)),
            int(payload.get("freight_only_flights", 0)),
            float(payload.get("freight_tonnes", 0.0)),
            submitted_at,
            due_date,
            on_time,
            "Submitted — Pending CAA Verification",
        ),
    )
    new_id = cur.lastrowid

    cur.execute(
        """
        INSERT INTO audit_log (timestamp, actor_profile, actor_name, action, target_ref, details)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            datetime.now().strftime("%Y-%m-%d %H:%M"),
            "AIRLINE_OPERATOR",
            payload.get("submitted_by", payload["operator_id"]),
            "SUBMIT_PART12_151_STATS",
            stat_ref,
            f"Submitted {payload['reporting_period']} operating return: {payload['hours_flown']} hrs, {payload['flights_a_to_b']} A-to-B passenger flights.",
        ),
    )

    conn.commit()
    row = dict(cur.execute("SELECT * FROM operating_stats WHERE id = ?", (new_id,)).fetchone())
    conn.close()
    return row


def verify_operating_stats(stat_id: int, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cur = conn.cursor()
    existing = cur.execute("SELECT * FROM operating_stats WHERE id = ?", (stat_id,)).fetchone()
    if not existing:
        conn.close()
        return None

    status = payload.get("status", "Verified by CAA").strip()
    verified_by = payload.get("verified_by", "CAA Data & Intelligence Unit").strip()
    notes = payload.get("inspector_notes", "").strip()

    cur.execute(
        """
        UPDATE operating_stats
        SET status = ?, verified_by = ?, inspector_notes = ?
        WHERE id = ?
        """,
        (status, verified_by, notes, stat_id),
    )

    cur.execute(
        """
        INSERT INTO audit_log (timestamp, actor_profile, actor_name, action, target_ref, details)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            datetime.now().strftime("%Y-%m-%d %H:%M"),
            "CAA_ANALYST",
            verified_by,
            "VERIFY_STATS_RETURN",
            existing["stat_ref"],
            f"Status: {status}. {notes}",
        ),
    )

    conn.commit()
    row = dict(cur.execute("SELECT * FROM operating_stats WHERE id = ?", (stat_id,)).fetchone())
    conn.close()
    return row


def create_sms_declaration(payload: Dict[str, Any]) -> Dict[str, Any]:
    conn = get_connection()
    cur = conn.cursor()
    submitted_at = datetime.now().strftime("%Y-%m-%d")
    next_num = (cur.execute("SELECT COALESCE(MAX(id), 0) FROM sms_declarations").fetchone()[0] or 0) + 100
    decl_ref = f"SMS-{datetime.now().year}-{next_num:03d}"

    cur.execute(
        """
        INSERT INTO sms_declarations (
            decl_ref, operator_id, submission_type, rule_part, senior_person,
            summary, audit_score, open_cars, submitted_at, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            decl_ref,
            payload["operator_id"],
            payload["submission_type"].strip(),
            payload["rule_part"].strip(),
            payload["senior_person"].strip(),
            payload["summary"].strip(),
            int(payload.get("audit_score", 95)),
            int(payload.get("open_cars", 0)),
            submitted_at,
            "Under CAA Assessment",
        ),
    )
    new_id = cur.lastrowid

    cur.execute(
        """
        INSERT INTO audit_log (timestamp, actor_profile, actor_name, action, target_ref, details)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            datetime.now().strftime("%Y-%m-%d %H:%M"),
            "AIRLINE_OPERATOR",
            payload.get("submitted_by", payload["senior_person"].strip()),
            "SUBMIT_PART100_119",
            decl_ref,
            f"Filed {payload['submission_type']} ({payload['rule_part']}).",
        ),
    )

    conn.commit()
    row = dict(cur.execute("SELECT * FROM sms_declarations WHERE id = ?", (new_id,)).fetchone())
    conn.close()
    return row


def review_sms_declaration(decl_id: int, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cur = conn.cursor()
    existing = cur.execute("SELECT * FROM sms_declarations WHERE id = ?", (decl_id,)).fetchone()
    if not existing:
        conn.close()
        return None

    status = payload.get("status", "Accepted — Compliant").strip()
    inspector_name = payload.get("inspector_name", "CAA SMS Principal Advisor").strip()
    inspector_notes = payload.get("inspector_notes", "").strip()

    cur.execute(
        """
        UPDATE sms_declarations
        SET status = ?, inspector_name = ?, inspector_notes = ?
        WHERE id = ?
        """,
        (status, inspector_name, inspector_notes, decl_id),
    )

    cur.execute(
        """
        INSERT INTO audit_log (timestamp, actor_profile, actor_name, action, target_ref, details)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            datetime.now().strftime("%Y-%m-%d %H:%M"),
            "CAA_ANALYST",
            inspector_name,
            "REVIEW_PART100_119",
            existing["decl_ref"],
            f"SMS/Exposition status updated to '{status}'.",
        ),
    )

    conn.commit()
    row = dict(cur.execute("SELECT * FROM sms_declarations WHERE id = ?", (decl_id,)).fetchone())
    conn.close()
    return row
