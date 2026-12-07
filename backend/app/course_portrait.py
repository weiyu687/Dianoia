"""Generate transparent portraits with the local BiRefNet ONNX model."""

import logging
import os
from functools import lru_cache
from pathlib import Path
from threading import Lock

import numpy as np
from PIL import Image

from .course_media import CourseMediaError
from .course_weights import PORTRAIT_FILE, PORTRAIT_WEIGHT, check_weight
from .db import DATA_DIR

log = logging.getLogger(__name__)
inference_lock = Lock()
MODEL_SIZE = 1024
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


class PortraitUnavailable(CourseMediaError):
    pass


class PortraitBusy(CourseMediaError):
    pass


@lru_cache(maxsize=1)
def model_session(path, modified_ns, size):
    # The file metadata in the cache key triggers verification after a replacement.
    try:
        import onnxruntime as ort
    except ImportError as error:
        raise PortraitUnavailable("服务器尚未安装 AI 抠图运行环境") from error
    status = check_weight(path, PORTRAIT_WEIGHT)
    if status != "ok":
        log.warning("BiRefNet model verification failed: %s", status)
        raise PortraitUnavailable("AI 抠图权重未通过完整性校验")
    try:
        options = ort.SessionOptions()
        options.intra_op_num_threads = min(4, os.cpu_count() or 1)
        session = ort.InferenceSession(str(path), sess_options=options, providers=["CPUExecutionProvider"])
        return session, session.get_inputs()[0].name
    except Exception as error:
        log.exception("Failed to initialize the BiRefNet session")
        raise PortraitUnavailable("无法初始化 AI 抠图模型") from error


def remove_avatar_background(path):
    with Image.open(path) as image:
        if "A" in image.getbands() and image.getchannel("A").getextrema()[0] < 255:
            return
        portrait = image.convert("RGB")
    model_path = Path(os.getenv("DIANOIA_COURSE_PORTRAIT_MODEL") or DATA_DIR / "models" / PORTRAIT_FILE)
    try:
        state = model_path.stat()
    except OSError as error:
        raise PortraitUnavailable("服务器尚未配置 AI 抠图权重") from error

    if not inference_lock.acquire(blocking=False):
        raise PortraitBusy("AI 正在处理另一张照片，请稍后重试")
    try:
        session, input_name = model_session(model_path.resolve(), state.st_mtime_ns, state.st_size)
        pixels = portrait.resize((MODEL_SIZE, MODEL_SIZE), Image.Resampling.LANCZOS)
        normalized = (np.asarray(pixels, dtype=np.float32) / 255 - MEAN) / STD
        tensor = np.ascontiguousarray(normalized.transpose(2, 0, 1)[None])
        try:
            logits = session.run(None, {input_name: tensor})[0][0, 0]
        except Exception as error:
            log.exception("BiRefNet inference failed")
            raise PortraitUnavailable("AI 抠图暂时不可用，请重试") from error
        probabilities = 1 / (1 + np.exp(-logits.clip(-60, 60)))
        low, high = probabilities.min(), probabilities.max()
        if not np.isfinite([low, high]).all() or high < .5 or high - low < .1:
            raise CourseMediaError("未识别到清晰的人像，请换一张主体清楚的照片")
        mask = Image.fromarray(((probabilities - low) / (high - low) * 255).astype(np.uint8))
        portrait.putalpha(mask.resize(portrait.size, Image.Resampling.LANCZOS))
        portrait.save(path, "PNG")
    finally:
        inference_lock.release()
