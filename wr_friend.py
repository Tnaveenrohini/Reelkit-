"""Small, on-site conversation layer for Wavi; no model or chat storage required."""
import re
import unicodedata


def _key(text):
    text = unicodedata.normalize("NFC", str(text or "")[:500]).casefold()
    words = "".join(c if unicodedata.category(c)[0] in "LNM" else " " for c in text).split()
    if len(words) > 1 and words[-1] in {"wavi", "వావి", "buddy", "akka", "అక్క"}:
        words.pop()
    if len(words) > 1 and words[0] in {"wavi", "వావి"}:
        words.pop(0)
    return " ".join(words)


# Exact matches keep casual replies from taking over actual tool and support requests.
_TURNS = {
    "meal": {
        "te": "నేను తినను కదా 😄 నువ్వు మాత్రం ఏమైనా తిన్నావా?",
        "tel": "Nenu tinanu kada 😄 Nuvvu maatram emaina tinnaava?",
        "en": "I don't eat, but I'm curious 😄 Did you have something?",
    },
    "ate": {
        "te": "బాగుంది! ఏం తిన్నావు? 😄",
        "tel": "Baagundi! Em tinnaavu? 😄",
        "en": "Nice! What did you have? 😄",
    },
    "idli": {
        "te": "ఇడ్లీకి చట్నీనా, సాంబారా? 😄",
        "tel": "Idliki chutney aa, sambar aa? 😄",
        "en": "Idli with chutney or sambar? 😄",
    },
    "both": {
        "te": "రెండూ ఉంటేనే ఇడ్లీ టిఫిన్ పూర్తి 😄",
        "tel": "Rendu untene idli tiffin complete 😄",
        "en": "Both? Now that's a proper idli breakfast 😄",
    },
    "how": {
        "te": "బాగున్నా 😊 నీ రోజు ఎలా ఉంది?",
        "tel": "Baagunna 😊 Nee roju ela undi?",
        "en": "I'm doing well 😊 How's your day going?",
    },
    "tired": {
        "te": "రోజు కాస్త భారంగా గడిచిందా? చెప్పాలనిపిస్తే వింటా.",
        "tel": "Roju kaasta bhaaranga gadichindaa? Cheppaalanipiste vintaa.",
        "en": "Sounds like a long day. Want to talk about it?",
    },
    "thanks": {
        "te": "పర్లేదు 😊",
        "tel": "Parledu 😊",
        "en": "Anytime 😊",
    },
    "joke": {
        "te": "ఫోన్‌కి సెలవు కావాలట. ఎందుకో తెలుసా? రోజంతా యాప్‌లను మోస్తోందట! 😄",
        "tel": "Phone ki selavu kaavalata. Enduko telusa? Rojantha app-lanni mosthondanta! 😄",
        "en": "My phone asked for a day off. Turns out it was tired of carrying all those apps. 😄",
    },
    "secret": {
        "te": "ఒక సరదా రహస్యం 🤫 ఆక్టోపస్‌కి మూడు గుండెలు ఉంటాయి!",
        "tel": "Oka sarada rahasyam 🤫 Octopus ki moodu gundelu untayi!",
        "en": "A little secret 🤫 An octopus has three hearts!",
    },
    "longday": {
        "te": "పని అయిపోయిందా? కాసేపు కూర్చో, నీళ్లు తాగు. ఇవాళ రోజు ఎలా గడిచింది?",
        "tel": "Pani aipoyindaa? Kaasepu koorcho, neellu thaagu. Ivvala roju ela gadichindi?",
        "en": "Done with work? Take a breath and get a glass of water. How did today go?",
    },
    "identity": {
        "te": "నా పేరు Wavi. నేను WaveRiseలోని చాట్ అసిస్టెంట్‌ని. మనం సరదాగా మాట్లాడుకోవచ్చు, సైట్ టూల్స్ వాడటంలోనూ సాయం చేస్తా.",
        "tel": "Naa peru Wavi. Nenu WaveRise chat assistant ni. Saradaaga maatlaadukovachu, site tools vaadatamlo kuda help chestaa.",
        "en": "I'm Wavi, WaveRise's chat assistant. We can chat a little, and I can help you use the site's tools.",
    },
}
_PHRASES = {
    "meal": ("తిన్నావా|తిన్నావా అక్క|టిఫిన్ చేశావా|భోజనం చేశావా",
             "tinnava|thinnava|tinnaava|thinnaava|tiffin chesava|food tinnava",
             "have you eaten|did you eat"),
    "how": ("ఎలా ఉన్నావు|ఎలా ఉన్నావ్|ఎలా ఉన్నావ్ వావి",
            "ela unnav|ela unnava|ela unnavu|ela unnaav|ela unnaavu",
            "how are you|how are you doing"),
    "tired": ("అలసిపోయాను|బాగా అలసిపోయాను|చాలా అలసిపోయాను",
              "alasipoyanu|baaga alasipoyanu|chala alasipoyanu|chaala alasipoyaanu",
              "i am tired|i m tired|i am exhausted"),
    "thanks": ("థాంక్స్|థాంక్యూ", "thanks andi|tq andi", "thanks|thank you|thx|tq"),
    "joke": ("ఒక జోక్ చెప్పు|జోక్ చెప్పు", "oka joke cheppu|joke cheppu", "tell me a joke"),
    "secret": ("ఒక రహస్యం చెప్పు|ఒక సీక్రెట్ చెప్పు", "oka secret cheppu|oka rahasyam cheppu", "tell me a secret"),
    "longday": ("డ్యూటీ అయిపోయింది|పని అయిపోయింది", "duty aipoyindi|duty ayyindi|duty ayyindhi|pani aipoyindi", "i finished work|just got home from work"),
    "identity": ("నీ పేరు ఏంటి|నీ పేరేంటి|నువ్వు ఎవరు|నువ్వు మనిషివా",
                 "nee peru enti|nee peru emiti|nuvvu evaru|nuvvu manishiva",
                 "who are you|what is your name|are you human|are you a bot"),
}
_LANGS = ("te", "tel", "en")
_LOOKUP = {text: (intent, style)
           for intent, values in _PHRASES.items()
           for style, choices in zip(_LANGS, values)
           for text in choices.split("|")}
_FOLLOWUPS = {
    "meal": ("ate", {"yes", "i ate", "i did", "chesa", "chesaanu", "chesanu", "tinna", "tinnanu",
                     "చేశా", "చేశాను", "తిన్నా", "తిన్నాను", "అవును"}),
    "ate": ("idli", {"idli", "idly", "idly tinnanu", "idli tinna", "ఇడ్లీ", "ఇడ్లి", "ఇడ్లీ తిన్నా"}),
    "idli": ("both", {"rendu", "renduu", "both", "both of them", "రెండు", "రెండూ"}),
}


def reply(query, history=None, lang="en"):
    key = _key(query)
    if key in _LOOKUP:
        intent, style = _LOOKUP[key]
        if style == "en" and lang == "te" and intent == "thanks":
            style = "te"
        return _TURNS[intent][style]
    # Only the preceding reply determines the local follow-up. It is supplied in
    # the current request by the chat UI, which does not grant any permissions.
    last = next((m for m in reversed((history or [])[-6:]) if isinstance(m, dict) and m.get("t")), {})
    if last.get("me"):
        return None
    for prior, (intent, replies) in _FOLLOWUPS.items():
        if key not in replies:
            continue
        for style, response in _TURNS[prior].items():
            if last.get("t") == response:
                if re.search("[ఀ-౿]", query):
                    style = "te"
                return _TURNS[intent][style]
    return None
