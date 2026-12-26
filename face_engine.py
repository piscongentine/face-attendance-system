"""Find faces with dlib and turn each one into a 512-number ArcFace encoding."""
import os
import threading

import cv2
import face_recognition
import numpy as np
import onnxruntime as ort

import config

ENCODING_SIZE = 512
# Where ArcFace expects the eyes, nose and mouth corners in a 112x112 crop
TEMPLATE = np.float32([[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366],
                       [41.5493, 92.3655], [70.7299, 92.2041]])
_session = None
_lock = threading.Lock()


def _model():
    global _session
    with _lock:
        if _session is None:
            if not os.path.exists(config.MODEL_PATH):
                raise SystemExit(f"❌ ArcFace model not found: {config.MODEL_PATH} (see README)")
            _session = ort.InferenceSession(config.MODEL_PATH, providers=["CPUExecutionProvider"])
        return _session


def _encode(rgb, marks):
    points = np.float32([np.mean(marks["left_eye"], axis=0), np.mean(marks["right_eye"], axis=0),
                         marks["nose_tip"][2], marks["top_lip"][0], marks["top_lip"][6]])
    matrix, _ = cv2.estimateAffinePartial2D(points, TEMPLATE, method=cv2.LMEDS)
    if matrix is None:
        return None
    crop = cv2.warpAffine(rgb, matrix, (112, 112)).astype(np.float32)
    blob = ((crop - 127.5) / 128).transpose(2, 0, 1)[None]
    session = _model()
    encoding = session.run(None, {session.get_inputs()[0].name: blob})[0].ravel()
    return encoding / np.linalg.norm(encoding)


def find_faces(image, detector="hog"):
    """Return [(location, encoding)] for a BGR image."""
    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    locations = face_recognition.face_locations(rgb, model=detector)
    if not locations:
        return []
    landmarks = face_recognition.face_landmarks(rgb, locations)
    pairs = ((loc, _encode(rgb, marks)) for loc, marks in zip(locations, landmarks))
    return [(loc, enc) for loc, enc in pairs if enc is not None]


def identify(encoding, known_encodings, known_ids):
    """Return the closest student's roll number, or None if nobody is similar enough."""
    if len(known_ids) == 0:
        return None
    scores = np.asarray(known_encodings) @ encoding
    best = int(np.argmax(scores))
    return known_ids[best] if scores[best] >= config.MATCH_THRESHOLD else None
