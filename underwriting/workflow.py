"""
LangGraph Multi-Agent Underwriting & Consistency Verification State Machine.
Coordinates A2A discovery, task delegation, artifact collection, HMAC verification,
and semantic consistency evaluation against Qdrant credit risk policies.
"""

import asyncio
import httpx
import re
import time
from typing import TypedDict, List, Dict, Any, Optional
from langgraph.graph import StateGraph, END

from common.a2a_models import TaskStatus, A2ATaskRequest
from common.ai_underwriter import run_gemini_underwriting_analysis
from common.security import verify_signature
from underwriting.discovery import A2ADiscoveryRegistry
from underwriting.policy_store import UnderwritingPolicyStore
from underwriting.telemetry import GLOBAL_TRACER

# Global singletons
policy_store = UnderwritingPolicyStore()
discovery_registry = A2ADiscoveryRegistry()

class UnderwritingState(TypedDict):
    applicant: Dict[str, Any]
    trace_id: str
    discovered_agents: Dict[str, Any]
    dispatched_tasks: Dict[str, Any]
    collected_artifacts: Dict[str, Any]
    consent_status: Dict[str, Any]
    verification_layers: Dict[str, Any]
    three_way_comparison: Dict[str, Any]
    ai_assessment: Dict[str, Any]
    mismatches: List[Dict[str, Any]]
    policy_citations: List[Dict[str, Any]]
    risk_score: float
    recommendation: str
    summary_explanation: str
    execution_timeline: List[Dict[str, Any]]
    status: str

# 1. Node: Discovery
async def discover_agents_node(state: UnderwritingState) -> Dict[str, Any]:
    trace_id = state["trace_id"]
    span = GLOBAL_TRACER.create_span(trace_id, "Discover_A2A_Institutions")
    timeline = list(state.get("execution_timeline", []))

    timeline.append({
        "timestamp": time.time(),
        "phase": "A2A_DISCOVERY",
        "message": "Querying /.well-known/agent.json across federated institution endpoints..."
    })

    agents = await discovery_registry.discover_all()
    span.end(outputs={"discovered_count": len(agents), "agents": list(agents.keys())})

    timeline.append({
        "timestamp": time.time(),
        "phase": "A2A_DISCOVERY",
        "message": f"Successfully resolved {len(agents)} Agent Cards: {', '.join(agents.keys())}"
    })

    return {
        "discovered_agents": {k: v.model_dump() for k, v in agents.items()},
        "execution_timeline": timeline
    }

# 2. Node: Dispatch A2A Tasks
async def dispatch_a2a_tasks_node(state: UnderwritingState) -> Dict[str, Any]:
    trace_id = state["trace_id"]
    span = GLOBAL_TRACER.create_span(trace_id, "Dispatch_A2A_Verification_Tasks")
    applicant = state["applicant"]
    timeline = list(state.get("execution_timeline", []))
    dispatched = {}

    targets = [
        {
            "name": "TaxRecordsOffice",
            "url": "http://127.0.0.1:8001/a2a/tasks",
            "skill_id": "verify_gst_revenue",
            "params": {
                "gstin": applicant.get("gstin", applicant.get("tax_id", "")),
                "tax_id": applicant.get("tax_id", applicant.get("gstin", "")),
                "applicant_business_name": applicant.get("business_name", ""),
                "claimed_gst_turnover": applicant.get("claimed_gst_turnover", applicant.get("stated_annual_revenue", 0)),
                "claimed_annual_revenue": applicant.get("stated_annual_revenue", 0),
                "fiscal_year": 2025,
                **({"submitted_gst_record": applicant["submitted_gst_record"]} if "submitted_gst_record" in applicant else {})
            }
        },
        {
            "name": "CompanyRegistry",
            "url": "http://127.0.0.1:8002/a2a/tasks",
            "skill_id": "verify_msme_standing",
            "params": {
                "msme_udyam_number": applicant.get("msme_udyam_number", applicant.get("registration_number", "")),
                "registration_number": applicant.get("registration_number", applicant.get("msme_udyam_number", "")),
                "applicant_business_name": applicant.get("business_name", ""),
                "jurisdiction": applicant.get("jurisdiction", "India"),
                **({"document_bytes_b64": applicant["msme_document_b64"], "document_filename": applicant.get("msme_filename", "msme.pdf")} if "msme_document_b64" in applicant else {}),
                **({"submitted_msme_record": applicant["submitted_msme_record"]} if "submitted_msme_record" in applicant else {})
            }
        },
        {
            "name": "AccountantsFirm",
            "url": "http://127.0.0.1:8003/a2a/tasks",
            "skill_id": "verify_bank_statement_solvency",
            "params": {
                "bank_account_number": applicant.get("bank_account_number", ""),
                "applicant_id": applicant["id"],
                "tax_id": applicant.get("tax_id", applicant.get("gstin", "")),
                "fiscal_year": 2025,
                **({"document_bytes_b64": applicant["bank_document_b64"], "document_filename": applicant.get("bank_filename", "bank.pdf")} if "bank_document_b64" in applicant else {}),
                **({"submitted_bank_record": applicant["submitted_bank_record"]} if "submitted_bank_record" in applicant else {})
            }
        }
    ]

    async with httpx.AsyncClient(timeout=5.0) as client:
        for t in targets:
            req_data = A2ATaskRequest(
                client_id="LenderUnderwriterAgent",
                target_agent=t["name"],
                skill_id=t["skill_id"],
                applicant_id=applicant["id"],
                parameters=t["params"],
                consent_token=applicant["consent_token"]
            ).model_dump()

            try:
                resp = await client.post(t["url"], json=req_data)
                if resp.status_code == 200:
                    task_resp = resp.json()
                    dispatched[t["name"]] = {
                        "task_id": task_resp["task_id"],
                        "target_agent": t["name"],
                        "url": t["url"],
                        "status": task_resp["status"],
                        "skill_id": t["skill_id"]
                    }
                    timeline.append({
                        "timestamp": time.time(),
                        "phase": "TASK_DISPATCH",
                        "message": f"Dispatched A2A task {task_resp['task_id']} to {t['name']} (Skill: {t['skill_id']})"
                    })
                else:
                    dispatched[t["name"]] = {"error": f"HTTP {resp.status_code}"}
            except Exception as e:
                dispatched[t["name"]] = {"error": str(e)}

    span.end(outputs={"dispatched_count": len(dispatched)})
    return {
        "dispatched_tasks": dispatched,
        "execution_timeline": timeline
    }

# 3. Node: Collect Artifacts & Validate HMAC Signatures
async def collect_artifacts_node(state: UnderwritingState) -> Dict[str, Any]:
    trace_id = state["trace_id"]
    span = GLOBAL_TRACER.create_span(trace_id, "Collect_A2A_Artifacts")
    timeline = list(state.get("execution_timeline", []))
    dispatched = state["dispatched_tasks"]
    collected = {}
    consent_status = {}

    async with httpx.AsyncClient(timeout=8.0) as client:
        for agent_name, task_info in dispatched.items():
            if "task_id" not in task_info:
                collected[agent_name] = {"status": "FAILED", "error": "Dispatch failed"}
                continue

            task_id = task_info["task_id"]
            poll_url = f"http://127.0.0.1:{'8001' if agent_name == 'TaxRecordsOffice' else '8002' if agent_name == 'CompanyRegistry' else '8003'}/a2a/tasks/{task_id}"

            # Poll until task finishes
            final_task = None
            for _ in range(12):
                await asyncio.sleep(0.15)
                try:
                    r = await client.get(poll_url)
                    if r.status_code == 200:
                        data = r.json()
                        if data["status"] in ["completed", "failed", "canceled"]:
                            final_task = data
                            break
                except Exception:
                    pass

            if not final_task:
                collected[agent_name] = {"status": "TIMEOUT", "error": "Task polling timed out"}
                continue

            if final_task["status"] == "failed":
                err = final_task.get("error_message", "Unknown failure")
                collected[agent_name] = {"status": "FAILED", "error_message": err}
                if "CONSENT" in err:
                    consent_status[agent_name] = {"consented": False, "reason": err}
                timeline.append({
                    "timestamp": time.time(),
                    "phase": "ARTIFACT_COLLECTION",
                    "message": f"Task {task_id} with {agent_name} failed: {err}"
                })
            elif final_task["status"] == "completed":
                consent_status[agent_name] = {"consented": True}
                artifacts = final_task.get("artifacts", [])
                verified_artifacts = []
                for art in artifacts:
                    # Verify HMAC signature integrity
                    parts_data = [p["data"] for p in art.get("parts", [])]
                    first_part_data = parts_data[0] if parts_data else {}
                    sig = art.get("signature", "")
                    sig_valid = verify_signature(agent_name, first_part_data, sig)

                    verified_artifacts.append({
                        "artifact_id": art["artifact_id"],
                        "name": art["name"],
                        "type": art["type"],
                        "issuer": art["issuer"],
                        "disclosed_attributes": art.get("disclosed_attributes", []),
                        "withheld_attributes": art.get("withheld_attributes", []),
                        "data": first_part_data,
                        "signature_verified": sig_valid
                    })

                collected[agent_name] = {
                    "status": "COMPLETED",
                    "execution_latency_ms": final_task.get("execution_latency_ms", 0),
                    "artifacts": verified_artifacts
                }
                timeline.append({
                    "timestamp": time.time(),
                    "phase": "ARTIFACT_COLLECTION",
                    "message": f"Received signed artifact from {agent_name} (Disclosed: {len(verified_artifacts[0]['disclosed_attributes'])} facts; Withheld: {len(verified_artifacts[0]['withheld_attributes'])} private items)"
                })

    span.end(outputs={"collected": list(collected.keys())})
    return {
        "collected_artifacts": collected,
        "consent_status": consent_status,
        "execution_timeline": timeline
    }

# 4. Node: Consistency Agent (Compares Facts & Evaluates Policies)
async def consistency_agent_node(state: UnderwritingState) -> Dict[str, Any]:
    trace_id = state["trace_id"]
    span = GLOBAL_TRACER.create_span(trace_id, "Consistency_Agent_Evaluation")
    applicant = state["applicant"]
    collected = state["collected_artifacts"]
    timeline = list(state.get("execution_timeline", []))

    mismatches = []
    policy_citations = []
    base_risk = 10.0 # Clean baseline score out of 100

    timeline.append({
        "timestamp": time.time(),
        "phase": "CONSISTENCY_ANALYSIS",
        "message": "Consistency Agent executing 4-Step Cross-Verification (Token, MSME Certificate, GST Filings, Bank Statements)..."
    })

    # Extract artifact data payloads
    tax_info = collected.get("TaxRecordsOffice", {})
    reg_info = collected.get("CompanyRegistry", {})
    cpa_info = collected.get("AccountantsFirm", {})

    tax_art = (tax_info.get("artifacts") or [{}])[0].get("data", {}) if tax_info.get("status") == "COMPLETED" else {}
    reg_art = (reg_info.get("artifacts") or [{}])[0].get("data", {}) if reg_info.get("status") == "COMPLETED" else {}
    cpa_art = (cpa_info.get("artifacts") or [{}])[0].get("data", {}) if cpa_info.get("status") == "COMPLETED" else {}

    # -------------------------------------------------------------
    # 0. HMAC Signature Integrity Check Across Collected A2A Artifacts
    # -------------------------------------------------------------
    hmac_failures = []
    for ag_name, ag_res in collected.items():
        for art in ag_res.get("artifacts", []):
            if art.get("signature_verified") is False:
                hmac_failures.append(ag_name)
    if hmac_failures:
        base_risk += 70.0
        mismatches.append({
            "severity": "CRITICAL",
            "category": "HMAC_SIGNATURE_FAILURE",
            "field": "artifact_signature",
            "claimed_value": "Valid A2A HMAC-SHA256 Signature",
            "verified_fact": f"Failed verification from: {', '.join(hmac_failures)}",
            "explanation": f"Cryptographic HMAC signature check failed on artifact(s) returned by {', '.join(hmac_failures)}.",
            "policy_code": "POL-CNS-04"
        })

    # -------------------------------------------------------------
    # 1. The Digital Security Token Check (Consent & Authorization)
    # -------------------------------------------------------------
    consent_failure_found = False
    for agent_name, agent_res in collected.items():
        if agent_res.get("status") == "FAILED" and "CONSENT" in agent_res.get("error_message", "").upper():
            consent_failure_found = True
            err_msg = agent_res.get("error_message", "Consent rejected")
            policies = policy_store.search_applicable_policy("Consent verification revoked expired privacy", limit=1)
            policy_citations.extend(policies)
            base_risk += 40.0
            mismatches.append({
                "severity": "HIGH",
                "category": "CONSENT_AUTHORIZATION_FAILURE",
                "field": "consent_token",
                "claimed_value": "Valid digital consent",
                "verified_fact": err_msg,
                "explanation": f"External institution ({agent_name}) declined verification request due to invalid, revoked, or expired applicant digital consent token.",
                "policy_code": policies[0]["policy_code"] if policies else "POL-CNS-04"
            })
            timeline.append({
                "timestamp": time.time(),
                "phase": "CONSISTENCY_ANALYSIS",
                "message": f"DIGITAL SECURITY TOKEN FAILED: Access refused by {agent_name} ({err_msg})"
            })
            break

    # -------------------------------------------------------------
    # 2. Cross-Agent Identity, GSTIN & MSME Document Security Checks
    # -------------------------------------------------------------
    def _norm_name(val: str) -> str:
        return " ".join((val or "").strip().lower().split())

    def _norm_acc(val: str) -> str:
        return re.sub(r"[^A-Z0-9]", "", (val or "").strip().upper())

    def _accounts_match(a: str, b: str) -> bool:
        na, nb = _norm_acc(a), _norm_acc(b)
        if not na or not nb or na == "NOTPROVIDED" or nb == "NOTPROVIDED":
            return True
        if na == nb:
            return True
        # Match full numeric account number if one includes bank prefix like HDFC-12345678 vs 12345678
        da = re.sub(r"^[A-Z]+", "", na)
        db = re.sub(r"^[A-Z]+", "", nb)
        return bool(da and db and len(da) >= 6 and da == db)

    conf_rec = applicant.get("submitted_confirmation_record") or {}
    conf_provided = bool(conf_rec.get("document_provided"))

    consent_name = _norm_name(applicant.get("business_name", ""))
    msme_name = _norm_name(reg_art.get("registered_legal_name") or reg_art.get("extracted_enterprise_name") or reg_art.get("legal_name", ""))
    gst_name = _norm_name(tax_art.get("registered_legal_name") or tax_art.get("trade_name", ""))
    bank_holder_name = _norm_name(cpa_art.get("account_holder_name", ""))
    conf_holder_name = _norm_name(conf_rec.get("account_holder_name", "")) if conf_provided else ""

    distinct_names = {n for n in [consent_name, msme_name, gst_name, bank_holder_name, conf_holder_name] if n and n != "applicant business"}
    if len(distinct_names) > 1:
        policies = policy_store.search_applicable_policy("MSME Identity Registration Standing", limit=1)
        policy_citations.extend(policies)
        base_risk += 50.0
        mismatches.append({
            "severity": "CRITICAL",
            "category": "IDENTITY_REGISTRATION_MISMATCH",
            "field": "business_name",
            "claimed_value": applicant.get("business_name"),
            "verified_fact": (
                f"Consent: {applicant.get('business_name') or 'N/A'} | MSME: {reg_art.get('registered_legal_name') or 'N/A'} | "
                f"GST: {tax_art.get('registered_legal_name') or 'N/A'} | Bank: {cpa_art.get('account_holder_name') or 'N/A'}"
                + (f" | Bank Letter: {conf_rec.get('account_holder_name') or 'N/A'}" if conf_provided else "")
            ),
            "explanation": f"Identity Match Failed: Legal business names differ across submitted documents / GST registry (Consent: '{applicant.get('business_name')}', MSME: '{reg_art.get('registered_legal_name') or 'N/A'}', GST: '{tax_art.get('registered_legal_name') or 'N/A'}', Bank: '{cpa_art.get('account_holder_name') or 'N/A'}').",
            "policy_code": policies[0]["policy_code"] if policies else "POL-REG-02"
        })
        timeline.append({
            "timestamp": time.time(),
            "phase": "CONSISTENCY_ANALYSIS",
            "message": f"FLAGGED IDENTITY MISMATCH across sources: {distinct_names}"
        })

    # -------------------------------------------------------------
    # 2B. Bank Confirmation Letter: Strict 4-Day Date + Bank A/C Match
    # -------------------------------------------------------------
    stmt_acc_raw = (applicant.get("submitted_bank_record") or {}).get("account_number") or applicant.get("bank_account_number") or ""
    conf_acc_raw = conf_rec.get("bank_account_number") or ""
    conf_bank_acc_matched: Optional[bool] = None

    if conf_provided:
        if not conf_rec.get("date_valid_4_days"):
            base_risk += 45.0
            mismatches.append({
                "severity": "CRITICAL",
                "category": "CONFIRMATION_LETTER_DATE_INVALID",
                "field": "confirmation_valid_until",
                "claimed_value": "Valid within next 4 days",
                "verified_fact": f"Issue: {conf_rec.get('issue_date') or 'N/A'} | Valid Until: {conf_rec.get('valid_until') or 'N/A'}",
                "explanation": conf_rec.get("validity_reason") or "Bank confirmation letter failed the strict 4-day validity check.",
                "policy_code": "POL-CNS-04",
            })

        if not conf_acc_raw:
            conf_bank_acc_matched = False
            base_risk += 40.0
            mismatches.append({
                "severity": "HIGH",
                "category": "BANK_ACCOUNT_NUMBER_MISMATCH",
                "field": "confirmation_bank_account",
                "claimed_value": stmt_acc_raw or "Bank account in statement",
                "verified_fact": "Missing bank account number in Bank Confirmation Letter",
                "explanation": "Bank confirmation letter does not specify a bank account number to match against the bank statement.",
                "policy_code": "POL-CNS-04",
            })
        elif stmt_acc_raw and not _accounts_match(conf_acc_raw, stmt_acc_raw):
            conf_bank_acc_matched = False
            base_risk += 55.0
            mismatches.append({
                "severity": "CRITICAL",
                "category": "BANK_ACCOUNT_NUMBER_MISMATCH",
                "field": "bank_account_number",
                "claimed_value": cpa_art.get("account_number_masked") or stmt_acc_raw,
                "verified_fact": f"Bank Letter A/C: {conf_rec.get('bank_account_masked') or conf_acc_raw} | Bank Statement A/C: {cpa_art.get('account_number_masked') or stmt_acc_raw}",
                "explanation": "Account Number Mismatch: Bank account number in the Bank Confirmation Letter does NOT match the Bank Statement account number.",
                "policy_code": "POL-CNS-04",
            })
        else:
            conf_bank_acc_matched = True

        if conf_rec.get("tampering_indicators"):
            base_risk += 15.0
            mismatches.append({
                "severity": "MEDIUM",
                "category": "DOCUMENT_TAMPERING_INDICATORS",
                "field": "confirmation_forensics",
                "claimed_value": "Unaltered bank confirmation letter",
                "verified_fact": "; ".join(conf_rec["tampering_indicators"][:3]),
                "explanation": f"Bank confirmation letter PDF inspection flagged tampering indicators: {'; '.join(conf_rec['tampering_indicators'][:3])}.",
                "policy_code": "POL-CNS-04",
            })

    # Check MSME Udyam number consistency (Consent vs MSME Certificate)
    consent_udyam = (applicant.get("msme_udyam_number") or "").strip().upper()
    cert_udyam = (reg_art.get("extracted_udyam_number") or reg_art.get("udyam_number_verified") or "").strip().upper()
    if consent_udyam and cert_udyam and cert_udyam != "NOT_PROVIDED" and consent_udyam != cert_udyam:
        policies = policy_store.search_applicable_policy("MSME Identity Registration Standing", limit=1)
        policy_citations.extend(policies)
        base_risk += 45.0
        mismatches.append({
            "severity": "CRITICAL",
            "category": "IDENTITY_REGISTRATION_MISMATCH",
            "field": "msme_udyam_number",
            "claimed_value": consent_udyam,
            "verified_fact": f"MSME Certificate Udyam: {cert_udyam}",
            "explanation": f"Identity Match Failed: Consent Form lists Udyam '{consent_udyam}', whereas MSME Certificate carries '{cert_udyam}'.",
            "policy_code": policies[0]["policy_code"] if policies else "POL-REG-02"
        })

    # Check GST verification status (FAILED vs UNAVAILABLE vs SANDBOX_VERIFIED)
    gst_ver_status = tax_art.get("verification_status", "UNAVAILABLE" if not tax_art else "SANDBOX_VERIFIED")
    if tax_art:
        if gst_ver_status == "FAILED":
            policies = policy_store.search_applicable_policy("GST Tax Compliance", limit=1)
            policy_citations.extend(policies)
            base_risk += 45.0
            mismatches.append({
                "severity": "CRITICAL",
                "category": "GSTIN_VALIDATION_FAILURE",
                "field": "gstin",
                "claimed_value": applicant.get("gstin") or "NOT_PROVIDED",
                "verified_fact": f"GST Status: {tax_art.get('gst_registration_status', 'FAILED')} ({tax_art.get('error_detail', 'Invalid or inactive GSTIN')})",
                "explanation": f"GSTIN verification FAILED for '{applicant.get('gstin') or 'missing'}': {tax_art.get('error_detail', 'Invalid format, cancelled, or unregistered GSTIN')}.",
                "policy_code": policies[0]["policy_code"] if policies else "POL-REV-01"
            })
        elif gst_ver_status == "UNAVAILABLE":
            base_risk += 15.0
            mismatches.append({
                "severity": "MEDIUM",
                "category": "EXTERNAL_API_UNAVAILABLE",
                "field": "gst_api",
                "claimed_value": applicant.get("gstin") or "NOT_PROVIDED",
                "verified_fact": f"GST API Unavailable: {tax_art.get('error_detail', tax_art.get('verification_source', 'Unavailable'))}",
                "explanation": "Sandbox GST verification service was unavailable or timed out; GST registration status could not be externally checked.",
                "policy_code": "POL-REV-01"
            })

    # Check MSME Certificate status, QR validation & tampering indicators
    msme_ver_status = reg_art.get("verification_status", "MANUAL_REVIEW" if not reg_art else "DOCUMENT_CHECKED")
    if reg_art:
        reg_status = reg_art.get("status", "")
        standing = reg_art.get("standing", "")
        qr_match = reg_art.get("qr_certificate_match", "NO_QR_FOUND")
        qr_allowlisted = reg_art.get("qr_domain_allowlisted")
        msme_tampering = reg_art.get("tampering_indicators") or []

        if qr_match == "MISMATCH" or qr_allowlisted is False:
            base_risk += 55.0
            mismatches.append({
                "severity": "CRITICAL",
                "category": "QR_TAMPERING_OR_UNTRUSTED_DOMAIN",
                "field": "msme_qr_code",
                "claimed_value": "Valid QR matching MSME Certificate on official .gov.in domain",
                "verified_fact": f"QR Match: {qr_match} | Domain Allowlisted: {qr_allowlisted} ({reg_art.get('qr_hostname', '')})",
                "explanation": "MSME QR code payload contradicts certificate details or points to a non-government domain.",
                "policy_code": "POL-REG-02"
            })
        if reg_status != "ACTIVE" or "GOOD_STANDING" not in standing:
            policies = policy_store.search_applicable_policy("Corporate legal charter suspended good standing", limit=1)
            policy_citations.extend(policies)
            base_risk += 55.0 if reg_status == "SUSPENDED" else 35.0
            mismatches.append({
                "severity": "CRITICAL" if reg_status in ("SUSPENDED", "INVALID_UDYAM_FORMAT", "NOT_FOUND_IN_UDYAM") else "HIGH",
                "category": "ENTITY_STATUS_MISMATCH",
                "field": "stated_entity_status",
                "claimed_value": applicant.get("stated_entity_status", "ACTIVE"),
                "verified_fact": f"MSME Status: {reg_status} | Standing: {standing}",
                "explanation": f"MSME Udyam verification reports status '{reg_status}' ({standing}).",
                "policy_code": policies[0]["policy_code"] if policies else "POL-REG-02"
            })
        if msme_tampering:
            base_risk += 15.0
            mismatches.append({
                "severity": "MEDIUM",
                "category": "DOCUMENT_TAMPERING_INDICATORS",
                "field": "msme_forensics",
                "claimed_value": "Unaltered official certificate",
                "verified_fact": "; ".join(msme_tampering[:3]),
                "explanation": f"MSME PDF forensic inspection flagged potential editing/tampering indicators: {'; '.join(msme_tampering[:3])}.",
                "policy_code": "POL-REG-02"
            })

    # -------------------------------------------------------------
    # 3. The 3-Way Financial Cross-Check: Claimed vs GST vs Bank Credits
    # -------------------------------------------------------------
    stated_rev = float(applicant.get("stated_annual_revenue", 0) or 0)
    raw_gst_sales = tax_art.get("reported_annual_gst_sales")
    gst_sales = float(raw_gst_sales) if raw_gst_sales is not None else 0.0
    gst_turnover_verified = bool(tax_art.get("turnover_verified", False))
    bank_credits = float(cpa_art.get("verified_bank_total_credits", 0) or 0)
    non_rev_credits = float(cpa_art.get("non_revenue_credits", 0) or 0)
    bracket_match = tax_art.get("bracket_match")
    disclosed_bracket = tax_art.get("disclosed_revenue_bracket", "Not verified by GST API")

    revenue_mismatch_detected = False
    if gst_turnover_verified and bracket_match is False:
        revenue_mismatch_detected = True
    elif gst_turnover_verified and gst_sales > 0 and stated_rev > gst_sales * 1.25:
        revenue_mismatch_detected = True
    elif cpa_art and stated_rev > 0:
        if bank_credits <= 0 or stated_rev > bank_credits * 1.25:
            revenue_mismatch_detected = True

    if not gst_turnover_verified and tax_art:
        bank_credits_note = (
            f"Note: Basic GSTIN API does NOT return GSTR-1/GSTR-3B turnover. "
            f"Total bank credits extracted from statement: ₹{int(bank_credits):,} (Non-revenue inflows detected: ₹{int(non_rev_credits):,}). "
            f"Bank credits may include loans/transfers and cannot be automatically treated as sales turnover."
        )
    elif bank_credits > 0 and gst_sales > 0 and bank_credits > gst_sales:
        excess = bank_credits - gst_sales
        bank_credits_note = (
            f"Total bank credits (₹{int(bank_credits):,}) exceed GST-reported turnover (₹{int(gst_sales):,}) by ₹{int(excess):,}. "
            f"Non-revenue inflows identified: ₹{int(non_rev_credits):,}. Bank credits may include loans/transfers and are not automatically treated as sales turnover."
        )
    else:
        bank_credits_note = "Extracted bank credits corroborate stated revenue range; bank statement analysis is document-based only."

    if revenue_mismatch_detected:
        policies = policy_store.search_applicable_policy("Revenue Match Bank Statements GST Returns", limit=1)
        policy_citations.extend(policies)
        base_risk += 50.0
        mismatches.append({
            "severity": "CRITICAL",
            "category": "INCOME_INFLATION",
            "field": "stated_annual_revenue",
            "claimed_value": f"₹{int(stated_rev):,}",
            "verified_fact": f"GST Turnover: {'₹' + f'{int(gst_sales):,}' if gst_turnover_verified else 'Not Verified by API'} | Bank Credits: ₹{int(bank_credits):,}",
            "explanation": f"Revenue Match Failed: Applicant claimed ₹{int(stated_rev):,}, which exceeds corroborated financial evidence (Bank Credits: ₹{int(bank_credits):,}, GST Turnover: {'₹' + f'{int(gst_sales):,}' if gst_turnover_verified else 'Not Verified'}).",
            "policy_code": policies[0]["policy_code"] if policies else "POL-REV-01"
        })

    # Tax / GST Liens Check
    if tax_art.get("has_outstanding_tax_liens"):
        base_risk += 25.0
        mismatches.append({
            "severity": "HIGH",
            "category": "TAX_LIEN",
            "field": "has_outstanding_tax_liens",
            "claimed_value": "No outstanding liens",
            "verified_fact": "Active GST / Tax demand lien reported",
            "explanation": "Tax authority attests active statutory GST demand liens exist on the applicant GSTIN.",
            "policy_code": "POL-REV-01"
        })

    # -------------------------------------------------------------
    # 4. Bank Statement Solvency, Forensics & Cash Flow Check
    # -------------------------------------------------------------
    bank_ver_status = cpa_art.get("verification_status", "MANUAL_REVIEW" if not cpa_art else "DOCUMENT_CHECKED")
    if cpa_art:
        cpa_cashflow = cpa_art.get("operating_cash_flow", "")
        opinion = cpa_art.get("cpa_opinion", "")
        bounces = cpa_art.get("inward_cheque_bounces", 0)
        bank_doc_indicators = cpa_art.get("document_integrity_indicators") or []

        if cpa_cashflow == "NEGATIVE" or bounces >= 3:
            policies = policy_store.search_applicable_policy("Cash flow solvency audit opinion", limit=1)
            policy_citations.extend(policies)
            base_risk += 35.0
            bounce_msg = f" ({bounces} inward cheque bounces)" if bounces > 0 else ""
            mismatches.append({
                "severity": "HIGH",
                "category": "SOLVENCY_CASHFLOW_MISMATCH",
                "field": "stated_operating_cashflow",
                "claimed_value": applicant.get("stated_operating_cashflow", "POSITIVE"),
                "verified_fact": f"Bank Cash Flow: {cpa_cashflow}{bounce_msg} | Assessment: {opinion}",
                "explanation": f"Bank statement analysis shows negative operating cash flow{bounce_msg}, contradicting claimed positive operating liquidity.",
                "policy_code": policies[0]["policy_code"] if policies else "POL-CPA-03"
            })
        if bank_doc_indicators:
            base_risk += 15.0
            mismatches.append({
                "severity": "MEDIUM",
                "category": "BANK_DOCUMENT_ANOMALIES",
                "field": "bank_statement_forensics",
                "claimed_value": "Consistent unedited bank statement PDF",
                "verified_fact": "; ".join(bank_doc_indicators[:3]),
                "explanation": f"Bank statement PDF inspection flagged document anomalies: {'; '.join(bank_doc_indicators[:3])}.",
                "policy_code": "POL-CPA-03"
            })

    # Deduplicate policy citations
    seen_policies = set()
    deduped_policies = []
    for p in policy_citations:
        if p["policy_code"] not in seen_policies:
            seen_policies.add(p["policy_code"])
            deduped_policies.append(p)

    # -------------------------------------------------------------
    # 5. Separated 3-Layer Verification & Conservative Recommendation
    # -------------------------------------------------------------
    live_verification_complete = (
        gst_ver_status == "LIVE_VERIFIED"
        and msme_ver_status == "LIVE_VERIFIED"
        and bank_ver_status == "LIVE_VERIFIED"
    )
    if not live_verification_complete and not consent_failure_found:
        # Ensure risk score reflects missing live institutional verification (non-zero baseline)
        base_risk = max(base_risk, 25.0)

    risk_score = min(100.0, round(base_risk, 1))
    has_critical = any(m["severity"] == "CRITICAL" for m in mismatches)
    has_high = any(m["severity"] == "HIGH" for m in mismatches)
    has_inconclusive = (
        any(m["severity"] == "MEDIUM" for m in mismatches)
        or not live_verification_complete
        or msme_ver_status in ("MANUAL_REVIEW", "UNAVAILABLE")
        or bank_ver_status in ("MANUAL_REVIEW", "UNAVAILABLE")
        or gst_ver_status in ("MANUAL_REVIEW", "UNAVAILABLE")
    )

    if has_critical or (has_high and risk_score >= 65.0):
        recommendation = "REJECTED"
        summary = f"APPLICATION REJECTED: Critical discrepancy or verification failure detected ({len(mismatches)} finding(s), Risk Score: {risk_score}/100)."
    elif has_high or has_inconclusive:
        recommendation = "FLAGGED_FOR_LOAN_OFFICER_REVIEW"
        if not mismatches and not live_verification_complete:
            summary = (
                "FLAGGED FOR LOAN OFFICER REVIEW: Document & Sandbox checks passed, but automated approval is blocked "
                "because live MSME Udyam and live Bank/AA verification APIs are unavailable. Human underwriter review is required."
            )
        else:
            summary = f"FLAGGED FOR LOAN OFFICER REVIEW: {len(mismatches)} issue(s) or inconclusive live checks require human underwriter adjudication."
    else:
        recommendation = "RECOMMEND_APPROVAL"
        summary = "RECOMMEND APPROVAL: All checks passed live authorized institutional verification with zero discrepancies or tampering indicators."

    timeline.append({
        "timestamp": time.time(),
        "phase": "DECISION_PREPARATION",
        "message": f"Consistency evaluation finished. Recommendation: {recommendation} (Risk Score: {risk_score}/100)"
    })

    span.end(outputs={
        "mismatches_count": len(mismatches),
        "recommendation": recommendation,
        "risk_score": risk_score
    })

    has_id_mismatch = any(m["category"] == "IDENTITY_REGISTRATION_MISMATCH" for m in mismatches)
    has_reg_issue = any(m["category"] == "ENTITY_STATUS_MISMATCH" for m in mismatches)
    has_gstin_issue = any(m["category"] == "GSTIN_VALIDATION_FAILURE" for m in mismatches)

    verification_layers = {
        "document_integrity": {
            "status": "FAILED" if (hmac_failures or any(m["category"] == "QR_TAMPERING_OR_UNTRUSTED_DOMAIN" for m in mismatches)) else ("MANUAL_REVIEW" if any(m["category"] in ("DOCUMENT_TAMPERING_INDICATORS", "BANK_DOCUMENT_ANOMALIES") for m in mismatches) else "DOCUMENT_CHECKED"),
            "hmac_verified": not bool(hmac_failures),
            "msme_qr_status": reg_art.get("qr_certificate_match", "NO_QR_FOUND"),
            "tampering_indicators_count": len(reg_art.get("tampering_indicators") or []) + len(cpa_art.get("document_integrity_indicators") or []),
        },
        "data_consistency": {
            "status": "FAILED" if (has_id_mismatch or revenue_mismatch_detected or has_reg_issue or has_gstin_issue or consent_failure_found) else ("MANUAL_REVIEW" if has_high else "DOCUMENT_CHECKED"),
            "identity_matched": not consent_failure_found and not has_id_mismatch and not has_reg_issue and not has_gstin_issue,
            "revenue_matched": not consent_failure_found and not revenue_mismatch_detected,
        },
        "live_verification": {
            "gst_status": gst_ver_status,
            "gst_source": tax_art.get("verification_source", "UNAVAILABLE"),
            "msme_status": msme_ver_status,
            "msme_source": reg_art.get("verification_source", "UNAVAILABLE"),
            "bank_status": bank_ver_status,
            "bank_source": cpa_art.get("verification_source", "UNAVAILABLE"),
            "all_live_verified": live_verification_complete,
        },
    }

    three_way_comparison = {
        "confirmation_letter": {
            "provided": conf_provided,
            "status": (
                "FAILED" if (conf_provided and (not conf_rec.get("date_valid_4_days") or conf_bank_acc_matched is False))
                else ("DOCUMENT_CHECKED" if conf_provided else "MANUAL_REVIEW")
            ),
            "authority": conf_rec.get("authority", ""),
            "account_holder_name": conf_rec.get("account_holder_name", ""),
            "bank_account_masked": conf_rec.get("bank_account_masked", "NOT_PROVIDED"),
            "statement_account_masked": cpa_art.get("account_number_masked", "NOT_PROVIDED"),
            "bank_account_matched": conf_bank_acc_matched,
            "issue_date": conf_rec.get("issue_date", ""),
            "valid_until": conf_rec.get("valid_until", ""),
            "days_remaining": conf_rec.get("days_remaining"),
            "date_valid_4_days": conf_rec.get("date_valid_4_days", False),
            "validity_reason": conf_rec.get("validity_reason", "Bank confirmation letter not uploaded"),
            "tampering_indicators": conf_rec.get("tampering_indicators", []),
        },
        "identity": {
            "msme": {
                "name": reg_art.get("extracted_enterprise_name") or reg_art.get("registered_legal_name") or applicant.get("business_name") or "N/A",
                "matched": not consent_failure_found and not has_id_mismatch and not has_reg_issue,
                "status": msme_ver_status,
                "record_status": reg_art.get("status", "UNKNOWN"),
                "source": reg_art.get("verification_source", "MSME_DOCUMENT_AND_QR_CHECK"),
            },
            "gst": {
                "name": tax_art.get("registered_legal_name") or "Not Returned",
                "matched": not consent_failure_found and not has_id_mismatch and not has_gstin_issue,
                "status": gst_ver_status,
                "record_status": tax_art.get("gst_registration_status", "UNKNOWN"),
                "source": tax_art.get("verification_source", "SANDBOX_GSTIN_API"),
            },
            "bank": {
                "name": cpa_art.get("account_holder_name") or applicant.get("business_name") or "N/A",
                "matched": not consent_failure_found and not has_id_mismatch,
                "status": bank_ver_status,
                "record_status": cpa_art.get("operating_cash_flow", "UNKNOWN"),
                "source": cpa_art.get("verification_source", "DOCUMENT_BASED_PDF_ANALYSIS"),
            },
            "confirmation": {
                "name": conf_rec.get("account_holder_name") or ("Not Provided" if not conf_provided else "N/A"),
                "matched": (not consent_failure_found and not has_id_mismatch and conf_bank_acc_matched is not False and bool(conf_rec.get("date_valid_4_days"))) if conf_provided else False,
                "status": conf_rec.get("verification_status", "MANUAL_REVIEW"),
                "source": "GOVT_CONFIRMATION_LETTER_CHECK",
            },
            "overall_identity_matched": not consent_failure_found and not has_id_mismatch and not has_reg_issue and not has_gstin_issue and (conf_bank_acc_matched is not False),
        },
        "financials": {
            "claimed_turnover": stated_rev,
            "gst_reported_turnover": gst_sales if gst_turnover_verified else None,
            "gst_turnover_verified": gst_turnover_verified,
            "bank_total_credits": bank_credits,
            "bank_average_monthly_credits": cpa_art.get("average_monthly_credits", 0.0),
            "non_revenue_credits_detected": non_rev_credits,
            "revenue_match_passed": not consent_failure_found and not revenue_mismatch_detected,
            "non_revenue_note": bank_credits_note,
        },
    }

    return {
        "verification_layers": verification_layers,
        "three_way_comparison": three_way_comparison,
        "mismatches": mismatches,
        "policy_citations": deduped_policies,
        "risk_score": risk_score,
        "recommendation": recommendation,
        "summary_explanation": summary,
        "execution_timeline": timeline,
        "status": "COMPLETED"
    }

# 5. Node: Gemini AI Underwriting Analyst (Hybrid Reasoning + Guardrails)
async def ai_underwriting_analyst_node(state: UnderwritingState) -> Dict[str, Any]:
    trace_id = state["trace_id"]
    span = GLOBAL_TRACER.create_span(trace_id, "Gemini_AI_Underwriting_Analyst")
    applicant = state["applicant"]
    timeline = list(state.get("execution_timeline", []))
    mismatches = list(state.get("mismatches", []))
    risk_score = float(state.get("risk_score", 0.0) or 0.0)
    recommendation = state.get("recommendation", "FLAGGED_FOR_LOAN_OFFICER_REVIEW")
    summary = state.get("summary_explanation", "")

    timeline.append({
        "timestamp": time.time(),
        "phase": "AI_UNDERWRITING_ANALYSIS",
        "message": "Invoking Google Gemini AI Analyst to cross-reason across A2A artifacts, 4-day confirmation check, and Qdrant policies..."
    })

    evidence = {
        "applicant_claims": {
            "id": applicant.get("id"),
            "business_name": applicant.get("business_name"),
            "gstin": applicant.get("gstin") or applicant.get("tax_id"),
            "msme_udyam_number": applicant.get("msme_udyam_number") or applicant.get("registration_number"),
            "stated_annual_revenue": applicant.get("stated_annual_revenue"),
            "bank_account_number": applicant.get("bank_account_number"),
        },
        "verification_layers": state.get("verification_layers", {}),
        "three_way_comparison": state.get("three_way_comparison", {}),
        "rule_mismatches": mismatches,
        "rule_risk_score": risk_score,
        "rule_recommendation": recommendation,
        "policy_citations": [
            {"policy_code": p.get("policy_code"), "title": p.get("title")}
            for p in state.get("policy_citations", [])
        ],
    }

    ai_res = await run_gemini_underwriting_analysis(evidence)

    # Conservative guardrails: AI can add bounded upward risk or escalate to Officer Review,
    # NEVER downgrade a REJECTED decision or waive required manual verification.
    ai_delta = max(0.0, min(15.0, float(ai_res.get("ai_risk_delta", 0.0) or 0.0)))
    if ai_res.get("ai_status") == "AI_ANALYZED" and ai_delta > 0:
        risk_score = min(100.0, round(risk_score + ai_delta, 1))

    sem_same = (ai_res.get("semantic_identity_assessment") or {}).get("same_legal_entity")
    fin_coh = (ai_res.get("financial_coherence_assessment") or {}).get("coherent")
    subtle_signals = list(ai_res.get("subtle_risk_signals") or [])

    if ai_res.get("ai_status") == "AI_ANALYZED" and (sem_same is False or fin_coh is False or subtle_signals):
        if recommendation == "RECOMMEND_APPROVAL":
            recommendation = "FLAGGED_FOR_LOAN_OFFICER_REVIEW"
            summary = "FLAGGED FOR LOAN OFFICER REVIEW: Gemini AI Underwriting Analyst detected additional semantic or financial signals requiring human review."
        if sem_same is False and not any(m.get("category") == "IDENTITY_REGISTRATION_MISMATCH" for m in mismatches):
            mismatches.append({
                "severity": "MEDIUM",
                "category": "AI_SEMANTIC_IDENTITY_ALERT",
                "field": "business_name",
                "claimed_value": applicant.get("business_name"),
                "verified_fact": "Gemini AI detected semantic entity mismatch across submitted sources",
                "explanation": (ai_res.get("semantic_identity_assessment") or {}).get("reasoning", "Semantic identity discrepancy flagged by AI analyst."),
                "policy_code": "POL-REG-02",
            })

    ai_res["guardrail_note"] = (
        "Hybrid AI Guardrail: Gemini AI risk adjustment is capped (+0..+15) and can never override hard deterministic rejections or waive human review when live APIs are unavailable."
    )

    span.end(outputs={
        "ai_status": ai_res.get("ai_status"),
        "model_name": ai_res.get("model_name"),
        "ai_risk_delta": ai_delta,
        "final_recommendation": recommendation,
        "final_risk_score": risk_score,
    })

    timeline.append({
        "timestamp": time.time(),
        "phase": "AI_UNDERWRITING_ANALYSIS",
        "message": f"Gemini AI Analyst ({ai_res.get('model_name')}): {ai_res.get('ai_status')} | Final Recommendation: {recommendation} (Risk: {risk_score}/100)"
    })

    return {
        "ai_assessment": ai_res,
        "mismatches": mismatches,
        "risk_score": risk_score,
        "recommendation": recommendation,
        "summary_explanation": summary,
        "execution_timeline": timeline,
        "status": "COMPLETED",
    }

# Build the LangGraph Workflow
def build_underwriting_graph():
    builder = StateGraph(UnderwritingState)

    builder.add_node("discover_agents", discover_agents_node)
    builder.add_node("dispatch_tasks", dispatch_a2a_tasks_node)
    builder.add_node("collect_artifacts", collect_artifacts_node)
    builder.add_node("consistency_agent", consistency_agent_node)
    builder.add_node("ai_underwriting_analyst", ai_underwriting_analyst_node)

    builder.set_entry_point("discover_agents")
    builder.add_edge("discover_agents", "dispatch_tasks")
    builder.add_edge("dispatch_tasks", "collect_artifacts")
    builder.add_edge("collect_artifacts", "consistency_agent")
    builder.add_edge("consistency_agent", "ai_underwriting_analyst")
    builder.add_edge("ai_underwriting_analyst", END)

    return builder.compile()

# Instantiated pipeline runner
UNDERWRITING_PIPELINE = build_underwriting_graph()

async def run_underwriting_pipeline(applicant: Dict[str, Any]) -> UnderwritingState:
    trace_id = GLOBAL_TRACER.start_trace(f"LoanUnderwriting_{applicant['id']}", applicant["id"])
    initial_state: UnderwritingState = {
        "applicant": applicant,
        "trace_id": trace_id,
        "discovered_agents": {},
        "dispatched_tasks": {},
        "collected_artifacts": {},
        "consent_status": {},
        "verification_layers": {},
        "three_way_comparison": {},
        "ai_assessment": {},
        "mismatches": [],
        "policy_citations": [],
        "risk_score": 0.0,
        "recommendation": "PENDING",
        "summary_explanation": "",
        "execution_timeline": [],
        "status": "INITIALIZING"
    }

    result = await UNDERWRITING_PIPELINE.ainvoke(initial_state)
    GLOBAL_TRACER.end_trace(trace_id, status=result["status"])
    return result
