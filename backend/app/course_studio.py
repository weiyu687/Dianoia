"""Shared 1080p scene geometry and deterministic video compositing."""

import os
import wave
from array import array
from pathlib import Path
from sys import byteorder
from typing import Literal

from PIL import Image, ImageDraw, ImageFont, ImageOps
from pydantic import BaseModel, Field, model_validator

from .course_media import GREEN_KEY, audio_seconds, executable, run


CANVAS = (1920, 1080)
Scene = Literal["auto", "studio", "focus", "pip"]


class PresenterRect(BaseModel):
    x: int = Field(ge=0, multiple_of=2)
    y: int = Field(ge=0, multiple_of=2)
    width: int = Field(ge=120, multiple_of=2)
    height: int = Field(ge=120, multiple_of=2)

    @model_validator(mode="after")
    def inside_canvas(self):
        if self.x + self.width > CANVAS[0] or self.y + self.height > CANVAS[1]:
            raise ValueError("讲师画框必须在视频画布内")
        return self


class StudioAsset(BaseModel):
    id: str = Field(pattern=r"^[0-9a-f]{32}$")
    name: str = Field(max_length=160)


class SlideAnimation(StudioAsset):
    duration_ms: int = Field(ge=100, le=120000)


class GestureCue(BaseModel):
    gesture_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    after: int = Field(ge=0, le=1500)


class StudioSettings(BaseModel):
    theme: Literal["navy", "paper", "chalk"] = "navy"
    layout: Scene = "auto"
    pages: list[Scene] = Field(default_factory=list, max_length=40)
    presenter: dict[int, PresenterRect] = Field(default_factory=dict, max_length=40)
    background: StudioAsset | None = None
    animations: dict[int, SlideAnimation] = Field(default_factory=dict, max_length=40)
    animation_cues: dict[int, int] = Field(default_factory=dict, max_length=40)
    gestures: dict[int, GestureCue] = Field(default_factory=dict, max_length=40)

    @model_validator(mode="after")
    def validate_pages(self):
        entries = (self.presenter, self.animations, self.animation_cues, self.gestures)
        if any(not 1 <= page <= 40 for entry in entries for page in entry):
            raise ValueError("无效的分镜页码")
        if any(not 0 <= delay <= 60 for delay in self.animation_cues.values()):
            raise ValueError("动画起播时间须在 0 至 60 秒内")
        return self


THEMES = {
    "navy": {"name": "深蓝演播室", "top": "#1b3553", "bottom": "#091627",
             "accent": "#90c6ff", "ink": "#eff7ff", "frame": "#385674", "matte": "#0d1d30"},
    "paper": {"name": "暖白课堂", "top": "#f5eee3", "bottom": "#dcd0bd",
              "accent": "#965335", "ink": "#362920", "frame": "#b8a791", "matte": "#e5dbcd"},
    "chalk": {"name": "墨绿教室", "top": "#204b43", "bottom": "#112b27",
              "accent": "#a9e6c6", "ink": "#edf9f1", "frame": "#477a6f", "matte": "#122f2a"},
}

# Coordinates are [left, top, width, height] on the exported 1920 × 1080 canvas.
LAYOUTS = {
    "studio": {"name": "演播室", "slide": (72, 188, 1260, 710), "avatar": (1376, 282, 470, 616)},
    "focus": {"name": "课件全屏", "slide": (54, 102, 1812, 924), "avatar": None},
    "pip": {"name": "画中画", "slide": (54, 102, 1812, 924), "avatar": (1528, 658, 320, 330)},
}


def resolve_scene(settings, index, total):
    chosen = settings.pages[index] if index < len(settings.pages) else "auto"
    if chosen == "auto":
        chosen = settings.layout
    if chosen == "auto":
        chosen = "studio" if index in {0, total - 1} else "focus"
    scene = LAYOUTS[chosen]
    rect = settings.presenter.get(index + 1)
    if rect and scene["avatar"]:
        return scene | {"avatar": (rect.x, rect.y, rect.width, rect.height)}
    return scene


def studio_font(size):
    configured = os.getenv("DIANOIA_COURSE_FONT")
    candidates = [configured, str(Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts/msyh.ttc"),
                  "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
                  "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"]
    for filename in candidates:
        if filename:
            try:
                return ImageFont.truetype(filename, size)
            except OSError:
                continue
    return ImageFont.load_default(size=size)


def trim_title(draw, title, font, width):
    if draw.textlength(title, font=font) <= width:
        return title
    while title and draw.textlength(title + "…", font=font) > width:
        title = title[:-1]
    return title + "…"


def normalize_background(source, destination):
    with Image.open(source, formats=["PNG", "JPEG"]) as image:
        if image.width * image.height > 25_000_000:
            raise ValueError("背景图像素过多")
        background = ImageOps.exif_transpose(image).convert("RGB")
        ImageOps.fit(background, CANVAS, Image.Resampling.LANCZOS).save(destination, "PNG")


def scene_background(image_path, slide, scene, theme, title, index, total, *, background=None, animated=False, cutout=False):
    if background is None:
        image = ImageOps.colorize(Image.linear_gradient("L").resize(CANVAS), theme["top"], theme["bottom"])
    else:
        with Image.open(background) as source:
            image = ImageOps.fit(source.convert("RGB"), CANVAS, Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(image)
    if background is not None:
        draw.rectangle((0, 0, 1919, 86), fill=theme["matte"])
    draw.rectangle((0, 0, 1919, 5), fill=theme["accent"])
    draw.line((54, 85, 1866, 85), fill=theme["frame"], width=2)
    label = studio_font(33)
    draw.text((54, 25), trim_title(draw, " ".join(title.split()), label, 1550), font=label, fill=theme["ink"])
    draw.text((1866, 29), f"{index + 1:02} / {total:02}", anchor="ra", font=studio_font(28), fill=theme["accent"])
    left, top, width, height = scene["slide"]
    draw.rounded_rectangle((left - 8, top - 8, left + width + 8, top + height + 8), 14, fill=theme["frame"])
    draw.rectangle((left, top, left + width - 1, top + height - 1), fill=theme["matte"])
    if not animated:
        with Image.open(slide) as source:
            content = ImageOps.contain(source.convert("RGB"), (width, height), Image.Resampling.LANCZOS)
        image.paste(content, (left + (width - content.width) // 2, top + (height - content.height) // 2))
    if scene["avatar"] and not cutout:
        x, y, w, h = scene["avatar"]
        draw.rounded_rectangle((x - 8, y - 8, x + w + 8, y + h + 8), 14, outline=theme["frame"], width=8)
    image.save(image_path)


def can_normalize_audio(filename):
    # FFmpeg loudnorm cannot normalize a silent stream. Examine the bounded PCM chunks.
    with wave.open(str(filename), "rb") as audio:
        while chunk := audio.readframes(audio.getframerate()):
            samples = array("h", chunk)
            if byteorder == "big":
                samples.byteswap()
            if max(samples) >= 32 or min(samples) <= -32:
                return True
    return False


def blend_gesture_face(presenter_input, gesture_input, gesture):
    # The half-body reference aligns the head near (0.5, 0.22). Keep the
    # continuous speaking track there and soften the boundary at the neck.
    square = ("fps=25,scale=768:768:force_original_aspect_ratio=decrease:force_divisible_by=2,"
              "pad=768:768:(ow-iw)/2:oh-ih:color=0x00ff00,setsar=1,format=gbrp")
    face = "clip((0.24-abs(X/W-0.5))/0.07,0,1)*clip((0.49-Y/H)/0.09,0,1)"
    fade = f"clip(min(T,{gesture.duration:.6f}-T)/0.08,0,1)"
    return [
        f"[{presenter_input}:v]{square},split=2[talk_source][face_source]",
        f"[face_source]trim=start={gesture.start:.6f},setpts=PTS-STARTPTS[continuous_face]",
        f"[{gesture_input}:v]{square},setpts=PTS-STARTPTS[action_source]",
        f"[continuous_face][action_source]blend=all_expr='A+(B-A)*(1-({face}))*({fade})':shortest=1[face_matched]",
    ]


def compose_scene(folder, image, avatar, audio, heartbeat, *, settings, title, index, total,
                  background=None, animation=None, preview=False, cutout=False, gesture=None):
    scene = resolve_scene(settings, index, total)
    theme = THEMES[settings.theme]
    backdrop = folder / "scene.png"
    scene_background(backdrop, image, scene, theme, title, index, total, background=background,
                     animated=bool(animation), cutout=cutout)
    output = folder / "segment.mp4"
    args = [executable("ffmpeg"), "-hide_banner", "-loglevel", "error", "-loop", "1", "-framerate", "25", "-i", str(backdrop)]
    layers = []
    video = "0:v"
    next_input = 1
    duration = audio_seconds(audio)
    if animation:
        x, y, w, h = scene["slide"]
        delay = settings.animation_cues.get(index + 1, 0)
        duration = max(duration, settings.animations[index + 1].duration_ms / 1000 + delay)
        args += ["-protocol_whitelist", "file", "-f", "mov", "-enable_drefs", "0", "-use_absolute_path", "0",
                 "-i", str(animation)]
        layers += [
            f"[{next_input}:v]fps=25,scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color={theme['matte']},setsar=1,"
            f"tpad=start_mode=clone:start_duration={delay}[slides];"
            f"[{video}][slides]overlay={x}:{y}:eof_action=repeat[stage]",
        ]
        video = "stage"
        next_input += 1
    if avatar:
        x, y, w, h = scene["avatar"]
        presenter_input = next_input
        next_input += 1
        args += ["-i", str(avatar)]
        fit = f"scale={w}:{h}:force_original_aspect_ratio="
        crop = (f"{fit}increase:force_divisible_by=2,crop={w}:{h}:(iw-ow)/2:(ih-oh)/3,setsar=1")
        contain = f"{fit}decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:oh-ih:color=black@0,setsar=1"
        portrait_filter = f"{GREEN_KEY},{contain}" if cutout else crop
        interval = (f"gte(t,{gesture.start:.6f})*lt(t,{gesture.start + gesture.duration:.6f})" if gesture else "")
        enabled = f":enable='not({interval})'" if gesture else ""
        portrait_source = f"[{presenter_input}:v]fps=25,"
        if gesture:
            gesture_input = next_input
            next_input += 1
            args += ["-protocol_whitelist", "file", "-f", "mov", "-enable_drefs", "0", "-use_absolute_path", "0",
                     "-i", str(gesture.source)]
            motion_source = f"[{gesture_input}:v]fps=25,"
            if cutout and gesture.preserve_face:
                layers.extend(blend_gesture_face(presenter_input, gesture_input, gesture))
                portrait_source = "[talk_source]"
                motion_source = "[face_matched]"
        layers += [
            f"{portrait_source}{portrait_filter}[portrait];"
            f"[{video}][portrait]overlay={x}:{y}:eof_action=repeat{enabled}[with_presenter]",
        ]
        video = "with_presenter"
        if gesture:
            layers += [
                f"{motion_source}{GREEN_KEY},{contain},setpts=PTS-STARTPTS+{gesture.start:.6f}/TB[motion];"
                f"[{video}][motion]overlay={x}:{y}:eof_action=repeat:enable='{interval}'[with_motion]",
            ]
            video = "with_motion"
    args += ["-i", str(audio), "-filter_complex_threads", "1", "-filter_complex",
             ";".join([*layers, f"[{video}]format=yuv420p[video]"]), "-map", "[video]", "-map", f"{next_input}:a:0"]
    audio_filters = []
    if can_normalize_audio(audio):
        audio_filters.append("loudnorm=I=-18:TP=-2:LRA=7")
    if animation:
        audio_filters.append("apad")
    if audio_filters:
        args += ["-af", ",".join(audio_filters)]
    if preview:
        duration = min(duration, 12)
    args += ["-t", f"{duration:.3f}", "-c:v", "libx264", "-preset", "fast", "-crf", "19",
             "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "1",
             "-movflags", "+faststart", str(output)]
    run(args, timeout=600, heartbeat=heartbeat)
    return output
