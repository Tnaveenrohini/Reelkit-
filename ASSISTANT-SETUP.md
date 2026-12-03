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

Optional: if you ever add a Google Gemini key as `GEMINI_API_KEY` in Vercel, free-form questions are answered
by Gemini, and WaveRise's own assistant takes over whenever Gemini is busy.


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
4. Open that run and download **wavi-code-proposal**. It contains a patch, a full updated file for copying from a phone, and review instructions. It is not a deployment.
5. Review the diff. Apply it on a new branch and open a PR. **WaveRise checks** runs the existing tests on that PR; verify the behavior before merging.

Wavi Developer uses the bundled repository prompt and the current file as context, not training on your chats. It runs an open-weight coding model on the GitHub runner, without a ChatGPT subscription or API key. It handles small changes to one of three files; larger or security-sensitive requests aren't this workflow's scope. It cannot execute its generated draft or change the live site.
