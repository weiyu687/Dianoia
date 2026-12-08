"""Render a short clip with a local EchoMimicV2 checkout and verified weights."""

import argparse
import json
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
    parser.add_argument("--frames", type=int, choices=range(12, 73), default=24, metavar="12-72")
    parser.add_argument("--steps", type=int, choices=range(1, 31), default=6, metavar="1-30")
    parser.add_argument("--context-frames", type=int, choices=range(3, 13), default=4, metavar="3-12")
    args = parser.parse_args()
    if not args.output and not args.reference_output:
        parser.error("Provide --output, --reference-output, or both")
    if args.reference_output and not args.reference:
        parser.error("--reference-output requires --reference")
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


def write_inputs(work, portrait, frames, demo):
    if portrait is None:
        return (demo / "refimag/natural_bk_openhand/0035.png",
                demo / "audio/chinese/echomimicv2_woman.wav")
    reference = work / "reference.png"
    audio = work / "silence.wav"
    rgb = Image.new("RGB", (SIZE, SIZE), (0, 255, 0))
    rgb.paste(portrait, (0, 0), portrait)
    rgb.save(reference)
    with wave.open(str(audio), "wb") as stream:
        stream.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        stream.writeframes(bytes(2 * (round(frames * 16000 / FPS) + 1600)))
    return reference, audio


def render(args, portrait):
    import imageio_ffmpeg

    upstream, weights = args.upstream, args.weights
    demo = upstream / "assets/halfbody_demo"
    pose_source = demo / "pose" / args.pose
    start = POSE_OFFSETS[args.pose] if args.reference else 0
    if any(not (pose_source / f"{frame}.npy").is_file() for frame in range(start, start + args.frames)):
        raise SystemExit("The trusted pose folder does not contain enough frames")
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
        reference, audio = write_inputs(work, portrait, args.frames, demo)
        pose = work / args.pose
        pose.mkdir()
        for offset in range(args.frames):
            shutil.copyfile(pose_source / f"{start + offset}.npy", pose / f"{offset}.npy")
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
        subprocess.run([
            sys.executable, str(upstream / "infer.py"), "--config", str(config),
            "--ref_images_dir", str(reference.parent.parent), "--refimg_name",
            f"{reference.parent.name}/{reference.name}", "--audio_dir", str(audio.parent), "--audio_name", audio.name,
            "--pose_dir", str(pose.parent), "--pose_name", pose.name, "-L", str(args.frames),
            "--steps", str(args.steps), "--context_frames", str(args.context_frames), "--context_overlap", "2",
        ], cwd=work, env=env, check=True)
        rendered = list(work.glob("outputs/**/*-i0_sig.mp4"))
        if len(rendered) != 1 or not rendered[0].stat().st_size:
            raise RuntimeError("EchoMimicV2 did not produce an MP4")
        subprocess.run([ffmpeg, "-v", "error", "-i", str(rendered[0]), "-map", "0:v:0",
                        "-pix_fmt", "yuv420p", "-c:v", "libx264", "-movflags", "+faststart",
                        "-n", str(args.output)], check=True)


if __name__ == "__main__":
    options = arguments()
    framed = frame_reference(options.reference) if options.reference else None
    if options.output:
        render(options, framed)
    if options.reference_output:
        framed.save(options.reference_output, "PNG")
