"""Local integrity checks for digital-course model files."""

import argparse
from hashlib import file_digest
from pathlib import Path

from .db import DATA_DIR

PORTRAIT_FILE = "BiRefNet-portrait/onnx/model.onnx"
PORTRAIT_WEIGHT = (972666916, "1ba1c8ff5a7bbfadc8d8d13fb11d7be793f91f23d9d466549e37a854f6668f99")
ECHO_FOLDER = "EchoMimicV2/pretrained_weights"
ECHO_WEIGHTS = {
    "denoising_unet.pth": (1702192597, "a4417d929ad13f02d8e6a7607aa2e3b147451e131a52bcb499b2c992ad01c327"),
    "denoising_unet_acc.pth": (3400035733, "1562718a3037f538c7c98a5b06121f09c2efd56f84b6c22eaf54b701da163c23"),
    "motion_module.pth": (908951917, "15d5d2bb5d184eaf9475285f0d5068bde32ae70c3961c799559ee3a6a25afabd"),
    "motion_module_acc.pth": (1817900227, "d268a48d153da174100161fb3d1cf8374b99a3e1a4a1f0020af23d8e10abee6d"),
    "pose_encoder.pth": (1702048079, "24113dffd754519d67ef960cb30a5e53958bb552d7ca7cafcd94addbe840204c"),
    "reference_unet.pth": (1631280213, "cfc1d7a28bd33daf365470d21a318833a014c43624314689eef6cc5f6a352778"),
}
ECHO_BASE_WEIGHTS = {
    "sd-image-variations-diffusers/unet/config.json": (871, "2a50fbaa1c20bec4f6c4474e5594237640ad26ee7b10b5da1e921f303ba706a1"),
    "sd-image-variations-diffusers/unet/diffusion_pytorch_model.bin": (3438354725, "ee23e3368e4e7c0e4ef636ed61923609c97fcaa583f8bb416e3e0986d4a0cfc6"),
    "sd-vae-ft-mse/config.json": (547, "92d3dfb746fca211a2c9e019e285f8597412211728dce3c5bcf4eda0f2d62e7e"),
    "sd-vae-ft-mse/diffusion_pytorch_model.safetensors": (334643276, "a1d993488569e928462932c8c38a0760b874d166399b14414135bd9c42df5815"),
    "audio_processor/tiny.pt": (75572083, "65147644a518d12f04e32d6f3b26facc3f8dd46e5390956a9424a650c0ce22b9"),
}


def check_weight(path, expected):
    size, sha256 = expected
    try:
        if not path.is_file():
            return "missing"
        if path.stat().st_size != size:
            return "size mismatch"
        with path.open("rb") as source:
            return "ok" if file_digest(source, "sha256").hexdigest() == sha256 else "SHA-256 mismatch"
    except OSError:
        return "unreadable"


def check_echo(root, variant):
    base = root / ECHO_FOLDER
    for name, expected in (ECHO_WEIGHTS | ECHO_BASE_WEIGHTS).items():
        if variant != "all" and name.startswith(("denoising_unet", "motion_module")):
            if name.endswith("_acc.pth") != (variant == "accelerated"):
                continue
        yield base / name, check_weight(base / name, expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DATA_DIR / "models")
    parser.add_argument("--model", choices=["all", "portrait", "echo"], default="all")
    parser.add_argument("--echo-variant", choices=["all", "standard", "accelerated"], default="all")
    args = parser.parse_args()
    results = []
    if args.model in ("all", "portrait"):
        path = args.root / PORTRAIT_FILE
        results.append((path, check_weight(path, PORTRAIT_WEIGHT)))
    if args.model in ("all", "echo"):
        results.extend(check_echo(args.root, args.echo_variant))
    for path, status in results:
        print(f"{status}: {path.relative_to(args.root)}")
    return 0 if all(status == "ok" for _, status in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
