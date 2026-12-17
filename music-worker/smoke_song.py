"""Generate a short sample on a dedicated GPU, without exposing a web service."""
import argparse
import json
import shutil
import subprocess
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--engine-root", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--language", choices=("te", "ta"), default="te")
    args = p.parse_args()

    import torch
    if not torch.cuda.is_available():
        raise SystemExit("No CUDA GPU assigned. Change the notebook runtime to GPU.")
    from acestep.handler import AceStepHandler
    from acestep.inference import GenerationConfig, GenerationParams, generate_music

    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise SystemExit("FFmpeg and ffprobe must be available before running.")
    args.output = args.output.resolve()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    handler = AceStepHandler()
    message, ready = handler.initialize_service(
        project_root=str(args.engine_root.resolve()), config_path="acestep-v15-turbo",
        device="cuda", use_flash_attention=False, compile_model=False, offload_to_cpu=True,
    )
    if not ready:
        raise SystemExit(message)
    lyrics = {
        "te": "[Verse]\nపొద్దున వెలుగు పలికింది\nచినుకు తాళం వేసింది\nమన ఊరి దారిలో\nకొత్త పాట వినిపించింది",
        "ta": "[Verse]\nகாலை ஒளி மலர்ந்ததே\nமழைத்துளி தாளம் போட்டதே\nநம் ஊரின் பாதையிலே\nபுதுப் பாடல் கேட்டதே",
    }
    language = "Telugu" if args.language == "te" else "Tamil"
    params = GenerationParams(
        caption=f"Short Indian folk song, clear {language} vocals, bamboo flute, light hand drums",
        lyrics=lyrics[args.language], vocal_language=args.language, duration=15, bpm=100,
        thinking=False, use_cot_caption=False, use_cot_metas=False, use_cot_language=False,
    )
    result = generate_music(handler, None, params, GenerationConfig(batch_size=1, audio_format="mp3"),
                            save_dir=str(args.output.parent))
    if not result.success or not result.audios:
        raise SystemExit(f"Generation did not produce audio: {result.error}")
    source = Path(result.audios[0]["path"]).resolve(strict=True)
    if source != args.output:
        shutil.copyfile(source, args.output)
    check = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                                    "stream=codec_name:format=duration", "-of", "json", str(args.output)])
    report = json.loads(check)
    if float(report["format"]["duration"]) < 10 or not any(s["codec_name"] == "mp3" for s in report["streams"]):
        raise SystemExit("Output was not a playable MP3 of the expected length.")
    print(f"Verified MP3: {args.output.name}, {report['format']['duration']}s")


if __name__ == "__main__":
    main()
