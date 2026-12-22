"""Wavi Mini v1: a small supervised character-ngram intent model.

Trained on authored examples, never on visitor messages. It predicts a narrow
WaveRise workflow, then returns a reviewed answer; this is not a general LLM.
No model/API downloads, credentials, GPU, network or visitor data storage.
"""
from collections import Counter
from math import log, sqrt
import re
import unicodedata

VERSION = "wavi-mini-1"
# Each language is a separate prototype within a class, so a Telugu query
# does not have to compete with an average of unrelated scripts.
TRAIN = {
    "photo": {
        "en": ["compress photo to 50 kb", "resize image for exam application", "reduce picture file size", "make passport jpg smaller", "photo mb to kb converter", "shrink image to under 20 kb"],
        "tel": ["photo size ela taggali", "photo ni 50 kb ki marchali", "exam form kosam photo size tagginchu", "image mb nunchi kb ki cheyyali", "photo chinnaga cheyali", "jpg size 20 kb kavali"],
        "te": ["ఫోటో సైజు తగ్గించాలి", "ఫోటోను 50 కేబీకి మార్చాలి", "పరీక్ష దరఖాస్తు కోసం ఫోటో", "చిత్రం పరిమాణం తగ్గించాలి", "ఫోటో 20 కేబీ", "ఫోటో చిన్నగా చేయాలి"],
    },
    "split": {
        "en": ["split long whatsapp status video", "cut video into 30 second parts", "divide long clip into status segments", "post long video as whatsapp status", "make multiple 60 second clips for status", "split status video into pieces"],
        "tel": ["whatsapp status video ni parts ga cheyyali", "long video status lo pettali", "30 seconds clips ga split cheyyi", "status kosam video mukkalu cheyali", "whatsapp lo long video ela pettali", "status splitter kavali"],
        "te": ["వాట్సాప్ స్టేటస్ వీడియో భాగాలుగా చేయాలి", "పెద్ద వీడియోను స్టేటస్ గా పెట్టాలి", "30 సెకన్ల వీడియో ముక్కలు", "స్టేటస్ కోసం వీడియో విభజించాలి", "వాట్సాప్ వీడియో కట్ భాగాలు", "స్టేటస్ స్ప్లిటర్ కావాలి"],
    },
    "audio": {
        "en": ["extract audio from video", "convert mp4 to mp3", "save only sound from a clip", "video to mp3 converter", "turn movie file into audio", "get audio track from video"],
        "tel": ["video nunchi audio teeyali", "mp4 ni mp3 ga marchali", "video lo sound matrame kavali", "video nunchi paata extract cheyyi", "video to mp3 ela cheyali", "video audio file ga save cheyyali"],
        "te": ["వీడియో నుంచి ఆడియో తీయాలి", "వీడియోను ఎంపీ3గా మార్చాలి", "వీడియోలో శబ్దం మాత్రమే కావాలి", "వీడియో నుంచి పాట తీసుకోవాలి", "ఆడియో ఫైల్ సేవ్ చేయాలి", "వీడియో ఎంపీ3 కన్వర్టర్"],
    },
    "ringtone": {
        "en": ["make a ringtone from a reel", "create a phone ringtone from video", "turn my clip into ringtone", "trim audio for ringtone", "reel to ringtone converter", "make custom mobile ringtone"],
        "tel": ["reel nunchi ringtone kavali", "phone ringtone ela cheyyali", "video ni ringtone ga marchali", "ringtone kosam audio cut cheyyali", "naa paata ringtone cheyali", "custom mobile ringtone kavali"],
        "te": ["రీల్ నుంచి రింగ్‌టోన్ కావాలి", "ఫోన్ రింగ్‌టోన్ ఎలా చేయాలి", "వీడియోను రింగ్‌టోన్ గా మార్చాలి", "పాట నుంచి రింగ్‌టోన్", "రింగ్‌టోన్ కోసం ఆడియో కట్", "మొబైల్ రింగ్‌టోన్ తయారు చేయాలి"],
    },
    "motion": {
        "en": ["animate text on video", "make a moving title for my reel", "keyframe text animation", "edit motion graphics on phone", "motion studio title animation", "add animated titles to vertical video"],
        "tel": ["video lo text animation cheyyali", "reels title move avvali", "keyframe animation ela cheyyali", "phone lo motion graphics edit cheyali", "motion studio lo title pettali", "video lo moving text kavali"],
        "te": ["వీడియోలో టెక్స్ట్ యానిమేషన్ చేయాలి", "రీల్ టైటిల్ కదలాలి", "కీఫ్రేమ్ యానిమేషన్", "ఫోన్ లో మోషన్ గ్రాఫిక్స్", "మోషన్ స్టూడియో టైటిల్", "వీడియోలో కదిలే అక్షరాలు కావాలి"],
    },
    "safezone": {
        "en": ["reel caption safe zone", "check if captions overlap reel buttons", "keep text away from instagram controls", "reels text placement guide", "check caption position on vertical video", "avoid text being covered in reels"],
        "tel": ["reels caption safe zone chudu", "reel text buttons kinda padakunda", "instagram controls text cover cheyakudadhu", "reels lo caption position check cheyyi", "video lo caption ekkada pettali", "reel text placement guide kavali"],
        "te": ["రీల్ క్యాప్షన్ సేఫ్ జోన్", "రీల్ టెక్స్ట్ బటన్ల కింద పడకూడదు", "క్యాప్షన్ స్థానం చెక్ చేయాలి", "రీల్స్ లో అక్షరాలు కనిపించాలి", "వీడియో క్యాప్షన్ ఎక్కడ పెట్టాలి", "రీల్ టెక్స్ట్ స్థానం చూడాలి"],
    },
    "music": {
        "en": ["generate original ai song", "make beats with music studio", "create ai music from lyrics", "compose my own music online", "music studio beat maker", "generate singing voice for lyrics"],
        "tel": ["ai paata generate cheyyali", "lyrics ki ai song create cheyyi", "music studio lo beats cheyyali", "naa paataki music compose cheyyali", "ai voice tho paata padali", "original song generate kavali"],
        "te": ["ఏఐ పాట తయారు చేయాలి", "సాహిత్యానికి సంగీతం సృష్టించాలి", "మ్యూజిక్ స్టూడియోలో బీట్స్ చేయాలి", "నా పాటకు సంగీతం కంపోజ్", "ఏఐ గొంతుతో పాట పాడాలి", "కొత్త పాట జనరేట్ చేయాలి"],
    },
    "other": {
        "en": ["download failed not working", "reset password sign in", "is my data safe", "youtube video download", "how much does it cost", "what is today's weather", "tell me a joke", "contact support", "private instagram account", "how to hack a phone", "video editor crashed", "make a pdf"],
        "tel": ["download avvatledu error vastundi", "password marchipoya login", "data safe aa", "youtube video download cheyali", "free aa charge entha", "eeroju weather enti", "joke cheppu", "contact number kavali", "private account video", "app crash ayyindi", "pdf ela cheyyali"],
        "te": ["డౌన్లోడ్ పని చేయడం లేదు", "పాస్వర్డ్ మర్చిపోయాను", "నా సమాచారం సురక్షితమా", "యూట్యూబ్ వీడియో డౌన్లోడ్", "ధర ఎంత", "ఈరోజు వాతావరణం", "జోక్ చెప్పు", "సంప్రదించాలి", "ప్రైవేట్ అకౌంట్", "యాప్ క్రాష్ అయింది", "పీడీఎఫ్ తయారు చేయాలి"],
    },
}
# Fixed answers with only public WaveRise routes. No visitor text interpolation.
ANSWERS = {
    "photo": ("reduce", "/photo-mb-to-kb", "Photo MB to KB",
              "Choose your photo, set the target KB and required dimensions, then download. Check the application form's exact limits. Processing happens on your device.",
              "Photo select chesi target KB, dimensions set cheyyandi. Download chesi exam form requirements tho check cheyyandi andi. Photo mee device lone process avuthundi.",
              "ఫోటో ఎంచుకుని కావలసిన కేబీ, కొలతలు సెట్ చేయండి. డౌన్లోడ్ చేసి దరఖాస్తు నియమాలతో సరిచూడండి. ఫోటో మీ పరికరంలోనే ప్రాసెస్ అవుతుంది."),
    "split": ("status", "/whatsapp-status-splitter", "WhatsApp Status Splitter",
              "Choose your own or authorised video, select 15, 30 or 60 seconds and split it. Check the current WhatsApp Status limit before posting.",
              "Mee own leda permission unna video select chesi 15, 30 leda 60 seconds parts ga split cheyyandi. Post mundu WhatsApp status limit check cheyyandi.",
              "మీ సొంత లేదా అనుమతి ఉన్న వీడియోను ఎంచుకుని 15, 30 లేదా 60 సెకన్ల భాగాలుగా చేయండి. పోస్ట్ చేసే ముందు వాట్సాప్ స్టేటస్ పరిమితిని చూడండి."),
    "audio": ("mp3", "/video-to-mp3", "Video to MP3",
              "Select a supported video you own or have permission to use, then follow the tool to convert the audio to MP3.",
              "Mee own leda permission unna supported video select cheyyandi. Tool lo audio ni MP3 ga convert cheyyandi.",
              "మీ సొంత లేదా అనుమతి ఉన్న వీడియోను ఎంచుకుని ఆడియోను ఎంపీ3గా మార్చండి."),
    "ringtone": ("ringtone", "/reel-to-ringtone", "Reel to Ringtone",
                 "Choose your own or authorised media, select the segment you want and export the ringtone.",
                 "Mee own leda permission unna media select chesi, nachina part cut chesi ringtone export cheyyandi.",
                 "మీ సొంత లేదా అనుమతి ఉన్న మీడియాను ఎంచుకుని కావలసిన భాగాన్ని కట్ చేసి రింగ్‌టోన్ ఎగుమతి చేయండి."),
    "motion": (None, "/motion-studio", "Motion Studio",
                "Try Motion Studio for a vertical title animation. Add your media and text, adjust keyframes, preview and export.",
                "Motion Studio lo mee media, text add cheyyandi. Keyframes set chesi preview chudandi, tarvata export try cheyyandi.",
                "మోషన్ స్టూడియోలో మీడియా, టెక్స్ట్ జోడించండి. కీఫ్రేమ్‌లు సెట్ చేసి ప్రివ్యూ చూసి ఎగుమతి చేయండి."),
    "safezone": (None, "/reel-safe-zone", "Reel Safe Zone",
                  "Use the guide to check whether your Reel caption crosses the safe area. Move text inside the dashed guide before exporting.",
                  "Reel Safe Zone lo caption position check cheyyandi. Text dashed guide lopala undela move cheyyandi.",
                  "రీల్ సేఫ్ జోన్‌లో క్యాప్షన్ స్థానాన్ని చూడండి. అక్షరాలు చుక్కల గీత లోపల ఉండేలా జరపండి."),
    "music": (None, "/music-studio", "Music Studio",
               "The browser beat maker is available for creating instrumental beats. AI full-song and vocal generation are not guaranteed available; check the studio for current status.",
               "Browser beat maker tho instrumental beats create cheyyochu. Full AI song, singing voice generation availability Music Studio lo check cheyyandi.",
               "బ్రౌజర్ బీట్ మేకర్‌లో వాయిద్య బీట్స్ చేయవచ్చు. పూర్తి ఏఐ పాట, గాత్రం అందుబాటులో ఉందో మ్యూజిక్ స్టూడియోలో చూడండి."),
}

def _features(text):
    text = unicodedata.normalize("NFC", str(text or "")[:500]).casefold()
    words = "".join(c if unicodedata.category(c)[0] in "LNM" else " " for c in text).split()
    words = [re.sub(r"\d+", "#", w) for w in words]
    f = Counter("w:" + w for w in words)
    for w in words:
        padded = "^" + w + "$"
        for n in (3, 4):
            f.update("c:" + padded[i:i+n] for i in range(len(padded)-n+1))
    return f

def _unit(vec):
    length = sqrt(sum(x*x for x in vec.values())) or 1.0
    return {k: v/length for k, v in vec.items()}

def _train():
    docs = [(label, style, _features(s)) for label, styles in TRAIN.items()
            for style, items in styles.items() for s in items]
    df = Counter(k for _, _, f in docs for k in f)
    idf = {k: log(1 + len(docs)/(1+v)) for k, v in df.items()}
    groups = {}
    for label, style, f in docs:
        vec = _unit({k: (1+log(v))*idf[k] for k, v in f.items()})
        groups.setdefault((label, style), Counter()).update(vec)
    return idf, {key: _unit(v) for key, v in groups.items()}

IDF, WEIGHTS = _train()
TRAINING_EXAMPLES = sum(len(items) for styles in TRAIN.values() for items in styles.values())

def classify(text):
    features = _features(text)
    if not features:
        return None, 0.0, 0.0
    # Unknown features contribute to the vector length (out-of-domain penalty).
    vec = _unit({k: (1+log(v))*IDF.get(k, 2.5) for k,v in features.items()})
    scores = {}
    for (label, _), weights in WEIGHTS.items():
        score = sum(v*weights.get(k, 0) for k,v in vec.items())
        scores[label] = max(scores.get(label, 0), score)
    ranked = sorted(scores.items(), key=lambda row: (-row[1], row[0]))
    label, score = ranked[0]
    margin = score - ranked[1][1]
    return label, score, margin

# Leave failure, security, account, copyright and sensitive requests to the
# existing support paths; the narrow model must not diagnose or make promises.
BLOCK = re.compile(r"\b(?:password|otp|private|hack|refund|payment|security|privacy|error|crash|failed|not working|not opening|does not work|avvatledu|avvatam ledhu|avvadam ledu|youtube|copyright|delete|admin|login|sign in|free|cost|not safe|scam|virus|illegal|stolen|contact|support|complaint|money|charge|medical|suicide|kill)\b|పాస్వర్డ్|ప్రైవేట్|పని చేయడం లేదు|క్రాష్|యూట్యూబ్|డబ్బు|లోపం", re.I)

def reply(q, style):
    # The existing language detector misses short mixed-English requests
    # such as "video lo title create cheyyi". Keep the other scripts intact.
    if style == "en" and isinstance(q, str) and re.search(
        r"\b(?:cheyyi|cheyi|cheyali|cheyyali|cheyyandi|kav[aā]li|kaavali|pettali|tagginchu|taggali|marchali|teeyali)\b", q, re.I
    ):
        style = "tel"
    if style not in ("en", "te", "tel") or not isinstance(q, str) or len(q) > 500 or BLOCK.search(q):
        return None
    if len(q.split()) < 3 or re.search(r"https?://|\S+@\S+|\b\d{10,}\b", q):
        return None
    label, score, margin = classify(q)
    if label not in ANSWERS or score < .32 or margin < .09:
        return None
    key, path, title, en, tel, te = ANSWERS[label]
    return f"[{title}]({path})\n\n" + {"en": en, "tel": tel, "te": te}[style], [key] if key else []
