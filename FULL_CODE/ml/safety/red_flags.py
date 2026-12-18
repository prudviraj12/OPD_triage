"""Red-flag phrase patterns, text normalisation and negation handling."""

import re
import unicodedata


def normal(value):
    return unicodedata.normalize("NFKC", str(value or "")).casefold().strip()


# Each expression describes affirmative evidence within one complaint clause.
# Multilingual alternatives come from training-period complaints (arrival before Aug 27).
# Each was checked against labelled training visits before inclusion.
PATTERNS = {
    "CHEST_PAIN_CARDIAC": r"\bchest (?:pressure|heaviness|tightness|pain)\b|seene mein (?:dabav|dard)|सीने में दर्द"
    r"|(?:chhati|chati|chhaati|seene|chest|sine|buke?|chhatit|nenju|gunde|छाती|सीने)\W+(?:\w+\W+){0,2}"
    r"(?:dard|bhaar|bojh|jakdan|pressure|byatha|dukh|vali|noppi|jad|heav|भारीपन|दर्द|पर बोझ)"
    r"|heavy feel\w* in (?:the )?ce\w*tre of chest"
    r"|pain (?:going|spreading) to (?:the )?(?:left|jaw|back)|left (?:hand|arm|shoulder) (?:also )?heavy"
    r"|(?:baayen|left|davya|bam) (?:haath|haat|haate|hand|arm|haatat)|jabde|बाएँ हाथ",
    "STROKE_SIGNS": r"face droop|slurred speech|one.sided weakness|muh tedha",
    "RESP_DISTRESS": r"cannot speak (?:in )?full sentences|struggl\w* to breathe|chest indrawing|pasli chal|choking on",
    "ALTERED_SENSORIUM": r"unresponsive|unconscious|new confusion|not recogni[sz]ing|not responding|drowsy|confused|behosh",
    "SEIZURE": r"convulsing|had a fit|seizure (?:now|today)|just had (?:a )?seizure|jhatke"
    r"|\bconvulsions?\b|seizure attack|jerking of \w+ and legs"
    r"|\bfits? (?:aaye|aa rahe|vach|vast|going on)|after (?:the )?fits?\b|since the fit"
    r"|daura pada|mirgi+ ka daura|khichuni hoy|\bvalippu|झटके आ",
    "SEVERE_BLEEDING": r"vomit\w* blood|black tarry stools?|bleeding (?:that )?(?:will not|won't) stop|uncontrolled (?:major )?bleeding|khoon ki ulti"
    r"|(?:khaa?n?si|cough\w*)\W+(?:\w+\W+){0,4}(?:bahut|bohot|bhot|lot of|cupful|katori|fresh|nraya)\W+(?:\w+\W+){0,1}(?:khoon|blood|ratham)"
    r"|fresh blood\W+(?:\w+\W+){0,2}(?:with )?cough|(?:blood|khoon)\W+(?:\w+\W+){0,3}(?:with|ke saath) (?:cough|khaa?n?si)"
    r"|खाँसी के साथ (?:\S+ )?खून|khoon (?:ruk|band) (?:nahi|nhi|nai|na)\b"
    r"|blood in vomit|rokto bomi|raktam vaanthi|khoon ki u+l?ti|bleeding a lot",
    "PREGNANCY_BLEEDING": r"heavy bleeding after delivery|postpartum haemorrhage|bleeding in pregnancy",
    "ECLAMPSIA_SIGNS": r"(?:late pregnan|third trimester|recently delivered|after delivery).{0,50}(?:severe headache|blurred vision|fits)",
    "REDUCED_FETAL_MOVEMENT": r"(?:third trimester|third.trimester|nine months pregnant).{0,50}(?:baby not moving|reduced (?:baby|fetal) movement)",
    "POISONING": r"(?:swallowed|drank|ingested).{0,20}(?:pesticide|rat poison|kerosene|insecticide)|overdose of tablets"
    r"|keet\w*nas+h?ak|keede maarne ki dawai|insecticide|pesticide|phosphate wali dawai"
    r"|zeher kha|zahar kha|ज़हर खा|rat (?:poison|killer)|chuha maar|mitti ka te+l pee|kerosene"
    r"|neend ki goliyan kha|saari goliyan kha|took poison|(?:spray|sprya)\w* karte",
    "SNAKEBITE": r"snake\s?bite|bitten by (?:a )?snake|saanp ne kaata|साँप ने काटा",
    "SCORPION_STING": r"scorpion sting.{0,50}(?:sweating|vomiting|cold limbs|breathless)",
    "SEVERE_DEHYDRATION": r"(?:diarrh\w+|vomiting).{0,50}(?:sunken eyes|unable to drink|very little urine|very slow skin pinch)",
    "CHILD_DANGER_SIGNS": r"unable to (?:drink|breastfeed)|vomiting everything|unconscious|convulsing",
    "SEPSIS_SIGNS": r"fever.{0,45}(?:cold limbs|cold clammy|very little urine|on chemotherapy)",
    "MENINGITIS_SIGNS": r"fever.{0,45}(?:neck stiffness|stiff neck)",
    "DENGUE_WARNING": r"(?:day [2-7] of fever|fever (?:for )?[2-7] days).{0,50}(?:bleeding gums|persistent vomiting|black stools|abdominal pain)",
    "SUICIDAL": r"suicidal|want to (?:die|end my life)|self.harm attempt|does not want to live",
    "ACUTE_PSYCHOSIS_AGITATION": r"violent (?:and|behaviour)|threatening to (?:kill|hurt) others",
    "TRAUMA_MAJOR": r"hit by (?:a )?(?:truck|bus)|fell from (?:a |the )?(?:roof|tree|first floor)|head injury.{0,35}(?:blackout|vomiting|confusion)"
    r"|(?:gaadi|bus|truck|car) ne (?:\w+ )?takkar|takkar ma\w*|टक्कर|(?:bus|road) accident"
    r"|highway (?:lo |pe )?(?:\w+ )?accident|multiple injuries|kai jagah chot|कई जगह चोट"
    r"|poore badan pe chot|chala chotla|(?:chhat|ped|roof|tree) se gir|fell from"
    r"|(?:sar|sir|sr|सिर) (?:pe|mein|में) (?:\w+ )?(?:chot|चोट).{0,40}(?:behosh|hosh n|ulti|yaad nahi|बहकी|उल्टी)",
    "ANAPHYLAXIS": r"throat (?:is )?closing|allergic reaction.{0,40}(?:swelling|breathing difficulty)",
    "DKA_SIGNS": r"(?:very high sugar|very high glucose).{0,40}(?:vomiting|deep fast breathing|drowsy)",
    "HYPOGLYCAEMIA": r"(?:low sugar|low glucose).{0,40}(?:confusion|confused|sweating|shaking|drowsy)",
    "HEAT_STROKE": r"(?:heat exposure|working in the sun).{0,55}(?:confused|collapse)",
    "ACUTE_ABDOMEN": r"(?:severe abdominal pain|severe belly pain).{0,45}(?:distended|hard belly|no stool or gas)",
    "THUNDERCLAP_HEADACHE": r"worst.ever headache|worst headache of my life",
    "TESTICULAR_TORSION": r"sudden severe testicular pain",
    "EYE_EMERGENCY": r"(?:chemical|lime|acid) splash.{0,22}eye|sudden (?:loss of vision|vision loss)",
    "BURNS_MAJOR": r"(?:large|extensive) burns|burns (?:of|on|to) (?:the )?(?:face|chest)"
    r"|(?:bahut|bht|bohot|onek|khub|badly|severely|face|chest|body)\W+(?:\w+\W+){0,2}"
    r"(?:burnt|burned|jal ga\w*|pu[rd]e ?ge(?:ch|s)\w*)",
}


# Pain on coughing, after meals or from the chest wall is not cardiac chest pain.
CHEST_NOT_CARDIAC = re.compile(
    r"after (?:a meal|meals|coughing)|chest.wall|chest injury|khaa*n?sne|khaa+n?si aane"
    r"|खाँसने|kashle|khokly|on cough|while cough|when cough|irumum|coughing"
)


# Sweating with breathlessness, vomiting, giddiness or weakness, without fever,
# is treated as an atypical cardiac presentation.
SWEAT = r"sweat|pasina|पसीना|ghaam|viyarv|chemat"


SWEAT_COMPANION = (
    r"breath|brth|saans|साँस|aayasam|ayasam|shash|moochu|dham|vomit|ulti|उल्टी|vaanth"
    r"|vandhi|vndhi|bomi|giddy|chakkar|चक्कर|tirug|ghurch|dizz|weak|thakan|थकान"
    r"|neerasam|jaan nahi|durbol|sorvaa|tired|spinning"
)


FEVER = re.compile(
    r"fever|bukhar|jwar|jvar|\bjor\b|temperature|kaaichal|taap|malaria|chills|kaanp"
)


PATTERNS = {k: re.compile(v) for k, v in PATTERNS.items()}


NEG = re.compile(
    r"(?:\bnot have\b|\bno\b|\bdenies\b|\bwithout\b|\bno longer\b|history of|years ago|\bif\b|family history of)(?:\s+\w+){0,4}\s*$"
)


# Hindi and Telugu place the negation straight after the symptom ("सीने में दर्द नहीं है",
# "gunde noppi ledu"). Only an immediately following negation counts, so
# "dard kam nahi ho raha" (pain not easing) still reads as pain.
NEG_AFTER = re.compile(
    r"\s*[,.]?\s*(?:nahi\b|nahin\b|nhi\b|nai\b|नहीं|नही\b|ledu\b|లేదు|illa\b|ille\b)"
)


def present(pattern, text):
    return any(
        not NEG.search(text[: m.start()])
        and not re.match(
            r"\s+(?:years ago|in the past|absent|denied)\b", text[m.end() :]
        )
        and not NEG_AFTER.match(text[m.end() :])
        for m in re.finditer(pattern, text)
    )
