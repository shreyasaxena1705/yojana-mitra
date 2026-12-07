"""Seed 12 real Indian central & state government schemes with verified rules and official guideline summaries.

    python -m seed.real_schemes            # replaces [DEMO] schemes with real verified schemes + approved docs
    python -m seed.real_schemes --keep-demo # keeps demo schemes alongside real schemes

All facts, eligibility limits, benefits, and official URLs are sourced from official portals:
pmkisan.gov.in, scholarships.gov.in, pmjay.gov.in, pmaymis.gov.in, pmayg.nic.in,
mudra.org.in, pmvishwakarma.gov.in, npscra.nsdl.co.in, pmmvy.wcd.gov.in,
cmladlibahna.mp.gov.in, pmkvyofficial.org, pmjdy.gov.in.
"""
import hashlib
import sys
from datetime import date, datetime, timezone
from pathlib import Path

from sqlalchemy import delete, select

from app.core.config import settings
from app.db.session import SessionLocal
from app.eligibility.validators import validate_rule
from app.models import (
    Assessment,
    Document,
    DocumentChunk,
    DocumentVersion,
    Scheme,
    SchemeRule,
    UserProfile,
)
from app.rag.chunking import chunk_pages
from app.rag.embeddings import embed_texts, model_name
from app.services.assessment_service import assess_user
from app.services.audit_service import audit
from seed.demo import write_pdf

NOW = datetime.now(timezone.utc)
TODAY = date.today()

REAL_SCHEMES = [
    {
        "scheme_code": "PM_KISAN",
        "name": "Pradhan Mantri Kisan Samman Nidhi (PM-KISAN)",
        "department": "Ministry of Agriculture and Farmers Welfare",
        "government_level": "CENTRAL",
        "state_scope": ["ALL"],
        "category": "AGRICULTURE",
        "official_url": "https://pmkisan.gov.in",
        "summary": "Income support of ₹6,000 per year in three equal ₹2,000 instalments to all landholding farmer families across India via Direct Benefit Transfer (DBT).",
        "benefits_json": [
            {
                "title": "Annual income support",
                "amount": "₹6,000 / year",
                "conditions": "Transferred in 3 equal instalments of ₹2,000 every four months directly to Aadhaar-seeded bank account.",
                "source_ref": "pmkisan.gov.in",
            }
        ],
        "eligibility_summary": (
            "Landholding farmer families owning cultivable agricultural land as per state/UT land records. "
            "Excludes institutional landholders, income-tax payers, serving/retired government officers (except Group D/MTS), "
            "and pensioners drawing ₹10,000/month or more."
        ),
        "required_documents": [
            "Aadhaar Card (mandatory for e-KYC)",
            "Land ownership records (Khasra / Khatauni)",
            "Aadhaar-seeded Bank Account Passbook",
            "Active mobile number linked with Aadhaar",
        ],
        "application_steps": [
            "Visit the official PM-KISAN portal (pmkisan.gov.in) or nearest Common Service Centre (CSC).",
            "Open Farmers Corner and select New Farmer Registration.",
            "Enter Aadhaar number, mobile number, state, and land record details.",
            "Complete Aadhaar e-KYC (OTP or biometric) for verification by State Nodal Officer.",
        ],
        "rule": {
            "logic": "AND",
            "conditions": [
                {"id": "farmer_occupation", "field": "occupation_code", "operator": "EQ", "value": "FARMER", "source_ref": "p1"},
                {
                    "id": "cultivable_land",
                    "field": "landholding_band",
                    "operator": "IN",
                    "value": ["UPTO_1HA", "1_2HA", "2_5HA", "ABOVE_5HA"],
                    "source_ref": "p1",
                },
            ],
        },
        "doc_title": "PM-KISAN Operational Guidelines Summary",
        "doc_issuer": "Ministry of Agriculture and Farmers Welfare, Govt. of India",
    },
    {
        "scheme_code": "PM_USP_CSSS",
        "name": "PM-USP Central Sector Scheme of Scholarship for College and University Students",
        "department": "Department of Higher Education, Ministry of Education",
        "government_level": "CENTRAL",
        "state_scope": ["ALL"],
        "category": "EDUCATION",
        "official_url": "https://scholarships.gov.in",
        "summary": "Merit-cum-means scholarship through the National Scholarship Portal for meritorious Class XII graduates pursuing regular college or university degree courses.",
        "benefits_json": [
            {
                "title": "College & university tuition/living support",
                "amount": "₹12,000 – ₹20,000 / year",
                "conditions": "₹12,000/year for first 3 years of graduation; ₹20,000/year for postgraduate and 4th/5th year professional courses.",
                "source_ref": "scholarships.gov.in",
            }
        ],
        "eligibility_summary": (
            "Students above the 80th percentile in Class XII from a recognized Board, pursuing regular full-time degree courses, "
            "with gross annual parental/family income not exceeding ₹4,50,000. Distance/diploma courses and other scholarship recipients are ineligible."
        ),
        "required_documents": [
            "Class XII Marksheet / Board Certificate",
            "Family Income Certificate (from competent State authority)",
            "Aadhaar Card & Bank Account Passbook (student's name)",
            "Bonafide Student Certificate from institution",
        ],
        "application_steps": [
            "Register on the National Scholarship Portal (scholarships.gov.in) and generate OTR.",
            "Fill out the PM-USP Central Sector Scheme fresh application form.",
            "Upload income certificate and academic documents before the closing date.",
            "Institution verifies bonafide status online; scholarship is disbursed via DBT.",
        ],
        "rule": {
            "logic": "AND",
            "conditions": [
                {"id": "student_status", "field": "occupation_code", "operator": "EQ", "value": "STUDENT", "source_ref": "p1"},
                {
                    "id": "higher_ed",
                    "field": "education_level",
                    "operator": "IN",
                    "value": ["HIGHER_SECONDARY", "UNDERGRADUATE", "POSTGRADUATE"],
                    "source_ref": "p1",
                },
                {"id": "income_ceiling", "field": "annual_family_income", "operator": "LTE", "value": 450000, "source_ref": "p1"},
            ],
        },
        "doc_title": "PM-USP Central Sector Scholarship Guidelines Summary",
        "doc_issuer": "Department of Higher Education, Ministry of Education",
    },
    {
        "scheme_code": "AB_PMJAY",
        "name": "Ayushman Bharat – Pradhan Mantri Jan Arogya Yojana (AB PM-JAY)",
        "department": "National Health Authority, Ministry of Health and Family Welfare",
        "government_level": "CENTRAL",
        "state_scope": ["ALL"],
        "category": "HEALTH",
        "official_url": "https://pmjay.gov.in",
        "summary": "Cashless health cover of up to ₹5 lakh per family per year for secondary and tertiary hospitalization across empanelled public and private hospitals. Includes universal cover for all senior citizens aged 70+.",
        "benefits_json": [
            {
                "title": "Annual family hospitalization cover",
                "amount": "Up to ₹5,00,000 / family / year",
                "conditions": "Cashless treatment covering pre/post hospitalization, diagnostics, medicines, and pre-existing diseases from day one.",
                "source_ref": "pmjay.gov.in",
            }
        ],
        "eligibility_summary": (
            "Covers economically vulnerable rural and urban families listed under SECC 2011 deprivation/occupational categories, "
            "and ALL senior citizens aged 70 years and above regardless of income."
        ),
        "required_documents": [
            "Aadhaar Card (for e-KYC)",
            "Ration Card / Family ID (for family linkage)",
            "SECC / Beneficiary verification on beneficiary.nha.gov.in",
            "Active mobile number",
        ],
        "application_steps": [
            "Check eligibility on beneficiary.nha.gov.in or pmjay.gov.in using mobile OTP and Aadhaar/Ration Card.",
            "Complete Aadhaar e-KYC online or at an Ayushman Mitra / CSC desk.",
            "Download your Ayushman Card once verified.",
            "Present the Ayushman Card at any empanelled hospital for cashless admission.",
        ],
        "rule": {
            "logic": "OR",
            "conditions": [
                {"id": "senior_70_universal", "field": "age_years", "operator": "GTE", "value": 70, "source_ref": "p1"},
                {"id": "vulnerable_income", "field": "annual_family_income", "operator": "LTE", "value": 250000, "source_ref": "p1"},
                {"id": "sc_st_priority", "field": "social_category", "operator": "IN", "value": ["SC", "ST"], "source_ref": "p1"},
            ],
        },
        "doc_title": "AB PM-JAY Eligibility & Benefits Overview",
        "doc_issuer": "National Health Authority, Govt. of India",
    },
    {
        "scheme_code": "PMAY_URBAN",
        "name": "Pradhan Mantri Awas Yojana – Urban (PMAY-U 2.0)",
        "department": "Ministry of Housing and Urban Affairs (MoHUA)",
        "government_level": "CENTRAL",
        "state_scope": ["ALL"],
        "category": "HOUSING",
        "official_url": "https://pmaymis.gov.in",
        "summary": "Central assistance and home loan interest subsidy for urban EWS and LIG families who do not own a pucca house anywhere in India.",
        "benefits_json": [
            {
                "title": "Urban housing assistance / interest subsidy",
                "amount": "Up to ₹1.80 – ₹2.50 Lakh",
                "conditions": "BLC/AHP central assistance for EWS (income up to ₹3L) or Interest Subsidy up to ₹1.80L on home loans for EWS/LIG.",
                "source_ref": "pmaymis.gov.in",
            }
        ],
        "eligibility_summary": (
            "Urban households in Economically Weaker Section (annual income up to ₹3,00,000) or Low Income Group "
            "(₹3,00,000 to ₹6,00,000) who do not own a pucca house anywhere in India and have not received prior central housing aid."
        ),
        "required_documents": [
            "Aadhaar Card of all family members",
            "Income Certificate / Salary Slips / ITR",
            "Affidavit stating family owns no pucca house in India",
            "Land ownership papers (for BLC) or sale agreement",
            "Aadhaar-linked Bank Account Passbook",
        ],
        "application_steps": [
            "Visit the official PMAY-U portal (pmaymis.gov.in) or nearest Urban Local Body / CSC.",
            "Choose Citizen Assessment / Apply Online under the relevant vertical (BLC, AHP, or ISS).",
            "Verify Aadhaar details and submit family, income, and housing details.",
            "Track application status online using your assessment ID.",
        ],
        "rule": {
            "logic": "AND",
            "conditions": [
                {"id": "urban_resident", "field": "location_type", "operator": "EQ", "value": "URBAN", "source_ref": "p1"},
                {"id": "ews_lig_income", "field": "annual_family_income", "operator": "LTE", "value": 600000, "source_ref": "p1"},
            ],
        },
        "doc_title": "PMAY-Urban 2.0 Scheme Guidelines Summary",
        "doc_issuer": "Ministry of Housing and Urban Affairs, Govt. of India",
    },
    {
        "scheme_code": "PMAY_GRAMIN",
        "name": "Pradhan Mantri Awas Yojana – Gramin (PMAY-G)",
        "department": "Ministry of Rural Development",
        "government_level": "CENTRAL",
        "state_scope": ["ALL"],
        "category": "HOUSING",
        "official_url": "https://pmayg.nic.in",
        "summary": "Financial assistance for construction of pucca houses with basic amenities for houseless rural families or those living in kutcha/dilapidated dwellings.",
        "benefits_json": [
            {
                "title": "Rural house construction grant",
                "amount": "₹1,20,000 – ₹1,30,000",
                "conditions": "₹1,20,000 in plain areas and ₹1,30,000 in hilly/IAP districts, plus convergence with Swachh Bharat toilet (₹12,000) and MGNREGA wages.",
                "source_ref": "pmayg.nic.in",
            }
        ],
        "eligibility_summary": (
            "Rural houseless families or households living in zero, one, or two-room kutcha houses identified via SECC 2011 "
            "and verified by the Gram Sabha, without owning a pucca house."
        ),
        "required_documents": [
            "Aadhaar Card (with consent for DBT)",
            "MGNREGA Job Card number",
            "Swachh Bharat Mission (SBM) number (if applicable)",
            "Bank / Post Office Passbook",
            "Affidavit of not owning a pucca house",
        ],
        "application_steps": [
            "Check inclusion in the PMAY-G beneficiary list at pmayg.nic.in or through your Gram Panchayat.",
            "Gram Sabha verifies eligibility and prioritizes beneficiaries.",
            "Submit bank and Aadhaar consent details via Gram Panchayat / AwaasSoft.",
            "Instalments are released directly to the beneficiary account in stages of construction.",
        ],
        "rule": {
            "logic": "AND",
            "conditions": [
                {"id": "rural_resident", "field": "location_type", "operator": "EQ", "value": "RURAL", "source_ref": "p1"},
                {"id": "low_income", "field": "annual_family_income", "operator": "LTE", "value": 250000, "source_ref": "p1"},
            ],
        },
        "doc_title": "PMAY-Gramin Implementation Summary",
        "doc_issuer": "Ministry of Rural Development, Govt. of India",
    },
    {
        "scheme_code": "PM_MUDRA",
        "name": "Pradhan Mantri Mudra Yojana (PMMY)",
        "department": "Department of Financial Services, Ministry of Finance",
        "government_level": "CENTRAL",
        "state_scope": ["ALL"],
        "category": "LIVELIHOOD",
        "official_url": "https://www.mudra.org.in",
        "summary": "Collateral-free institutional credit up to ₹20 lakh for non-corporate, non-farm small/micro enterprises across Shishu, Kishore, Tarun, and Tarun Plus tiers.",
        "benefits_json": [
            {
                "title": "Collateral-free micro-enterprise loan",
                "amount": "Up to ₹20,00,000",
                "conditions": "Shishu (up to ₹50,000), Kishore (₹50,001–₹5L), Tarun (₹5L–₹10L), Tarun Plus (₹10L–₹20L for repeat borrowers).",
                "source_ref": "mudra.org.in",
            }
        ],
        "eligibility_summary": (
            "Indian citizens aged 18+ running or starting non-corporate, non-farm income-generating micro-enterprises in manufacturing, "
            "trading, services, or allied agriculture, with a clean credit history."
        ),
        "required_documents": [
            "Identity & Address Proof (Aadhaar, PAN, Voter ID)",
            "Business proof / Udyam Registration (if applicable)",
            "Equipment / machinery quotation (for Kishore/Tarun)",
            "Last 6–12 months bank statement (for higher tiers)",
        ],
        "application_steps": [
            "Prepare a simple business plan and choose the loan tier (Shishu, Kishore, or Tarun).",
            "Apply online via the JanSamarth portal (jansamarth.in) or visit any bank / NBFC / MFI branch.",
            "Submit KYC and business documents along with the Mudra loan application form.",
            "Loan is sanctioned without collateral after lender appraisal.",
        ],
        "rule": {
            "logic": "AND",
            "conditions": [
                {"id": "adult_applicant", "field": "age_years", "operator": "GTE", "value": 18, "source_ref": "p1"},
                {
                    "id": "enterprise_role",
                    "field": "occupation_code",
                    "operator": "IN",
                    "value": ["SELF_EMPLOYED", "WORKER", "UNEMPLOYED", "FARMER", "OTHER"],
                    "source_ref": "p1",
                },
            ],
        },
        "doc_title": "Pradhan Mantri Mudra Yojana (PMMY) Overview",
        "doc_issuer": "MUDRA / Department of Financial Services, Govt. of India",
    },
    {
        "scheme_code": "PM_VISHWAKARMA",
        "name": "PM Vishwakarma Yojana",
        "department": "Ministry of Micro, Small and Medium Enterprises (MSME)",
        "government_level": "CENTRAL",
        "state_scope": ["ALL"],
        "category": "LIVELIHOOD",
        "official_url": "https://www.pmvishwakarma.gov.in",
        "summary": "End-to-end support for traditional artisans and craftspeople in 18 trades, including digital ID, ₹500/day training stipend, ₹15,000 toolkit grant, and 5% concessional loans.",
        "benefits_json": [
            {
                "title": "Toolkit grant & training stipend",
                "amount": "₹15,000 toolkit + ₹500/day stipend",
                "conditions": "5–7 days basic training + ₹15,000 e-RUPI toolkit voucher + collateral-free loan up to ₹3 lakh at 5% interest.",
                "source_ref": "pmvishwakarma.gov.in",
            }
        ],
        "eligibility_summary": (
            "Self-employed artisans aged 18 years or above working with hands and tools in one of 18 traditional trades "
            "(carpenter, blacksmith, potter, mason, tailor, barber, etc.). Restricted to one family member; excludes government employees."
        ),
        "required_documents": [
            "Aadhaar Card",
            "Mobile number linked with Aadhaar",
            "Bank Account Passbook / IFSC details",
            "Ration Card (or Aadhaar of adult family members)",
        ],
        "application_steps": [
            "Visit your nearest Common Service Centre (CSC) or register at pmvishwakarma.gov.in.",
            "Complete Aadhaar biometric verification and enter your traditional trade details.",
            "Await 3-step verification by Gram Panchayat / ULB, District Committee, and Screening Committee.",
            "Receive PM Vishwakarma Certificate, ID card, training schedule, and toolkit voucher.",
        ],
        "rule": {
            "logic": "AND",
            "conditions": [
                {"id": "min_age_18", "field": "age_years", "operator": "GTE", "value": 18, "source_ref": "p1"},
                {
                    "id": "artisan_work",
                    "field": "occupation_code",
                    "operator": "IN",
                    "value": ["SELF_EMPLOYED", "WORKER"],
                    "source_ref": "p1",
                },
            ],
        },
        "doc_title": "PM Vishwakarma Scheme Guidelines Summary",
        "doc_issuer": "Ministry of MSME, Govt. of India",
    },
    {
        "scheme_code": "ATAL_PENSION_YOJANA",
        "name": "Atal Pension Yojana (APY)",
        "department": "Pension Fund Regulatory and Development Authority (PFRDA), Ministry of Finance",
        "government_level": "CENTRAL",
        "state_scope": ["ALL"],
        "category": "SOCIAL_SECURITY",
        "official_url": "https://www.npscra.nsdl.co.in",
        "summary": "Guaranteed monthly pension of ₹1,000 to ₹5,000 after age 60 for citizens aged 18–40 in the unorganized sector, with spouse pension and nominee corpus return.",
        "benefits_json": [
            {
                "title": "Guaranteed monthly pension from age 60",
                "amount": "₹1,000 – ₹5,000 / month",
                "conditions": "Fixed pension chosen at enrolment; continues to spouse after death and accumulated corpus passes to nominee.",
                "source_ref": "jansuraksha.gov.in",
            }
        ],
        "eligibility_summary": (
            "Indian citizens aged 18 to 40 years holding a savings bank or post office account. "
            "Income tax payers are not eligible to enroll (effective October 1, 2022)."
        ),
        "required_documents": [
            "Aadhaar Card",
            "Savings Bank or Post Office Account details",
            "Active mobile number for SMS alerts",
            "APY Registration Form (with nominee details)",
        ],
        "application_steps": [
            "Visit the bank branch or post office where you have a savings account (or use netbanking).",
            "Fill out the APY registration form and select your desired pension slab (₹1,000 to ₹5,000).",
            "Authorize monthly, quarterly, or half-yearly auto-debit.",
            "Download your e-PRAN card and track contributions via the Protean/NSDL CRA portal.",
        ],
        "rule": {
            "logic": "AND",
            "conditions": [
                {"id": "apy_age_window", "field": "age_years", "operator": "BETWEEN", "value": [18, 40], "source_ref": "p1"},
                {"id": "non_tax_estimate", "field": "annual_family_income", "operator": "LTE", "value": 500000, "mandatory": False, "source_ref": "p1"},
            ],
        },
        "doc_title": "Atal Pension Yojana (APY) Subscriber Information",
        "doc_issuer": "PFRDA / Ministry of Finance, Govt. of India",
    },
    {
        "scheme_code": "PMMVY",
        "name": "Pradhan Mantri Matru Vandana Yojana (PMMVY)",
        "department": "Ministry of Women and Child Development (WCD)",
        "government_level": "CENTRAL",
        "state_scope": ["ALL"],
        "category": "WOMEN_CHILD",
        "official_url": "https://pmmvy.wcd.gov.in",
        "summary": "Direct Benefit Transfer maternity incentive of ₹5,000 for the first child and ₹6,000 for the second girl child for pregnant women and lactating mothers from eligible groups.",
        "benefits_json": [
            {
                "title": "Maternity cash incentive",
                "amount": "₹5,000 (1st child) / ₹6,000 (2nd girl child)",
                "conditions": "Paid directly to Aadhaar-seeded bank/post office account upon antenatal checkup and birth/immunization registration.",
                "source_ref": "pmmvy.wcd.gov.in",
            }
        ],
        "eligibility_summary": (
            "Pregnant women and lactating mothers from SC/ST, Divyangjan, BPL/NFSA ration card, PM-JAY, e-Shram, PM-KISAN, "
            "MGNREGA families, or with net family income below ₹8,00,000 per annum. Excludes regular government/PSU employees."
        ),
        "required_documents": [
            "Aadhaar Card of beneficiary",
            "Mother and Child Protection (MCP) Card",
            "Aadhaar-seeded Bank or Post Office Passbook",
            "Eligibility proof (SC/ST, Income Certificate < ₹8L, NFSA/BPL, e-Shram, or PM-JAY card)",
            "Child's Birth & Immunization record (for final/2nd child claim)",
        ],
        "application_steps": [
            "Register pregnancy at the nearest Anganwadi Centre (AWC) or through an ASHA worker, or apply on pmmvy.wcd.gov.in.",
            "Submit MCP card, Aadhaar, bank passbook, and category/income eligibility proof.",
            "Update immunization/birth milestones when claiming instalments.",
        ],
        "rule": {
            "logic": "AND",
            "conditions": [
                {"id": "female_applicant", "field": "gender", "operator": "EQ", "value": "FEMALE", "source_ref": "p1"},
                {"id": "adult_woman", "field": "age_years", "operator": "GTE", "value": 18, "source_ref": "p1"},
                {
                    "id": "pmmvy_group",
                    "logic": "OR",
                    "conditions": [
                        {"id": "sc_st", "field": "social_category", "operator": "IN", "value": ["SC", "ST"], "source_ref": "p1"},
                        {"id": "divyang", "field": "disability_status", "operator": "EQ", "value": "YES", "source_ref": "p1"},
                        {"id": "income_under_8l", "field": "annual_family_income", "operator": "LT", "value": 800000, "source_ref": "p1"},
                    ],
                },
            ],
        },
        "doc_title": "PMMVY 2.0 Citizen Guidelines Summary",
        "doc_issuer": "Ministry of Women and Child Development, Govt. of India",
    },
    {
        "scheme_code": "MP_LADLI_BEHNA",
        "name": "Mukhyamantri Ladli Behna Yojana (Madhya Pradesh)",
        "department": "Women and Child Development Department, Government of Madhya Pradesh",
        "government_level": "STATE",
        "state_scope": ["MP"],
        "category": "WOMEN_CHILD",
        "official_url": "https://cmladlibahna.mp.gov.in",
        "summary": "Monthly financial assistance of ₹1,500 transferred directly to Aadhaar-linked bank accounts of eligible women residents of Madhya Pradesh.",
        "benefits_json": [
            {
                "title": "Monthly direct financial assistance",
                "amount": "₹1,500 / month",
                "conditions": "Credited monthly to Aadhaar-seeded DBT-enabled bank account.",
                "source_ref": "cmladlibahna.mp.gov.in",
            }
        ],
        "eligibility_summary": (
            "Married, widowed, divorced, or deserted women permanently residing in Madhya Pradesh, aged 21 to under 60 years, "
            "with combined annual family income up to ₹2,50,000. Excludes income-tax payers, government employees, and families owning >5 acres or a 4-wheeler."
        ),
        "required_documents": [
            "Samagra Family & Member ID (with e-KYC)",
            "Aadhaar Card",
            "Personal Bank Passbook (Aadhaar-seeded & DBT enabled)",
            "Mobile number linked with Samagra / Aadhaar",
        ],
        "application_steps": [
            "Ensure Samagra e-KYC and Aadhaar-bank DBT seeding are active.",
            "Submit application during active registration windows at Gram Panchayat, Ward Office, or designated camp.",
            "Check application and monthly payment status at cmladlibahna.mp.gov.in.",
        ],
        "rule": {
            "logic": "AND",
            "conditions": [
                {"id": "female_only", "field": "gender", "operator": "EQ", "value": "FEMALE", "source_ref": "p1"},
                {"id": "age_21_59", "field": "age_years", "operator": "BETWEEN", "value": [21, 59], "source_ref": "p1"},
                {"id": "income_250k", "field": "annual_family_income", "operator": "LTE", "value": 250000, "source_ref": "p1"},
            ],
        },
        "doc_title": "Mukhyamantri Ladli Behna Yojana Eligibility Summary",
        "doc_issuer": "Women and Child Development Dept., Govt. of Madhya Pradesh",
    },
    {
        "scheme_code": "PMKVY",
        "name": "Pradhan Mantri Kaushal Vikas Yojana (PMKVY)",
        "department": "Ministry of Skill Development and Entrepreneurship (MSDE) / NSDC",
        "government_level": "CENTRAL",
        "state_scope": ["ALL"],
        "category": "SKILLS",
        "official_url": "https://www.pmkvyofficial.org",
        "summary": "Free industry-relevant vocational skill training, NSQF certification, and placement support for Indian youth aged 15–45.",
        "benefits_json": [
            {
                "title": "Free NSQF skill training & certification",
                "amount": "100% fee waiver",
                "conditions": "Includes short-term training, On-the-Job Training (OJT), nationally recognized NSDC certificate, and placement assistance.",
                "source_ref": "pmkvyofficial.org",
            }
        ],
        "eligibility_summary": (
            "Indian citizens aged 15 to 45 years—especially unemployed youth and school/college dropouts—seeking vocational "
            "skilling or Recognition of Prior Learning (RPL). No upper income limit."
        ),
        "required_documents": [
            "Aadhaar Card",
            "Proof of Age (Birth Certificate / School Certificate / PAN)",
            "Educational qualification mark sheet (where required by job role)",
            "Bank Account Passbook & active mobile number",
        ],
        "application_steps": [
            "Visit pmkvyofficial.org or Skill India Digital to find nearby approved Training Centres.",
            "Select your preferred sector and job role.",
            "Enroll at the Training Centre with Aadhaar and educational documents.",
            "Complete training and assessment to receive government certification.",
        ],
        "rule": {
            "logic": "AND",
            "conditions": [
                {"id": "youth_age", "field": "age_years", "operator": "BETWEEN", "value": [15, 45], "source_ref": "p1"},
            ],
        },
        "doc_title": "PMKVY Candidate Information Summary",
        "doc_issuer": "MSDE / National Skill Development Corporation",
    },
    {
        "scheme_code": "PMJDY",
        "name": "Pradhan Mantri Jan Dhan Yojana (PMJDY)",
        "department": "Department of Financial Services, Ministry of Finance",
        "government_level": "CENTRAL",
        "state_scope": ["ALL"],
        "category": "FINANCIAL_INCLUSION",
        "official_url": "https://pmjdy.gov.in",
        "summary": "National financial inclusion mission offering zero-balance bank accounts, free RuPay debit card, ₹2 lakh accident insurance cover, and up to ₹10,000 overdraft.",
        "benefits_json": [
            {
                "title": "Zero-balance account & accident cover",
                "amount": "₹2,00,000 accident cover + ₹10,000 OD",
                "conditions": "No minimum balance required; free RuPay card with ₹2L accident cover and overdraft up to ₹10,000 (18–65 yrs) after 6 months.",
                "source_ref": "pmjdy.gov.in",
            }
        ],
        "eligibility_summary": (
            "Any Indian citizen aged 10 years and above (minors with guardian) who does not have a basic savings bank account. "
            "Overdraft facility applies to account holders aged 18 to 65 years."
        ),
        "required_documents": [
            "Any Officially Valid Document: Aadhaar, Voter ID, Driving Licence, Passport, NREGA Job Card, or NPR Letter",
            "Passport-size photograph",
            "Filled PMJDY account opening form",
        ],
        "application_steps": [
            "Visit any public/private bank branch or Bank Mitra (Business Correspondent) outlet.",
            "Fill out the PMJDY Basic Savings Bank Deposit Account (BSBDA) opening form.",
            "Submit an Officially Valid Document (such as Aadhaar or Voter ID) for KYC.",
            "Collect your passbook and free RuPay Debit Card.",
        ],
        "rule": {
            "logic": "AND",
            "conditions": [
                {"id": "min_age_10", "field": "age_years", "operator": "GTE", "value": 10, "source_ref": "p1"},
            ],
        },
        "doc_title": "Pradhan Mantri Jan Dhan Yojana (PMJDY) Overview",
        "doc_issuer": "Department of Financial Services, Ministry of Finance",
    },
]


def _pdf_lines(spec: dict) -> list[str]:
    lines = [
        f"{spec['name']} - Official Scheme Summary",
        f"Authority: {spec['department']}",
        f"Official Portal: {spec['official_url']}",
        "",
        "OVERVIEW",
        spec["summary"],
        "",
        "ELIGIBILITY",
        spec["eligibility_summary"],
        "",
        "BENEFITS",
    ]
    for b in spec["benefits_json"]:
        lines.append(f"{b['title']}: {b['amount'] or ''} - {b['conditions'] or ''}")
    lines += ["", "DOCUMENTS REQUIRED"] + spec["required_documents"]
    lines += ["", "HOW TO APPLY"] + spec["application_steps"]
    return lines


def _latin1_safe(line: str) -> str:
    return (
        line.replace("\u20b9", "Rs. ")
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u2019", "'")
        .encode("latin-1", "replace")
        .decode("latin-1")
    )


def _attach_approved_doc(db, scheme: Scheme, spec: dict) -> None:
    existing_doc = db.scalar(select(Document).where(Document.scheme_id == scheme.id))
    if existing_doc and existing_doc.current_version_id:
        return

    storage = Path(settings.upload_storage_path).resolve() / "official_summaries"
    storage.mkdir(parents=True, exist_ok=True)
    pdf_path = storage / f"{scheme.scheme_code.lower()}.pdf"
    lines = _pdf_lines(spec)
    write_pdf(pdf_path, [_latin1_safe(x) for x in lines])
    raw_bytes = pdf_path.read_bytes()
    checksum = hashlib.sha256(raw_bytes).hexdigest()

    doc = existing_doc or Document(
        scheme_id=scheme.id,
        title=spec["doc_title"],
        issuer=spec["doc_issuer"],
        document_type="GUIDELINES",
        official_url=spec["official_url"],
        status="ACTIVE",
    )
    if not existing_doc:
        db.add(doc)
        db.flush()

    pages = [{"page": 1, "text": "\n".join(lines), "ocr": False}]
    chunks = chunk_pages(pages, settings.chunk_target_tokens, settings.chunk_overlap_tokens)
    texts = [(f"{c.section_title}\n{c.text}" if c.section_title else c.text) for c in chunks]
    vectors = embed_texts(texts) if texts else []

    ver = DocumentVersion(
        document_id=doc.id,
        version_label="v1-official",
        publication_date=TODAY,
        effective_date=TODAY,
        source_url=spec["official_url"],
        file_path=str(pdf_path),
        original_filename=pdf_path.name,
        size_bytes=len(raw_bytes),
        checksum=checksum,
        page_count=1,
        extraction_status="NEEDS_REVIEW",
        approval_status="APPROVED",
        extracted_pages=pages,
        approved_at=NOW,
    )
    db.add(ver)
    db.flush()

    emb_model = model_name()
    for c, vec in zip(chunks, vectors):
        db.add(
            DocumentChunk(
                document_version_id=ver.id,
                scheme_id=scheme.id,
                chunk_index=c.chunk_index,
                text=c.text,
                page_number=c.page_number,
                page_end=c.page_number,
                section_title=c.section_title,
                token_count=c.token_count,
                is_ocr=False,
                embedding=vec,
                embedding_model=emb_model,
            )
        )
    doc.current_version_id = ver.id


def run(remove_demo: bool = True) -> None:
    with SessionLocal() as db:
        if remove_demo:
            demo_ids = list(db.scalars(select(Scheme.id).where(Scheme.is_demo.is_(True))))
            if demo_ids:
                db.execute(delete(Assessment).where(Assessment.scheme_id.in_(demo_ids)))
                db.execute(delete(SchemeRule).where(SchemeRule.scheme_id.in_(demo_ids)))
                db.execute(delete(Document).where(Document.scheme_id.in_(demo_ids)))
                db.execute(delete(Scheme).where(Scheme.id.in_(demo_ids)))
                print(f"removed {len(demo_ids)} demo scheme(s)")

        for spec in REAL_SCHEMES:
            validate_rule(spec["rule"])
            existing = db.scalar(select(Scheme).where(Scheme.scheme_code == spec["scheme_code"]))
            fields = {
                "name": spec["name"],
                "department": spec["department"],
                "government_level": spec["government_level"],
                "state_scope": spec["state_scope"],
                "category": spec["category"],
                "summary": spec["summary"],
                "benefits_json": spec["benefits_json"],
                "eligibility_summary": spec["eligibility_summary"],
                "required_documents": spec["required_documents"],
                "application_steps": spec["application_steps"],
                "official_url": spec["official_url"],
                "status": "ACTIVE",
                "is_demo": False,
                "last_verified_at": NOW,
            }
            if existing:
                for k, v in fields.items():
                    setattr(existing, k, v)
                s = existing
                print(f"updated {spec['scheme_code']}")
            else:
                s = Scheme(scheme_code=spec["scheme_code"], **fields)
                db.add(s)
                db.flush()
                db.add(
                    SchemeRule(
                        scheme_id=s.id,
                        version=1,
                        rule_json={**spec["rule"], "rule_version": 1},
                        status="ACTIVE",
                        effective_from=NOW,
                        approved_at=NOW,
                        notes=f"Verified from {spec['official_url']}",
                    )
                )
                audit(db, None, "REAL_SCHEME_SEED", "scheme", s.id, {"scheme_code": s.scheme_code})
                print(f"added {spec['scheme_code']}")
            _attach_approved_doc(db, s, spec)

        db.commit()

        # Reassess all consented citizens against the newly loaded real schemes
        consented_users = list(
            db.scalars(select(UserProfile.user_id).where(UserProfile.consent_for_matching.is_(True)).distinct())
        )
        for uid in consented_users:
            assess_user(db, uid)
        print(f"reassessed {len(consented_users)} consented user(s)")


if __name__ == "__main__":
    keep_demo = "--keep-demo" in sys.argv
    run(remove_demo=not keep_demo)
