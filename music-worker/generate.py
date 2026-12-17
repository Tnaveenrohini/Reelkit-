"""Generate one MP3 in the worker's pinned ACE-Step environment."""
import json
import shutil
import subprocess
import sys
from pathlib import Path


def main():
    out = Path(sys.argv[1]).resolve()
    request = json.load(sys.stdin)

    import torch
    from acestep.handler import AceStepHandler
    from acestep.inference import GenerationConfig, GenerationParams, generate_music
    if not torch.cuda.is_available():
        raise SystemExit("CUDA required")
    handler = AceStepHandler()
    _, ready = handler.initialize_service(
        project_root=str(Path.cwd()), config_path="acestep-v15-turbo", device="cuda",
        use_flash_attention=False, compile_model=False, offload_to_cpu=True,
    )
    if not ready:
        raise SystemExit("Model initialization failed")
    wanted = request["audio_duration"]
    params = GenerationParams(
        caption=request["prompt"], lyrics=request["lyrics"], duration=wanted,
        vocal_language=request["vocal_language"], thinking=False,
        use_cot_caption=False, use_cot_metas=False, use_cot_language=False,
    )
    result = generate_music(
        handler, None, params, GenerationConfig(batch_size=1, audio_format="mp3"),
        save_dir=str(out.parent),
    )
    if not result.success or not result.audios:
        raise SystemExit("ACE-Step did not produce audio")
    original = Path(result.audios[0]["path"]).resolve(strict=True)
    if original.parent != out.parent:
        raise SystemExit("Invalid output path")
    if original != out:
        shutil.move(original, out)
    report = json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_name:format=duration",
         "-of", "json", str(out)], timeout=10,
    ))
    duration = float(report["format"]["duration"])
    if not wanted - 2 <= duration <= wanted + 2 or not any(
        s.get("codec_name") == "mp3" for s in report["streams"]
    ):
        raise SystemExit("Unexpected audio format or duration")
    # ACE-Step may also export sidecar metadata containing the original input.
    for item in out.parent.iterdir():
        if item != out:
            if item.is_dir() and not item.is_symlink():
                shutil.rmtree(item)
            else:
                item.unlink()


if __name__ == "__main__":
    main()
