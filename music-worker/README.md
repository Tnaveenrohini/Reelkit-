# WaveRise independent GPU test

This uses upstream ACE-Step 1.5, not Raagam. The browser continues using WaveRise's own API. Keep the live AI feature off until a 15-second Telugu and Tamil sample play and download on a phone, and the separately hosted private worker is tested end to end.

Use a CUDA GPU notebook or owned GPU with Python 3.12, FFmpeg and a compatible driver. Free notebook runtimes are for the interactive smoke test, not for hosting the public worker. The notebook is included alongside this README. It runs a pinned ACE-Step revision and does not start a tunnel or send any private recording.

For persistent deployment, run the authenticated upstream ACE-Step API on a dedicated GPU under your control (see upstream INSTALL.md). Disable the optional language model for the first test, use the turbo checkpoint and restrict ingress to the authenticated WaveRise integration. Configure the backend secrets on the server, not in website code. Test host limits, expiry, audio download, and failed-job handling before enabling public generation. See MUSIC-STUDIO.md in the repo.
