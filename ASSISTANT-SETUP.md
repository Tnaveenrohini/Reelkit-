# WaveRise Assistant

What it does while you are away:

| Part | Where |
|---|---|
| Talks to visitors like a person (Telugu, Hindi, Tamil, English, also "Tenglish") | WaveRise Chat and the Help button on every page |
| Notes every error: server crashes, page (browser) errors, failed downloads, daily site check | Admin → **Error log** |
| Your own assistant: ask "ఈరోజు site ela undi?" and get a report | Admin → **Assistant** |
| A morning report, written after the daily site check (about 8:30 am IST) | Admin → **Assistant** → Today's report |
| Drafts replies to Contact messages; you edit, then send by email or WhatsApp | Admin → **Messages** → Draft a reply |

## No key needed
Everything runs on WaveRise's own assistant (`wr_brain.py`): no API key, no outside AI, no cost, no limits.
It understands English, Telugu, Hindi and Tamil (in their own script or typed in English letters) and learns
from the site itself: the help answers, every tool's steps and FAQ, and the tool list. When you add a tool's
steps or FAQ in the Guide editor, the assistant knows them too.

## Optional visitor AI

The built-in Wavi works independent of any ChatGPT subscription and stays available without a model provider. For more open-ended replies, a site owner can separately enable the OpenAI API. It is metered separately from ChatGPT. Never paste an API key into chat, a browser script or a GitHub commit.

1. Confirm the site's shared Upstash Redis is configured.
2. Create a dedicated OpenAI API project/key for this site. Set provider billing alerts; the site budget below caps requests, not rupees.
3. In Vercel's **production** Environment Variables, add `WAVI_OPENAI_API_KEY` (mark it sensitive), `WAVI_OPENAI_MODEL` (a Responses-compatible text model available to the project), `WAVI_AI_ENABLED=1`, and optionally `WAVI_AI_DAILY_LIMIT=100` (1–500 requests per UTC day; and 8/hour per visitor network). Then redeploy.
4. Visit `/chat`. The visitor must opt in before sending any message to OpenAI. Check a real reply. Turn the feature off with `WAVI_AI_ENABLED=0` and redeploy if needed.

AI mode receives only new text and the latest few AI turns, with API response storage set to false. No Contact inbox, admin records or private ChatGPT history is linked to this integration. The built-in chat remains available on quota, network or database errors. Optional `GEMINI_API_KEY` remains an admin-only integration, separate from this visitor chat setup.

## Friendly Telugu chat

Open [WaveRise Chat](https://www.waverise.in/chat) or use the Wavi button on the site. Try
`Thinnava?`, reply `Chesa`, then `Idli` and `Rendu`. Wavi can follow those short replies
in the same chat, in Telugu or Tanglish. The local conversation layer also handles simple
check-ins and assistant identity without an API key. The owner assistant can use the same
casual replies while keeping its existing site-management features.

This is light small talk and WaveRise tool help, not general-purpose ChatGPT.
It does not connect to anyone's private ChatGPT account or copy ChatGPT memory.

## Wavi Developer: draft a bug fix or feature from your phone

1. Sign in to GitHub as the repository owner. Open **Actions → Wavi Developer → Run workflow**. Use the `main` branch.
2. Pick an area: **telugu-chat** (small-talk replies), **batch-tools** (link parsing/deduplication), or **notice-style** (banner appearance).
3. Enter one specific request. For a bug, say what you see and what should happen instead. For a new feature, describe what a user should be able to do. Do not enter passwords, private messages, or customer data: the repository and its build logs are public.
4. Open that run and download **wavi-code-proposal**. It contains a patch, a full updated file for copying from a phone, and review instructions. It is not a deployment. The workflow now runs the area’s regression tests automatically, against a disposable copy without network access or credentials. A failed test leaves the run red; do not use that draft.
5. Review the diff. Apply it on a new branch and open a PR. **WaveRise checks** runs the existing tests on that PR; verify the behavior before merging.

Wavi Developer uses the bundled repository prompt and the current file as context, not training on your chats. It runs an open-weight coding model on the GitHub runner, without a ChatGPT subscription or API key. It handles small changes to one of three files; larger or security-sensitive requests aren't this workflow's scope. Generated code runs only in the isolated test container and cannot change the live site.


For the active announcement color only, sign in to WaveRise Admin as Owner, open **Wavi**, and type
`publish banner theme blue`, `publish banner theme rose`, or `publish banner theme amber`.
The server checks text contrast and saves that preset directly. The notice text, timing, ads and
downloads stay unchanged. Refresh the public page to see it, and use amber to restore the default.
Generated Python or JavaScript never goes live without review.
