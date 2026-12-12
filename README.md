# A2A Cross-Bank Loan Underwriting & Document Verification Network

A federated multi-agent commercial loan verification system built with **4 independent FastAPI A2A microservices**, **LangGraph**, **Qdrant**, **Langfuse**, **Sandbox GSTIN API**, **PyMuPDF + OpenCV QR + OCR inspection**, and **pdfplumber** bank statement analysis.

---

## Architecture Overview

```
                     ┌───────────────────────────────────────────────────┐
                     │     Lender Underwriting Agent (Port :8000)        │
                     │   LangGraph Orchestrator • Web Console • Qdrant   │
                     └─────────┬───────────────┬───────────────┬─────────┘
                               │ A2A Protocol  │               │
                               ▼               ▼               ▼
              ┌────────────────────┐ ┌──────────────────┐ ┌──────────────────────┐
              │  GST / Tax Agent   │ │ MSME Udyam Agent │ │ Banking / CPA Agent  │
              │    (Port :8001)    │ │   (Port :8002)   │ │     (Port :8003)     │
              │ Sandbox GSTIN API  │ │ PDF/Image/QR/OCR │ │ PDF Tx & Forensics   │
              └────────────────────┘ └──────────────────┘ └──────────────────────┘
```

### Preserved A2A Guarantees
- **Agent Discovery**: Polls `/.well-known/agent.json` on Ports `8001`, `8002`, and `8003`.
- **Async Task Lifecycle**: `POST /a2a/tasks` dispatch and `GET /a2a/tasks/{task_id}` polling.
- **Consent Enforcement**: Cryptographic token structure, expiry, applicant match, and scope validation (`tax:gst:filings`, `registry:msme:udyam`, `cpa:bank:statement`).
- **HMAC-SHA256 Integrity**: Artifacts signed by issuer keys and verified on collection.
- **Selective Disclosure**: Confidential transaction rows and promoter identifiers withheld from disclosed artifacts.

---

## Verification Capabilities & Standardized Statuses

Every agent outputs one of six honest verification statuses:

| Status | Meaning |
|---|---|
| `LIVE_VERIFIED` | Verified via an authorized live production API |
| `SANDBOX_VERIFIED` | Verified using Sandbox.co.in GSTIN compliance API / test ledger |
| `DOCUMENT_CHECKED` | Document extraction, QR allowlist / PDF consistency checks passed |
| `MANUAL_REVIEW` | Human verification required (tampering alerts, missing QR, or no live API) |
| `FAILED` | Validation failed (invalid GSTIN/Udyam, suspended entity, QR mismatch) |
| `UNAVAILABLE` | External verification API unavailable, unconfigured, or timed out |

### 1. GST Verification Agent (Port 8001)
- Validates 15-character Indian GSTIN syntax prior to API calls.
- Queries configured **Sandbox.co.in GSTIN API** (`SANDBOX_API_KEY`, `SANDBOX_API_SECRET`) for legal/trade name, state, registration date, and status.
- Explicitly marks `gstr1_gstr3b_verified = False` and `turnover_verified = False` for basic GSTIN lookups (never fabricates turnover figures).

### 2. MSME / Udyam Verification Agent (Port 8002)
- Accepts **PDF and Image** certificates (`.pdf`, `.png`, `.jpg`, `.jpeg`, `.webp`).
- Extracts visible text via **PyMuPDF (`fitz`)** + optional **Tesseract OCR** (`pytesseract`).
- Detects and decodes QR codes using **OpenCV** (`QRCodeDetector`) across rendered pages & embedded images.
- Validates QR URL hostnames against an explicit Indian Government domain allowlist (`udyamregistration.gov.in`, `msme.gov.in`, `apisetu.gov.in`, `digilocker.gov.in`).
- Inspects PDF metadata, creation vs modification dates, fonts, and overlapping blocks for tampering indicators.
- Never treats QR decoding or PDF inspection as proof of live registration (`DOCUMENT_CHECKED` / `MANUAL_REVIEW` when live Udyam API is unavailable).

### 3. Banking / Accountant Agent (Port 8003)
- Fully document-based **pdfplumber + PyMuPDF** analysis of borrower-uploaded bank statement PDFs (no bank API dependency).
- Extracts transaction lines (`date`, `description`, `debit`, `credit`, `balance`), total credits/debits, monthly cash flow, average monthly credits, average balance, inward cheque bounces, unusual transactions, and non-revenue inflows (loan disbursements, self/owner transfers).
- Masks account numbers (`XXXX-...`) and inspects PDF forensics. Explicitly sets `bank_origin_authenticated = False`.

### 4. Lender Underwriting Agent (Port 8000)
- Separates **Document Authenticity**, **Cross-Agent Data Consistency**, and **Live Verification Coverage**.
- Generates a Risk Score (`0–100`) and conservative final result:
  - `RECOMMEND_APPROVAL` (only when live authorized checks verify all sources cleanly)
  - `FLAGGED_FOR_LOAN_OFFICER_REVIEW` (when live APIs are missing/inconclusive or non-critical warnings exist)
  - `REJECTED` (critical discrepancies, invalid/cancelled GSTIN, QR domain/data tampering, suspended MSME, severe income inflation, consent failure)

---

## Setup & Running

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure `.env` (Never Commit Keys)
```ini
SUREPASS_BASE_URL=https://kyc-api.surepass.io
SUREPASS_API_TOKEN=

SANDBOX_BASE_URL=https://test-api.sandbox.co.in
SANDBOX_API_KEY=your_sandbox_key
SANDBOX_API_SECRET=your_sandbox_secret
```
*(Or click **`⚙️ API Keys`** in the top right of the web portal.)*

### 3. Start All 4 Agents
```bash
python run_network.py
```
Open **[http://localhost:8000](http://localhost:8000)**.

### 4. Run Automated Tests
```bash
python test_network.py
```
