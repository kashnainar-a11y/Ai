"""
CAA NZ Compliance & Regulatory Reporting Server
Serves the web application (static/) and authenticated REST APIs backed by SQLite + NZCAR rules engine.
"""

import csv
import io
import json
import mimetypes
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional
from urllib.parse import parse_qs, urlparse

from caa_rules import (
    ATA_CHAPTERS,
    NZ_AERODROMES,
    NZ_AVIATION_RULES_REFERENCE,
    validate_occurrence_payload,
    validate_operating_stats_payload,
    validate_sms_declaration_payload,
)
from database import (
    authenticate_user,
    create_occurrence,
    create_operating_stats,
    create_session_for_user,
    create_sms_declaration,
    create_user,
    delete_session,
    fetch_bootstrap_data,
    fetch_public_operators,
    get_user_by_token,
    init_db,
    list_users,
    review_occurrence,
    review_sms_declaration,
    toggle_user_status,
    verify_operating_stats,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")


class CAAComplianceHandler(BaseHTTPRequestHandler):
    """HTTP Request Handler for CAA NZ Airline & Authority Portals."""

    def _send_json(self, data: object, status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def _extract_token(self) -> str:
        auth = self.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            return auth[7:].strip()
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        if "token" in qs and qs["token"]:
            return qs["token"][0].strip()
        return self.headers.get("X-Session-Token", "").strip()

    def _require_auth(self, required_profile: Optional[str] = None) -> Optional[dict]:
        token = self._extract_token()
        user = get_user_by_token(token)
        if not user:
            self._send_json({"error": "Authentication required. Please sign in."}, status=401)
            return None
        if required_profile and user["profile_type"] != required_profile:
            self._send_json(
                {"error": f"Access denied: requires {required_profile} profile authority."},
                status=403,
            )
            return None
        return user

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Session-Token")
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/health":
            self._send_json({"status": "ok", "agency": "CAA NZ - Te Mana Rererangi Tūmatanui o Aotearoa"})
            return

        if path == "/api/public/operators":
            self._send_json({"operators": fetch_public_operators()})
            return

        if path == "/api/auth/me":
            user = self._require_auth()
            if not user:
                return
            self._send_json({"user": user})
            return

        if path == "/api/users":
            user = self._require_auth()
            if not user:
                return
            if user["profile_type"] == "CAA_ANALYST":
                self._send_json({"users": list_users()})
            else:
                self._send_json({"users": list_users(operator_id=user["operator_id"])})
            return

        if path == "/api/bootstrap":
            user = self._require_auth()
            if not user:
                return
            data = fetch_bootstrap_data(user)
            data["current_user"] = user
            data["rules_reference"] = NZ_AVIATION_RULES_REFERENCE
            data["aerodromes"] = NZ_AERODROMES
            data["ata_chapters"] = ATA_CHAPTERS
            self._send_json(data)
            return

        if path == "/api/export/occurrences.csv":
            user = self._require_auth()
            if not user:
                return
            data = fetch_bootstrap_data(user)
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow([
                "CAA Ref", "Operator", "AOC", "Form Type", "Occurrence Date", "Submitted Date",
                "Days to Submit", "Rule 12.57 On-Time", "Rule 12.59 Due", "Aircraft Reg",
                "Aerodrome", "Rule Part", "Category", "Severity", "Risk Band", "Risk Score",
                "Status", "Finding Issued", "Inspector"
            ])
            for o in data["occurrences"]:
                writer.writerow([
                    o["caa_ref"], o["operator_name"], o["aoc_number"], o["form_type"],
                    o["occurrence_date"], o["submitted_at"], o["days_to_submit"],
                    "Compliant" if o["on_time_12_57"] else "Late", o["rule_12_59_due"],
                    o["aircraft_reg"], o["aerodrome"], o["rule_part"], o["category"],
                    o["severity"], o["risk_band"], o["risk_score"], o["status"],
                    "Yes" if o["finding_issued"] else "No", o["inspector_name"]
                ])
            csv_bytes = output.getvalue().encode("utf-8-sig")
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="caa_nz_compliance_occurrences.csv"')
            self.send_header("Content-Length", str(len(csv_bytes)))
            self.end_headers()
            self.wfile.write(csv_bytes)
            return

        # Static file serving
        rel_path = "index.html" if path in ("/", "") else path.lstrip("/")
        safe_path = os.path.normpath(os.path.join(STATIC_DIR, rel_path))
        if not safe_path.startswith(STATIC_DIR) or not os.path.isfile(safe_path):
            self._send_json({"error": "Not found"}, status=404)
            return

        mime, _ = mimetypes.guess_type(safe_path)
        with open(safe_path, "rb") as f:
            content = f.read()
        self.send_response(200)
        self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        try:
            payload = self._read_json_body()
        except json.JSONDecodeError:
            self._send_json({"error": "Invalid JSON payload"}, status=400)
            return

        if path == "/api/auth/login":
            token, user, msg = authenticate_user(
                payload.get("username", ""),
                payload.get("password", ""),
                payload.get("expected_profile") or None,
            )
            if not token or not user:
                self._send_json({"error": msg}, status=401)
                return
            self._send_json({"message": "Authenticated", "token": token, "user": user})
            return

        if path == "/api/auth/register":
            user, msg = create_user(payload, actor_name="Portal Self-Registration")
            if not user:
                self._send_json({"error": msg}, status=400)
                return
            token = create_session_for_user(user["id"])
            self._send_json({"message": "Account registered and signed in.", "token": token, "user": user}, status=201)
            return

        if path == "/api/auth/logout":
            token = self._extract_token()
            delete_session(token)
            self._send_json({"message": "Signed out."})
            return

        if path == "/api/users":
            actor = self._require_auth()
            if not actor:
                return
            # Airline users can only provision colleagues under their own AOC
            if actor["profile_type"] == "AIRLINE":
                if payload.get("profile_type") != "AIRLINE":
                    self._send_json(
                        {"error": "Airline accounts can only add users to their own Airline AOC profile."},
                        status=403,
                    )
                    return
                payload["operator_id"] = actor["operator_id"]

            new_user, msg = create_user(payload, actor_name=f"{actor['full_name']} ({actor['username']})")
            if not new_user:
                self._send_json({"error": msg}, status=400)
                return
            self._send_json({"message": f"User '{new_user['username']}' added.", "user": new_user}, status=201)
            return

        if path == "/api/occurrences":
            user = self._require_auth()
            if not user:
                return
            if user["profile_type"] == "AIRLINE":
                payload["operator_id"] = user["operator_id"]
            payload["submitted_by"] = f"{user['full_name']} ({user['username']})"

            ok, msg = validate_occurrence_payload(payload)
            if not ok:
                self._send_json({"error": msg}, status=400)
                return
            record = create_occurrence(payload)
            self._send_json({"message": "CA005/CA005D filed with CAA NZ.", "record": record}, status=201)
            return

        if path == "/api/operating-stats":
            user = self._require_auth()
            if not user:
                return
            if user["profile_type"] == "AIRLINE":
                payload["operator_id"] = user["operator_id"]
            payload["submitted_by"] = f"{user['full_name']} ({user['username']})"

            ok, msg = validate_operating_stats_payload(payload)
            if not ok:
                self._send_json({"error": msg}, status=400)
                return
            record = create_operating_stats(payload)
            self._send_json({"message": "CAR Part 12.151 statistical return submitted.", "record": record}, status=201)
            return

        if path == "/api/sms-compliance":
            user = self._require_auth()
            if not user:
                return
            if user["profile_type"] == "AIRLINE":
                payload["operator_id"] = user["operator_id"]
            payload["submitted_by"] = f"{user['full_name']} ({user['username']})"

            ok, msg = validate_sms_declaration_payload(payload)
            if not ok:
                self._send_json({"error": msg}, status=400)
                return
            record = create_sms_declaration(payload)
            self._send_json({"message": "Part 100/119 compliance filing submitted.", "record": record}, status=201)
            return

        self._send_json({"error": "Endpoint not found"}, status=404)

    def do_PATCH(self) -> None:
        path = urlparse(self.path).path
        try:
            payload = self._read_json_body()
        except json.JSONDecodeError:
            self._send_json({"error": "Invalid JSON payload"}, status=400)
            return

        m_user = re.match(r"^/api/users/(\d+)/status$", path)
        if m_user:
            user = self._require_auth(required_profile="CAA_ANALYST")
            if not user:
                return
            target_id = int(m_user.group(1))
            if target_id == user["id"] and not payload.get("is_active", True):
                self._send_json({"error": "You cannot deactivate your own active session account."}, status=400)
                return
            updated = toggle_user_status(target_id, bool(payload.get("is_active", True)), user["full_name"])
            if not updated:
                self._send_json({"error": "User not found"}, status=404)
                return
            self._send_json({"message": "User status updated.", "user": updated})
            return

        m_occ = re.match(r"^/api/occurrences/(\d+)/review$", path)
        if m_occ:
            user = self._require_auth(required_profile="CAA_ANALYST")
            if not user:
                return
            payload["inspector_name"] = f"{user['full_name']} ({user['role_title']})"
            updated = review_occurrence(int(m_occ.group(1)), payload)
            if not updated:
                self._send_json({"error": "Occurrence not found"}, status=404)
                return
            self._send_json({"message": "CAA Surveillance review saved.", "record": updated})
            return

        m_stat = re.match(r"^/api/operating-stats/(\d+)/verify$", path)
        if m_stat:
            user = self._require_auth(required_profile="CAA_ANALYST")
            if not user:
                return
            payload["verified_by"] = f"{user['full_name']} ({user['role_title']})"
            updated = verify_operating_stats(int(m_stat.group(1)), payload)
            if not updated:
                self._send_json({"error": "Statistical return not found"}, status=404)
                return
            self._send_json({"message": "Statistical return verified.", "record": updated})
            return

        m_sms = re.match(r"^/api/sms-compliance/(\d+)/review$", path)
        if m_sms:
            user = self._require_auth(required_profile="CAA_ANALYST")
            if not user:
                return
            payload["inspector_name"] = f"{user['full_name']} ({user['role_title']})"
            updated = review_sms_declaration(int(m_sms.group(1)), payload)
            if not updated:
                self._send_json({"error": "SMS declaration not found"}, status=404)
                return
            self._send_json({"message": "Part 100/119 assessment updated.", "record": updated})
            return

        self._send_json({"error": "Endpoint not found"}, status=404)

    def log_message(self, fmt: str, *args: object) -> None:
        print(f"[CAA-NZ] {self.address_string()} - {fmt % args}")


def run_server() -> None:
    init_db()
    port = int(os.environ.get("PORT", 5050))
    server = ThreadingHTTPServer(("0.0.0.0", port), CAAComplianceHandler)
    print("=" * 64)
    print("  CAA NZ — Te Mana Rererangi Tūmatanui o Aotearoa")
    print("  Compliance & Regulatory Reporting Portal")
    print(f"  Listening on http://localhost:{port}")
    print("=" * 64)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down CAA NZ portal server...")
        server.server_close()


if __name__ == "__main__":
    run_server()
