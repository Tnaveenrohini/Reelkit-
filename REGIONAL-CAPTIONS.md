# Regional caption studio: feasibility and release gate

WaveRise's next speech recognition feature should be a genuine, optional local model, not a scripted transcript. Do not advertise it as available until an actual speech recognition test passes.

* Multilingual Whisper supports Telugu, Tamil and Hindi. Initial candidate: multilingual Whisper tiny quantized ONNX in a version-pinned Transformers.js worker (Apache 2.0 converted model; upstream Whisper MIT). Fetch code and model provenance and retain licenses before bundling.
* Use the existing local audio decoding approach. Decode supported phone MP4/audio files, mix to mono, resample to 16 kHz PCM, then pass only this in-memory audio to the local worker. Start with at most 60 seconds and 30 MB input. Reject undecodable files explicitly.
* Show first-run model download size and progress before downloading (~100–120 MB estimate for quantized Tiny; measure exact pinned artifacts). Cache assets when browser storage permits. Offer cancel (terminate worker) and CPU/WASM fallback with clear speed caveat; use WebGPU only when capability detected.
* Do not send speech or media to a recognition endpoint, and do not silently substitute browser remote speech recognition. No fake AI text. Editable timed cues, SRT/VTT export, and explicit silent/no-speech result.
* Keep any worker isolation or CSP changes scoped to the caption route. Avoid global COOP/COEP changes that could break Google sign-in or ads.
* Before live release: measure real Telugu, Tamil, Hindi and mixed-language clips with permission or original speech, including clear/noisy/silent clips; report errors, timing and actual download size. Verify cue order, duration, code-switch errors, cancellation, export and absence of media upload. Test Android Chrome memory and completion on a real phone or clearly distinguish emulator from device testing.
* No need for a GPU server for this experiment; low-end phones may not be fast enough. Test before making a performance or accuracy promise.

Primary references:
- https://github.com/openai/whisper/blob/main/whisper/tokenizer.py
- https://github.com/openai/whisper#license
- https://huggingface.co/Xenova/whisper-tiny
- https://huggingface.co/docs/transformers.js/en/api/pipelines
- https://developer.chrome.com/blog/new-in-webgpu-121
- https://github.com/ggml-org/whisper.cpp/tree/master/examples/whisper.wasm
