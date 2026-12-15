# Civil Aviation Authority of New Zealand (CAA NZ) — Compliance & Regulatory Reporting Portal
**Te Mana Rererangi Tūmatanui o Aotearoa**

A full-stack compliance and regulatory reporting web application built around the **Civil Aviation Act 2023** and **New Zealand Civil Aviation Rules (NZCAR)**, featuring two dedicated operational profiles backed by a live SQLite database.

---

## Two Operational Profiles

### 1. Airline / Air Operator Portal (`AIRLINE`)
Designed for **Part 119 / 121 / 125 / 135 / 129** certificate holders (`Air New Zealand Ltd`, `Jetstar Airways NZ`, `Sounds Air Ltd`, `Air Chathams Ltd`):
- **Form CA005 & CA005D (CAR Part 12):** Submit occurrence, serious incident, accident, and technical/component defect reports with automated enforcement of:
  - **Rule 12.55 & Civil Aviation Act 2023:** Immediate ("as soon as practicable") notification alerts for accidents/serious incidents.
  - **Rule 12.57 (14-Day Limit):** Automatic 14-day deadline calculation and timeliness evaluation, plus mandatory **14-day defective component retention** verification on `CA005D` filings.
  - **Rule 12.59 (90-Day Investigation Window):** Automated 90-day investigation due tracking.
  - **Rule 12.101:** Wreckage, flight recorder, and records preservation attestation for accidents.
- **Operating Statistics Return (CAR Part 12 Subpart D — Rule 12.151):** Submit quarterly (Table 2: Hire or Reward) or annual (Table 3) hours flown, A-to-B passenger flights, same-aerodrome flights without intermediate landing, passenger counts, and freight tonnage.
- **SMS & Exposition Compliance (CAR Part 100 & Part 119):** File quarterly SMS safety assurance attestations, internal audit scores, open CAR counts, Senior Person updates, and Exposition amendments.
- **Submission Docket & CAA Feedback:** Real-time visibility into statutory countdowns, risk scores, and CAA Inspector findings/CARs.

### 2. CAA NZ Regulatory Analysis & Surveillance Portal (`CAA_ANALYST`)
Designed for CAA NZ Operations Inspectors, Airworthiness Inspectors, and Safety Intelligence Analysts:
- **Safety Intelligence & Scorecards:** Executive KPIs, hazard category breakdown, CAA 5×5 Risk Matrix distribution, exposure-normalized occurrence rates (per 10,000 flight hours combining Part 12 + Rule 12.151 returns), NZCAR rule part distribution, and operator compliance scorecards (`Routine Surveillance`, `Targeted Monitoring`, `Enhanced Surveillance`).
- **Occurrence Triage & Inspector Review:** Inspect submitted `CA005`/`CA005D` filings, assign **5×5 Risk Matrix** ratings (Likelihood × Severity), issue formal **Part 100/119 CAR Findings**, and record regulatory assessments that immediately sync back to the airline's docket.
- **Verification & NZCAR Rulebook:** Verify Rule 12.151 statistical returns, assess Part 100/119 SMS filings, browse the NZCAR statutory rulebook, export occurrences to CSV (`/api/export/occurrences.csv`), and inspect the immutable audit trail.

---

## Authentication, Login Gateway & User Management
- **Role-Separated Login Gateway:** Users sign in selecting either **Profile 1: Airline / Air Operator** or **Profile 2: CAA NZ Analyst** (backed by salted PBKDF2-HMAC-SHA256 password hashing and SQLite-persisted session tokens).
- **Add New Users to Either Profile:**
  - Use the **Add / Register New User** tab on the Login page to create new Airline Operator users (linked to any AOC holder) or CAA NZ Inspector / Analyst users.
  - Inside the portal, click **Users & Add User** in the header to inspect registered users, add new accounts, or (as a CAA NZ Analyst) activate/deactivate accounts across both profiles.
- **Seeded Demo Accounts:**
  - **Profile 1 (Airline):** `airnz.safety` (`CAA-AirNZ-2026`), `sounds.sms` (`CAA-Sounds-2026`), `jetstar.nz` (`CAA-Jetstar-2026`), `chathams.ops` (`CAA-Chathams-2026`)
  - **Profile 2 (CAA NZ):** `h.thompson`, `r.tewhare`, `a.ngata` (`CAA-Inspector-2026`)

---

## Quick Start

```bash
python server.py
```

Open **http://localhost:5050** in your browser.
