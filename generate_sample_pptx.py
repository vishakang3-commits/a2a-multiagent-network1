"""
Generates Fake PPT (PowerPoint presentation) files for the 3-portal manual upload:
1. fake_loan_application_presentation.pptx (Contains all 3 fake documents across slides)
2. fake_consent_form.pptx
3. fake_msme_certificate.pptx
4. fake_bank_statement.pptx
"""

import os
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SAMPLE_DOCS_DIR = os.path.join(BASE_DIR, "sample_documents")
PPT_DIR = os.path.join(SAMPLE_DOCS_DIR, "ppt_files")
os.makedirs(PPT_DIR, exist_ok=True)

def apply_slide_background(slide, rgb_color):
    background = slide.background
    fill = background.fill
    fill.solid()
    fill.fore_color.rgb = rgb_color

def create_card_box(slide, left, top, width, height, title, body_lines, accent_color=RGBColor(220, 38, 38)):
    # Add title shape
    title_box = slide.shapes.add_textbox(left, top, width, Inches(0.8))
    tf = title_box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(22)
    p.font.bold = True
    p.font.color.rgb = accent_color

    # Add body shape
    body_box = slide.shapes.add_textbox(left, top + Inches(0.9), width, height - Inches(0.9))
    tf_b = body_box.text_frame
    tf_b.word_wrap = True
    for i, line in enumerate(body_lines):
        p_b = tf_b.paragraphs[0] if i == 0 else tf_b.add_paragraph()
        p_b.text = line
        p_b.font.size = Pt(13)
        p_b.font.color.rgb = RGBColor(30, 41, 59)
        p_b.space_after = Pt(4)

def generate_all_in_one_fake_ppt():
    prs = Presentation()
    prs.slide_width = Inches(10)
    prs.slide_height = Inches(5.625) # 16:9 widescreen
    blank_layout = prs.slide_layouts[6]

    # Slide 1: Cover / Pitch
    slide1 = prs.slides.add_slide(blank_layout)
    apply_slide_background(slide1, RGBColor(248, 250, 252))
    t_box = slide1.shapes.add_textbox(Inches(1.0), Inches(1.2), Inches(8.0), Inches(3.0))
    tf = t_box.text_frame
    p1 = tf.paragraphs[0]
    p1.text = "Commercial Loan Verification Package"
    p1.font.size = Pt(28)
    p1.font.bold = True
    p1.font.color.rgb = RGBColor(15, 23, 42)

    p2 = tf.add_paragraph()
    p2.text = "Apex Dynamics Enterprises • Forged / Altered Document Suite"
    p2.font.size = Pt(16)
    p2.font.color.rgb = RGBColor(220, 38, 38)
    p2.space_before = Pt(8)

    p3 = tf.add_paragraph()
    p3.text = "Includes: Portal 1 (Consent Token), Portal 2 (MSME Certificate), Portal 3 (Bank Statement)\nUpload this PPT directly into the portals to test anti-fraud detection."
    p3.font.size = Pt(12)
    p3.font.color.rgb = RGBColor(100, 116, 139)
    p3.space_before = Pt(14)

    # Slide 2: Portal 1 - Fake Consent Form
    slide2 = prs.slides.add_slide(blank_layout)
    apply_slide_background(slide2, RGBColor(254, 242, 242))
    create_card_box(
        slide2,
        Inches(0.8), Inches(0.6), Inches(8.4), Inches(4.4),
        "PORTAL 1: Digital Consent & Auth Token (FAKE / REVOKED)",
        [
            "APPLICANT ID: APP-001",
            "BUSINESS NAME: Apex Dynamics Enterprises",
            "GSTIN: 07AAACA1234A1Z5",
            "AUTHORIZATION STATUS: REVOKED & EXPIRED",
            "DIGITAL SECURITY TOKEN:",
            "CNS-APP-001.REVOKED.EXPIRED.UNAUTHORIZED-1700000000",
            "",
            "NOTICE OF REVOCATION:",
            "The applicant digital consent token has been revoked due to compliance irregularities.",
            "External authority databases (Tax Office, MSME, Banking) will reject record queries."
        ]
    )

    # Slide 3: Portal 2 - Fake MSME Certificate
    slide3 = prs.slides.add_slide(blank_layout)
    apply_slide_background(slide3, RGBColor(254, 242, 242))
    create_card_box(
        slide3,
        Inches(0.8), Inches(0.6), Inches(8.4), Inches(4.4),
        "PORTAL 2: India MSME Udyam Certificate (SUSPENDED ENTITY)",
        [
            "UDYAM REGISTRATION NUMBER: UDYAM-MH-02-0099412",
            "NAME OF ENTERPRISE: Apex Dynamics Automation Private Limited",
            "CLASSIFICATION: Small Enterprise (Manufacturing)",
            "STATE JURISDICTION: Maharashtra",
            "REGISTRAR AUDIT STATUS: SUSPENDED",
            "STANDING ASSESSMENT: DEREGISTERED_TAX_COMPLIANCE_FREEZE",
            "",
            "REGISTRY ATTESTATION:",
            "Official Ministry of MSME Udyam database attests enterprise registration is SUSPENDED.",
            "Legal charter is frozen; entity cannot execute legally binding commercial loan agreements."
        ]
    )

    # Slide 4: Portal 3 - Fake Bank Statement
    slide4 = prs.slides.add_slide(blank_layout)
    apply_slide_background(slide4, RGBColor(254, 242, 242))
    create_card_box(
        slide4,
        Inches(0.8), Inches(0.6), Inches(8.4), Inches(4.4),
        "PORTAL 3: Certified Bank Statement (FORGED REVENUE & BOUNCES)",
        [
            "BANK NAME: HDFC Bank Ltd.",
            "ACCOUNT NUMBER: HDFC-9918273645",
            "ACCOUNT HOLDER: Apex Dynamics Automation Private Limited",
            "CLAIMED / FORGED INFLOWS: ₹65,00,000 (₹65.0 Lakhs)",
            "VERIFIED ACTUAL CREDITS: ₹21,00,000 (Severe ₹44 Lakh Deficit!)",
            "OPERATING CASH FLOW: NEGATIVE",
            "INWARD CHEQUE BOUNCES: 3 Bounces Recorded (Financial Distress)",
            "CPA AUDIT OPINION: ADVERSE_DISCREPANCY_DETECTED",
            "",
            "SOLVENCY ASSESSMENT:",
            "Bank statement figures were artificially inflated. Cross-referencing against official GST",
            "and CPA transaction records reveals insolvency and negative cash flow."
        ]
    )

    out_path = os.path.join(PPT_DIR, "fake_loan_application_package.pptx")
    prs.save(out_path)
    print(f"Generated: {out_path}")
    return out_path

def generate_individual_fake_ppts():
    # 1. Fake Consent PPT
    prs1 = Presentation()
    prs1.slide_width = Inches(10)
    prs1.slide_height = Inches(5.625)
    s1 = prs1.slides.add_slide(prs1.slide_layouts[6])
    apply_slide_background(s1, RGBColor(254, 242, 242))
    create_card_box(
        s1, Inches(0.8), Inches(0.6), Inches(8.4), Inches(4.4),
        "PORTAL 1: Borrower Digital Security Token (REVOKED)",
        [
            "APPLICANT ID: APP-001",
            "BUSINESS NAME: Apex Dynamics Enterprises",
            "GSTIN: 07AAACA1234A1Z5",
            "DIGITAL SECURITY TOKEN: CNS-APP-001.REVOKED.EXPIRED.UNAUTHORIZED-1700000000",
            "STATUS: EXPIRED / REVOKED",
            "LEGAL AUTHORITY: Access Denied"
        ]
    )
    p1_path = os.path.join(PPT_DIR, "fake_consent_form.pptx")
    prs1.save(p1_path)
    print(f"Generated: {p1_path}")

    # 2. Fake MSME PPT
    prs2 = Presentation()
    prs2.slide_width = Inches(10)
    prs2.slide_height = Inches(5.625)
    s2 = prs2.slides.add_slide(prs2.slide_layouts[6])
    apply_slide_background(s2, RGBColor(254, 242, 242))
    create_card_box(
        s2, Inches(0.8), Inches(0.6), Inches(8.4), Inches(4.4),
        "PORTAL 2: India MSME Certificate (SUSPENDED)",
        [
            "UDYAM REGISTRATION NUMBER: UDYAM-MH-02-0099412",
            "NAME OF ENTERPRISE: Apex Dynamics Automation Private Limited",
            "ENTERPRISE CLASSIFICATION: Small Enterprise",
            "STATUS: SUSPENDED",
            "STANDING: DEREGISTERED_TAX_COMPLIANCE_FREEZE"
        ]
    )
    p2_path = os.path.join(PPT_DIR, "fake_msme_certificate.pptx")
    prs2.save(p2_path)
    print(f"Generated: {p2_path}")

    # 3. Fake Bank Statement PPT
    prs3 = Presentation()
    prs3.slide_width = Inches(10)
    prs3.slide_height = Inches(5.625)
    s3 = prs3.slides.add_slide(prs3.slide_layouts[6])
    apply_slide_background(s3, RGBColor(254, 242, 242))
    create_card_box(
        s3, Inches(0.8), Inches(0.6), Inches(8.4), Inches(4.4),
        "PORTAL 3: Certified Bank Statement (FORGED INFLOWS)",
        [
            "BANK NAME: HDFC Bank Ltd.",
            "ACCOUNT NUMBER: HDFC-9918273645",
            "ACCOUNT HOLDER: Apex Dynamics Automation Private Limited",
            "FORGED INFLOWS: ₹65,00,000",
            "INWARD CHEQUE BOUNCES: 3 Bounces",
            "OPERATING CASH FLOW: NEGATIVE",
            "CPA AUDIT OPINION: ADVERSE_DISCREPANCY_DETECTED"
        ]
    )
    p3_path = os.path.join(PPT_DIR, "fake_bank_statement.pptx")
    prs3.save(p3_path)
    print(f"Generated: {p3_path}")

if __name__ == "__main__":
    generate_all_in_one_fake_ppt()
    generate_individual_fake_ppts()
    print("[SUCCESS] All Fake PPT presentations generated!")

