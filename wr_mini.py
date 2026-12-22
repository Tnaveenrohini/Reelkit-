"""Wavi Mini v2: a small supervised character-ngram intent model.

Trained on authored examples, never on visitor messages. It predicts a narrow
WaveRise workflow, then returns a reviewed answer; this is not a general LLM.
No model/API downloads, credentials, GPU, network or visitor data storage.
"""
from collections import Counter
from math import log, sqrt
import re
import unicodedata

VERSION = "wavi-mini-2"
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

# More native-script and transliterated examples for Hindi and Tamil.
MORE_TRAIN = {
    "photo": {
        "hi": ["फोटो का साइज कम करना है", "फॉर्म के लिए फोटो 50 केबी", "तस्वीर का आकार घटाना", "फोटो एमबी से केबी करें", "परीक्षा के लिए छोटी फोटो"],
        "hil": ["photo ka size kam karna hai", "exam form ke liye photo 50 kb", "image chhoti kaise kare", "photo mb se kb karo", "jpg ka size ghatao"],
        "ta": ["படத்தின் அளவைக் குறைக்க வேண்டும்", "தேர்வு படிவத்திற்கு 50 கேபி புகைப்படம்", "புகைப்பட அளவை சிறிதாக்கு", "படம் எம்பி முதல் கேபி வரை மாற்று", "புகைப்படத்தை சுருக்க வேண்டும்"],
        "tal": ["photo size kuraikanum", "exam form ku photo 50 kb venum", "image size chinnatha pannanum", "photo mb la irundhu kb ku maathanum", "jpg size korai eppadi"],
    },
    "split": {
        "hi": ["व्हाट्सऐप स्टेटस वीडियो के भाग बनाएं", "लंबी वीडियो स्टेटस के लिए काटना", "30 सेकंड में वीडियो बांटना", "स्टेटस के लिए वीडियो टुकड़े", "लंबा व्हाट्सऐप स्टेटस लगाना"],
        "hil": ["whatsapp status video ke parts banao", "lambi video status pe lagani hai", "video ko 30 second mein baanto", "status ke liye clip ke tukde karo", "whatsapp status splitter chahiye"],
        "ta": ["வாட்ஸ்அப் ஸ்டேட்டஸ் வீடியோவை பிரிக்க", "நீண்ட வீடியோவை ஸ்டேட்டஸாக போட", "30 வினாடி வீடியோ துண்டுகள்", "ஸ்டேட்டஸுக்கு வீடியோ பகுதிகள்", "வாட்ஸ்அப் வீடியோவை பல பகுதிகளாகப் பிரி"],
        "tal": ["whatsapp status video parts ah pirikanum", "long video status la podanum", "30 seconds clips ah split pannanum", "status ku video pieces venum", "whatsapp status splitter venum"],
    },
    "audio": {
        "hi": ["वीडियो से ऑडियो निकालना", "वीडियो एमपी3 में बदलें", "केवल वीडियो की आवाज चाहिए", "वीडियो से गाना निकालें", "ऑडियो फाइल में वीडियो बदलना"],
        "hil": ["video se audio nikalna hai", "mp4 ko mp3 mein badlo", "video ki sirf awaaz chahiye", "video se gana extract karo", "video ko audio file banana hai"],
        "ta": ["வீடியோவிலிருந்து ஆடியோ எடுக்க", "வீடியோவை எம்பி3 ஆக மாற்று", "வீடியோவின் ஒலி மட்டும் வேண்டும்", "வீடியோவிலிருந்து பாடல் எடுக்க", "வீடியோவை ஆடியோ கோப்பாக மாற்று"],
        "tal": ["video la irundhu audio edukkanum", "mp4 ah mp3 ku maathanum", "video sound mattum venum", "video la irundhu paatu edukkanum", "video va audio file ah maathu"],
    },
    "ringtone": {
        "hi": ["रील से रिंगटोन बनाएं", "फोन के लिए रिंगटोन बनाना", "वीडियो को रिंगटोन में बदलें", "गाने को रिंगटोन के लिए काटना", "अपनी मोबाइल रिंगटोन बनाएं"],
        "hil": ["reel se ringtone banana hai", "phone ki ringtone kaise banaye", "video ko ringtone mein badlo", "ringtone ke liye gana kaato", "apni mobile ringtone banao"],
        "ta": ["ரீலில் இருந்து ரிங்டோன் உருவாக்கு", "போனுக்கு ரிங்டோன் செய்ய வேண்டும்", "வீடியோவை ரிங்டோனாக மாற்று", "பாடலை ரிங்டோனுக்கு வெட்ட", "சொந்த மொபைல் ரிங்டோன் உருவாக்கு"],
        "tal": ["reel la irundhu ringtone seiyanum", "phone ku ringtone eppadi panna", "video va ringtone ah maathanum", "paatu cut panni ringtone venum", "sontha mobile ringtone pannanum"],
    },
    "motion": {
        "hi": ["वीडियो में टेक्स्ट एनिमेशन लगाएं", "रील का टाइटल हिलना चाहिए", "कीफ्रेम से टेक्स्ट एनिमेशन", "फोन पर मोशन ग्राफिक्स बनाएं", "मोशन स्टूडियो में टाइटल डालें"],
        "hil": ["video mein text animation lagao", "reel ka title move karna hai", "keyframe animation kaise kare", "phone par motion graphics edit karo", "motion studio mein title lagana hai"],
        "ta": ["வீடியோவில் உரை அனிமேஷன் செய்ய", "ரீல் தலைப்பு நகர வேண்டும்", "கீஃப்ரேம் அனிமேஷன்", "போனில் மோஷன் கிராபிக்ஸ் உருவாக்கு", "மோஷன் ஸ்டுடியோவில் தலைப்பு சேர்க்க"],
        "tal": ["video la text animation pannanum", "reel title move aaganum", "keyframe animation eppadi", "phone la motion graphics edit pannu", "motion studio la title podanum"],
    },
    "safezone": {
        "hi": ["रील कैप्शन सेफ जोन देखना", "रील के बटन टेक्स्ट ढक रहे हैं", "इंस्टाग्राम कंट्रोल से कैप्शन दूर रखें", "कैप्शन की जगह जांचें", "रील टेक्स्ट कहां रखें"],
        "hil": ["reel caption safe zone dekho", "reel ke buttons text ko dhak na de", "instagram controls se text door rakho", "caption position check karo", "reel text kahan rakhe"],
        "ta": ["ரீல் கேப்ஷன் பாதுகாப்பு பகுதி", "ரீல் பொத்தான்கள் உரையை மறைக்காமல்", "வீடியோ கேப்ஷன் இடத்தை சரிபார்", "இன்ஸ்டாகிராம் கட்டுப்பாடுகளுக்கு கீழ் உரை வேண்டாம்", "ரீல் உரையை எங்கே வைப்பது"],
        "tal": ["reel caption safe zone paaru", "reel buttons text mela vara koodathu", "caption position check pannu", "instagram controls text marakka koodathu", "reel text enga vaikanum"],
    },
    "music": {
        "hi": ["एआई से नया गाना बनाएं", "गीत के बोल से संगीत बनाना", "म्यूजिक स्टूडियो में बीट बनाएं", "अपना संगीत कंपोज करना", "एआई आवाज से गाना बनाएं"],
        "hil": ["ai se naya gana banana hai", "lyrics se ai song banao", "music studio mein beats banao", "apna music compose karna hai", "ai awaaz mein gana chahiye"],
        "ta": ["ஏஐ மூலம் புதிய பாடல் உருவாக்கு", "பாடல் வரிகளுக்கு இசை உருவாக்கு", "மியூசிக் ஸ்டுடியோவில் பீட்ஸ் செய்ய", "சொந்த இசையை கம்போஸ் செய்ய", "ஏஐ குரலில் பாடல் உருவாக்கு"],
        "tal": ["ai la puthu paatu create pannanum", "lyrics ku ai song pannu", "music studio la beats seiyanum", "sontha music compose pannanum", "ai voice la paatu venum"],
    },
    "other": {
        "en": ["make passport photo for visa", "write a caption for my post", "translate a song lyric", "video file download fails", "what is an instagram reel", "how much is this service", "show me a good song", "my phone is broken", "download a private video", "can I read song lyrics", "my photo looks blurry", "merge several pdf documents"],
        "tel": ["photo clear ga ledhu", "paata meaning cheppu", "instagram video download kavali", "caption translate cheyyi", "naa phone problem undi", "passport photo kavali", "pdf merge cheyyali"],
        "te": ["పాట అర్థం చెప్పు", "పాస్‌పోర్ట్ ఫోటో కావాలి", "ఫోటో స్పష్టంగా లేదు", "క్యాప్షన్ అనువదించాలి", "వీడియో డౌన్లోడ్ కావాలి"],
        "hi": ["पासवर्ड भूल गया", "वीडियो डाउनलोड नहीं हो रहा", "निजी खाता", "पैसे कितने लगते हैं", "आज का मौसम", "मेरा फोन खराब है", "गाने का मतलब बताओ", "पीडीएफ जोड़ना", "कैप्शन लिखना", "शिकायत करना"],
        "hil": ["password bhool gaya", "download nahi ho raha", "private account video", "kitne paise lagenge", "aaj mausam kaisa hai", "phone kharab hai", "gane ka matlab batao", "pdf jodna hai", "caption likhna hai", "shikayat karni hai"],
        "ta": ["கடவுச்சொல் மறந்துவிட்டேன்", "வீடியோ பதிவிறக்கம் ஆகவில்லை", "தனிப்பட்ட கணக்கு", "எவ்வளவு பணம்", "இன்றைய வானிலை", "போன் வேலை செய்யவில்லை", "பாடலின் பொருள் சொல்லுங்கள்", "பிடிஎப் இணைக்க", "கேப்ஷன் எழுத", "புகார் செய்ய வேண்டும்"],
        "tal": ["password maranthuten", "download aagala", "private account video", "evlo kaasu", "innaiku weather enna", "phone velai seyyala", "paatu meaning sollu", "pdf onna serkanum", "caption ezhuthanum", "complaint pannanum"],
    },
}
for _label, _styles in MORE_TRAIN.items():
    for _style, _examples in _styles.items():
        TRAIN[_label].setdefault(_style, []).extend(_examples)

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


MORE_ANSWERS = {
    "photo": (
        "फ़ोटो चुनें, आवश्यक KB और माप सेट करें, फिर डाउनलोड करें। आवेदन की सटीक सीमा जाँचें। फ़ोटो आपके डिवाइस पर ही प्रोसेस होती है।",
        "Photo chun kar target KB aur dimensions set kijiye, phir download kijiye. Form ki exact limit check karein. Photo aapke device par hi process hoti hai.",
        "புகைப்படத்தைத் தேர்ந்தெடுத்து தேவையான KB, அளவுகளை அமைத்து பதிவிறக்குங்கள். விண்ணப்பத்தின் விதிகளைச் சரிபார்க்கவும். செயலாக்கம் உங்கள் சாதனத்திலேயே நடக்கும்.",
        "Photo select panni target KB, dimensions set pannunga. Download panni form limit check pannunga. Photo unga device-la irundhe process aagum."),
    "split": (
        "अपना या अनुमति वाला वीडियो चुनें, 15, 30 या 60 सेकंड के भाग बनाएं। पोस्ट करने से पहले WhatsApp स्टेटस की मौजूदा सीमा देखें।",
        "Apni ya permission wali video chun kar 15, 30 ya 60 second ke parts banaiye. Post se pehle WhatsApp status ki limit check karein.",
        "உங்கள் சொந்த அல்லது அனுமதி பெற்ற வீடியோவைத் தேர்ந்தெடுத்து 15, 30 அல்லது 60 வினாடி பகுதிகளாகப் பிரிக்கவும். பதிவிடும் முன் WhatsApp வரம்பைப் பாருங்கள்.",
        "Unga own illa permission ulla video select panni 15, 30, 60 seconds parts ah split pannunga. Post panna munnaadi WhatsApp limit check pannunga."),
    "audio": (
        "अपना या अनुमति वाला समर्थित वीडियो चुनें और टूल से उसका ऑडियो MP3 में बदलें।",
        "Apna ya permission wala supported video chun kar tool mein audio ko MP3 mein badliye.",
        "உங்கள் சொந்த அல்லது அனுமதி பெற்ற ஆதரிக்கப்படும் வீடியோவைத் தேர்ந்தெடுத்து அதன் ஆடியோவை MP3 ஆக மாற்றுங்கள்.",
        "Unga own illa permission ulla supported video select panni audio-va MP3 ah maathunga."),
    "ringtone": (
        "अपना या अनुमति वाला मीडिया चुनें, मनपसंद भाग काटें और रिंगटोन एक्सपोर्ट करें।",
        "Apna ya permission wala media chun kar pasand ka part kaatiye aur ringtone export kijiye.",
        "உங்கள் சொந்த அல்லது அனுமதி பெற்ற மீடியாவைத் தேர்வு செய்து விரும்பிய பகுதியை வெட்டி ரிங்டோனை எக்ஸ்போர்ட் செய்யுங்கள்.",
        "Unga own illa permission ulla media select panni pidicha part cut panni ringtone export pannunga."),
    "motion": (
        "Motion Studio में मीडिया और टेक्स्ट जोड़ें। कीफ्रेम सेट करें, प्रीव्यू देखें और एक्सपोर्ट करें।",
        "Motion Studio mein media aur text add kijiye. Keyframes set karke preview dekhiye aur export try kijiye.",
        "Motion Studio-வில் மீடியா மற்றும் உரையைச் சேர்த்து கீஃப்ரேம்களை அமைக்கவும். முன்னோட்டம் பார்த்து எக்ஸ்போர்ட் செய்யவும்.",
        "Motion Studio la media, text add panni keyframes set pannunga. Preview paarthu export try pannunga."),
    "safezone": (
        "रील कैप्शन की स्थिति जाँचें। एक्सपोर्ट करने से पहले टेक्स्ट को डैश वाली गाइड के अंदर रखें।",
        "Reel caption ki position check kijiye. Export se pehle text ko dashed guide ke andar rakhiye.",
        "ரீல் கேப்ஷனின் இடத்தைச் சரிபாருங்கள். எக்ஸ்போர்ட் செய்யும் முன் உரையை புள்ளிக் கோட்டுக்குள் வையுங்கள்.",
        "Reel caption position check pannunga. Export panna munnaadi text dashed guide kulla vainga."),
    "music": (
        "ब्राउज़र बीट मेकर से इंस्ट्रूमेंटल बीट बना सकते हैं। पूरे AI गाने और आवाज की उपलब्धता Music Studio में जाँचें।",
        "Browser beat maker se instrumental beats bana sakte hain. Full AI song aur singing voice ki availability Music Studio mein check karein.",
        "பிரௌசர் பீட் மேக்கரில் இசைக்கருவி பீட்களை உருவாக்கலாம். முழு AI பாடல் மற்றும் குரல் கிடைக்கிறதா என்று Music Studio-வில் பார்க்கவும்.",
        "Browser beat maker la instrumental beats pannalaam. Full AI song, singing voice available ah nu Music Studio la paarunga."),
}
STYLE_ANSWERS = {style: idx for idx, style in enumerate(("en", "tel", "te", "hi", "hil", "ta", "tal"), 3)}
for _label, _answers in MORE_ANSWERS.items():
    ANSWERS[_label] += _answers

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

def _rank(text):
    features = _features(text)
    if not features:
        return [], 0.0
    # Unknown features contribute to the vector length (out-of-domain penalty).
    vec = _unit({k: (1+log(v))*IDF.get(k, 2.5) for k,v in features.items()})
    scores = {}
    for (label, _), weights in WEIGHTS.items():
        score = sum(v*weights.get(k, 0) for k,v in vec.items())
        scores[label] = max(scores.get(label, 0), score)
    ranked = sorted(scores.items(), key=lambda row: (-row[1], row[0]))
    coverage = sum(1 for k in features if k in IDF) / len(features)
    return ranked, coverage

def classify(text):
    ranked, _ = _rank(text)
    if not ranked:
        return None, 0.0, 0.0
    label, score = ranked[0]
    return label, score, score - ranked[1][1]

# Leave failure, security, account, copyright and sensitive requests to the
# existing support paths; the narrow model must not diagnose or make promises.
BLOCK = re.compile(r"\b(?:password|otp|private|hack|refund|payment|security|privacy|error|crash|failed|not working|not opening|does not work|avvatledu|avvatam ledhu|avvadam ledu|youtube|copyright|delete|admin|login|sign in|free|cost|not safe|scam|virus|illegal|stolen|contact|support|complaint|money|charge|medical|suicide|kill|hack|nahi ho raha|nahi chal raha|bhool gaya|paise|shikayat|aagala|maranthuten|velai seyyala|kaasu|complaint)\b|పాస్వర్డ్|ప్రైవేట్|పని చేయడం లేదు|క్రాష్|యూట్యూబ్|డబ్బు|లోపం|पासवर्ड|भूल गया|निजी|नहीं हो रहा|शिकायत|पैसे|கடவுச்சொல்|மறந்துவிட்டேன்|தனிப்பட்ட|வேலை செய்யவில்லை|புகார்|பணம்", re.I)

def reply(q, style):
    if not isinstance(q, str) or len(q) > 500 or BLOCK.search(q):
        return None
    if len(q.split()) < 3 or re.search(r"https?://|\S+@\S+|\b\d{10,}\b", q):
        return None
    # Explicit native script wins; otherwise preserve the legacy detector.
    if re.search(r"[ఀ-౿]", q):
        style = "te"
    elif re.search(r"[ऀ-ॿ]", q):
        style = "hi"
    elif re.search(r"[஀-௿]", q):
        style = "ta"
    elif style in ("en", "te", "hi", "ta"):
        # Short code-mixed phrases sometimes evade the older language detector.
        for candidate, marker in (
            ("tel", r"\b(?:cheyyi|cheyi|cheyali|cheyyali|cheyyandi|kav[aā]li|kaavali|pettali|tagginchu|taggali|marchali|teeyali)\b"),
            ("hil", r"\b(?:kijiye|kaise|chahiye|banaiye|banao|badlo|rakho|kaato|ghatao|nikalna|banani|lagana|karna|karni|mein|baantna|nikalna|badalna)\b"),
            ("tal", r"\b(?:pannanum|pannunga|pannu|maathanum|maathu|venum|podanum|seiyanum|edukkanum|vaikanum|kuraikanum)\b"),
        ):
            if re.search(marker, q, re.I):
                style = candidate
                break
    if style not in STYLE_ANSWERS:
        return None
    ranked, coverage = _rank(q)
    if not ranked:
        return None
    label, score = ranked[0]
    runner, runner_score = ranked[1]
    if label not in ANSWERS or score < .32 or coverage < .40:
        return None
    # A mixed request should not silently choose one unrelated workflow.
    if score - runner_score < .09:
        if runner in ANSWERS and runner_score >= .32:
            first, second = ANSWERS[label][2], ANSWERS[runner][2]
            clarify = {
                "en": f"Which tool do you need first: {first} or {second}?",
                "tel": f"Mundu ye tool kavali: {first} leda {second}?",
                "te": f"ముందుగా ఏ టూల్ కావాలి: {first} లేదా {second}?",
                "hi": f"पहले कौन सा टूल चाहिए: {first} या {second}?",
                "hil": f"Pehle kaunsa tool chahiye: {first} ya {second}?",
                "ta": f"முதலில் எந்த கருவி வேண்டும்: {first} அல்லது {second}?",
                "tal": f"Mudhalil endha tool venum: {first} illa {second}?",
            }
            return clarify[style], []
        return None
    key, path, title = ANSWERS[label][:3]
    return f"[{title}]({path})\n\n" + ANSWERS[label][STYLE_ANSWERS[style]], [key] if key else []
