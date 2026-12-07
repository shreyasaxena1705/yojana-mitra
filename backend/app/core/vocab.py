"""Controlled vocabularies shared by profile validation, rules and the UI (spec §4).

Stable codes live in the database; readable labels are shown in the UI. The frontend
fetches these from GET /api/v1/meta/vocab so the two never drift apart.
"""

STATES = {
    "AN": "Andaman and Nicobar Islands", "AP": "Andhra Pradesh", "AR": "Arunachal Pradesh", "AS": "Assam",
    "BR": "Bihar", "CH": "Chandigarh", "CG": "Chhattisgarh", "DH": "Dadra and Nagar Haveli and Daman and Diu",
    "DL": "Delhi", "GA": "Goa", "GJ": "Gujarat", "HR": "Haryana", "HP": "Himachal Pradesh",
    "JK": "Jammu and Kashmir", "JH": "Jharkhand", "KA": "Karnataka", "KL": "Kerala", "LA": "Ladakh",
    "LD": "Lakshadweep", "MP": "Madhya Pradesh", "MH": "Maharashtra", "MN": "Manipur", "ML": "Meghalaya",
    "MZ": "Mizoram", "NL": "Nagaland", "OD": "Odisha", "PY": "Puducherry", "PB": "Punjab", "RJ": "Rajasthan",
    "SK": "Sikkim", "TN": "Tamil Nadu", "TS": "Telangana", "TR": "Tripura", "UP": "Uttar Pradesh",
    "UK": "Uttarakhand", "WB": "West Bengal",
}

LOCATION_TYPES = {"RURAL": "Rural", "URBAN": "Urban", "UNKNOWN": "Not provided"}

OCCUPATIONS = {
    "FARMER": "Farmer", "AGRICULTURAL_WORKER": "Agricultural worker", "STUDENT": "Student",
    "SALARIED": "Salaried employee", "WORKER": "Daily-wage / unorganised worker", "SELF_EMPLOYED": "Self-employed",
    "UNEMPLOYED": "Unemployed", "HOMEMAKER": "Homemaker", "RETIRED": "Retired", "OTHER": "Other",
}

EDUCATION_LEVELS = {
    "NONE": "No formal education", "PRIMARY": "Primary (up to Class 5)", "MIDDLE": "Middle (Class 6–8)",
    "SECONDARY": "Secondary (Class 10)", "HIGHER_SECONDARY": "Higher secondary (Class 12)",
    "DIPLOMA": "Diploma / ITI", "UNDERGRADUATE": "Undergraduate", "POSTGRADUATE": "Postgraduate",
    "DOCTORATE": "Doctorate",
}

# Lower bound inclusive, upper bound exclusive (rupees per year).
INCOME_BANDS = {
    "0_100000": "Below ₹1,00,000", "100000_200000": "₹1,00,000 – ₹2,00,000",
    "200000_250000": "₹2,00,000 – ₹2,50,000", "250000_300000": "₹2,50,000 – ₹3,00,000",
    "300000_500000": "₹3,00,000 – ₹5,00,000", "500000_800000": "₹5,00,000 – ₹8,00,000",
    "800000_PLUS": "₹8,00,000 and above",
}

SOCIAL_CATEGORIES = {"GENERAL": "General", "OBC": "OBC", "SC": "SC", "ST": "ST", "EWS": "EWS",
                     "NOT_PROVIDED": "Prefer not to say"}
GENDERS = {"FEMALE": "Female", "MALE": "Male", "TRANSGENDER": "Transgender", "NOT_PROVIDED": "Prefer not to say"}
DISABILITY = {"YES": "Yes", "NO": "No", "NOT_PROVIDED": "Prefer not to say"}
LANDHOLDING_BANDS = {"LANDLESS": "Landless", "UPTO_1HA": "Up to 1 hectare", "1_2HA": "1–2 hectares",
                     "2_5HA": "2–5 hectares", "ABOVE_5HA": "Above 5 hectares"}
FARMER_TYPES = {"OWNER": "Owner cultivator", "TENANT": "Tenant / sharecropper", "NOT_A_FARMER": "Not a farmer"}

CATEGORIES = {"AGRICULTURE": "Agriculture", "EDUCATION": "Education", "HEALTH": "Health", "HOUSING": "Housing",
              "LIVELIHOOD": "Livelihood & employment", "WOMEN_CHILD": "Women & child", "SOCIAL_SECURITY":
              "Social security & pension", "SKILLS": "Skills & training", "FINANCIAL_INCLUSION": "Financial inclusion"}

MISSING_VALUES = {None, "", "NOT_PROVIDED", "UNKNOWN"}

STATES_HI = {
    "AN": "अंडमान और निकोबार द्वीप समूह", "AP": "आंध्र प्रदेश", "AR": "अरुणाचल प्रदेश", "AS": "असम",
    "BR": "बिहार", "CH": "चंडीगढ़", "CG": "छत्तीसगढ़", "DH": "दादरा और नगर हवेली तथा दमन और दीव",
    "DL": "दिल्ली", "GA": "गोवा", "GJ": "गुजरात", "HR": "हरियाणा", "HP": "हिमाचल प्रदेश",
    "JK": "जम्मू और कश्मीर", "JH": "झारखंड", "KA": "कर्नाटक", "KL": "केरल", "LA": "लद्दाख",
    "LD": "लक्षद्वीप", "MP": "मध्य प्रदेश", "MH": "महाराष्ट्र", "MN": "मणिपुर", "ML": "मेघालय",
    "MZ": "मिज़ोरम", "NL": "नागालैंड", "OD": "ओडिशा", "PY": "पुडुचेरी", "PB": "पंजाब", "RJ": "राजस्थान",
    "SK": "सिक्किम", "TN": "तमिलनाडु", "TS": "तेलंगाना", "TR": "त्रिपुरा", "UP": "उत्तर प्रदेश",
    "UK": "उत्तराखंड", "WB": "पश्चिम बंगाल",
}

LOCATION_TYPES_HI = {"RURAL": "ग्रामीण", "URBAN": "शहरी", "UNKNOWN": "जानकारी नहीं दी गई"}

OCCUPATIONS_HI = {
    "FARMER": "किसान", "AGRICULTURAL_WORKER": "कृषि श्रमिक", "STUDENT": "विद्यार्थी",
    "SALARIED": "वेतनभोगी कर्मचारी", "WORKER": "दैनिक मज़दूर / असंगठित श्रमिक", "SELF_EMPLOYED": "स्वरोज़गार",
    "UNEMPLOYED": "बेरोज़गार", "HOMEMAKER": "गृहिणी", "RETIRED": "सेवानिवृत्त", "OTHER": "अन्य",
}

EDUCATION_LEVELS_HI = {
    "NONE": "कोई औपचारिक शिक्षा नहीं", "PRIMARY": "प्राथमिक (कक्षा 5 तक)", "MIDDLE": "माध्यमिक (कक्षा 6–8)",
    "SECONDARY": "हाई स्कूल (कक्षा 10)", "HIGHER_SECONDARY": "उच्चतर माध्यमिक (कक्षा 12)",
    "DIPLOMA": "डिप्लोमा / आईटीआई", "UNDERGRADUATE": "स्नातक", "POSTGRADUATE": "स्नातकोत्तर",
    "DOCTORATE": "डॉक्टरेट",
}

INCOME_BANDS_HI = {
    "0_100000": "₹1,00,000 से कम", "100000_200000": "₹1,00,000 – ₹2,00,000",
    "200000_250000": "₹2,00,000 – ₹2,50,000", "250000_300000": "₹2,50,000 – ₹3,00,000",
    "300000_500000": "₹3,00,000 – ₹5,00,000", "500000_800000": "₹5,00,000 – ₹8,00,000",
    "800000_PLUS": "₹8,00,000 और उससे अधिक",
}

SOCIAL_CATEGORIES_HI = {
    "GENERAL": "सामान्य", "OBC": "अन्य पिछड़ा वर्ग (OBC)", "SC": "अनुसूचित जाति (SC)",
    "ST": "अनुसूचित जनजाति (ST)", "EWS": "आर्थिक रूप से कमज़ोर वर्ग (EWS)",
    "NOT_PROVIDED": "बताना नहीं चाहते",
}
GENDERS_HI = {"FEMALE": "महिला", "MALE": "पुरुष", "TRANSGENDER": "ट्रांसजेंडर", "NOT_PROVIDED": "बताना नहीं चाहते"}
DISABILITY_HI = {"YES": "हाँ", "NO": "नहीं", "NOT_PROVIDED": "बताना नहीं चाहते"}
LANDHOLDING_BANDS_HI = {
    "LANDLESS": "भूमिहीन", "UPTO_1HA": "1 हेक्टेयर तक", "1_2HA": "1–2 हेक्टेयर",
    "2_5HA": "2–5 हेक्टेयर", "ABOVE_5HA": "5 हेक्टेयर से अधिक",
}
FARMER_TYPES_HI = {"OWNER": "स्वयं भूमि मालिक किसान", "TENANT": "बटाईदार / किराएदार किसान", "NOT_A_FARMER": "किसान नहीं"}

CATEGORIES_HI = {
    "AGRICULTURE": "कृषि", "EDUCATION": "शिक्षा", "HEALTH": "स्वास्थ्य", "HOUSING": "आवास",
    "LIVELIHOOD": "आजीविका और रोज़गार", "WOMEN_CHILD": "महिला एवं बाल विकास",
    "SOCIAL_SECURITY": "सामाजिक सुरक्षा और पेंशन", "SKILLS": "कौशल और प्रशिक्षण",
    "FINANCIAL_INCLUSION": "वित्तीय समावेशन",
}


def all_vocab(lang: str = "en") -> dict:
    if lang == "hi":
        return {
            "states": STATES_HI, "location_types": LOCATION_TYPES_HI, "occupations": OCCUPATIONS_HI,
            "education_levels": EDUCATION_LEVELS_HI, "income_bands": INCOME_BANDS_HI,
            "social_categories": SOCIAL_CATEGORIES_HI, "genders": GENDERS_HI, "disability": DISABILITY_HI,
            "landholding_bands": LANDHOLDING_BANDS_HI, "farmer_types": FARMER_TYPES_HI, "categories": CATEGORIES_HI,
        }
    return {
        "states": STATES, "location_types": LOCATION_TYPES, "occupations": OCCUPATIONS,
        "education_levels": EDUCATION_LEVELS, "income_bands": INCOME_BANDS, "social_categories": SOCIAL_CATEGORIES,
        "genders": GENDERS, "disability": DISABILITY, "landholding_bands": LANDHOLDING_BANDS,
        "farmer_types": FARMER_TYPES, "categories": CATEGORIES,
    }
