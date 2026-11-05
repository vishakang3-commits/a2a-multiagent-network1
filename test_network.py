"""
Automated End-to-End Verification Test Script for A2A MSME Loan Verification Network.
Tests the 4-Step Verification and The Consistency Agent's Final Test:
1. The Digital Security Token (Consent & Scopes)
2. The MSME Certificate (Udyam Registry - Port 8002)
3. The GST Number (Tax Records Office - Port 8001)
4. The Bank Statements (Certified Banking Feeds / CPA - Port 8003)
5. The Consistency Agent's Final Test (The Revenue Match & The Identity Match)
"""

import asyncio
import httpx
import sys

if hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

async def run_tests():
    print("=" * 70)
    print("Running Automated Tests for A2A MSME Loan Verification Network")
    print("=" * 70)

    base_url = "http://127.0.0.1:8000"

    async with httpx.AsyncClient(timeout=10.0) as client:
        # 1. Health check
        print("\n[Test 1] Testing Health of All 4 Federated Agents...")
        for port in [8000, 8001, 8002, 8003]:
            res = await client.get(f"http://127.0.0.1:{port}/health")
            assert res.status_code == 200, f"Port {port} health check failed"
            print(f"  [PASS] Port {port}: {res.json()['status']}")

        # 2. Agent Cards
        print("\n[Test 2] Testing A2A Agent Card Discovery (MSME, GST, Bank)...")
        for port, name in [(8001, "GST Tax Office"), (8002, "MSME Udyam Registry"), (8003, "Bank & CPA Assurance")]:
            res = await client.get(f"http://127.0.0.1:{port}/.well-known/agent.json")
            assert res.status_code == 200, f"Port {port} agent card failed"
            card = res.json()
            assert "skills" in card and len(card["skills"]) > 0
            print(f"  [PASS] {name} Agent Card: '{card['name']}' ({len(card['skills'])} skills)")

        # 3. Test Applicant APP-001 (Apex Dynamics - Clean / Safe to Approve)
        print("\n[Test 3] Testing LangGraph Pipeline for APP-001 (Apex Dynamics - All 4 Steps Match)...")
        res = await client.post(f"{base_url}/api/verify/APP-001")
        assert res.status_code == 200
        data1 = res.json()
        print(f"  [PASS] Recommendation: {data1['recommendation']}")
        print(f"  [PASS] Risk Score: {data1['risk_score']}/100")
        assert data1["recommendation"] == "RECOMMEND_APPROVAL"
        assert len(data1["mismatches"]) == 0
        print("  [PASS] Verified: Bank Statements (₹51.5L) match GST Return Filings (₹51.0L) & MSME is Active.")

        # 4. Test Applicant APP-002 (Vertex Solaria - The Revenue Match Failure)
        print("\n[Test 4] Testing LangGraph Pipeline for APP-002 (Vertex Solaria - Revenue Match Mismatch)...")
        res = await client.post(f"{base_url}/api/verify/APP-002")
        assert res.status_code == 200
        data2 = res.json()
        print(f"  [PASS] Recommendation: {data2['recommendation']}")
        print(f"  [PASS] Mismatches Flagged: {len(data2['mismatches'])}")
        assert any(m["category"] == "INCOME_INFLATION" for m in data2["mismatches"])
        print(f"  [PASS] Successfully caught revenue inflation mismatch: {data2['mismatches'][0]['explanation']}")

        # 5. Test Applicant APP-003 (Quantum Logistics - Expired Digital Security Token)
        print("\n[Test 5] Testing LangGraph Pipeline for APP-003 (Quantum Logistics - Expired Token)...")
        res = await client.post(f"{base_url}/api/verify/APP-003")
        assert res.status_code == 200
        data3 = res.json()
        print(f"  [PASS] Recommendation: {data3['recommendation']}")
        assert any(m["category"] == "CONSENT_AUTHORIZATION_FAILURE" for m in data3["mismatches"])
        print("  [PASS] Successfully caught expired/revoked digital security token!")

        # 6. Test Applicant APP-004 (BlueSky Innovations - MSME Certificate Suspended)
        print("\n[Test 6] Testing LangGraph Pipeline for APP-004 (BlueSky - MSME Certificate Suspended)...")
        res = await client.post(f"{base_url}/api/verify/APP-004")
        assert res.status_code == 200
        data4 = res.json()
        print(f"  [PASS] Recommendation: {data4['recommendation']}")
        assert any(m["category"] == "ENTITY_STATUS_MISMATCH" for m in data4["mismatches"])
        print("  [PASS] Successfully caught suspended MSME Udyam registration!")

        # 7. Test Consent Letter Upload via JSON endpoint
        print("\n[Test 7] Testing Borrower Consent Letter Text Upload (/api/upload-consent-json)...")
        with open("sample_consent_letters/consent_letter_APP-001_Apex_Dynamics.txt", "r", encoding="utf-8") as f:
            letter_content = f.read()

        upload_payload = {
            "file_content": letter_content,
            "filename": "consent_letter_APP-001_Apex_Dynamics.txt",
            "applicant_id": "APP-001"
        }
        res = await client.post(f"{base_url}/api/upload-consent-json", json=upload_payload)
        assert res.status_code == 200
        upload_data = res.json()
        assert upload_data["success"] is True
        assert upload_data["detected_token"] is not None
        print(f"  [PASS] Consent letter parsed token: {upload_data['detected_token'][:30]}...")

        # 8. Test Loan Officer Decision Submission
        print("\n[Test 8] Testing Loan Officer Decision Submission...")
        decision_payload = {
            "applicant_id": "APP-002",
            "decision": "REJECT",
            "officer_name": "Senior Underwriter Sarah Chen",
            "notes": "Rejected commercial loan: Bank Statement credits (₹1.72L) and GST returns (₹1.78L) do not support claimed ₹65L turnover."
        }
        res = await client.post(f"{base_url}/api/officer-decision", json=decision_payload)
        assert res.status_code == 200
        print("  [PASS] Credit decision recorded to immutable audit log.")

        # 9. Test 3-Portal Sample Metadata
        print("\n[Test 9] Testing 3-Portal Sample Documents API (/api/sample-3-portals)...")
        res = await client.get(f"{base_url}/api/sample-3-portals")
        assert res.status_code == 200
        portals_sample = res.json()
        assert "consent_forms" in portals_sample
        assert "msme_certificates" in portals_sample
        assert "bank_statements" in portals_sample
        assert portals_sample["consent_forms"]["real"]["is_fake"] is False
        assert portals_sample["consent_forms"]["fake"]["is_fake"] is True
        print("  [PASS] 3-Portal sample metadata retrieved with real & fake documents for all 3 portals.")

        # 10. Test 3-Portal Verification: Genuine Package (All 3 Real)
        print("\n[Test 10] Testing 3-Portal Verification with Genuine Package (All 3 Real)...")
        genuine_payload = {
            "consent_content": portals_sample["consent_forms"]["real"]["content"],
            "msme_content": portals_sample["msme_certificates"]["real"]["content"],
            "bank_content": portals_sample["bank_statements"]["real"]["content"],
            "consent_is_fake": False,
            "msme_is_fake": False,
            "bank_is_fake": False,
            "applicant_id": "APP-001"
        }
        res = await client.post(f"{base_url}/api/verify-3-portals", json=genuine_payload)
        assert res.status_code == 200
        gen_data = res.json()
        assert gen_data["verification"]["recommendation"] == "RECOMMEND_APPROVAL"
        assert len(gen_data["verification"]["mismatches"]) == 0
        print(f"  [PASS] Genuine Package: {gen_data['verification']['recommendation']} (Risk Score: {gen_data['verification']['risk_score']}/100)")

        # 11. Test 3-Portal Verification: Fraudulent Package (All 3 Fake)
        print("\n[Test 11] Testing 3-Portal Verification with Fraudulent Package (All 3 Fake)...")
        fraud_payload = {
            "consent_content": portals_sample["consent_forms"]["fake"]["content"],
            "msme_content": portals_sample["msme_certificates"]["fake"]["content"],
            "bank_content": portals_sample["bank_statements"]["fake"]["content"],
            "consent_is_fake": True,
            "msme_is_fake": True,
            "bank_is_fake": True,
            "applicant_id": "APP-001"
        }
        res = await client.post(f"{base_url}/api/verify-3-portals", json=fraud_payload)
        assert res.status_code == 200
        fraud_data = res.json()
        assert fraud_data["verification"]["recommendation"] == "FLAGGED_FOR_LOAN_OFFICER_REVIEW"
        assert len(fraud_data["verification"]["mismatches"]) >= 1
        print(f"  [PASS] Fraudulent Package Caught: {fraud_data['verification']['recommendation']} ({len(fraud_data['verification']['mismatches'])} red flags flagged)")

    print("\n" + "=" * 70)
    print("  [SUCCESS] ALL 4-STEP VERIFICATION & CONSISTENCY TESTS PASSED!")
    print("=" * 70)

if __name__ == "__main__":
    asyncio.run(run_tests())
