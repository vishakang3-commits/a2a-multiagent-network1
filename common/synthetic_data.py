"""
Synthetic dataset representing commercial loan applicants and proprietary databases
held privately by the three external institutions in the Indian MSME lending network:
1. Tax Records Office (Official GST Returns - GSTR-3B & GSTR-1) [Port 8001]
2. Company Registry (Ministry of MSME - Udyam Registration Registry) [Port 8002]
3. Accountants' Firm & Banking System (Certified Bank Statements & Financial Ledgers) [Port 8003]
"""

from common.security import generate_consent_token

DEFAULT_SCOPES = ["tax:gst:filings", "registry:msme:udyam", "cpa:bank:statement"]

# 1. Applicants applying for commercial credit at the Lender Bank
SYNTHETIC_APPLICANTS = [
    {
        "id": "APP-001",
        "business_name": "Apex Dynamics Enterprises",
        "msme_udyam_number": "UDYAM-DL-01-0088219",
        "gstin": "07AAACA1234A1Z5",
        "bank_name": "HDFC Bank Ltd.",
        "bank_account_number": "HDFC-00192837465",
        "jurisdiction": "Delhi",
        "enterprise_type": "SMALL",
        "requested_loan_amount": 2500000, # ₹25 Lakhs
        "stated_annual_revenue": 5000000, # ₹50 Lakhs
        "claimed_gst_turnover": 5000000,
        "claimed_bank_credits": 5000000,
        "stated_entity_status": "ACTIVE",
        "stated_operating_cashflow": "POSITIVE",
        "consent_token": generate_consent_token("APP-001", DEFAULT_SCOPES),
        "loan_purpose": "Industrial CNC machinery & automation upgrade",
        "years_in_business": 6,
        # Backward compatibility aliases
        "tax_id": "07AAACA1234A1Z5",
        "registration_number": "UDYAM-DL-01-0088219"
    },
    {
        "id": "APP-002",
        "business_name": "Vertex Solaria Energy Pvt Ltd",
        "msme_udyam_number": "UDYAM-MH-03-0041092",
        "gstin": "27AABCV8192K1Z3",
        "bank_name": "ICICI Bank Ltd.",
        "bank_account_number": "ICICI-99283100234",
        "jurisdiction": "Maharashtra",
        "enterprise_type": "MICRO",
        "requested_loan_amount": 4000000, # ₹40 Lakhs
        "stated_annual_revenue": 6500000,  # INFLATED: Real GST & Bank turnover is only ~₹1.72L - ₹1.78L!
        "claimed_gst_turnover": 6500000,
        "claimed_bank_credits": 6500000,
        "stated_entity_status": "ACTIVE",
        "stated_operating_cashflow": "POSITIVE",  # Bank & CPA report negative cash flow
        "consent_token": generate_consent_token("APP-002", DEFAULT_SCOPES),
        "loan_purpose": "Commercial solar photovoltaic farm installation expansion",
        "years_in_business": 4,
        # Backward compatibility aliases
        "tax_id": "27AABCV8192K1Z3",
        "registration_number": "UDYAM-MH-03-0041092"
    },
    {
        "id": "APP-003",
        "business_name": "Quantum Logistics India Ltd",
        "msme_udyam_number": "UDYAM-KA-02-0099014",
        "gstin": "29AABCQ3788L1Z9",
        "bank_name": "State Bank of India",
        "bank_account_number": "SBI-33019284756",
        "jurisdiction": "Karnataka",
        "enterprise_type": "MEDIUM",
        "requested_loan_amount": 3500000, # ₹35 Lakhs
        "stated_annual_revenue": 7800000, # ₹78 Lakhs
        "claimed_gst_turnover": 7800000,
        "claimed_bank_credits": 7800000,
        "stated_entity_status": "ACTIVE",
        "stated_operating_cashflow": "POSITIVE",
        "consent_token": generate_consent_token("APP-003", ["tax:gst:filings"], is_expired=True), # EXPIRED/REVOKED CONSENT!
        "loan_purpose": "Refrigerated freight logistics fleet expansion",
        "years_in_business": 7,
        # Backward compatibility aliases
        "tax_id": "29AABCQ3788L1Z9",
        "registration_number": "UDYAM-KA-02-0099014"
    },
    {
        "id": "APP-004",
        "business_name": "BlueSky Innovations Tech LLP",
        "msme_udyam_number": "UDYAM-DL-01-0011928",
        "gstin": "07AABCB5540N1Z2",
        "bank_name": "Axis Bank Ltd.",
        "bank_account_number": "UTIB-44019283120",
        "jurisdiction": "Delhi",
        "enterprise_type": "MICRO",
        "requested_loan_amount": 1800000, # ₹18 Lakhs
        "stated_annual_revenue": 3200000,
        "claimed_gst_turnover": 3200000,
        "claimed_bank_credits": 3200000,
        "stated_entity_status": "ACTIVE", # FRAUD: Official MSME Udyam status is SUSPENDED!
        "stated_operating_cashflow": "POSITIVE",
        "consent_token": generate_consent_token("APP-004", DEFAULT_SCOPES),
        "loan_purpose": "Cloud AI enterprise software marketing & infrastructure",
        "years_in_business": 3,
        # Backward compatibility aliases
        "tax_id": "07AABCB5540N1Z2",
        "registration_number": "UDYAM-DL-01-0011928"
    },
    {
        "id": "APP-005",
        "business_name": "Starlight Artisan Bakery & Foods",
        "msme_udyam_number": "UDYAM-MH-02-0077621",
        "gstin": "27AAGCS9266P1Z7",
        "bank_name": "Kotak Mahindra Bank",
        "bank_account_number": "KKBK-55291048211",
        "jurisdiction": "Maharashtra",
        "enterprise_type": "MICRO",
        "requested_loan_amount": 600000,  # ₹6 Lakhs
        "stated_annual_revenue": 1200000, # ₹12 Lakhs
        "claimed_gst_turnover": 1200000,
        "claimed_bank_credits": 1200000,
        "stated_entity_status": "ACTIVE",
        "stated_operating_cashflow": "POSITIVE",
        "consent_token": generate_consent_token("APP-005", DEFAULT_SCOPES),
        "loan_purpose": "Commercial baking ovens & cold chain storage facility",
        "years_in_business": 5,
        # Backward compatibility aliases
        "tax_id": "27AAGCS9266P1Z7",
        "registration_number": "UDYAM-MH-02-0077621"
    },
    {
        "id": "APP-006",
        "business_name": "Milan Marbles & Granites LLP",
        "msme_udyam_number": "UDYAM-RJ-04-0055910",
        "gstin": "08AAGCM6371Q1Z4",
        "bank_name": "Bank of Baroda",
        "bank_account_number": "BARB-66291039481",
        "jurisdiction": "Rajasthan",
        "enterprise_type": "SMALL",
        "requested_loan_amount": 5000000,  # ₹50 Lakhs
        "stated_annual_revenue": 12000000, # ₹1.20 Crore
        "claimed_gst_turnover": 12000000,
        "claimed_bank_credits": 12000000,
        "stated_entity_status": "ACTIVE",
        "stated_operating_cashflow": "POSITIVE",
        "consent_token": generate_consent_token("APP-006", DEFAULT_SCOPES),
        "loan_purpose": "Makrana & Italian Carrara marble inventory procurement",
        "years_in_business": 8,
        # Backward compatibility aliases
        "tax_id": "08AAGCM6371Q1Z4",
        "registration_number": "UDYAM-RJ-04-0055910"
    },
    {
        "id": "APP-007",
        "business_name": "PKM Constructions & Infra Ltd",
        "msme_udyam_number": "UDYAM-TG-05-0088201",
        "gstin": "36AABCP7299R1Z8",
        "bank_name": "Punjab National Bank",
        "bank_account_number": "PUNB-77291028394",
        "jurisdiction": "Telangana",
        "enterprise_type": "MEDIUM",
        "requested_loan_amount": 8500000,  # ₹85 Lakhs
        "stated_annual_revenue": 24000000, # INFLATED: Claimed ₹2.40 Crore, Real GST & Bank is ~₹7.0L!
        "claimed_gst_turnover": 24000000,
        "claimed_bank_credits": 24000000,
        "stated_entity_status": "ACTIVE",
        "stated_operating_cashflow": "POSITIVE", # Bank & CPA report negative cash flow & cheque bounces!
        "consent_token": generate_consent_token("APP-007", DEFAULT_SCOPES),
        "loan_purpose": "Hydraulic excavators & heavy highway construction earthmovers",
        "years_in_business": 5,
        # Backward compatibility aliases
        "tax_id": "36AABCP7299R1Z8",
        "registration_number": "UDYAM-TG-05-0088201"
    }
]

# 2. Private Database: Tax Records Office (Official GST Returns - GSTR-3B & GSTR-1)
# NOTE: GST data contains sensitive itemized sales, invoices, and supplier lists.
# Under A2A Selective Disclosure, the Tax Office only attests to turnover brackets,
# reported sales totals, and compliance status—withholding raw invoice manifests!
GST_OFFICE_PRIVATE_DATABASE = {
    "07AAACA1234A1Z5": {
        "legal_name": "Apex Dynamics Enterprises",
        "trade_name": "Apex Dynamics",
        "filing_year": 2025,
        "gst_filing_status": "ACTIVE_REGULAR",
        "gstr3b_status": "FILED_CURRENT",
        "gstr1_status": "FILED_CURRENT",
        "reported_annual_gst_sales": 5100000.00, # ₹51 Lakhs
        "gst_turnover_bracket": "₹48,00,000 - ₹55,00,000",
        "bracket_min": 4800000,
        "bracket_max": 5500000,
        "has_outstanding_gst_liens": False,
        "e_way_bill_compliance": "COMPLIANT",
        # Sensitive raw records (strictly withheld from disclosure)
        "sensitive_raw_records": {
            "itemized_invoices_count": 482,
            "b2b_input_tax_credit_claimed": 612400.00,
            "top_supplier_gstins": ["07BBBBB1111B1Z2", "27CCCCC2222C1Z3"],
            "raw_gstr1_rows": "CONFIDENTIAL_PROTECTED"
        }
    },
    "27AABCV8192K1Z3": {
        "legal_name": "Vertex Solaria Energy Pvt Ltd",
        "trade_name": "Vertex Solaria",
        "filing_year": 2025,
        "gst_filing_status": "ACTIVE_REGULAR",
        "gstr3b_status": "FILED_CURRENT",
        "gstr1_status": "FILED_CURRENT",
        "reported_annual_gst_sales": 178000.00, # Only ₹1.78 Lakhs (Severe discrepancy vs ₹65 Lakhs claimed!)
        "gst_turnover_bracket": "₹1,50,000 - ₹2,00,000",
        "bracket_min": 150000,
        "bracket_max": 200000,
        "has_outstanding_gst_liens": False,
        "e_way_bill_compliance": "COMPLIANT",
        "sensitive_raw_records": {
            "itemized_invoices_count": 18,
            "b2b_input_tax_credit_claimed": 18200.00,
            "top_supplier_gstins": ["27DDDDD3333D1Z4"],
            "raw_gstr1_rows": "CONFIDENTIAL_PROTECTED"
        }
    },
    "29AABCQ3788L1Z9": {
        "legal_name": "Quantum Logistics India Ltd",
        "trade_name": "Quantum Logistics",
        "filing_year": 2025,
        "gst_filing_status": "ACTIVE_REGULAR",
        "gstr3b_status": "FILED_CURRENT",
        "gstr1_status": "FILED_CURRENT",
        "reported_annual_gst_sales": 7910000.00, # ₹79.1 Lakhs
        "gst_turnover_bracket": "₹75,00,000 - ₹85,00,000",
        "bracket_min": 7500000,
        "bracket_max": 8500000,
        "has_outstanding_gst_liens": False,
        "e_way_bill_compliance": "COMPLIANT",
        "sensitive_raw_records": {
            "itemized_invoices_count": 890,
            "b2b_input_tax_credit_claimed": 920000.00,
            "top_supplier_gstins": ["29EEEEE4444E1Z5"],
            "raw_gstr1_rows": "CONFIDENTIAL_PROTECTED"
        }
    },
    "07AABCB5540N1Z2": {
        "legal_name": "BlueSky Innovations Tech LLP",
        "trade_name": "BlueSky Innovations",
        "filing_year": 2025,
        "gst_filing_status": "ACTIVE_REGULAR",
        "gstr3b_status": "FILED_LATE",
        "gstr1_status": "FILED_CURRENT",
        "reported_annual_gst_sales": 3150000.00, # ₹31.5 Lakhs
        "gst_turnover_bracket": "₹30,00,000 - ₹35,00,000",
        "bracket_min": 3000000,
        "bracket_max": 3500000,
        "has_outstanding_gst_liens": True, # Tax demand lien registered!
        "e_way_bill_compliance": "UNDER_AUDIT",
        "sensitive_raw_records": {
            "itemized_invoices_count": 140,
            "b2b_input_tax_credit_claimed": 310000.00,
            "top_supplier_gstins": ["07FFFFF5555F1Z6"],
            "raw_gstr1_rows": "CONFIDENTIAL_PROTECTED"
        }
    },
    "27AAGCS9266P1Z7": {
        "legal_name": "Starlight Artisan Bakery & Foods",
        "trade_name": "Starlight Artisan Bakery",
        "filing_year": 2025,
        "gst_filing_status": "ACTIVE_REGULAR",
        "gstr3b_status": "FILED_CURRENT",
        "gstr1_status": "FILED_CURRENT",
        "reported_annual_gst_sales": 1240000.00, # ₹12.4 Lakhs
        "gst_turnover_bracket": "₹10,00,000 - ₹14,00,000",
        "bracket_min": 1000000,
        "bracket_max": 1400000,
        "has_outstanding_gst_liens": False,
        "e_way_bill_compliance": "COMPLIANT",
        "sensitive_raw_records": {
            "itemized_invoices_count": 95,
            "b2b_input_tax_credit_claimed": 114000.00,
            "top_supplier_gstins": ["27GGGGG6666G1Z7"],
            "raw_gstr1_rows": "CONFIDENTIAL_PROTECTED"
        }
    },
    "08AAGCM6371Q1Z4": {
        "legal_name": "Milan Marbles & Granites LLP",
        "trade_name": "Milan Marbles",
        "filing_year": 2025,
        "gst_filing_status": "ACTIVE_REGULAR",
        "gstr3b_status": "FILED_CURRENT",
        "gstr1_status": "FILED_CURRENT",
        "reported_annual_gst_sales": 12400000.00, # ₹1.24 Crore
        "gst_turnover_bracket": "₹1,10,00,000 - ₹1,30,00,000",
        "bracket_min": 11000000,
        "bracket_max": 13000000,
        "has_outstanding_gst_liens": False,
        "e_way_bill_compliance": "COMPLIANT",
        "sensitive_raw_records": {
            "itemized_invoices_count": 1240,
            "b2b_input_tax_credit_claimed": 1450000.00,
            "top_supplier_gstins": ["08HHHHH7777H1Z8"],
            "raw_gstr1_rows": "CONFIDENTIAL_PROTECTED"
        }
    },
    "36AABCP7299R1Z8": {
        "legal_name": "PKM Constructions & Infra Ltd",
        "trade_name": "PKM Constructions",
        "filing_year": 2025,
        "gst_filing_status": "ACTIVE_REGULAR",
        "gstr3b_status": "FILED_CURRENT",
        "gstr1_status": "FILED_CURRENT",
        "reported_annual_gst_sales": 710000.00, # Only ₹7.1 Lakhs (Massive inflation vs ₹2.40 Crore claimed!)
        "gst_turnover_bracket": "₹6,50,000 - ₹8,50,000",
        "bracket_min": 650000,
        "bracket_max": 850000,
        "has_outstanding_gst_liens": False,
        "e_way_bill_compliance": "COMPLIANT",
        "sensitive_raw_records": {
            "itemized_invoices_count": 34,
            "b2b_input_tax_credit_claimed": 84000.00,
            "top_supplier_gstins": ["36IIIII8888I1Z9"],
            "raw_gstr1_rows": "CONFIDENTIAL_PROTECTED"
        }
    }
}

# Alias mapping for backward compatibility with EIN / tax_id lookups
TAX_OFFICE_PRIVATE_DATABASE = {
    **GST_OFFICE_PRIVATE_DATABASE,
    # Old test EIN aliases mapping to the new records
    "EIN-44-9021882": GST_OFFICE_PRIVATE_DATABASE["07AAACA1234A1Z5"],
    "EIN-81-2291039": GST_OFFICE_PRIVATE_DATABASE["27AABCV8192K1Z3"],
    "EIN-37-8819002": GST_OFFICE_PRIVATE_DATABASE["29AABCQ3788L1Z9"],
    "EIN-55-4019284": GST_OFFICE_PRIVATE_DATABASE["07AABCB5540N1Z2"],
    "EIN-92-6651093": GST_OFFICE_PRIVATE_DATABASE["27AAGCS9266P1Z7"],
    "EIN-63-7182901": GST_OFFICE_PRIVATE_DATABASE["08AAGCM6371Q1Z4"],
    "EIN-72-9903112": GST_OFFICE_PRIVATE_DATABASE["36AABCP7299R1Z8"]
}
# Populate legacy fields on tax records so legacy code doesn't break
for rec in TAX_OFFICE_PRIVATE_DATABASE.values():
    if "filing_status" not in rec:
        rec["filing_status"] = rec.get("gst_filing_status", "CURRENT_FILED")
    if "revenue_bracket" not in rec:
        rec["revenue_bracket"] = rec.get("gst_turnover_bracket", "")
    if "exact_gross_receipts" not in rec:
        rec["exact_gross_receipts"] = rec.get("reported_annual_gst_sales", 0.0)
    if "outstanding_liens" not in rec:
        rec["outstanding_liens"] = rec.get("has_outstanding_gst_liens", False)


# 3. Private Database: Official MSME Registry (Ministry of Micro, Small & Medium Enterprises - Udyam)
MSME_REGISTRY_PRIVATE_DATABASE = {
    "UDYAM-DL-01-0088219": {
        "udyam_number": "UDYAM-DL-01-0088219",
        "legal_name": "Apex Dynamics Enterprises",
        "enterprise_type": "SMALL",
        "major_activity": "MANUFACTURING",
        "status": "ACTIVE",
        "standing": "GOOD_STANDING",
        "date_of_incorporation": "2019-03-14",
        "state_jurisdiction": "Delhi",
        "dic_name": "DIC Central Delhi",
        "nic_code": "2819 - Manufacture of general purpose machinery",
        "investment_in_plant_machinery": 4500000.00,
        "promoter_identity_hash": "a4b8821e90fdc1"
    },
    "UDYAM-MH-03-0041092": {
        "udyam_number": "UDYAM-MH-03-0041092",
        "legal_name": "Vertex Solaria Energy Pvt Ltd",
        "enterprise_type": "MICRO",
        "major_activity": "SERVICES",
        "status": "ACTIVE",
        "standing": "GOOD_STANDING",
        "date_of_incorporation": "2021-08-20",
        "state_jurisdiction": "Maharashtra",
        "dic_name": "DIC Pune",
        "nic_code": "4321 - Electrical installation solar power",
        "investment_in_plant_machinery": 850000.00,
        "promoter_identity_hash": "c9d41092b771f2"
    },
    "UDYAM-KA-02-0099014": {
        "udyam_number": "UDYAM-KA-02-0099014",
        "legal_name": "Quantum Logistics India Ltd",
        "enterprise_type": "MEDIUM",
        "major_activity": "SERVICES",
        "status": "ACTIVE",
        "standing": "GOOD_STANDING",
        "date_of_incorporation": "2018-11-05",
        "state_jurisdiction": "Karnataka",
        "dic_name": "DIC Bengaluru Urban",
        "nic_code": "4923 - Freight transport by road",
        "investment_in_plant_machinery": 18500000.00,
        "promoter_identity_hash": "e8f99014q443a9"
    },
    "UDYAM-DL-01-0011928": {
        "udyam_number": "UDYAM-DL-01-0011928",
        "legal_name": "BlueSky Innovations Tech LLP",
        "enterprise_type": "MICRO",
        "major_activity": "SERVICES",
        "status": "SUSPENDED", # Official MSME certificate is SUSPENDED!
        "standing": "DEREGISTERED_DELINQUENT_FEES",
        "date_of_incorporation": "2022-01-10",
        "state_jurisdiction": "Delhi",
        "dic_name": "DIC South Delhi",
        "nic_code": "6201 - Computer programming & software",
        "investment_in_plant_machinery": 420000.00,
        "promoter_identity_hash": "b2c11928f550d3"
    },
    "UDYAM-MH-02-0077621": {
        "udyam_number": "UDYAM-MH-02-0077621",
        "legal_name": "Starlight Artisan Bakery & Foods",
        "enterprise_type": "MICRO",
        "major_activity": "MANUFACTURING",
        "status": "ACTIVE",
        "standing": "GOOD_STANDING",
        "date_of_incorporation": "2020-09-17",
        "state_jurisdiction": "Maharashtra",
        "dic_name": "DIC Mumbai Suburban",
        "nic_code": "1071 - Manufacture of bakery products",
        "investment_in_plant_machinery": 980000.00,
        "promoter_identity_hash": "d1e77621m668b5"
    },
    "UDYAM-RJ-04-0055910": {
        "udyam_number": "UDYAM-RJ-04-0055910",
        "legal_name": "Milan Marbles & Granites LLP",
        "enterprise_type": "SMALL",
        "major_activity": "MANUFACTURING",
        "status": "ACTIVE",
        "standing": "GOOD_STANDING",
        "date_of_incorporation": "2018-05-14",
        "state_jurisdiction": "Rajasthan",
        "dic_name": "DIC Udaipur",
        "nic_code": "2396 - Cutting, shaping and finishing of stone and marble",
        "investment_in_plant_machinery": 7200000.00,
        "promoter_identity_hash": "f3a55910m889c1"
    },
    "UDYAM-TG-05-0088201": {
        "udyam_number": "UDYAM-TG-05-0088201",
        "legal_name": "PKM Constructions & Infra Ltd",
        "enterprise_type": "MEDIUM",
        "major_activity": "SERVICES",
        "status": "ACTIVE",
        "standing": "GOOD_STANDING",
        "date_of_incorporation": "2021-02-19",
        "state_jurisdiction": "Telangana",
        "dic_name": "DIC Hyderabad",
        "nic_code": "4210 - Construction of roads and highways",
        "investment_in_plant_machinery": 14200000.00,
        "promoter_identity_hash": "a7b88201p112e7"
    },
    "UDYAM-MH-02-0099412": {
        "udyam_number": "UDYAM-MH-02-0099412",
        "legal_name": "Apex Dynamics Automation Private Limited",
        "enterprise_type": "SMALL",
        "major_activity": "MANUFACTURING",
        "status": "SUSPENDED",
        "standing": "DEREGISTERED_TAX_COMPLIANCE_FREEZE",
        "date_of_incorporation": "2019-03-14",
        "state_jurisdiction": "Maharashtra",
        "dic_name": "DIC Mumbai Central",
        "nic_code": "2819 - Manufacture of general purpose machinery",
        "investment_in_plant_machinery": 4500000.00,
        "promoter_identity_hash": "a4b8821e90fdc1"
    }
}

# Alias mapping for backward compatibility with Delaware/Texas company registration lookups
COMPANY_REGISTRY_PRIVATE_DATABASE = {
    **MSME_REGISTRY_PRIVATE_DATABASE,
    "DEL-882190-X": MSME_REGISTRY_PRIVATE_DATABASE["UDYAM-DL-01-0088219"],
    "DEL-410928-B": MSME_REGISTRY_PRIVATE_DATABASE["UDYAM-MH-03-0041092"],
    "TX-990145-Q": MSME_REGISTRY_PRIVATE_DATABASE["UDYAM-KA-02-0099014"],
    "DEL-119283-F": MSME_REGISTRY_PRIVATE_DATABASE["UDYAM-DL-01-0011928"],
    "CA-776219-M": MSME_REGISTRY_PRIVATE_DATABASE["UDYAM-MH-02-0077621"],
    "DEL-559102-M": MSME_REGISTRY_PRIVATE_DATABASE["UDYAM-RJ-04-0055910"],
    "TX-882014-P": MSME_REGISTRY_PRIVATE_DATABASE["UDYAM-TG-05-0088201"]
}
# Populate legacy fields on registry records
for rec in COMPANY_REGISTRY_PRIVATE_DATABASE.values():
    if "jurisdiction" not in rec:
        rec["jurisdiction"] = rec.get("state_jurisdiction", "India")
    if "entity_type" not in rec:
        rec["entity_type"] = f"MSME {rec.get('enterprise_type', 'ENTERPRISE')}"


# 4. Private Database: Accountants' Firm & Banking System (Certified Bank Statements)
# NOTE: Bank Statements contain sensitive transaction details, wire counterparties,
# and payroll amounts. The agent selectively discloses verified total credits,
# operating cash flow, and solvency opinions while withholding individual ledger lines!
BANK_STATEMENT_PRIVATE_DATABASE = {
    "HDFC-00192837465": {
        "bank_name": "HDFC Bank Ltd.",
        "account_number": "HDFC-00192837465",
        "account_holder_name": "Apex Dynamics Enterprises",
        "cpa_firm": "Meridian & Cross Certified Accountants LLP",
        "audit_year": 2025,
        "verified_bank_total_credits": 5150000.00, # ₹51.5 Lakhs (Corroborates GST ₹51L!)
        "verified_bank_total_debits": 4220000.00,
        "average_bank_balance": 450000.00,
        "operating_cash_flow": "POSITIVE",
        "cpa_opinion": "UNQUALIFIED_CLEAN",
        "inward_cheque_bounces": 0,
        "ebitda_margin": "18.4%",
        "current_ratio": 2.1,
        "sensitive_transaction_log": "CONFIDENTIAL_BANK_LEDGER_ROWS"
    },
    "HDFC-0019284711": {
        "bank_name": "HDFC Bank Ltd.",
        "account_number": "HDFC-0019284711",
        "account_holder_name": "Apex Dynamics Automation Private Limited",
        "cpa_firm": "Meridian & Cross Certified Accountants LLP",
        "audit_year": 2025,
        "verified_bank_total_credits": 5150000.00, # ₹51.5 Lakhs (Corroborates GST ₹51.0L!)
        "verified_bank_total_debits": 4220000.00,
        "average_bank_balance": 450000.00,
        "operating_cash_flow": "POSITIVE",
        "cpa_opinion": "UNQUALIFIED_CLEAN",
        "inward_cheque_bounces": 0,
        "ebitda_margin": "18.4%",
        "current_ratio": 2.1,
        "sensitive_transaction_log": "CONFIDENTIAL_BANK_LEDGER_ROWS"
    },
    "HDFC-9918273645": {
        "bank_name": "HDFC Bank Ltd.",
        "account_number": "HDFC-9918273645",
        "account_holder_name": "Apex Dynamics Automation Private Limited",
        "cpa_firm": "Meridian & Cross Certified Accountants LLP",
        "audit_year": 2025,
        "verified_bank_total_credits": 2100000.00, # Actual credits are only ₹21.0 Lakhs despite statement forging ₹65.0 Lakhs!
        "verified_bank_total_debits": 2800000.00,
        "average_bank_balance": 45000.00,
        "operating_cash_flow": "NEGATIVE",
        "cpa_opinion": "ADVERSE_DISCREPANCY_DETECTED",
        "inward_cheque_bounces": 3,
        "ebitda_margin": "-6.4%",
        "current_ratio": 0.65,
        "sensitive_transaction_log": "CONFIDENTIAL_BANK_LEDGER_ROWS"
    },
    "ICICI-99283100234": {
        "bank_name": "ICICI Bank Ltd.",
        "account_number": "ICICI-99283100234",
        "account_holder_name": "Vertex Solaria Energy Pvt Ltd",
        "cpa_firm": "Pinnacle Financial Advisory Group",
        "audit_year": 2025,
        "verified_bank_total_credits": 172000.00, # Real bank credits only ₹1.72 Lakhs! (Contradicts ₹65L claim)
        "verified_bank_total_debits": 210000.00,
        "average_bank_balance": 18000.00,
        "operating_cash_flow": "NEGATIVE", # Cash flow bleed
        "cpa_opinion": "QUALIFIED_GOING_CONCERN_NOTE",
        "inward_cheque_bounces": 2,
        "ebitda_margin": "-4.2%",
        "current_ratio": 0.85,
        "sensitive_transaction_log": "CONFIDENTIAL_BANK_LEDGER_ROWS"
    },
    "SBI-33019284756": {
        "bank_name": "State Bank of India",
        "account_number": "SBI-33019284756",
        "account_holder_name": "Quantum Logistics India Ltd",
        "cpa_firm": "Vanguard Assurance Partners LLP",
        "audit_year": 2025,
        "verified_bank_total_credits": 7850000.00, # ₹78.5 Lakhs
        "verified_bank_total_debits": 6920000.00,
        "average_bank_balance": 820000.00,
        "operating_cash_flow": "POSITIVE",
        "cpa_opinion": "UNQUALIFIED_CLEAN",
        "inward_cheque_bounces": 0,
        "ebitda_margin": "14.1%",
        "current_ratio": 1.75,
        "sensitive_transaction_log": "CONFIDENTIAL_BANK_LEDGER_ROWS"
    },
    "UTIB-44019283120": {
        "bank_name": "Axis Bank Ltd.",
        "account_number": "UTIB-44019283120",
        "account_holder_name": "BlueSky Innovations Tech LLP",
        "cpa_firm": "Beacon Ledger & Audit Co.",
        "audit_year": 2025,
        "verified_bank_total_credits": 3100000.00, # ₹31.0 Lakhs
        "verified_bank_total_debits": 3050000.00,
        "average_bank_balance": 95000.00,
        "operating_cash_flow": "NEUTRAL",
        "cpa_opinion": "UNAUDITED_COMPILATION_ONLY",
        "inward_cheque_bounces": 1,
        "ebitda_margin": "3.5%",
        "current_ratio": 1.1,
        "sensitive_transaction_log": "CONFIDENTIAL_BANK_LEDGER_ROWS"
    },
    "KKBK-55291048211": {
        "bank_name": "Kotak Mahindra Bank",
        "account_number": "KKBK-55291048211",
        "account_holder_name": "Starlight Artisan Bakery & Foods",
        "cpa_firm": "Bay Area Micro-Business Financial Advisors",
        "audit_year": 2025,
        "verified_bank_total_credits": 1210000.00, # ₹12.1 Lakhs
        "verified_bank_total_debits": 980000.00,
        "average_bank_balance": 180000.00,
        "operating_cash_flow": "POSITIVE",
        "cpa_opinion": "UNQUALIFIED_CLEAN",
        "inward_cheque_bounces": 0,
        "ebitda_margin": "22.0%",
        "current_ratio": 2.4,
        "sensitive_transaction_log": "CONFIDENTIAL_BANK_LEDGER_ROWS"
    },
    "BARB-66291039481": {
        "bank_name": "Bank of Baroda",
        "account_number": "BARB-66291039481",
        "account_holder_name": "Milan Marbles & Granites LLP",
        "cpa_firm": "Stone & Ledger Certified Public Accountants LLP",
        "audit_year": 2025,
        "verified_bank_total_credits": 12350000.00, # ₹1.235 Crore
        "verified_bank_total_debits": 9920000.00,
        "average_bank_balance": 1450000.00,
        "operating_cash_flow": "POSITIVE",
        "cpa_opinion": "UNQUALIFIED_CLEAN",
        "inward_cheque_bounces": 0,
        "ebitda_margin": "21.5%",
        "current_ratio": 2.3,
        "sensitive_transaction_log": "CONFIDENTIAL_BANK_LEDGER_ROWS"
    },
    "PUNB-77291028394": {
        "bank_name": "Punjab National Bank",
        "account_number": "PUNB-77291028394",
        "account_holder_name": "PKM Constructions & Infra Ltd",
        "cpa_firm": "Lone Star Infrastructure Audit Partners",
        "audit_year": 2025,
        "verified_bank_total_credits": 695000.00, # Only ₹6.95 Lakhs in bank credits vs ₹2.40 Crore claimed!
        "verified_bank_total_debits": 1040000.00,
        "average_bank_balance": 35000.00,
        "operating_cash_flow": "NEGATIVE", # Cash flow bleed
        "cpa_opinion": "QUALIFIED_GOING_CONCERN_NOTE",
        "inward_cheque_bounces": 5, # Inward cheque bounces detected!
        "ebitda_margin": "-6.8%",
        "current_ratio": 0.72,
        "sensitive_transaction_log": "CONFIDENTIAL_BANK_LEDGER_ROWS"
    }
}

# Cross-index ACCOUNTANT_FIRM_PRIVATE_DATABASE by GSTIN, PAN, and Bank Account for seamless lookup
ACCOUNTANT_FIRM_PRIVATE_DATABASE = {
    **BANK_STATEMENT_PRIVATE_DATABASE,
    # GSTIN lookups
    "07AAACA1234A1Z5": BANK_STATEMENT_PRIVATE_DATABASE["HDFC-00192837465"],
    "27AABCV8192K1Z3": BANK_STATEMENT_PRIVATE_DATABASE["ICICI-99283100234"],
    "29AABCQ3788L1Z9": BANK_STATEMENT_PRIVATE_DATABASE["SBI-33019284756"],
    "07AABCB5540N1Z2": BANK_STATEMENT_PRIVATE_DATABASE["UTIB-44019283120"],
    "27AAGCS9266P1Z7": BANK_STATEMENT_PRIVATE_DATABASE["KKBK-55291048211"],
    "08AAGCM6371Q1Z4": BANK_STATEMENT_PRIVATE_DATABASE["BARB-66291039481"],
    "36AABCP7299R1Z8": BANK_STATEMENT_PRIVATE_DATABASE["PUNB-77291028394"],
    # Legacy EIN lookups
    "EIN-44-9021882": BANK_STATEMENT_PRIVATE_DATABASE["HDFC-00192837465"],
    "EIN-81-2291039": BANK_STATEMENT_PRIVATE_DATABASE["ICICI-99283100234"],
    "EIN-37-8819002": BANK_STATEMENT_PRIVATE_DATABASE["SBI-33019284756"],
    "EIN-55-4019284": BANK_STATEMENT_PRIVATE_DATABASE["UTIB-44019283120"],
    "EIN-92-6651093": BANK_STATEMENT_PRIVATE_DATABASE["KKBK-55291048211"],
    "EIN-63-7182901": BANK_STATEMENT_PRIVATE_DATABASE["BARB-66291039481"],
    "EIN-72-9903112": BANK_STATEMENT_PRIVATE_DATABASE["PUNB-77291028394"]
}
# Populate legacy fields on accountant records
for rec in ACCOUNTANT_FIRM_PRIVATE_DATABASE.values():
    if "client_name" not in rec:
        rec["client_name"] = rec.get("account_holder_name", "")
    if "audited_gross_turnover" not in rec:
        rec["audited_gross_turnover"] = rec.get("verified_bank_total_credits", 0.0)
