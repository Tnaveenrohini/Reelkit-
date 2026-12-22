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
                self.assertIn(mini.ANSWERS[expected][{"en":3, "tel":4, "te":5}[style]], result[0])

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
        self.assertIsNone(mini.reply("photo size reduce", "hi"))
        self.assertIsNone(mini.reply("photo size reduce", "ta"))
        self.assertIsNone(mini.reply("a" * 501, "en"))

    def test_training_reproducible(self):
        self.assertEqual(mini._train(), (mini.IDF, mini.WEIGHTS))
        self.assertLess(sum(map(len, mini.WEIGHTS.values())), 10000)

    def test_actual_help_route_and_kill_switch(self):
        from fastapi.testclient import TestClient
        import app
        import wr_wavi
        client = TestClient(app.app)
        # Network AI must never be called without consent.
        with patch.object(wr_wavi, "answer", side_effect=AssertionError("outside AI")), patch.dict("os.environ", {"WAVI_MINI_ENABLED":"1"}):
            for prompt, expected in [
                ("exam application image below 100 KB", "/photo-mb-to-kb"),
                ("video lo moving title create cheyyi", "/motion-studio"),
                ("రీల్ క్యాప్షన్ బటన్ల మధ్య కనిపించాలి", "/reel-safe-zone"),
                ("AI lyrics paata generate cheyyi", "/music-studio"),
            ]:
                r = client.post("/api/help", json={"q":prompt, "lang":"en", "ai_consent":False})
                self.assertEqual(r.status_code, 200, r.text)
                self.assertIn(expected, r.json()["answer"])
                self.assertFalse(r.json().get("cloud", False))
                if prompt.startswith("video lo"):
                    self.assertIn("cheyyandi", r.json()["answer"])
                if prompt.startswith("AI lyrics"):
                    self.assertIn("cheyyochu", r.json()["answer"])
        with patch.dict("os.environ", {"WAVI_MINI_ENABLED":"0"}), patch.object(mini, "reply", side_effect=AssertionError("mini disabled")):
            r = client.post("/api/help", json={"q":"photo size ela taggali"})
            self.assertEqual(r.status_code, 200)
            self.assertIn("/photo-mb-to-kb", r.json()["answer"])

if __name__ == "__main__":
    unittest.main()
