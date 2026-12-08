"""Render a short clip with a local EchoMimicV2 checkout and verified weights."""

import argparse
import json
from math import ceil
import os
from pathlib import Path, PureWindowsPath
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import wave

from PIL import Image

POSE_OFFSETS = {"01": 24, "good": 12, "salute": 24}
SIZE = 768
FPS = 24
SPEAKING_GESTURE_SECONDS = 2.4


def local_path(value):
    if os.name != "nt" and PureWindowsPath(value).drive:
        value = subprocess.check_output(["wslpath", "-a", value], text=True).strip()
    return Path(value).resolve()


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", required=True, type=local_path)
    parser.add_argument("--weights", required=True, type=local_path)
    parser.add_argument("--output", type=local_path)
    parser.add_argument("--reference", type=local_path)
    parser.add_argument("--reference-output", type=local_path)
    parser.add_argument("--pose", choices=POSE_OFFSETS, default="01")
    parser.add_argument("--frames", type=int, choices=range(12, 73), metavar="12-72")
    parser.add_argument("--audio", type=local_path, help="Use a single narration file to render mouth and gesture together")
    parser.add_argument("--gesture-at", type=float, help="Seconds from the start of narration when the gesture begins")
    parser.add_argument("--steps", type=int, choices=range(1, 31), default=6, metavar="1-30")
    parser.add_argument("--context-frames", type=int, choices=range(3, 13), default=4, metavar="3-12")
    args = parser.parse_args()
    if not args.output and not args.reference_output:
        parser.error("Provide --output, --reference-output, or both")
    if args.reference_output and not args.reference:
        parser.error("--reference-output requires --reference")
    if args.audio:
        if not args.reference or not args.output or args.pose != "good":
            parser.error("--audio requires --reference, --output and --pose good")
        if args.frames is not None or args.gesture_at is None or not 0 <= args.gesture_at < 10:
            parser.error("Use --gesture-at with a time from 0 to under 10 seconds and omit --frames for narrated clips")
        if not args.audio.is_file():
            parser.error("The narration file does not exist")
    elif args.gesture_at is not None:
        parser.error("--gesture-at requires --audio")
    return args


def frame_reference(source):
    import cv2
    import numpy as np

    with Image.open(source) as image:
        portrait = image.convert("RGBA")
        gray = np.asarray(portrait.convert("L"))
        classifier = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        faces = classifier.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(24, 24))
        if len(faces) == 0:
            raise SystemExit("No frontal face was found in the reference image")
        x, y, width, height = max(faces, key=lambda face: face[2] * face[3])
        # EchoMimic's hand guidance expects a half-body reference. Match the face
        # scale and position of the supplied half-body pose sequences.
        side = width / .235
        left = x + width / 2 - side / 2
        top = y + height / 2 - side * .22
        portrait = portrait.crop(tuple(round(v) for v in (left, top, left + side, top + side)))
        return portrait.resize((SIZE, SIZE), Image.Resampling.LANCZOS)


def write_green_reference(reference, portrait):
    rgb = Image.new("RGB", (SIZE, SIZE), (0, 255, 0))
    rgb.paste(portrait, (0, 0), portrait)
    rgb.save(reference)


def write_silent_audio(audio, frames):
    with wave.open(str(audio), "wb") as stream:
        stream.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        stream.writeframes(bytes(2 * (round(frames * 16000 / FPS) + 1600)))


def write_narration(work, narration, ffmpeg, gesture_at):
    normalized = work / "narration.wav"
    subprocess.run([ffmpeg, "-v", "error", "-protocol_whitelist", "file", "-i", str(narration),
                    "-t", "10.1", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(normalized)], check=True)
    with wave.open(str(normalized), "rb") as stream:
        seconds = stream.getnframes() / stream.getframerate()
    if seconds > 10 or round(gesture_at * FPS) + round(SPEAKING_GESTURE_SECONDS * FPS) > int(seconds * FPS):
        raise SystemExit(f"The {SPEAKING_GESTURE_SECONDS}s gesture must fit in the narration of at most 10s")
    # Give Whisper enough context to condition the last video frame.
    audio = work / "narration-context.wav"
    subprocess.run([ffmpeg, "-v", "error", "-i", str(normalized), "-af", "apad=pad_dur=0.25", str(audio)], check=True)
    return normalized, audio, ceil(seconds * FPS)


def write_speaking_poses(source, destination, frames, gesture_at):
    import numpy as np

    # Read only the pinned checkout's trusted `good` pose preset. The full take
    # includes the raise, the held thumb and the return to a resting pose.
    take = [np.load(source / f"{index}.npy", allow_pickle=True).item() for index in range(102)]
    start = round(gesture_at * FPS)
    duration = round(SPEAKING_GESTURE_SECONDS * FPS)
    for index in range(frames):
        time = min(max((index - start) / (duration - 1), 0), 1)
        # Interpolate hand landmarks and confidence with zero speed at the ends.
        position = time * time * (3 - 2 * time) * (len(take) - 1)
        previous = int(position)
        weight = position - previous
        current = take[previous]
        following = take[min(previous + 1, len(take) - 1)]
        pose = dict(current)
        for key in ("hands", "hands_score"):
            pose[key] = np.asarray(current[key]) * (1 - weight) + np.asarray(following[key]) * weight
        np.save(destination / f"{index}.npy", pose)


def render(args, portrait):
    import imageio_ffmpeg

    upstream, weights = args.upstream, args.weights
    demo = upstream / "assets/halfbody_demo"
    pose_source = demo / "pose" / args.pose
    start = POSE_OFFSETS[args.pose] if args.reference else 0
    frames = args.frames or 24
    if not args.output.parent.is_dir():
        raise SystemExit("The output directory does not exist")
    if args.output.exists():
        raise SystemExit("The output file already exists")
    env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    with TemporaryDirectory(prefix="dianoia-echo-") as directory:
        work = Path(directory)
        # Whisper invokes ffmpeg by name. Reuse the binary supplied by imageio-ffmpeg.
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            local_ffmpeg = work / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
            shutil.copy2(imageio_ffmpeg.get_ffmpeg_exe(), local_ffmpeg)
            ffmpeg = str(local_ffmpeg)
        ffmpeg_dir = str(Path(ffmpeg).parent)
        env.update(FFMPEG_BINARY=ffmpeg, FFMPEG_PATH=ffmpeg_dir, PATH=ffmpeg_dir + os.pathsep + env["PATH"])
        reference = demo / "refimag/natural_bk_openhand/0035.png"
        audio = demo / "audio/chinese/echomimicv2_woman.wav"
        if portrait is not None:
            reference = work / "reference.png"
            write_green_reference(reference, portrait)
        pose = work / args.pose
        pose.mkdir()
        if args.audio:
            narration, audio, frames = write_narration(work, args.audio, ffmpeg, args.gesture_at)
            write_speaking_poses(pose_source, pose, frames, args.gesture_at)
        else:
            if portrait is not None:
                audio = work / "silence.wav"
                write_silent_audio(audio, frames)
            for offset in range(frames):
                clip_frame = pose_source / f"{start + offset}.npy"
                if not clip_frame.is_file():
                    raise SystemExit("The trusted pose folder does not contain enough frames")
                shutil.copyfile(clip_frame, pose / f"{offset}.npy")
        config = work / "infer.json"
        config.write_text(json.dumps({
            "pretrained_base_model_path": str(weights / "sd-image-variations-diffusers"),
            "pretrained_vae_path": str(weights / "sd-vae-ft-mse"),
            "denoising_unet_path": (weights / "denoising_unet.pth").as_posix(),
            "reference_unet_path": str(weights / "reference_unet.pth"),
            "motion_module_path": (weights / "motion_module.pth").as_posix(),
            "pose_encoder_path": str(weights / "pose_encoder.pth"),
            "audio_model_path": str(weights / "audio_processor/tiny.pt"),
            "inference_config": str(upstream / "configs/inference/inference_v2.yaml"),
            "weight_dtype": "fp16",
        }), encoding="utf-8")
        entry = [str(upstream / "infer.py")]
        if args.audio:
            entry.insert(0, str(Path(__file__).with_name("echomimic_inference.py").resolve()))
        subprocess.run([
            sys.executable, *entry, "--config", str(config),
            "--ref_images_dir", str(reference.parent.parent), "--refimg_name",
            f"{reference.parent.name}/{reference.name}", "--audio_dir", str(audio.parent), "--audio_name", audio.name,
            "--pose_dir", str(pose.parent), "--pose_name", pose.name, "-L", str(frames), "-W", str(SIZE), "-H", str(SIZE),
            "--steps", str(args.steps), "--context_frames", str(args.context_frames), "--context_overlap", "2",
        ], cwd=work, env=env, check=True)
        rendered = list(work.glob("outputs/**/*-i0_sig.mp4"))
        if len(rendered) != 1 or not rendered[0].stat().st_size:
            raise RuntimeError("EchoMimicV2 did not produce an MP4")
        command = [ffmpeg, "-v", "error", "-i", str(rendered[0])]
        if args.audio:
            command += ["-i", str(narration), "-map", "1:a:0", "-c:a", "aac", "-shortest"]
        subprocess.run([*command, "-map", "0:v:0", "-pix_fmt", "yuv420p", "-c:v", "libx264",
                        "-movflags", "+faststart", "-n", str(args.output)], check=True)


if __name__ == "__main__":
    options = arguments()
    framed = frame_reference(options.reference) if options.reference else None
    if options.output:
        render(options, framed)
    if options.reference_output:
        framed.save(options.reference_output, "PNG")
