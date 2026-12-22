"""Holdout examples are authored independently of the training corpus."""
import unittest
from unittest.mock import patch

import wr_mini as mini

HOLDOUT = [
    ("exam application image below 100 KB", "en", "photo"),
    ("100 kb lo photo kavali", "tel", "photo"),
    ("ఫోటో పరిమాణం తగ్గించాలి", "te", "photo"),
    ("divide whatsapp status into short video segments", "en", "split"),
    ("whatsapp status lo 2 minute video pettali", "tel", "split"),
    ("వాట్సాప్ స్టేటస్ కోసం వీడియో భాగాలు కావాలి", "te", "split"),
    ("extract only the soundtrack from a video", "en", "audio"),
    ("mp4 audio ga convert cheyyi", "tel", "audio"),
    ("వీడియో నుంచి ఆడియో మాత్రమే తీసుకోవాలి", "te", "audio"),
    ("ringtone from my favourite reel", "en", "ringtone"),
    ("naa reel ni ringtone cheyali", "tel", "ringtone"),
    ("పాటను ఫోన్ రింగ్‌టోన్ గా చేయాలి", "te", "ringtone"),
    ("make my reel title move", "en", "motion"),
    ("video lo moving title create cheyyi", "tel", "motion"),
    ("వీడియోలో కదిలే టైటిల్ చేయాలి", "te", "motion"),
    ("caption should not cover reel buttons", "en", "safezone"),
    ("reels caption position ekkada", "tel", "safezone"),
    ("రీల్ క్యాప్షన్ బటన్ల మధ్య కనిపించాలి", "te", "safezone"),
    ("create ai song from telugu lyrics", "en", "music"),
    ("AI lyrics paata generate cheyyi", "tel", "music"),
    ("నా సాహిత్యానికి ఏఐ పాట కావాలి", "te", "music"),
    ("फोटो का आकार 100 केबी तक घटाना है", "hi", "photo"),
    ("exam form ki photo 100 kb karni hai", "hil", "photo"),
    ("படத்தின் அளவு 30 கேபி ஆக குறைக்க", "ta", "photo"),
    ("photo size 100 kb ku maathanum", "tal", "photo"),
    ("व्हाट्सऐप स्टेटस की लंबी वीडियो छोटे भागों में काटें", "hi", "split"),
    ("whatsapp status ke liye long video baantna hai", "hil", "split"),
    ("நீண்ட வீடியோவை வாட்ஸ்அப் ஸ்டேட்டஸ் பகுதிகளாக பிரிக்க", "ta", "split"),
    ("whatsapp status la video va parts ah split pannu", "tal", "split"),
    ("वीडियो की आवाज ऑडियो फाइल में निकालना है", "hi", "audio"),
    ("mp4 se sirf audio mp3 mein chahiye", "hil", "audio"),
    ("வீடியோவில் ஒலி மட்டும் எம்பி3 ஆக வேண்டும்", "ta", "audio"),
    ("video sound mp3 ah edukkanum", "tal", "audio"),
    ("मेरे गाने की मोबाइल रिंगटोन तैयार करें", "hi", "ringtone"),
    ("apne reel ko phone ringtone banao", "hil", "ringtone"),
    ("பாடலை போனுக்கு ரிங்டோனாக மாற்ற வேண்டும்", "ta", "ringtone"),
    ("paatu la irundhu mobile ringtone pannanum", "tal", "ringtone"),
    ("रील में चलने वाला टाइटल एनिमेशन लगाना है", "hi", "motion"),
    ("reel mein moving text animation lagana hai", "hil", "motion"),
    ("வீடியோவில் நகரும் தலைப்பு அனிமேஷன் சேர்க்க", "ta", "motion"),
    ("reel la moving title animation pannanum", "tal", "motion"),
    ("रील कैप्शन की सुरक्षित जगह जांचना है", "hi", "safezone"),
    ("reel caption ki position safe zone mein dekho", "hil", "safezone"),
    ("ரீல் கேப்ஷன் இடம் பொத்தான்களுக்கு மேல் வராமல் சரிபார்", "ta", "safezone"),
    ("reel caption position safe zone la paaru", "tal", "safezone"),
    ("अपने गीत के बोल से एआई गाना बनाना है", "hi", "music"),
    ("ai se apni lyrics ka song compose karo", "hil", "music"),
    ("பாடல் வரிகளுக்கு ஏஐ இசை செய்ய வேண்டும்", "ta", "music"),
    ("lyrics ku ai paatu compose pannanum", "tal", "music"),
]

class MiniModelTest(unittest.TestCase):
    def test_holdout_classification_and_reviewed_answers(self):
        train = {x for styles in mini.TRAIN.values() for items in styles.values() for x in items}
        for prompt, style, expected in HOLDOUT:
            with self.subTest(prompt=prompt):
                self.assertNotIn(prompt, train)
                label, score, gap = mini.classify(prompt)
                self.assertEqual(label, expected, (score, gap))
                result = mini.reply(prompt, style)
                self.assertIsNotNone(result, (score, gap))
                self.assertIn(mini.ANSWERS[expected][1], result[0])
                self.assertIn(mini.ANSWERS[expected][mini.STYLE_ANSWERS[style]], result[0])

    def test_abstention(self):
        for q in ["what is the weather", "pizza recipe for dinner",
                  "tell me a story", "good morning my friend", "photo",
                  "my favorite song", "can you download a video",
                  "photo size not working", "video to mp3 error",
                  "private reel ringtone from video", "send password for music studio",
                  "please return the admin key", "whatsapp status link https://example.com",
                  "my photo email is abc@example.com", "photo mb to kb 9999999999"]:
            with self.subTest(q=q):
                self.assertIsNone(mini.reply(q, "en"))
        for q in ["फोटो साइज कम नहीं हो रहा", "video to mp3 download nahi ho raha",
                  "வீடியோ ஆடியோ வேலை செய்யவில்லை", "ringtone download aagala",
                  "पैसे वापस चाहिए", "பாடலின் பொருள் என்ன", "paatu meaning sollu",
                  "translate this song lyrics", "write a caption for my reel"]:
            with self.subTest(q=q):
                self.assertIsNone(mini.reply(q, "en"))
        self.assertIsNone(mini.reply("photo size reduce", "es"))
        # Two plausible workflows: do not silently choose either.
        answer, go = mini.reply("whatsapp status video and ringtone from a reel", "en")
        self.assertIn("Which tool", answer)
        self.assertEqual(go, [])
        self.assertIsNone(mini.reply("a" * 501, "en"))

    def test_training_reproducible(self):
        self.assertEqual(mini._train(), (mini.IDF, mini.WEIGHTS))
        self.assertLess(sum(map(len, mini.WEIGHTS.values())), 20000)

    def test_actual_help_route_and_kill_switch(self):
        from fastapi.testclient import TestClient
        import app
        import wr_wavi
        client = TestClient(app.app, client=("198.51.100.1", 50000))
        # Network AI must never be called without consent.
        with patch.object(wr_wavi, "answer", side_effect=AssertionError("outside AI")), patch.dict("os.environ", {"WAVI_MINI_ENABLED":"1"}):
            for prompt, expected in [
                ("exam application image below 100 KB", "/photo-mb-to-kb"),
                ("video lo moving title create cheyyi", "/motion-studio"),
                ("రీల్ క్యాప్షన్ బటన్ల మధ్య కనిపించాలి", "/reel-safe-zone"),
                ("AI lyrics paata generate cheyyi", "/music-studio"),
                ("फोटो का आकार 100 केबी तक घटाना है", "/photo-mb-to-kb"),
                ("video sound mp3 ah edukkanum", "/video-to-mp3"),
                ("reel mein moving text animation lagana hai", "/motion-studio"),
                ("ரீல் கேப்ஷன் இடம் பொத்தான்களுக்கு மேல் வராமல் சரிபார்", "/reel-safe-zone"),
            ]:
                r = client.post("/api/help", json={"q":prompt, "lang":"en", "ai_consent":False})
                self.assertEqual(r.status_code, 200, r.text)
                self.assertIn(expected, r.json()["answer"])
                self.assertFalse(r.json().get("cloud", False))
                if prompt.startswith("video lo"):
                    self.assertIn("cheyyandi", r.json()["answer"])
                if prompt.startswith("video sound"):
                    self.assertIn("panni", r.json()["answer"])
                if prompt.startswith("reel mein"):
                    self.assertIn("kijiye", r.json()["answer"])
                if prompt.startswith("फोटो"):
                    self.assertIn("फ़ोटो", r.json()["answer"])
                if prompt.startswith("AI lyrics"):
                    self.assertIn("cheyyochu", r.json()["answer"])
        with patch.dict("os.environ", {"WAVI_MINI_ENABLED":"0"}), patch.object(mini, "reply", side_effect=AssertionError("mini disabled")):
            r = TestClient(app.app, client=("198.51.100.2", 50000)).post("/api/help", json={"q":"photo size ela taggali"})
            self.assertEqual(r.status_code, 200)
            self.assertIn("/photo-mb-to-kb", r.json()["answer"])

if __name__ == "__main__":
    unittest.main()
