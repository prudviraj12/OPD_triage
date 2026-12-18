"""Medical terminology dictionaries (English, Hindi, Telugu, common Indian brand names).

These are documented lookup lists for recognising what a patient or document *states*.
They do not encode any clinical decision rule. Romanised and native-script forms are
included because speech recognition and patients use both.
"""

CONDITIONS = {
    "Diabetes": ("diabetes", "diabetic", "diabetes mellitus", "type 2 diabetes", "type 1 diabetes", "t2dm", "t1dm",
                 "dm", "sugar patient", "sugar problem", "sugar hai", "sugar undi", "madhumeh", "मधुमेह", "डायबिटीज",
                 "शुगर है", "शुगर की बीमारी", "షుగర్", "షుగర్ ఉంది", "మధుమేహం", "డయాబెటిస్", "చక్కెర వ్యాధి"),
    "Hypertension": ("hypertension", "hypertensive", "high blood pressure", "high bp", "bp patient", "htn",
                     "उच्च रक्तचाप", "हाई बीपी", "बीपी की बीमारी", "హై బీపీ", "బీపీ ఉంది", "రక్తపోటు", "అధిక రక్తపోటు"),
    "Asthma": ("asthma", "asthmatic", "दमा", "अस्थमा", "ఆస్తమా", "ఉబ్బసం"),
    "COPD": ("copd", "chronic obstructive pulmonary disease", "chronic bronchitis", "emphysema"),
    "Heart disease": ("heart disease", "coronary artery disease", "cad", "ihd", "ischaemic heart disease",
                      "ischemic heart disease", "heart failure", "angina", "हृदय रोग", "दिल की बीमारी", "గుండె జబ్బు"),
    "Epilepsy": ("epilepsy", "seizure disorder", "मिर्गी", "మూర్ఛ వ్యాధి"),
    "Chronic kidney disease": ("chronic kidney disease", "ckd", "kidney disease", "on dialysis", "किडनी की बीमारी",
                               "కిడ్నీ వ్యాధి"),
    "Thyroid disorder": ("hypothyroidism", "hypothyroid", "hyperthyroidism", "hyperthyroid", "thyroid problem",
                         "thyroid", "थायराइड", "థైరాయిడ్"),
    "Tuberculosis": ("tuberculosis", "pulmonary tb", "टीबी", "क्षय रोग", "క్షయ"),
    "Cancer": ("cancer", "malignancy", "on chemotherapy", "कैंसर", "క్యాన్సర్"),
    "HIV": ("hiv", "hiv positive"),
    "Liver disease": ("liver disease", "cirrhosis", "hepatitis b", "hepatitis c", "लीवर की बीमारी", "కాలేయ వ్యాధి"),
    "Anaemia": ("anaemia", "anemia", "खून की कमी", "రక్తహీనత"),
    "Stroke (previous)": ("previous stroke", "old stroke", "history of stroke", "लकवा", "పక్షవాతం"),
}

MEDICATIONS = {
    "Metformin": ("metformin", "glycomet", "glyciphage", "मेटफॉर्मिन", "మెట్‌ఫార్మిన్", "మెట్ఫార్మిన్"),
    "Glimepiride": ("glimepiride", "amaryl"),
    "Gliclazide": ("gliclazide", "diamicron"),
    "Sitagliptin": ("sitagliptin", "januvia"),
    "Insulin": ("insulin", "इंसुलिन", "ఇన్సులిన్"),
    "Amlodipine": ("amlodipine", "amlong", "stamlo"),
    "Telmisartan": ("telmisartan", "telma"),
    "Losartan": ("losartan", "losar"),
    "Atenolol": ("atenolol", "aten"),
    "Metoprolol": ("metoprolol", "metolar"),
    "Enalapril": ("enalapril",),
    "Ramipril": ("ramipril", "cardace"),
    "Hydrochlorothiazide": ("hydrochlorothiazide", "hctz"),
    "Furosemide": ("furosemide", "frusemide", "lasix"),
    "Atorvastatin": ("atorvastatin", "atorva", "lipitor"),
    "Rosuvastatin": ("rosuvastatin", "rosuvas"),
    "Aspirin": ("aspirin", "ecosprin", "disprin", "एस्पिरिन"),
    "Clopidogrel": ("clopidogrel", "clopilet", "plavix"),
    "Warfarin": ("warfarin",),
    "Levothyroxine": ("levothyroxine", "thyroxine", "thyronorm", "eltroxin"),
    "Salbutamol": ("salbutamol", "albuterol", "asthalin"),
    "Budesonide": ("budesonide", "budecort"),
    "Montelukast": ("montelukast", "montair"),
    "Omeprazole": ("omeprazole", "omez"),
    "Pantoprazole": ("pantoprazole", "pantop", "pan 40", "pan-d"),
    "Ranitidine": ("ranitidine", "rantac"),
    "Paracetamol": ("paracetamol", "acetaminophen", "dolo", "dolo 650", "crocin", "calpol", "पैरासिटामोल",
                    "పారాసిటమాల్"),
    "Ibuprofen": ("ibuprofen", "brufen", "combiflam"),
    "Diclofenac": ("diclofenac", "voveran"),
    "Amoxicillin": ("amoxicillin", "amoxycillin", "mox"),
    "Azithromycin": ("azithromycin", "azithral", "azee"),
    "Ciprofloxacin": ("ciprofloxacin", "ciplox"),
    "Cetirizine": ("cetirizine", "cetzine", "okacet"),
    "Prednisolone": ("prednisolone", "wysolone"),
    "Phenytoin": ("phenytoin", "eptoin", "dilantin"),
    "Levetiracetam": ("levetiracetam", "levera", "keppra"),
    "Sodium valproate": ("sodium valproate", "valproate", "valparin"),
    "Ferrous sulphate": ("ferrous sulphate", "ferrous sulfate", "iron tablets"),
    "Folic acid": ("folic acid", "folvite"),
    "Ondansetron": ("ondansetron", "emeset", "vomikind"),
    "Domperidone": ("domperidone", "domstal"),
}

ALLERGENS = ("penicillin", "sulfa", "sulpha", "aspirin", "ibuprofen", "nsaids", "peanuts", "peanut", "egg", "eggs",
             "milk", "seafood", "shellfish", "dust", "pollen", "latex", "iodine", "contrast", "amoxicillin")

# Context cues (normalised, matched as whole words/phrases within a clause).
NEGATION = ("no", "not", "denies", "denied", "without", "never", "negative for", "nil", "free of", "does not",
            "doesn't", "dont", "don't", "do not", "is not", "isn't", "absent", "नहीं", "नही", "ना", "nahi", "nahin",
            "लेदु", "లేదు", "లేవు", "కాదు", "ledu", "levu")
PAST = ("history of", "h/o", "h o", "previously", "previous", "past", "in the past", "years ago", "last year",
        "used to", "had been", "known case of", "operated for", "pehle", "पहले", "पिछले साल", "గతంలో", "ఇంతకుముందు",
        "old")
FAMILY = ("family history", "f/h", "mother", "father", "brother", "sister", "parents", "grandmother",
          "grandfather", "son", "daughter", "wife", "husband", "माँ", "मां", "माता", "पिता", "पापा", "भाई", "बहन",
          "అమ్మ", "నాన్న", "తల్లి", "తండ్రి", "అన్న", "అక్క", "తమ్ముడు", "చెల్లి")
REPORTED = ("at home", "home reading", "checked at home", "last week", "yesterday it was", "was", "were",
            "earlier", "last visit", "previous visit", "usually", "normally", "on record", "ghar par", "घर पर",
            "ఇంట్లో")

# Spoken numbers. Recognition variants (e.g. "साट" for "साठ") are listed so a likely value can
# be proposed; every number read from words is flagged for nurse review.
HINDI_NUMBERS = {
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "छः": 6, "सात": 7, "आठ": 8, "नौ": 9,
    "दस": 10, "ग्यारह": 11, "बारह": 12, "तेरह": 13, "चौदह": 14, "पंद्रह": 15, "सोलह": 16, "सत्रह": 17,
    "अठारह": 18, "उन्नीस": 19, "बीस": 20, "इक्कीस": 21, "बाईस": 22, "तेईस": 23, "चौबीस": 24, "पच्चीस": 25,
    "छब्बीस": 26, "सत्ताईस": 27, "अट्ठाईस": 28, "उनतीस": 29, "तीस": 30, "इकतीस": 31, "बत्तीस": 32,
    "तैंतीस": 33, "चौंतीस": 34, "पैंतीस": 35, "छत्तीस": 36, "सैंतीस": 37, "अड़तीस": 38, "उनतालीस": 39,
    "चालीस": 40, "इकतालीस": 41, "बयालीस": 42, "तैंतालीस": 43, "चवालीस": 44, "पैंतालीस": 45, "छियालीस": 46,
    "सैंतालीस": 47, "अड़तालीस": 48, "उनचास": 49, "पचास": 50, "इक्यावन": 51, "बावन": 52, "तिरपन": 53,
    "चौवन": 54, "पचपन": 55, "छप्पन": 56, "सत्तावन": 57, "अट्ठावन": 58, "उनसठ": 59, "साठ": 60, "साट": 60,
    "इकसठ": 61, "बासठ": 62, "तिरसठ": 63, "चौंसठ": 64, "पैंसठ": 65, "छियासठ": 66, "सड़सठ": 67, "अड़सठ": 68,
    "उनहत्तर": 69, "सत्तर": 70, "इकहत्तर": 71, "बहत्तर": 72, "तिहत्तर": 73, "चौहत्तर": 74, "पचहत्तर": 75,
    "छिहत्तर": 76, "सतहत्तर": 77, "अठहत्तर": 78, "उन्यासी": 79, "अस्सी": 80, "इक्यासी": 81, "बयासी": 82,
    "तिरासी": 83, "चौरासी": 84, "पचासी": 85, "छियासी": 86, "सत्तासी": 87, "अट्ठासी": 88, "नवासी": 89,
    "नब्बे": 90, "इक्यानवे": 91, "बानवे": 92, "तिरानवे": 93, "चौरानवे": 94, "पचानवे": 95, "छियानवे": 96,
    "सत्तानवे": 97, "अट्ठानवे": 98, "निन्यानवे": 99, "सौ": 100,
    "ek": 1, "do": 2, "teen": 3, "char": 4, "paanch": 5, "panch": 5, "chhe": 6, "saat": 7, "aath": 8, "nau": 9,
    "das": 10,
}
TELUGU_UNITS = {"ఒకటి": 1, "ఒక": 1, "రెండు": 2, "మూడు": 3, "నాలుగు": 4, "ఐదు": 5, "అయిదు": 5, "ఆరు": 6,
                "ఏడు": 7, "ఎనిమిది": 8, "తొమ్మిది": 9}
TELUGU_TENS = {"పది": 10, "ఇరవై": 20, "ముప్పై": 30, "నలభై": 40, "యాభై": 50, "అరవై": 60, "డెబ్బై": 70,
               "ఎనభై": 80, "తొంభై": 90, "వంద": 100}
ENGLISH_NUMBERS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
                   "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fourteen": 14, "fifteen": 15,
                   "twenty": 20, "thirty": 30}

DURATION_UNITS = {  # hours per unit
    "hour": 1, "hours": 1, "hr": 1, "hrs": 1, "घंटे": 1, "घंटा": 1, "ghante": 1, "గంటలు": 1, "గంటల": 1,
    "day": 24, "days": 24, "din": 24, "दिन": 24, "दिनों": 24, "రోజు": 24, "రోజులు": 24, "రోజులుగా": 24,
    "రోజుల": 24, "week": 168, "weeks": 168, "hafte": 168, "हफ्ते": 168, "हफ़्ते": 168, "सप्ताह": 168,
    "వారం": 168, "వారాలు": 168, "month": 720, "months": 720, "mahine": 720, "महीने": 720, "महीना": 720,
    "నెల": 720, "నెలలు": 720,
}
AGE_UNITS = ("years", "year", "yrs", "yr", "yo", "y o", "saal", "sal", "साल", "वर्ष", "बरस", "సంవత్సరాలు",
             "సంవత్సరం", "ఏళ్ళు", "ఏళ్లు", "ఏండ్లు")
AGE_CUES = ("age", "aged", "उम्र", "उमर", "आयु", "umar", "umr", "వయస్సు", "వయసు", "vayasu")

GENDER = {
    "male": ("male", "man", "boy", "gentleman", "पुरुष", "आदमी", "लड़का", "పురుషుడు", "మగ", "అబ్బాయి"),
    "female": ("female", "woman", "girl", "lady", "महिला", "औरत", "लड़की", "स्त्री", "స్త్రీ", "మహిళ", "ఆడ",
               "అమ్మాయి"),
}
PREGNANCY = ("pregnant", "pregnancy", "गर्भवती", "प्रेगनेंट", "गर्भ से", "గర్భవతి", "గర్భిణీ", "గర్భం")
