"""
Generates real and fake sample documents for the 3 Document Verification Portals:
1. Consent Forms (Real vs Fake)
2. MSME Certificates (Real vs Fake)
3. Bank Statements (Real vs Fake)
Generates both .txt and professional .pdf files.
"""

import os
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.pdfgen import canvas

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SAMPLE_DOCS_DIR = os.path.join(BASE_DIR, "sample_documents")

def ensure_dirs():
    os.makedirs(os.path.join(SAMPLE_DOCS_DIR, "consent_forms"), exist_ok=True)
    os.makedirs(os.path.join(SAMPLE_DOCS_DIR, "msme_certificates"), exist_ok=True)
    os.makedirs(os.path.join(SAMPLE_DOCS_DIR, "bank_statements"), exist_ok=True)

# -------------------------------------------------------------
# 1. CONSENT FORMS
# -------------------------------------------------------------
REAL_CONSENT_TEXT = """================================================================================
BORROWER CONSENT & 4-STEP VERIFICATION AUTHORIZATION LETTER (PORTAL 1 - GENUINE)
================================================================================

DATE: October 26, 2026
LENDER: Commercial SME Credit & Lending Bank Ltd.
APPLICANT ID: APP-001
BUSINESS NAME: Apex Dynamics Enterprises
MSME UDYAM REGISTRATION: UDYAM-DL-01-0088219 (Delhi, Small Enterprise)
GSTIN (GST NUMBER): 07AAACA1234A1Z5 (Delhi Jurisdiction)
BANK ACCOUNT: HDFC Bank Ltd. - A/C No: HDFC-00192837465
REQUESTED LOAN AMOUNT: ₹25,00,000 (INR)
STATED ANNUAL REVENUE: ₹50,00,000 (INR)
CLAIMED GST TURNOVER: ₹50,00,000 (INR)
CLAIMED BANK CREDITS: ₹50,00,000 (INR)
STATED ENTITY STATUS: ACTIVE
OPERATING CASH FLOW: POSITIVE

SENSITIVE DATA PROTECTION NOTICE:
Official GST return invoice manifests and bank transaction ledgers are classified as confidential proprietary data. External agents shall only release zero-knowledge attestations and turnover bracket validations without disclosing itemized transaction logs.

AUTHORIZATION CLAUSE:
I, the undersigned authorized managing partner of Apex Dynamics Enterprises, hereby grant full legal consent to the Lender Bank and its autonomous verification agents to query:
1. The MSME Certificate (Legal Identity): Query Ministry of MSME Udyam Registry (Port 8002) for active standing.
2. The GST Number (Revenue Tracker): Query Tax Records Office (Port 8001) for official GSTR-3B/1 sales return filings.
3. The Bank Statements (Reality Check): Query Certified CPA / Banking Systems (Port 8003) for bank inflows and solvency.

DIGITAL SECURITY TOKEN (THE KEY):
CNS-APP-001.VALID.tax:gst:filings+registry:msme:udyam+cpa:bank:statement.1999999999

AUTHORIZED SIGNATORY:
Name: Alexander Vance
Title: Managing Director, Apex Dynamics Enterprises
Signature: [Digitally Authenticated Cryptographic Signature - VALID]
================================================================================"""

FAKE_CONSENT_TEXT = """================================================================================
BORROWER CONSENT & VERIFICATION LETTER (PORTAL 1 - FAKE / REVOKED TOKEN)
================================================================================

DATE: September 10, 2026 (EXPIRED & EXPLICITLY REVOKED)
LENDER: Commercial SME Credit & Lending Bank Ltd.
APPLICANT ID: APP-003
BUSINESS NAME: Quantum Logistics India Ltd
MSME UDYAM REGISTRATION: UDYAM-KA-02-0099014 (Karnataka, Medium Enterprise)
GSTIN (GST NUMBER): 29AABCQ3788L1Z9 (Karnataka Jurisdiction)
BANK ACCOUNT: State Bank of India - A/C No: SBI-33019284756
REQUESTED LOAN AMOUNT: ₹35,00,000 (INR)
STATED ANNUAL REVENUE: ₹78,00,000 (INR)
STATED ENTITY STATUS: ACTIVE
OPERATING CASH FLOW: POSITIVE

AUTHORIZATION CLAUSE:
Borrower attempted to grant record access under revoked authorization.

DIGITAL SECURITY TOKEN (THE KEY - INVALID / EXPIRED):
CNS-APP-003.EXPIRED.REVOKED-1761400000

AUTHORIZED SIGNATORY:
Name: David Chen
Title: Operations Director, Quantum Logistics India Ltd
Signature: [REVOKED TOKEN - ACCESS REFUSED BY EXTERNAL GATEWAYS]
================================================================================"""


# -------------------------------------------------------------
# 2. MSME CERTIFICATES
# -------------------------------------------------------------
REAL_MSME_TEXT = """================================================================================
GOVERNMENT OF INDIA - MINISTRY OF MICRO, SMALL & MEDIUM ENTERPRISES
UDYAM REGISTRATION CERTIFICATE (PORTAL 2 - GENUINE ACTIVE CERTIFICATE)
================================================================================

UDYAM REGISTRATION NUMBER: UDYAM-DL-01-0088219
NAME OF ENTERPRISE: Apex Dynamics Enterprises
TYPE OF ENTERPRISE: SMALL ENTERPRISE
MAJOR ACTIVITY: MANUFACTURING
SOCIAL CATEGORY OF ENTREPRENEUR: General
DATE OF INCORPORATION / REGISTRATION: 14/03/2019
DATE OF UDYAM COMMENCEMENT: 15/07/2020

ENTERPRISE LOCATION / DETAILS:
District Industries Centre: DIC Central Delhi
State: Delhi (07)
National Industry Classification (NIC): 2819 - Manufacture of general purpose machinery

REGISTRAR VERIFICATION & STANDING:
Official Registry Status: ACTIVE
Standing Assessment: GOOD_STANDING
Delinquent Franchise Fees: None
Legal Authority to Contract Debt: Fully Authorized & Compliant

ISSUING AUTHORITY:
Ministry of Micro, Small & Medium Enterprises, Government of India
Digital Verification Key: UDYAM-VERIFIED-AUTH-88219-DL
================================================================================"""

FAKE_MSME_TEXT = """================================================================================
GOVERNMENT OF INDIA - MINISTRY OF MICRO, SMALL & MEDIUM ENTERPRISES
UDYAM REGISTRATION CERTIFICATE (PORTAL 2 - FAKE / SUSPENDED REGISTRATION)
================================================================================

UDYAM REGISTRATION NUMBER: UDYAM-DL-01-0011928
NAME OF ENTERPRISE: BlueSky Innovations Tech LLP
CLAIMED STATUS ON PAPER: ACTIVE (FRAUDULENT / ALTERED CLAIM)
TYPE OF ENTERPRISE: MICRO ENTERPRISE
MAJOR ACTIVITY: SERVICES (Software Development)
DATE OF INCORPORATION: 10/01/2022
STATE: Delhi (07)

OFFICIAL REGISTRAR ATTRIBUTES:
Official Registry Status: SUSPENDED
Standing Assessment: DEREGISTERED_DELINQUENT_FEES
Revocation Date: 12/08/2024
Reason for Revocation: Delinquent statutory fees, failure to submit mandatory bi-annual declarations.
Legal Authority to Contract Debt: FORFEITED / NOT AUTHORIZED TO BORROW

AUDIT NOTE:
This enterprise certificate has been officially suspended by the Registrar. Borrower cannot enter binding commercial loan contracts.
================================================================================"""


# -------------------------------------------------------------
# 3. BANK STATEMENTS
# -------------------------------------------------------------
REAL_BANK_TEXT = """================================================================================
HDFC BANK LIMITED - COMMERCIAL CURRENT ACCOUNT STATEMENT (PORTAL 3 - GENUINE)
================================================================================

BANK NAME: HDFC Bank Ltd.
BRANCH: Barakhamba Road, Connaught Place, New Delhi - 110001
ACCOUNT NUMBER: HDFC-00192837465
ACCOUNT HOLDER: Apex Dynamics Enterprises
STATEMENT PERIOD: 01-April-2024 to 31-March-2025 (FY 2024-2025)
CURRENCY: Indian Rupee (INR)

ACCOUNT SUMMARY & TURNOVER RECONCILIATION:
Opening Balance (01-Apr-2024): ₹3,80,000.00
TOTAL VERIFIED INFLOWS / CREDITS: ₹51,50,000.00  (Corroborates GST Sales ₹51,00,000)
Total Outflows / Debits: ₹42,20,000.00
Closing Balance (31-Mar-2025): ₹13,10,000.00
Average Monthly Balance (AMB): ₹4,50,000.00
Inward Cheque / Mandate Bounces: 0 (Zero Delinquencies)

OPERATING LIQUIDITY & CPA ASSESSMENT:
Operating Cash Flow: POSITIVE
Auditor Opinion: UNQUALIFIED_CLEAN
EBITDA Margin: 18.4%
Debt Service Coverage Ratio (DSCR): 2.15

CERTIFICATION:
Certified accurate by Meridian & Cross Certified Accountants LLP & HDFC Commercial Banking Interface.
Sensitive transaction-level itemized ledger rows protected under selective disclosure.
================================================================================"""

FAKE_BANK_TEXT = """================================================================================
ICICI BANK LIMITED - COMMERCIAL ACCOUNT STATEMENT (PORTAL 3 - FAKE FORGED INFLOWS)
================================================================================

BANK NAME: ICICI Bank Ltd.
BRANCH: Senapati Bapat Marg, Lower Parel, Mumbai - 400013
ACCOUNT NUMBER: ICICI-99283100234
ACCOUNT HOLDER: Vertex Solaria Energy Pvt Ltd
STATEMENT PERIOD: 01-April-2024 to 31-March-2025 (FY 2024-2025)

CLAIMED / TAMPERED PAPER FIGURES (BORROWER SUBMISSION):
Claimed Total Bank Inflows: ₹65,00,000.00  [FRAUD: TAMPERED PAPER STATEMENT]
Claimed Operating Cash Flow: POSITIVE

ACTUAL CERTIFIED BANK SYSTEM RECORDS (PORT 8003 ATTRIBUTED DATA):
Actual Total Verified Inflows: ₹1,72,000.00  [MASSIVE 38X DISCREPANCY!]
Actual Total Outflows: ₹2,10,000.00
Average Monthly Balance: ₹18,000.00
Actual Operating Cash Flow: NEGATIVE (CASH FLOW DEFICIT)
Inward Cheque Bounces: 2 Inward Return Delinquencies
Auditor Opinion: QUALIFIED_GOING_CONCERN_NOTE

CONSISTENCY CHECK FAILURE:
Stated ₹65 Lakhs contradicts real Bank Inflows (₹1.72 Lakhs) and official GST Returns (₹1.78 Lakhs).
The Consistency Agent will flag a CRITICAL Revenue Match Mismatch.
================================================================================"""


def draw_styled_pdf(filepath: str, title: str, subtitle: str, lines_list: list, accent_color: str, tag_text: str):
    c = canvas.Canvas(filepath, pagesize=letter, pageCompression=0)
    width, height = letter

    # Border
    c.setStrokeColor(colors.HexColor(accent_color))
    c.setLineWidth(2)
    c.rect(36, 36, width - 72, height - 72)

    # Header Box
    c.setFillColor(colors.HexColor(accent_color))
    c.rect(36, height - 90, width - 72, 54, fill=1, stroke=0)

    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 13)
    c.drawCentredString(width / 2.0, height - 60, title)
    c.setFont("Helvetica", 9)
    c.drawCentredString(width / 2.0, height - 78, subtitle)

    # Tag Badge (GENUINE vs FAKE)
    c.setFillColor(colors.white)
    c.setStrokeColor(colors.HexColor(accent_color))
    badge_bg = "#16a34a" if "GENUINE" in tag_text or "REAL" in tag_text else "#dc2626"
    c.setFillColor(colors.HexColor(badge_bg))
    c.roundRect(width - 150, height - 125, 100, 20, 4, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 8)
    c.drawCentredString(width - 100, height - 112, tag_text)

    y = height - 120
    c.setFillColor(colors.HexColor("#0f172a"))
    c.setFont("Helvetica", 8.5)

    for item in lines_list:
        if y < 60:
            break
        if item.startswith("###"):
            y -= 14
            c.setFont("Helvetica-Bold", 9.5)
            c.setFillColor(colors.HexColor(accent_color))
            c.drawString(50, y, item.replace("###", "").strip())
            c.setFont("Helvetica", 8.5)
            c.setFillColor(colors.HexColor("#0f172a"))
        elif item.startswith("---"):
            y -= 8
            c.setStrokeColor(colors.HexColor("#e2e8f0"))
            c.setLineWidth(0.8)
            c.line(50, y, width - 50, y)
            y -= 8
        elif ":" in item and not item.startswith("CNS-"):
            parts = item.split(":", 1)
            c.setFont("Helvetica-Bold", 8.5)
            c.setFillColor(colors.HexColor("#475569"))
            c.drawString(50, y, parts[0] + ":")
            c.setFont("Helvetica", 8.5)
            c.setFillColor(colors.HexColor("#0f172a"))
            c.drawString(210, y, parts[1].strip())
            y -= 14
        else:
            c.drawString(50, y, item)
            y -= 13

    c.save()
    print(f"Generated PDF: {filepath}")


def generate_all():
    ensure_dirs()

    # 1. Consent Forms
    cf_dir = os.path.join(SAMPLE_DOCS_DIR, "consent_forms")
    with open(os.path.join(cf_dir, "real_consent_form_Apex_Dynamics.txt"), "w", encoding="utf-8") as f:
        f.write(REAL_CONSENT_TEXT)
    with open(os.path.join(cf_dir, "fake_consent_form_Expired_Revoked.txt"), "w", encoding="utf-8") as f:
        f.write(FAKE_CONSENT_TEXT)

    draw_styled_pdf(
        os.path.join(cf_dir, "real_consent_form_Apex_Dynamics.pdf"),
        "BORROWER CONSENT & 4-STEP VERIFICATION LETTER",
        "Portal 1: Digital Security Authorization Form • Form A2A-MSME-2026",
        [
            "### 1. BORROWER IDENTIFICATION",
            "Applicant Reference ID: APP-001",
            "Legal Entity Name: Apex Dynamics Enterprises",
            "MSME Udyam Registration: UDYAM-DL-01-0088219 (Small Enterprise)",
            "GSTIN Identification: 07AAACA1234A1Z5 (Delhi Jurisdiction)",
            "Bank Institution & A/C: HDFC Bank Ltd. - A/C HDFC-00192837465",
            "Requested Loan Amount: ₹25,00,000 (INR)",
            "Stated Annual Revenue: ₹50,00,000 (INR)",
            "Stated Entity Status: ACTIVE (Good Standing)",
            "Stated Cash Flow: POSITIVE",
            "---",
            "### 2. FORMAL AUTHORIZATION CLAUSE",
            "Authorizes Lender to query MSME Registry (Port 8002), GST Returns (Port 8001),",
            "and Certified Bank Statements (Port 8003) under zero-knowledge selective disclosure.",
            "---",
            "### 3. DIGITAL SECURITY TOKEN (THE AUTHORIZATION KEY)",
            "CNS-APP-001.VALID.tax:gst:filings+registry:msme:udyam+cpa:bank:statement.1999999999",
            "Status: Cryptographically Signed & Bound to Applicant ID APP-001"
        ],
        "#1e3a8a",
        "REAL / VALID"
    )

    draw_styled_pdf(
        os.path.join(cf_dir, "fake_consent_form_Expired_Revoked.pdf"),
        "BORROWER CONSENT & VERIFICATION LETTER",
        "Portal 1: Digital Security Authorization Form • Revoked Status",
        [
            "### 1. BORROWER IDENTIFICATION",
            "Applicant Reference ID: APP-003",
            "Legal Entity Name: Quantum Logistics India Ltd",
            "MSME Udyam Registration: UDYAM-KA-02-0099014",
            "GSTIN Identification: 29AABCQ3788L1Z9",
            "Requested Loan Amount: ₹35,00,000 (INR)",
            "Stated Annual Revenue: ₹78,00,000 (INR)",
            "---",
            "### 2. REVOKED / EXPIRED STATUS NOTICE",
            "Borrower digital consent token was revoked on 10-Sep-2026.",
            "External authorities will refuse record access upon presentation.",
            "---",
            "### 3. DIGITAL SECURITY TOKEN (THE KEY - EXPIRED)",
            "CNS-APP-003.EXPIRED.REVOKED-1761400000",
            "Status: EXPIRED / REVOKED - GATEWAY ACCESS REFUSED"
        ],
        "#b91c1c",
        "FAKE / EXPIRED"
    )

    # 2. MSME Certificates
    msme_dir = os.path.join(SAMPLE_DOCS_DIR, "msme_certificates")
    with open(os.path.join(msme_dir, "real_msme_certificate_Apex_Dynamics.txt"), "w", encoding="utf-8") as f:
        f.write(REAL_MSME_TEXT)
    with open(os.path.join(msme_dir, "fake_msme_certificate_Suspended_Entity.txt"), "w", encoding="utf-8") as f:
        f.write(FAKE_MSME_TEXT)

    draw_styled_pdf(
        os.path.join(msme_dir, "real_msme_certificate_Apex_Dynamics.pdf"),
        "MINISTRY OF MICRO, SMALL & MEDIUM ENTERPRISES",
        "Portal 2: Official Udyam Registration Certificate • Govt. of India",
        [
            "### 1. UDYAM REGISTRATION DETAILS",
            "Udyam Registration Number: UDYAM-DL-01-0088219",
            "Name of Enterprise: Apex Dynamics Enterprises",
            "Enterprise Classification: SMALL ENTERPRISE",
            "Major Business Activity: MANUFACTURING",
            "Date of Incorporation: 14/03/2019",
            "Jurisdiction / State: Delhi (07)",
            "NIC Code: 2819 - Manufacture of general purpose machinery",
            "---",
            "### 2. OFFICIAL REGISTRAR STANDING (PORT 8002)",
            "Registry Charter Status: ACTIVE",
            "Standing Assessment: GOOD_STANDING",
            "Statutory Franchise Taxes: Up to date & compliant",
            "Legal Authority: Authorized to borrow & enter binding contracts",
            "---",
            "### 3. VERIFICATION WATERMARK",
            "Digital Verification Key: UDYAM-VERIFIED-AUTH-88219-DL"
        ],
        "#1e3a8a",
        "REAL / ACTIVE"
    )

    draw_styled_pdf(
        os.path.join(msme_dir, "fake_msme_certificate_Suspended_Entity.pdf"),
        "MINISTRY OF MICRO, SMALL & MEDIUM ENTERPRISES",
        "Portal 2: Official Udyam Registration Certificate • Suspended Entity",
        [
            "### 1. UDYAM REGISTRATION DETAILS",
            "Udyam Registration Number: UDYAM-DL-01-0011928",
            "Name of Enterprise: BlueSky Innovations Tech LLP",
            "Claimed Status on Paper: ACTIVE (Forged / Altered Submission)",
            "Enterprise Classification: MICRO ENTERPRISE",
            "Major Business Activity: SERVICES (Software Tech)",
            "Date of Incorporation: 10/01/2022",
            "---",
            "### 2. ACTUAL OFFICIAL REGISTRY RECORD (PORT 8002)",
            "Actual Registry Status: SUSPENDED",
            "Standing Assessment: DEREGISTERED_DELINQUENT_FEES",
            "Revocation Reason: Delinquent franchise fees & failure to file declarations",
            "Legal Authority: FORFEITED / NOT AUTHORIZED TO BORROW",
            "---",
            "### 3. AUDIT RESULT",
            "The Consistency Agent will catch this corporate charter suspension immediately."
        ],
        "#b91c1c",
        "FAKE / SUSPENDED"
    )

    # 3. Bank Statements
    bank_dir = os.path.join(SAMPLE_DOCS_DIR, "bank_statements")
    with open(os.path.join(bank_dir, "real_bank_statement_HDFC_Apex_Dynamics.txt"), "w", encoding="utf-8") as f:
        f.write(REAL_BANK_TEXT)
    with open(os.path.join(bank_dir, "fake_bank_statement_Forged_Inflows.txt"), "w", encoding="utf-8") as f:
        f.write(FAKE_BANK_TEXT)

    draw_styled_pdf(
        os.path.join(bank_dir, "real_bank_statement_HDFC_Apex_Dynamics.pdf"),
        "HDFC BANK - COMMERCIAL CURRENT ACCOUNT STATEMENT",
        "Portal 3: Certified Annual Account Reconciliation • FY 2024-2025",
        [
            "### 1. ACCOUNT PROFILE",
            "Commercial Institution: HDFC Bank Ltd.",
            "Account Number: HDFC-00192837465",
            "Account Holder Name: Apex Dynamics Enterprises",
            "Statement Fiscal Period: 01-April-2024 to 31-March-2025",
            "---",
            "### 2. CERTIFIED CASH FLOW RECONCILIATION",
            "Opening Balance: ₹3,80,000.00",
            "Total Annual Inflows / Credits: ₹51,50,000.00 (Corroborates GST ₹51.0L)",
            "Total Outflows / Debits: ₹42,20,000.00",
            "Closing Ledger Balance: ₹13,10,000.00",
            "Average Monthly Balance: ₹4,50,000.00",
            "Inward Cheque Bounces: 0 (Zero Delinquencies)",
            "---",
            "### 3. AUDIT & SOLVENCY ASSESSMENT",
            "Operating Cash Flow: POSITIVE",
            "CPA Opinion: UNQUALIFIED_CLEAN",
            "The Revenue Match: Bank Inflows match official GST Returns."
        ],
        "#1e3a8a",
        "REAL / MATCH"
    )

    draw_styled_pdf(
        os.path.join(bank_dir, "fake_bank_statement_Forged_Inflows.pdf"),
        "ICICI BANK - COMMERCIAL CURRENT ACCOUNT STATEMENT",
        "Portal 3: Tampered Account Submission • Forged Revenue Claims",
        [
            "### 1. ACCOUNT PROFILE",
            "Commercial Institution: ICICI Bank Ltd.",
            "Account Number: ICICI-99283100234",
            "Account Holder Name: Vertex Solaria Energy Pvt Ltd",
            "---",
            "### 2. FORGED PAPER CLAIM vs ACTUAL BANK SYSTEM (PORT 8003)",
            "Claimed Paper Deposits: ₹65,00,000.00  (FORGED CLAIM)",
            "Actual Verified Bank Inflows: ₹1,72,000.00  (MASSIVE 38X DISCREPANCY!)",
            "Actual GST Return Sales: ₹1,78,000.00  (Tax Bracket ₹1.5L - ₹2.0L)",
            "Actual Operating Cash Flow: NEGATIVE (-₹38,000 Deficit)",
            "Inward Cheque Bounces: 2 Inward Return Delinquencies",
            "---",
            "### 3. CONSISTENCY TEST OUTCOME",
            "The Revenue Match Failed: Bank deposits do not support claimed ₹65 Lakhs."
        ],
        "#b91c1c",
        "FAKE / FORGED"
    )

    print("\n[SUCCESS] Generated all 3 Portal Real & Fake sample documents!")

if __name__ == "__main__":
    generate_all()
