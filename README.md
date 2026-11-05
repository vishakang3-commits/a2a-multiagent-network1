# A2A Cross-Bank Loan Document Verification Network

An end-to-end multi-agent system coordinating independent agents over the **A2A (Agent-to-Agent) Protocol** for privacy-preserving, zero-leakage commercial loan underwriting. Built for high-difficulty hackathons, enterprise portfolios, and production credit systems.

---

## 📌 Executive Summary & Resume Bullets

> **Resume Bullet:**  
> *Built a cross-institution loan verification network in which lender and institution agents communicate over the A2A protocol, disclose only consented minimal facts as task artifacts, and flag application mismatches via LangGraph and Qdrant for loan officer review.*

- **Problem:** When small businesses apply for commercial credit, proof of income, corporate registration, and audited accounts are locked across disparate institutions. Verification historically relies on manual emails and unredacted document leaks taking 2–4 weeks.
- **Solution:** Each institution runs an autonomous A2A service with an **Agent Card** (`/.well-known/agent.json`). The lender underwriting agent discovers these services, checks digital consent tokens, delegates verification tasks naming strictly minimal parameters, and processes signed **Task Artifacts** with zero raw data exposure.
- **Key Breakthrough:** Privacy-preserving selective disclosure. Institutions attest to income brackets and good standing without disclosing raw balance sheets, tax returns, or owner identifiers.

---

## 🛠️ Architecture & Tech Stack

| Layer | Technology | Role |
|---|---|---|
| **Agent Protocol** | A2A Protocol Standard | Dynamic Agent Cards (`/.well-known/agent.json`), Tasks, Task Artifacts, HMAC Signatures |
| **Multi-Agent Orchestrator** | **LangGraph** | Directed state machine coordinating discovery, task delegation, artifact collection, and consistency mismatch analysis |
| **Microservice Backend** | **FastAPI + Uvicorn** | 4 independent agents running on dedicated local ports |
| **Vector Database** | **Qdrant** | In-memory semantic policy store for credit risk guidelines & compliance retrieval |
| **Observability** | **Langfuse** | Distributed traces, span latencies, and multi-agent audit logging |
| **User Interface** | Modern Vanilla HTML5/CSS3/ES6 | Glassmorphic dark-mode dashboard, animated network topology, artifact inspector, loan officer console |

---

## 🌐 The 4 Federated A2A Agents

```
                        ┌──────────────────────────────────────────────┐
                        │   Lender Underwriting Agent (Port :8000)     │
                        │      LangGraph Orchestrator & UI Console     │
                        └───────┬──────────────┬──────────────┬────────┘
                                │              │              │
                   A2A Protocol │              │              │
                                ▼              ▼              ▼
                 ┌──────────────────┐ ┌──────────────────┐ ┌──────────────────┐
                 │Tax Records Office│ │ Company Registry │ │Accountants' Firm │
                 │   (Port :8001)   │ │   (Port :8002)   │ │   (Port :8003)   │
                 └──────────────────┘ └──────────────────┘ └──────────────────┘
```

1. **Lender Underwriting Agent (`http://localhost:8000`)**
   - Polls federated seeds to discover Agent Cards.
   - Executes LangGraph pipeline: Discovery → Task Dispatch → Artifact Collection → Consistency Analysis.
   - Integrates Qdrant for policy matching and Langfuse for distributed tracing.
   - Hosts the interactive Loan Officer Review Console.

2. **Tax Records Office Agent (`http://localhost:8001`)**
   - Holds private IRS / state tax return records.
   - Declares skills: `verify_revenue_bracket`, `verify_tax_filing_status`.
   - **Selective Disclosure:** Discloses income bracket (`$150k - $200k`) rather than exact gross receipts (`$178,200.00`).

3. **Company Registry Agent (`http://localhost:8002`)**
   - Holds Secretary of State corporate registration charters.
   - Declares skill: `verify_corporate_standing`.
   - Discloses charter standing, formation date, and active/suspended status.

4. **Accountants' Firm Agent (`http://localhost:8003`)**
   - Holds certified CPA financial ledgers.
   - Declares skill: `verify_financial_solvency`.
   - Attests to operating cash flow (Positive/Negative) and audit opinions without releasing raw general ledgers.

---

## 🧪 5 Synthetic Applicant Scenarios

1. **`APP-001`: Apex Dynamics LLC (Clean Match / Recommended Approval)**
   - Stated revenue: $500,000. Verified tax bracket: $450k–$550k. Charter active. Clean audit.
2. **`APP-002`: Vertex Solaria Inc. (Flagged Income Inflation Mismatch)**
   - Stated revenue: $650,000. Real tax records: $150k–$200k. Accountant confirms negative operating cash flow. Flagged as **CRITICAL INFLATION**!
3. **`APP-003`: Quantum Logistics Ltd. (Consent Authorization Failure)**
   - Consent token is expired/revoked. Tax authority denies task with `CONSENT_REJECTED`.
4. **`APP-004`: BlueSky Innovations Inc. (Corporate Charter Suspended Fraud)**
   - Stated entity is active Delaware corp. Registrar reveals status is `SUSPENDED / DELINQUENT`.
5. **`APP-005`: Starlight Artisan Bakery (Micro-Business Standard Tier)**
   - Small business with modest turnover; corroborated across all checks.

---

## 🚀 How to Run the Network

### 1. Launch the Multi-Agent Cluster
```bash
python run_network.py
```
This boots all four services simultaneously, waits for health checks, and federates the network.

### 2. Access the Dashboard
Open your browser to:
**`http://localhost:8000`**

### 3. Inspect A2A Agent Cards
- Tax Records: `http://localhost:8001/.well-known/agent.json`
- Company Registry: `http://localhost:8002/.well-known/agent.json`
- Accountants' Firm: `http://localhost:8003/.well-known/agent.json`

