"""
New Zealand Civil Aviation Rules (NZCAR) & Civil Aviation Act 2023
Statutory Validation, Deadline Calculation, and Risk Matrix Engine.
"""

from datetime import datetime, timedelta
from typing import Dict, Any, List, Tuple


NZ_AVIATION_RULES_REFERENCE: List[Dict[str, Any]] = [
    {
        "code": "CA Act 2023",
        "title": "Civil Aviation Act 2023",
        "category": "Primary Legislation",
        "summary": (
            "Primary statutory framework governing civil aviation safety, security, "
            "and participant duties in New Zealand (replacing the 1990 Act). "
            "Requires mandatory notification 'as soon as practicable' for accidents and "
            "establishes continuous participant safety accountability."
        ),
        "key_obligations": [
            "Notify CAA of accidents and serious safety events as soon as practicable.",
            "Maintain safe systems, airworthy aircraft, and competent personnel.",
            "Cooperate with CAA Director safety inspections and statutory audits."
        ],
        "reference_url": "https://www.aviation.govt.nz/rules/civil-aviation-act-2023/"
    },
    {
        "code": "CAR Part 12",
        "title": "Part 12 — Accidents, Incidents, and Statistics",
        "category": "Occurrence & Statistical Reporting",
        "summary": (
            "Prescribes mandatory notification, investigation, site preservation, and "
            "statistical reporting obligations across all NZ aviation participants."
        ),
        "key_obligations": [
            "Rule 12.55: Immediate / 'as soon as practicable' notification of serious incidents or immediate hazards.",
            "Rule 12.57: Full occurrence or defect details (CA005 / CA005D) submitted within 14 days.",
            "Rule 12.57 (Defects): Retain defective product/component for at least 14 days after reporting unless CAA releases.",
            "Rule 12.59: Certificate holder internal investigation & final report submitted within 90 days.",
            "Rule 12.101: Preserve aircraft wreckage, contents, and records following an accident.",
            "Rule 12.151 (Subpart D): Submit aircraft operating statistics (hours flown, passenger flights, freight tonnage) quarterly (Table 2: Hire or Reward) or annually (Table 3)."
        ],
        "reference_url": "https://www.aviation.govt.nz/rules/rule-part/show/12/"
    },
    {
        "code": "CAR Part 100",
        "title": "Part 100 — Safety Management (SMS)",
        "category": "Safety Management System",
        "summary": (
            "Requires certified organisations (Parts 119, 139, 145, 171–175, etc.) to operate "
            "an integrated Safety Management System built on four ICAO/CAA pillars."
        ),
        "key_obligations": [
            "Safety Policy & Objectives with senior executive accountability and Just Culture.",
            "Proactive Hazard Identification and Risk Management linked to Part 12 occurrence trends.",
            "Safety Assurance via internal quality audits, SPIs, and corrective action tracking.",
            "Safety Promotion, training, and cross-organisational safety communication."
        ],
        "reference_url": "https://www.aviation.govt.nz/rules/rule-part/show/100/"
    },
    {
        "code": "CAR Part 119",
        "title": "Part 119 — Air Operator — Certification",
        "category": "Air Operator Certification",
        "summary": (
            "Establishes certification standards, Senior Persons requirements, and Exposition "
            "control for NZ commercial air transport operators (Parts 121, 125, and 135)."
        ),
        "key_obligations": [
            "Maintain an approved AOC Exposition detailing organisation structure, SMS, and Maintenance Control.",
            "Ensure Chief Executive, Safety Manager, Maintenance Controller, and Chief Pilot meet fit-and-proper-person standards.",
            "File exposition amendments and Senior Person changes with the CAA Director."
        ],
        "reference_url": "https://www.aviation.govt.nz/rules/rule-part/show/119/"
    },
    {
        "code": "CAR Part 121",
        "title": "Part 121 — Air Operations — Large Aeroplanes",
        "category": "Airline Operations",
        "summary": (
            "Governs air transport operations using aeroplanes with >30 passenger seats "
            "or >3,410 kg payload (scheduled domestic & international airlines)."
        ),
        "key_obligations": [
            "Strict flight & duty time / Fatigue Risk Management (FRMS) compliance.",
            "Minimum Equipment List (MEL) dispatch governance and FDM/FOQA flight data monitoring.",
            "Cabin safety, dangerous goods (Part 92), and ETOPS / EDTO surveillance."
        ],
        "reference_url": "https://www.aviation.govt.nz/rules/rule-part/show/121/"
    },
    {
        "code": "CAR Part 125 / 135",
        "title": "Part 125 (Medium) & Part 135 (Small / Helicopters)",
        "category": "Regional & General Air Transport",
        "summary": (
            "Prescribes operating rules for medium aeroplanes (10–30 seats, Part 125) "
            "and helicopters / small aeroplanes (≤9 seats, Part 135)."
        ),
        "key_obligations": [
            "Operating minima, single-pilot IFR / VFR requirements, and weight & balance controls.",
            "Mandatory quarterly Rule 12.151 stats distinguishing A-to-B vs same-aerodrome scenic flights."
        ],
        "reference_url": "https://www.aviation.govt.nz/rules/rule-part/show/125/"
    },
    {
        "code": "CAR Part 129",
        "title": "Part 129 — Foreign Air Transport Operator — Certification",
        "category": "Foreign Operators",
        "summary": (
            "Regulates foreign airlines operating commercial air transport to, from, "
            "or within New Zealand under ICAO Annex 6 oversight."
        ),
        "key_obligations": [
            "Hold valid Foreign Air Operator Certificate (FAOC) and Operations Specifications.",
            "Notify CAA NZ of occurrences in NZ airspace under Part 12 and maintain current home-state AOC."
        ],
        "reference_url": "https://www.aviation.govt.nz/rules/rule-part/show/129/"
    },
    {
        "code": "CAR Part 43 / 145",
        "title": "Part 43 (Maintenance) & Part 145 (Maintenance Organisations)",
        "category": "Airworthiness & Continuing Maintenance",
        "summary": (
            "Governs maintenance performance, Release-to-Service certification, Airworthiness "
            "Directives (Part 39), and approved Maintenance Organisations (Part 145)."
        ),
        "key_obligations": [
            "Certify Release-to-Service only when aircraft/component conforms to type design and ADs.",
            "Report major airworthiness defects on Form CA005D within 14 days and quarantine failed parts for 14 days."
        ],
        "reference_url": "https://www.aviation.govt.nz/rules/rule-part/show/43/"
    }
]


NZ_AERODROMES: List[Dict[str, str]] = [
    {"icao": "NZAA", "name": "Auckland Airport"},
    {"icao": "NZWN", "name": "Wellington Airport"},
    {"icao": "NZCH", "name": "Christchurch Airport"},
    {"icao": "NZQN", "name": "Queenstown Airport"},
    {"icao": "NZDN", "name": "Dunedin Airport"},
    {"icao": "NZTG", "name": "Tauranga Airport"},
    {"icao": "NZHN", "name": "Hamilton Airport"},
    {"icao": "NZNP", "name": "New Plymouth Airport"},
    {"icao": "NZNR", "name": "Napier / Hawke's Bay Airport"},
    {"icao": "NZNS", "name": "Nelson Airport"},
    {"icao": "NZPM", "name": "Palmerston North Airport"},
    {"icao": "NZNV", "name": "Invercargill Airport"},
    {"icao": "NZWB", "name": "Woodbourne / Blenheim Airport"},
    {"icao": "NZCI", "name": "Chatham Islands / Tuuta Airport"},
    {"icao": "ENROUTE", "name": "En-Route / NZFIR Airspace"},
]


ATA_CHAPTERS: List[str] = [
    "ATA 21 — Air Conditioning / Pressurisation",
    "ATA 24 — Electrical Power",
    "ATA 27 — Flight Controls",
    "ATA 28 — Fuel System",
    "ATA 29 — Hydraulic Power",
    "ATA 30 — Ice & Rain Protection",
    "ATA 32 — Landing Gear & Brakes",
    "ATA 34 — Navigation / Avionics",
    "ATA 52/53 — Doors & Fuselage Structure",
    "ATA 71/72 — Powerplant / Turbine Engine",
    "ATA 61 — Propellers / Rotors",
    "Other / General Airframe"
]


def parse_iso_date(date_str: str) -> datetime:
    """Parses YYYY-MM-DD or full ISO timestamp safely."""
    clean = (date_str or "").strip()
    if len(clean) >= 10:
        clean = clean[:10]
    return datetime.strptime(clean, "%Y-%m-%d")


def evaluate_part12_timelines(
    form_type: str,
    severity: str,
    occurrence_date: str,
    submitted_at: str,
    component_retained_14d: bool = False,
    wreckage_preserved: bool = False,
) -> Dict[str, Any]:
    """
    Evaluates statutory compliance against NZCAR Part 12 (Rules 12.55, 12.57, 12.59, 12.101)
    and the Civil Aviation Act 2023.
    """
    occ_dt = parse_iso_date(occurrence_date)
    sub_dt = parse_iso_date(submitted_at)

    days_elapsed = max(0, (sub_dt - occ_dt).days)
    rule_12_57_due = occ_dt + timedelta(days=14)
    rule_12_59_due = occ_dt + timedelta(days=90)

    is_accident_or_serious = severity in ("Accident", "Serious Incident")
    rule_12_55_required = is_accident_or_serious

    flags: List[str] = []
    timeliness_status = "Compliant (Within 14 Days)"

    if days_elapsed > 14:
        timeliness_status = f"Late Filing (+{days_elapsed - 14}d past Rule 12.57 14-day limit)"
        flags.append(f"CAR 12.57 Breach: Filed {days_elapsed} days after occurrence (14-day limit).")

    if is_accident_or_serious and days_elapsed > 1:
        flags.append(
            "CAR 12.55 / Act 2023 Notice: Accidents & serious incidents require notification 'as soon as practicable' (immediate / <24h)."
        )

    if severity == "Accident" and not wreckage_preserved:
        flags.append("CAR 12.101 Warning: Wreckage & records preservation confirmation not checked.")

    if form_type == "CA005D" and not component_retained_14d:
        flags.append("CAR 12.57 Defect Rule: Defective component must be retained for >=14 days post-submission.")

    return {
        "days_to_submit": days_elapsed,
        "rule_12_55_immediate_required": rule_12_55_required,
        "rule_12_57_due_date": rule_12_57_due.strftime("%Y-%m-%d"),
        "rule_12_59_due_date": rule_12_59_due.strftime("%Y-%m-%d"),
        "on_time_12_57": days_elapsed <= 14,
        "timeliness_status": timeliness_status,
        "compliance_flags": flags,
        "statutory_compliant": len(flags) == 0,
    }


def compute_risk_matrix(likelihood: int, severity_score: int) -> Tuple[int, str]:
    """
    Computes CAA / ICAO 5x5 Safety Risk Matrix score (1..25) and band.
    """
    l_val = max(1, min(5, int(likelihood)))
    s_val = max(1, min(5, int(severity_score)))
    score = l_val * s_val
    if score >= 16:
        band = "Critical"
    elif score >= 10:
        band = "High"
    elif score >= 5:
        band = "Medium"
    else:
        band = "Low"
    return score, band


def validate_occurrence_payload(payload: Dict[str, Any]) -> Tuple[bool, str]:
    """Validates an airline CA005 or CA005D submission against mandatory NZCAR Part 12 fields."""
    required = ["operator_id", "form_type", "occurrence_date", "aircraft_reg", "aerodrome", "category", "severity", "title", "description"]
    for field in required:
        val = str(payload.get(field, "")).strip()
        if not val:
            return False, f"Missing required NZCAR Part 12 field: {field}"

    form_type = payload.get("form_type", "")
    if form_type not in ("CA005", "CA005D"):
        return False, "form_type must be CA005 (Occurrence) or CA005D (Defect Report)."

    reg = str(payload.get("aircraft_reg", "")).strip().upper()
    if len(reg) < 3:
        return False, "Aircraft registration must be a valid tail mark (e.g., ZK-NZQ or VH-VQA)."

    try:
        occ_dt = parse_iso_date(payload["occurrence_date"])
        if occ_dt.date() > datetime.now().date() + timedelta(days=1):
            return False, "Occurrence date cannot be in the future."
    except ValueError:
        return False, "occurrence_date must be formatted YYYY-MM-DD."

    if form_type == "CA005D" and not payload.get("component_retained_14d"):
        return False, "Under CAR Part 12 (Rule 12.57), you must confirm 14-day retention of the defective product/component."

    if payload.get("severity") == "Accident" and not payload.get("wreckage_preserved"):
        return False, "Under CAR Rule 12.101, you must confirm aircraft wreckage, contents, and records preservation."

    return True, "Valid"


def validate_operating_stats_payload(payload: Dict[str, Any]) -> Tuple[bool, str]:
    """Validates CAR Part 12 Subpart D (Rule 12.151) aircraft operating statistics."""
    required = ["operator_id", "reporting_period", "return_schedule", "hours_flown", "flights_a_to_b", "flights_same_aerodrome"]
    for field in required:
        if payload.get(field) is None or str(payload.get(field)).strip() == "":
            return False, f"Missing required Rule 12.151 Table 1 field: {field}"

    try:
        hours = float(payload["hours_flown"])
        a_to_b = int(payload["flights_a_to_b"])
        same_ad = int(payload["flights_same_aerodrome"])
        passengers = int(payload.get("passengers_carried", 0))
        freight_flights = int(payload.get("freight_only_flights", 0))
        freight_tonnes = float(payload.get("freight_tonnes", 0.0))
        if min(hours, a_to_b, same_ad, passengers, freight_flights, freight_tonnes) < 0:
            return False, "Statistical quantities cannot be negative."
    except (TypeError, ValueError):
        return False, "Hours, flights, passengers, and freight figures must be valid numbers."

    return True, "Valid"


def validate_sms_declaration_payload(payload: Dict[str, Any]) -> Tuple[bool, str]:
    """Validates CAR Part 100 SMS & Part 119 AOC Compliance submission."""
    required = ["operator_id", "submission_type", "rule_part", "senior_person", "summary"]
    for field in required:
        if not str(payload.get(field, "")).strip():
            return False, f"Missing required Part 100/119 compliance field: {field}"
    return True, "Valid"
