"""
Script to generate official professional PDF consent letters for all synthetic applicants.
Uses ReportLab with pageCompression=0 for uncompressed text readability and 100% PDF compliance.
"""

import os
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.pdfgen import canvas
from common.synthetic_data import SYNTHETIC_APPLICANTS

SAMPLE_DIR = os.path.join(os.path.dirname(__file__), "sample_consent_letters")

def draw_pdf_consent_letter(filepath: str, app: dict):
    # Set pageCompression=0 so text is clean and directly indexable by search & parsers
    c = canvas.Canvas(filepath, pagesize=letter, pageCompression=0)
    width, height = letter

    # Border & Header Accent Bar
    c.setStrokeColor(colors.HexColor("#1e3a8a")) # Deep Navy Blue
    c.setLineWidth(2)
    c.rect(36, 36, width - 72, height - 72)

    c.setFillColor(colors.HexColor("#1e3a8a"))
    c.rect(36, height - 90, width - 72, 54, fill=1, stroke=0)

    # Header Title
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 14)
    c.drawCentredString(width / 2.0, height - 60, "BORROWER CONSENT & 4-STEP VERIFICATION LETTER")
    c.setFont("Helvetica", 9)
    c.drawCentredString(width / 2.0, height - 78, "Commercial SME Credit Underwriting • Standard Form A2A-MSME-2026")

    # Metadata Row
    y = height - 115
    c.setFillColor(colors.HexColor("#334155"))
    c.setFont("Helvetica-Bold", 9)
    c.drawString(50, y, "DATE: October 26, 2026")
    c.drawRightString(width - 50, y, f"APPLICANT ID: {app['id']}")

    y -= 14
    c.drawString(50, y, "LENDER: Commercial SME Lending Bank Ltd.")
    c.drawRightString(width - 50, y, f"JURISDICTION: {app.get('jurisdiction', 'India')}")

    # Separator Line
    y -= 10
    c.setStrokeColor(colors.HexColor("#cbd5e1"))
    c.setLineWidth(0.8)
    c.line(50, y, width - 50, y)

    # Section 1: Business & Registration Profile Table
    y -= 20
    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(colors.HexColor("#0f172a"))
    c.drawString(50, y, "1. BORROWER IDENTIFICATION & STATUTORY REGISTRATIONS")

    fields = [
        ("Legal Business Name:", app["business_name"]),
        ("MSME Udyam Number:", f"{app['msme_udyam_number']} ({app.get('enterprise_type', 'Small')} Enterprise)"),
        ("GSTIN (GST Number):", f"{app['gstin']} (Official Tax Identification)"),
        ("Bank & Account No:", f"{app['bank_name']} — A/C {app['bank_account_number']}"),
        ("Requested Loan Amount:", f"₹{app['requested_loan_amount']:,} INR"),
        ("Stated Annual Revenue:", f"₹{app['stated_annual_revenue']:,} INR"),
        ("Claimed GST Turnover:", f"₹{app.get('claimed_gst_turnover', app['stated_annual_revenue']):,} INR"),
        ("Claimed Bank Inflows:", f"₹{app.get('claimed_bank_credits', app['stated_annual_revenue']):,} INR"),
        ("Claimed Charter Status:", f"{app.get('stated_entity_status', 'ACTIVE')} (Good Standing)"),
        ("Stated Cash Flow:", f"{app.get('stated_operating_cashflow', 'POSITIVE')}")
    ]

    y -= 16
    c.setFont("Helvetica", 9)
    for label, val in fields:
        c.setFillColor(colors.HexColor("#475569"))
        c.drawString(60, y, label)
        c.setFillColor(colors.HexColor("#0f172a"))
        c.setFont("Helvetica-Bold", 9)
        c.drawString(220, y, str(val))
        c.setFont("Helvetica", 9)
        y -= 16

    # Section 2: Sensitive Data Protection Notice
    y -= 8
    c.setFillColor(colors.HexColor("#f8fafc"))
    c.setStrokeColor(colors.HexColor("#e2e8f0"))
    c.rect(50, y - 40, width - 100, 48, fill=1, stroke=1)

    c.setFillColor(colors.HexColor("#b45309")) # Amber dark
    c.setFont("Helvetica-Bold", 8.5)
    c.drawString(60, y - 6, "SENSITIVE DATA PROTECTION & ZERO-KNOWLEDGE POLICY:")
    c.setFillColor(colors.HexColor("#334155"))
    c.setFont("Helvetica", 8)
    c.drawString(60, y - 20, "Official GST return invoice manifests and bank transaction ledgers are classified as confidential proprietary data.")
    c.drawString(60, y - 32, "Autonomous verification agents disclose only turnover brackets, credit totals, and solvency without leaking raw rows.")

    # Section 3: Legal Authorization Clauses (The 4 Steps)
    y -= 60
    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(colors.HexColor("#0f172a"))
    c.drawString(50, y, "2. FORMAL AUTHORIZATION CLAUSE (4-STEP VERIFICATION)")

    y -= 14
    c.setFont("Helvetica", 8)
    c.setFillColor(colors.HexColor("#334155"))
    c.drawString(50, y, "I, the authorized representative of the borrower, grant full legal authority to the Lender Bank to query:")

    steps = [
        "• MSME Certificate (Port 8002): Ministry of MSME Udyam Registry for legal registration, classification, and charter standing.",
        "• GST Number (Port 8001): Tax Records Office to verify official GSTR-3B/1 sales return filings and turnover brackets.",
        "• Bank Statements (Port 8003): Certified Banking / CPA systems to verify total annual deposits, liquidity, and solvency.",
        "• Cross-Verification: The Consistency Agent to test Revenue Match (Bank vs GST) & Identity Match (MSME vs GST)."
    ]
    for step in steps:
        y -= 13
        c.drawString(60, y, step)

    # Section 4: Digital Security Token Box (The Key)
    y -= 25
    c.setFillColor(colors.HexColor("#eff6ff")) # Soft blue box
    c.setStrokeColor(colors.HexColor("#3b82f6")) # Blue border
    c.rect(50, y - 42, width - 100, 48, fill=1, stroke=1)

    c.setFillColor(colors.HexColor("#1d4ed8"))
    c.setFont("Helvetica-Bold", 9)
    c.drawString(60, y - 8, "DIGITAL SECURITY TOKEN (THE AUTHORIZATION KEY):")
    c.setFont("Courier-Bold", 8.5)
    c.setFillColor(colors.HexColor("#0f172a"))
    c.drawString(60, y - 26, app["consent_token"])

    # Signatory Block
    y -= 68
    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(colors.HexColor("#0f172a"))
    c.drawString(50, y, "AUTHORIZED SIGNATORY:")
    c.drawRightString(width - 50, y, "SECURITY VERIFICATION STAMP:")

    y -= 14
    c.setFont("Helvetica", 8.5)
    c.drawString(50, y, f"Name: {app.get('signatory_name', 'Authorized Managing Director')}")
    c.drawRightString(width - 50, y, "[DIGITALLY AUTHENTICATED]")

    y -= 12
    c.drawString(50, y, f"Entity: {app['business_name']}")
    c.drawRightString(width - 50, y, "SHA-256 HMAC Bound")

    c.save()
    print(f"Generated PDF: {filepath}")

def main():
    os.makedirs(SAMPLE_DIR, exist_ok=True)
    
    signatories = {
        "APP-001": "Alexander Vance, Managing Director",
        "APP-002": "Elena Rostova, Chief Executive Officer",
        "APP-003": "David Chen, Operations Director",
        "APP-004": "Vikramaditya Malhotra, Designated Partner",
        "APP-005": "Meera Deshmukh, Proprietor",
        "APP-006": "Rajeshwar Singhania, Managing Partner",
        "APP-007": "P. K. Murthy, Chairman & MD"
    }

    filenames = {
        "APP-001": "consent_letter_APP-001_Apex_Dynamics.pdf",
        "APP-002": "consent_letter_APP-002_Vertex_Solaria_Mismatch.pdf",
        "APP-003": "consent_letter_APP-003_Quantum_Logistics_Expired.pdf",
        "APP-004": "consent_letter_APP-004_BlueSky_Suspended.pdf",
        "APP-005": "consent_letter_APP-005_Starlight_Bakery.pdf",
        "APP-006": "consent_letter_APP-006_Milan_Marbles.pdf",
        "APP-007": "consent_letter_APP-007_PKM_Constructions.pdf"
    }

    for app in SYNTHETIC_APPLICANTS:
        app_id = app["id"]
        app_copy = dict(app)
        app_copy["signatory_name"] = signatories.get(app_id, "Authorized Officer")
        fname = filenames.get(app_id, f"consent_letter_{app_id}.pdf")
        fpath = os.path.join(SAMPLE_DIR, fname)
        draw_pdf_consent_letter(fpath, app_copy)

if __name__ == "__main__":
    main()

