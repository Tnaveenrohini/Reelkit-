# WaveRise Music Studio

Public route: /music-studio. Browser beats are local synthesized audio and export WAV; this mode never sends an input to a server. AI is not enabled unless all of the following are configured server-side:

- `WAVERISE_MUSIC_ENGINE_URL`: HTTPS origin of a dedicated, WaveRise-operated ACE-Step 1.5 worker. Do not reuse any shared app gateway. Expose only its generation and result routes behind machine credentials; keep keys in hosting secrets.
- `WAVERISE_MUSIC_ENGINE_KEY`: worker bearer key.
- `WAVERISE_MUSIC_JOB_SECRET`: independent random signing secret of at least 32 characters.
- Existing shared Upstash rate limiter. AI jobs fail closed if shared rate limiting is unavailable.

Use a dedicated audio worker that supports /release_task, /query_result and /v1/audio as documented by ACE-Step. No engine is provisioned by a Vercel build. Test availability, one 15-second Telugu song and one 15-second Tamil song from original lyrics, and the MP3 download on Android before enabling for visitors. When enabled, update the privacy notice to describe prompt/lyrics transfer and generated file retention; configure the worker to expire generated files. Keep AI disabled until these checks are complete.

The frontend communicates with WaveRise only, and it never asks users for worker credentials. Turn off AI without affecting browser beats by removing the engine configuration.
