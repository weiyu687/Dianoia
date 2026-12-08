"""Sentence-boundary gesture timing using actual synthesized audio durations."""

import re
import wave
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path

from .course_media import CourseMediaError


def script_sentences(script):
    return [part.strip() for part in re.split(r"(?<=[。！？；!?;])|(?<=\.)(?=\s|$)|\n+", script) if part.strip()]


@dataclass(frozen=True)
class GestureSpan:
    source: Path
    start: float
    duration: float
    preserve_face: bool = False


def add_gesture_pause(output, lead, follow, milliseconds):
    with ExitStack() as stack:
        def read(path):
            return stack.enter_context(wave.open(str(path), "rb")) if path else None
        before, after = read(lead), read(follow)
        reference = before or after
        rate = reference.getframerate()
        start = before.getnframes() / before.getframerate() if before else 0
        samples = round(rate * milliseconds / 1000)
        if before and after and before.getparams()[:3] != after.getparams()[:3]:
            raise CourseMediaError("动作前后的语音格式不一致")
        with wave.open(str(output), "wb") as audio:
            audio.setparams(reference.getparams())
            if before:
                audio.writeframes(before.readframes(before.getnframes()))
            audio.writeframes(bytes(samples * reference.getnchannels() * reference.getsampwidth()))
            if after:
                audio.writeframes(after.readframes(after.getnframes()))
    return start, samples / rate
