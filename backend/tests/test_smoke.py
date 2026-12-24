"""End-to-end API & RBAC verification suite for NyayaSaathi.
Run against the live backend or via FastAPI TestClient."""

import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.main import app
from fastapi.testclient import TestClient  # requires httpx

client = TestClient(app)


def login(email: str, password: str = "DemoUser@2026") -> str:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, f"Login failed for {email}: {r.text}"
    return r.json()["access_token"]


def run_all():
    with TestClient(app) as c:
        # 1. Health
        assert c.get("/api/v1/health").status_code == 200

        # 2. Roles & self-registration guard
        roles_r = c.get("/api/v1/users/roles")
        assert roles_r.status_code == 200 and len(roles_r.json()["roles"]) == 10
        bad_reg = c.post("/api/v1/auth/register", json={
            "email": "hack@example.com", "password": "Password123", "full_name": "Bad", "role": "admin"
        })
        assert bad_reg.status_code == 403, f"Admin self-reg should be 403, got {bad_reg.status_code}"

        # 3. Log in across roles
        def tok(email):
            r = c.post("/api/v1/auth/login", json={"email": email, "password": "DemoUser@2026"})
            assert r.status_code == 200, r.text
            return {"Authorization": f"Bearer {r.json()['access_token']}"}

        buyer_h = tok("buyer@nyayasaathi.demo")
        citizen_h = tok("citizen@nyayasaathi.demo")
        adv_h = tok("advocate@nyayasaathi.demo")
        govt_h = tok("govt@nyayasaathi.demo")
        dept_h = tok("dept@nyayasaathi.demo")
        admin_h = tok("admin@nyayasaathi.demo")

        # 4. Strict RBAC isolation tests
        assert c.get("/api/v1/govt-compliance/orders", headers=citizen_h).status_code == 403
        assert c.get("/api/v1/admin/audit-logs", headers=citizen_h).status_code == 403
        assert c.get("/api/v1/govt-compliance/orders", headers=govt_h).status_code == 200
        assert c.get("/api/v1/govt-compliance/orders", headers=dept_h).status_code == 200

        # 5. Citizen creates a private case -> Govt officer MUST get 403
        case_r = c.post("/api/v1/cases", headers=citizen_h, json={
            "title": "Smoke Test Private Case", "category": "threats", "district": "Mysuru"
        })
        assert case_r.status_code == 201
        case_id = case_r.json()["id"]
        assert c.get(f"/api/v1/cases/{case_id}", headers=govt_h).status_code == 403
        assert c.get(f"/api/v1/cases/{case_id}", headers=adv_h).status_code == 403
        assert c.get(f"/api/v1/cases/{case_id}", headers=citizen_h).status_code == 200

        # 6. Upload two documents & compare
        doc_a = c.post("/api/v1/documents/upload", headers=buyer_h, files={
            "file": ("sale_deed_sample.txt", io.BytesIO(b"SALE DEED\nSurvey No: 42/2\nExtent: 2400 sq.ft\nVendor: Demo Seller X\nRegistration No: SRO-2024-111"), "text/plain")
        })
        doc_b = c.post("/api/v1/documents/upload", headers=buyer_h, files={
            "file": ("rtc_pahani_sample.txt", io.BytesIO(b"RTC Pahani Record of Rights\nSurvey No: 42/3\nExtent: 1800 sq.ft\nVendor: Other Person"), "text/plain")
        })
        assert doc_a.status_code == 201 and doc_b.status_code == 201
        da_id, db_id = doc_a.json()["id"], doc_b.json()["id"]

        # Advocate CANNOT read unshared doc
        assert c.get(f"/api/v1/documents/{da_id}", headers=adv_h).status_code == 403

        # Compare detects mismatches
        cmp_r = c.post("/api/v1/documents/compare", headers=buyer_h, json={"doc_a_id": da_id, "doc_b_id": db_id})
        assert cmp_r.status_code == 200
        assert any(d["status"] == "mismatch" for d in cmp_r.json()["differences"])

        # 7. Demo land project duplicate-sale risk check & HTML report
        lp_list = c.get("/api/v1/land/projects", headers=buyer_h).json()["projects"]
        assert len(lp_list) >= 1
        lp_id = lp_list[0]["id"]
        det = c.get(f"/api/v1/land/projects/{lp_id}", headers=buyer_h).json()
        assert any(f["severity"] == "red" for f in det["risk_flags"]), "Expected duplicate-sale red flag on demo plot"
        rep_r = c.get(f"/api/v1/land/projects/{lp_id}/report?format=html", headers=buyer_h)
        assert rep_r.status_code == 200 and "NyayaSaathi" in rep_r.text

        # 8. GPS lookup never guesses survey/owner
        gps_r = c.post("/api/v1/gps/identify", headers=buyer_h, json={"latitude": 17.3297, "longitude": 76.8343, "input_method": "lat_lng"})
        assert gps_r.status_code == 200
        assert gps_r.json()["matched_parcel"]["survey_number"] is None
        assert gps_r.json()["matched_parcel"]["owner_name"] is None

        # 9. Digital Advocate RAG & Draft
        ai_r = c.post("/api/v1/advocate-ai/ask", headers=citizen_h, json={"question": "Someone sold the same land to two people", "language": "kn"})
        assert ai_r.status_code == 200 and len(ai_r.json()["result"]["relevant_laws"]) >= 1
        conv_id = ai_r.json()["conversation_id"]
        draft_r = c.post(f"/api/v1/advocate-ai/conversations/{conv_id}/draft", headers=citizen_h)
        assert draft_r.status_code == 200 and "DRAFT ONLY" in draft_r.json()["draft"]

        # 10. Laws, Sample Library (27 types), Student topics, Simulation
        assert len(c.get("/api/v1/documents/library/samples").json()["samples"]) == 27
        assert len(c.get("/api/v1/laws?q=theft").json()["laws"]) >= 1
        sim_r = c.post("/api/v1/simulation/run", headers=citizen_h, json={
            "title": "Test Sim", "category": "property_dispute", "facts_text": "Two sale deeds reference overlapping survey area."
        })
        assert sim_r.status_code == 201 and len(sim_r.json()["analysis"]["roles"]) == 6

        # 11. Audit logs recorded denials (403)
        logs = c.get("/api/v1/admin/audit-logs?limit=50", headers=admin_h).json()["logs"]
        assert any(l["action"] == "ACCESS_DENIED" for l in logs)

        # Clean up uploaded smoke test docs
        c.delete(f"/api/v1/documents/{da_id}", headers=buyer_h)
        c.delete(f"/api/v1/documents/{db_id}", headers=buyer_h)

        print("ALL 11 END-TO-END & RBAC VERIFICATION SUITES PASSED!")


if __name__ == "__main__":
    run_all()
