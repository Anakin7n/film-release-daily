"""Use Apple Vision and emit the same coordinates as the Windows OCR helper."""

import json
import os
from pathlib import Path
import re


def word_bounds(text, rectangle, width, height):
    x, y = rectangle.origin
    w, h = rectangle.size
    return {"text": text, "x": x * width, "y": (1 - y - h) * height,
            "w": w * width, "h": h * height}


def recognized_lines(observations, width, height):
    for observation in observations:
        candidates = observation.topCandidates_(1)
        if not candidates:
            continue
        candidate = candidates[0]
        text = str(candidate.string())
        words = []
        for match in re.finditer(r"\S+", text):
            # NSString indices and lengths are UTF-16 code units.
            start = len(text[:match.start()].encode("utf-16-le")) // 2
            length = len(match[0].encode("utf-16-le")) // 2
            box, _ = candidate.boundingBoxForRange_error_((start, length), None)
            if box is not None:
                words.append(word_bounds(match[0], box.boundingBox(), width, height))
        if not words:
            words = [word_bounds(text, observation.boundingBox(), width, height)]
        yield {"text": text, "words": words}


def read_image(path, badges):
    import objc
    import Vision
    from Foundation import NSURL
    from PIL import Image

    with Image.open(path) as image:
        width, height = image.size
    if max(width, height) > 10_000 or width * height > 30_000_000:
        return {"error": "dimensions"}

    with objc.autorelease_pool():
        handler = Vision.VNImageRequestHandler.alloc().initWithURL_options_(
            NSURL.fileURLWithPath_(str(path)), {}
        )
        request = Vision.VNRecognizeTextRequest.alloc().init()
        request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
        available, _ = request.supportedRecognitionLanguagesAndReturnError_(None)
        available = set(available or [])
        chinese = next((lang for lang in ("zh-Hans", "zh-Hant") if lang in available), None)
        english = "en-US" if "en-US" in available else None
        languages = [lang for lang in ((chinese,) if badges else (chinese, english)) if lang]
        if not languages:
            return {"error": "language"}

        passes = []
        for language in languages:
            request = Vision.VNRecognizeTextRequest.alloc().init()
            request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
            request.setRecognitionLanguages_([language])
            request.setUsesLanguageCorrection_(False)
            success, _ = handler.performRequests_error_([request], None)
            if success:
                passes.append({"language": language, "angle": 0,
                               "lines": list(recognized_lines(request.results() or [], width, height))})
        if not passes:
            return {"error": "image"}
        return {"width": width, "height": height, "passes": passes}


if __name__ == "__main__":
    result = read_image(Path(os.environ["MAOYAN_REPORT_OCR_IMAGE"]), os.environ.get("MAOYAN_REPORT_OCR_BADGES") == "1")
    print(json.dumps(result, ensure_ascii=True))
