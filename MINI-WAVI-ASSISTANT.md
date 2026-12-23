# Mini Wavi Assistant (v6)

Admin page at **Admin → Mini Wavi Assistant** (`/admin#assist`). Behind the existing
Google admin sign-in; visitors never see it. Owner sees every part, Editor sees the
writer and trends, Support sees nothing here.

| Part | What it does | Who |
|---|---|---|
| Bug watch | Open bug counts (24 h / 7 days), last automatic daily run, links to Repair Lab and Error log | Owner |
| Tools analyser | Every tool scored from recorded errors, last SEO audit, steps, FAQ, guides and download failures. Weakest first | Owner |
| Editor & content writer | Instagram/Reels caption, WhatsApp message, Shorts title + description, FAQ, guide draft, short announcement. English or Telugu-English. Built from each tool's verified steps | Owner, Editor |
| Trending tools finder | Reads Google Trends India, Product Hunt, Hacker News (Show HN) and Reddit r/InternetIsBeautiful, keeps tool-related items, and says whether WaveRise already has a matching tool | Owner, Editor |

Rules:
- Read-only for the public site. Drafts are copied by the admin; nothing is saved, published or posted.
- Bug fixing keeps the existing reviewed paths (Wavi Repair Lab, Wavi Operations, Wavi Safe Repair workflow). A live code change still needs the owner's merge.
- Trends refresh automatically in the daily cron (production only, at most every 6 hours) and on demand (6 per hour). Feed titles are other websites' text: shown as plain text, never followed.
- No API key, no outside AI, no new dependency. A feed that blocks the server is shown as "not reachable"; the others still work.

Roll back by reverting the commit. Tests: `python -m pytest -q tests/test_mini_wavi_assist.py` and `node --test tests/admin-assist.test.cjs`.
