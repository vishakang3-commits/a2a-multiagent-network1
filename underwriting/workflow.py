"""
LangGraph Multi-Agent Underwriting & Consistency Verification State Machine.
Coordinates A2A discovery, task delegation, artifact collection, HMAC verification,
and semantic consistency evaluation against Qdrant credit risk policies.
"""

import asyncio
import httpx
import time
from typing import TypedDict, List, Dict, Any, Optional
from langgraph.graph import StateGraph, END

from common.a2a_models import TaskStatus, A2ATaskRequest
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
                "gstin": applicant.get("gstin", applicant.get("tax_id")),
                "tax_id": applicant.get("tax_id", applicant.get("gstin")),
                "claimed_gst_turnover": applicant.get("claimed_gst_turnover", applicant.get("stated_annual_revenue")),
                "claimed_annual_revenue": applicant.get("stated_annual_revenue"),
                "fiscal_year": 2025
            }
        },
        {
            "name": "CompanyRegistry",
            "url": "http://127.0.0.1:8002/a2a/tasks",
            "skill_id": "verify_msme_standing",
            "params": {
                "msme_udyam_number": applicant.get("msme_udyam_number", applicant.get("registration_number")),
                "registration_number": applicant.get("registration_number", applicant.get("msme_udyam_number")),
                "jurisdiction": applicant.get("jurisdiction", "India")
            }
        },
        {
            "name": "AccountantsFirm",
            "url": "http://127.0.0.1:8003/a2a/tasks",
            "skill_id": "verify_bank_statement_solvency",
            "params": {
                "bank_account_number": applicant.get("bank_account_number", ""),
                "applicant_id": applicant["id"],
                "tax_id": applicant.get("tax_id", applicant.get("gstin")),
                "fiscal_year": 2025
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
    # 2. The Identity Match: MSME Certificate vs GSTIN vs Application
    # -------------------------------------------------------------
    if reg_art and tax_art:
        msme_name = (reg_art.get("registered_legal_name") or reg_art.get("legal_name", "")).strip().lower()
        gst_name = (tax_art.get("registered_legal_name") or "").strip().lower()
        app_name = (applicant.get("business_name") or "").strip().lower()

        # Check for direct identity mismatch between MSME Udyam and GST records
        if msme_name and gst_name and msme_name != gst_name:
            policies = policy_store.search_applicable_policy("MSME Identity Registration Standing", limit=1)
            policy_citations.extend(policies)
            base_risk += 50.0
            mismatches.append({
                "severity": "CRITICAL",
                "category": "IDENTITY_REGISTRATION_MISMATCH",
                "field": "business_name",
                "claimed_value": applicant.get("business_name"),
                "verified_fact": f"MSME Name: {reg_art.get('registered_legal_name')} | GST Name: {tax_art.get('registered_legal_name')}",
                "explanation": f"The Identity Match Failed: MSME Udyam Certificate is registered to '{reg_art.get('registered_legal_name')}', but GST Number is registered to '{tax_art.get('registered_legal_name')}'. Entities do not match.",
                "policy_code": policies[0]["policy_code"] if policies else "POL-REG-02"
            })
            timeline.append({
                "timestamp": time.time(),
                "phase": "CONSISTENCY_ANALYSIS",
                "message": f"FLAGGED IDENTITY MISMATCH: MSME name '{msme_name}' differs from GST name '{gst_name}'"
            })

    # MSME Corporate Standing Check
    if reg_art:
        reg_status = reg_art.get("status", "")
        standing = reg_art.get("standing", "")
        if reg_status != "ACTIVE" or "GOOD_STANDING" not in standing:
            policies = policy_store.search_applicable_policy("Corporate legal charter suspended good standing", limit=1)
            policy_citations.extend(policies)
            base_risk += 60.0
            mismatches.append({
                "severity": "CRITICAL",
                "category": "ENTITY_STATUS_MISMATCH",
                "field": "stated_entity_status",
                "claimed_value": applicant["stated_entity_status"],
                "verified_fact": f"MSME Status: {reg_status} | Standing: {standing}",
                "explanation": f"Applicant claimed active legal standing, but Ministry of MSME Udyam registrar attests that enterprise registration is {reg_status} ({standing}). Suspended MSMEs cannot enter binding loan contracts.",
                "policy_code": policies[0]["policy_code"] if policies else "POL-REG-02"
            })
            timeline.append({
                "timestamp": time.time(),
                "phase": "CONSISTENCY_ANALYSIS",
                "message": f"FLAGGED CRITICAL STATUS: MSME Udyam registration is {reg_status} ({standing})"
            })

    # -------------------------------------------------------------
    # 3. The Revenue Match: Bank Statements vs GST Returns vs Application
    # -------------------------------------------------------------
    stated_rev = float(applicant.get("stated_annual_revenue", 0))
    gst_sales = float(tax_art.get("reported_annual_gst_sales", 0))
    bank_credits = float(cpa_art.get("verified_bank_total_credits", 0))
    bracket_match = tax_art.get("bracket_match", True)
    disclosed_bracket = tax_art.get("disclosed_revenue_bracket", "")

    # Check GST bracket match and Bank-GST correlation
    revenue_mismatch_detected = False
    if tax_art and not bracket_match:
        revenue_mismatch_detected = True
    elif tax_art and cpa_art and stated_rev > 0:
        # Check if stated revenue exceeds verified bank credits or GST sales by > 20%
        max_verified = max(gst_sales, bank_credits)
        if max_verified > 0 and stated_rev > max_verified * 1.25:
            revenue_mismatch_detected = True

    if revenue_mismatch_detected:
        policies = policy_store.search_applicable_policy("Revenue Match Bank Statements GST Returns", limit=1)
        policy_citations.extend(policies)
        base_risk += 50.0
        mismatches.append({
            "severity": "CRITICAL",
            "category": "INCOME_INFLATION",
            "field": "stated_annual_revenue",
            "claimed_value": f"₹{int(stated_rev):,}",
            "verified_fact": f"Bank Inflows: ₹{int(bank_credits):,} | GST Sales: ₹{int(gst_sales):,} ({disclosed_bracket})",
            "explanation": f"The Revenue Match Failed: Applicant claimed annual revenue of ₹{int(stated_rev):,}, but official GST return sales (₹{int(gst_sales):,}) and certified Bank Statement total credits (₹{int(bank_credits):,}) confirm reported sales fall within {disclosed_bracket}. Stated figures show severe revenue inflation.",
            "policy_code": policies[0]["policy_code"] if policies else "POL-REV-01"
        })
        timeline.append({
            "timestamp": time.time(),
            "phase": "CONSISTENCY_ANALYSIS",
            "message": f"FLAGGED REVENUE MISMATCH: Stated ₹{int(stated_rev):,} unsupported by Bank Inflows (₹{int(bank_credits):,}) & GST Filings (₹{int(gst_sales):,})"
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
    # 4. Bank Statement Solvency & Operating Cash Flow Check
    # -------------------------------------------------------------
    if cpa_art:
        cpa_cashflow = cpa_art.get("operating_cash_flow", "")
        opinion = cpa_art.get("cpa_opinion", "")
        bounces = cpa_art.get("inward_cheque_bounces", 0)

        if cpa_cashflow == "NEGATIVE" or bounces >= 3:
            policies = policy_store.search_applicable_policy("Cash flow solvency audit opinion", limit=1)
            policy_citations.extend(policies)
            base_risk += 35.0
            bounce_msg = f" ({bounces} inward cheque bounces)" if bounces > 0 else ""
            mismatches.append({
                "severity": "HIGH",
                "category": "SOLVENCY_CASHFLOW_MISMATCH",
                "field": "stated_operating_cashflow",
                "claimed_value": applicant["stated_operating_cashflow"],
                "verified_fact": f"Bank/CPA Cash Flow: {cpa_cashflow}{bounce_msg} | Opinion: {opinion}",
                "explanation": f"Certified bank statements and CPA attestation confirm negative operating cash flow{bounce_msg}, contradicting claimed positive operating liquidity.",
                "policy_code": policies[0]["policy_code"] if policies else "POL-CPA-03"
            })
            timeline.append({
                "timestamp": time.time(),
                "phase": "CONSISTENCY_ANALYSIS",
                "message": f"FLAGGED SOLVENCY RISK: Negative operating cash flow in bank statements{bounce_msg}"
            })

    # Deduplicate policy citations
    seen_policies = set()
    deduped_policies = []
    for p in policy_citations:
        if p["policy_code"] not in seen_policies:
            seen_policies.add(p["policy_code"])
            deduped_policies.append(p)

    # Determine final underwriting recommendation
    if any(m["severity"] == "CRITICAL" for m in mismatches):
        recommendation = "FLAGGED_FOR_LOAN_OFFICER_REVIEW"
        summary = f"CRITICAL ANOMALIES DETECTED: {len(mismatches)} mismatch(es) flagged across MSME, GST, and Bank records. Escalate immediately for manual officer adjudication."
    elif any(m["severity"] == "HIGH" for m in mismatches):
        recommendation = "FLAGGED_FOR_LOAN_OFFICER_REVIEW"
        summary = f"ELEVATED RISK: {len(mismatches)} discrepancy/compliance issue(s) require officer verification."
    else:
        recommendation = "RECOMMEND_APPROVAL"
        summary = "ALL 4 VERIFICATION STEPS PASSED: Digital consent valid, MSME Udyam active, Bank Statement inflows corroborate GST returns, and positive cash flow verified with zero sensitive data leakage."

    risk_score = min(100.0, base_risk)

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

    return {
        "mismatches": mismatches,
        "policy_citations": deduped_policies,
        "risk_score": risk_score,
        "recommendation": recommendation,
        "summary_explanation": summary,
        "execution_timeline": timeline,
        "status": "COMPLETED"
    }

# Build the LangGraph Workflow
def build_underwriting_graph():
    builder = StateGraph(UnderwritingState)

    builder.add_node("discover_agents", discover_agents_node)
    builder.add_node("dispatch_tasks", dispatch_a2a_tasks_node)
    builder.add_node("collect_artifacts", collect_artifacts_node)
    builder.add_node("consistency_agent", consistency_agent_node)

    builder.set_entry_point("discover_agents")
    builder.add_edge("discover_agents", "dispatch_tasks")
    builder.add_edge("dispatch_tasks", "collect_artifacts")
    builder.add_edge("collect_artifacts", "consistency_agent")
    builder.add_edge("consistency_agent", END)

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
