"""YOLOX object detection and local, explicitly enrolled face matching."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from models.assistant_assets import ASSETS


MODEL_DIR = ASSETS / "vision"
INPUT_SIZE = 640
FACE_THRESHOLD = 0.45
COCO = (
    "person,bicycle,car,motorcycle,airplane,bus,train,truck,boat,traffic light,fire hydrant,stop sign,"
    "parking meter,bench,bird,cat,dog,horse,sheep,cow,elephant,bear,zebra,giraffe,backpack,umbrella,"
    "handbag,tie,suitcase,frisbee,skis,snowboard,sports ball,kite,baseball bat,baseball glove,skateboard,"
    "surfboard,tennis racket,bottle,wine glass,cup,fork,knife,spoon,bowl,banana,apple,sandwich,orange,"
    "broccoli,carrot,hot dog,pizza,donut,cake,chair,couch,potted plant,bed,dining table,toilet,tv,laptop,"
    "mouse,remote,keyboard,cell phone,microwave,oven,toaster,sink,refrigerator,book,clock,vase,scissors,"
    "teddy bear,hair drier,toothbrush"
).split(",")


@dataclass(frozen=True)
class Detection:
    label: str
    score: float
    xyxy: tuple[int, int, int, int]
    source: str = "YOLOX"


def image_rgb(path: Path) -> np.ndarray:
    with Image.open(path) as image:
        if image.width * image.height > 32_000_000:
            raise ValueError("Scegli un'immagine con meno di 32 megapixel.")
        return np.array(ImageOps.exif_transpose(image).convert("RGB"))


def simulated_ball(rgb: np.ndarray) -> Detection | None:
    """Detect the orange sphere from Pollen's scene_ball RGB image."""
    import cv2

    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    mask = cv2.inRange(hsv, (6, 135, 80), (27, 255, 255))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for contour in sorted(contours, key=cv2.contourArea, reverse=True):
        area = cv2.contourArea(contour)
        if area < 90:
            break
        x, y, w, h = cv2.boundingRect(contour)
        perimeter = cv2.arcLength(contour, True)
        circularity = 4 * np.pi * area / (perimeter * perimeter)
        if circularity >= 0.70 and 0.76 <= w / h <= 1.30:
            return Detection("palla", float(circularity), (x, y, x + w, y + h), "Colore e forma")
    return None


def intersection_over_union(a, b) -> float:
    overlap = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    return overlap / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - overlap)


class Vision:
    def __init__(self) -> None:
        self.net = None
        self.detector = self.recognizer = None
        grids, scales = [], []
        for stride in (8, 16, 32):
            axis = np.arange(INPUT_SIZE // stride)
            grid = np.column_stack([value.ravel() for value in np.meshgrid(axis, axis)])
            grids.append(grid)
            scales.append(np.full((len(grid), 1), stride, dtype=np.float32))
        self.grid = np.concatenate(grids)
        self.stride = np.concatenate(scales)

    def detect(self, rgb: np.ndarray) -> list[Detection]:
        import cv2

        if self.net is None:
            self.net = cv2.dnn.readNetFromONNX(str(MODEL_DIR / "object_detection_yolox_2022nov.onnx"))
        height, width = rgb.shape[:2]
        scale = INPUT_SIZE / max(height, width)
        size = (max(1, int(width * scale)), max(1, int(height * scale)))
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        image = np.full((INPUT_SIZE, INPUT_SIZE, 3), 114, dtype=np.uint8)
        # Letterbox anchored at top left, as in the published YOLOX model demo.
        image[:size[1], :size[0]] = cv2.resize(bgr, size)
        self.net.setInput(cv2.dnn.blobFromImage(image))
        rows = self.net.forward()[0]
        probability = rows[:, 4:5] * rows[:, 5:]
        labels = probability.argmax(axis=1)
        scores = probability[np.arange(len(rows)), labels]
        mask = scores >= 0.32
        size_px = np.exp(rows[mask, 2:4]) * self.stride[mask] / scale
        center = (rows[mask, :2] + self.grid[mask]) * self.stride[mask] / scale
        boxes = np.column_stack((center - size_px / 2, size_px))
        scores, labels = scores[mask], labels[mask]
        keep = cv2.dnn.NMSBoxesBatched(boxes.tolist(), scores.tolist(), labels.tolist(), 0.32, 0.45)
        detections = []
        for index in keep[:30]:
            x, y, w, h = boxes[index]
            rect = tuple(round(v) for v in np.clip([x, y, x + w, y + h], 0, [width, height] * 2))
            if rect[2] > rect[0] and rect[3] > rect[1]:
                detections.append(Detection(COCO[labels[index]], float(scores[index]), rect))
        return detections

    def face_embeddings(self, rgb: np.ndarray) -> list[tuple[tuple[int, int, int, int], np.ndarray]]:
        import cv2

        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        height, width = bgr.shape[:2]
        ratio = min(1.0, 960 / max(height, width))
        if ratio < 1:
            bgr = cv2.resize(bgr, (round(width * ratio), round(height * ratio)), interpolation=cv2.INTER_AREA)
        img_size = (bgr.shape[1], bgr.shape[0])
        if self.detector is None:
            self.detector = cv2.FaceDetectorYN.create(
                str(MODEL_DIR / "face_detection_yunet_2023mar.onnx"), "", img_size, 0.86, 0.3, 100,
            )
            self.recognizer = cv2.FaceRecognizerSF.create(
                str(MODEL_DIR / "face_recognition_sface_2021dec.onnx"), "",
            )
        self.detector.setInputSize(img_size)
        _, faces = self.detector.detect(bgr)
        if faces is None:
            return []
        embeddings = []
        for face in faces[:12]:
            x, y, w, h = face[:4] / ratio
            box = tuple(round(v) for v in np.clip([x, y, x + w, y + h], 0, [width, height] * 2))
            crop = self.recognizer.alignCrop(bgr, face)
            vector = self.recognizer.feature(crop).ravel()
            norm = np.linalg.norm(vector)
            if norm > 0 and np.isfinite(norm):
                embeddings.append((box, vector / norm))
        return embeddings

    def analyze(self, rgb: np.ndarray, known: dict[str, np.ndarray], *, ball_scene: bool = False) -> list[Detection]:
        result = self.detect(rgb)
        if ball_scene and (ball := simulated_ball(rgb)) is not None:
            result = [item for item in result if intersection_over_union(item.xyxy, ball.xyxy) < 0.5]
            result.insert(0, ball)
        if known:
            for box, vector in self.face_embeddings(rgb):
                score, name = max((float(vector @ feature), name) for name, feature in known.items())
                result.append(Detection(name if score >= FACE_THRESHOLD else "Volto non associato", score, box,
                                        "SFace"))
        return result
