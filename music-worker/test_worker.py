"""Worker contract tests; no GPU or network calls required."""
import asyncio
import subprocess
import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
from service import create_app, TTL

KEY = "k" * 40
HEADERS = {"Authorization": "Bearer " + KEY}
SONG = dict(prompt="Indian folk", lyrics="Original test verse", vocal_language="te",
            audio_duration=15, batch_size=1, audio_format="mp3",
            thinking=False, use_random_seed=True)


class WorkerTest(unittest.IsolatedAsyncioTestCase):
    async def finished(self, client, task):
        for _ in range(120):
            row = (await client.post("/query_result", json={"task_id_list": [task]})).json()["data"][0]
            if row["status"] != 0:
                return row
            await asyncio.sleep(.01)
        self.fail("Worker did not finish fixture")

    async def test_audio_and_expiry(self):
        with TemporaryDirectory() as d:
            fixture = Path(d) / "fixture.mp3"
            subprocess.run(
                ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440",
                 "-t", "1", str(fixture)], check=True,
            )
            mp3 = fixture.read_bytes()
        clock = [100.]
        def engine(body, out):
            self.assertEqual(body["lyrics"], SONG["lyrics"])
            out.write_bytes(mp3)
        app = create_app(key=KEY, runner=engine, now=lambda: clock[0])
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                         base_url="https://worker.test", headers=HEADERS) as c:
                self.assertTrue((await c.get("/health")).json()["ready"])
                self.assertEqual((await c.post("/release_task", json=SONG,
                                               headers={"Authorization": "Bearer bad"})).status_code, 401)
                self.assertEqual((await c.post("/release_task", content=b"*"*20_001)).status_code, 413)
                self.assertEqual((await c.post("/release_task", json={**SONG, "audio_duration": 60})).status_code, 422)
                self.assertEqual((await c.post("/release_task", json={**SONG, "batch_size": True})).status_code, 422)
                job = (await c.post("/release_task", json=SONG)).json()["data"]["task_id"]
                row = await self.finished(c, job)
                self.assertEqual(row["status"], 1)
                audio = row["result"][0]["file"]
                self.assertTrue(audio.startswith("/v1/audio?"))
                got = await c.get(audio)
                self.assertEqual(got.content, mp3)
                self.assertEqual(got.headers["content-type"], "audio/mpeg")
                self.assertEqual(got.headers["cache-control"], "no-store")
                self.assertEqual((await c.get(audio, headers={"Authorization": ""})).status_code, 401)
                clock[0] += TTL + 1
                self.assertEqual((await c.get(audio)).status_code, 404)
                self.assertEqual((await self.finished(c, job))["status"], 2)

    async def test_capacity_and_failure(self):
        gate = threading.Event()
        def engine(body, out):
            gate.wait(3)
            raise RuntimeError("mock exception with confidential input")
        app = create_app(key=KEY, runner=engine)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                         base_url="https://worker.test", headers=HEADERS) as c:
                try:
                    first = (await c.post("/release_task", json=SONG)).json()["data"]["task_id"]
                    second = (await c.post("/release_task", json=SONG)).json()["data"]["task_id"]
                    self.assertEqual((await c.post("/release_task", json=SONG)).status_code, 429)
                    data = (await c.post("/query_result", json={"task_id_list": [first]})).json()
                    self.assertEqual(data["data"][0]["status"], 0)
                finally:
                    gate.set()
                self.assertEqual(await self.finished(c, first), {"status": 2})
                self.assertEqual(await self.finished(c, second), {"status": 2})
                self.assertEqual((await c.get("/v1/audio", params={"id": "../service.py"})).status_code, 404)

    def test_missing_key(self):
        with self.assertRaises(RuntimeError):
            create_app(key="short")


if __name__ == "__main__":
    unittest.main()
