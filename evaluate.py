"""Score the recognition system on the registered photos. Reads photos only; changes no records.

python evaluate.py          HOG detector: dlib against ArcFace, threshold, harder photos, speed
python evaluate.py --cnn    also try dlib's CNN detector (slow: several minutes on a CPU)

People are shown as A, B, C. Totals are saved in evaluation_results.json.
"""
import argparse
import json
import os
import time
from concurrent.futures import ProcessPoolExecutor

import cv2
import face_recognition
import numpy as np

import config
import face_engine

DLIB_LIMIT = 0.5  # the limit used before ArcFace


def load_photos():
    photos, people = [], []
    folders = [f for f in sorted(os.listdir(config.REGISTER_DIR))
               if os.path.isdir(os.path.join(config.REGISTER_DIR, f)) and not f.startswith("backups")]
    for folder in folders:
        path = os.path.join(config.REGISTER_DIR, folder)
        images = [cv2.imread(os.path.join(path, f)) for f in sorted(os.listdir(path))
                  if f.lower().endswith((".jpg", ".jpeg", ".png"))]
        images = [i for i in images if i is not None]
        if images:
            photos += images
            people += [chr(ord("A") + len(set(people)))] * len(images)
    return photos, np.array(people)


def detect_cnn(image):
    start = time.perf_counter()
    boxes = face_recognition.face_locations(cv2.cvtColor(image, cv2.COLOR_BGR2RGB), model="cnn")
    return boxes, time.perf_counter() - start


def pair_scores(encodings, people, cosine):
    """Similarity of every pair of photos (higher = more alike) and whether it is one person."""
    if cosine:
        table = encodings @ encodings.T
    else:
        table = -np.linalg.norm(encodings[:, None] - encodings[None], axis=2)
    i, j = np.triu_indices(len(people), 1)
    return table, table[i, j], people[i] == people[j]


def score(encodings, people, limit, cosine=True):
    table, pairs, same = pair_scores(encodings, people, cosine)
    limit = limit if cosine else -limit
    np.fill_diagonal(table, -np.inf)  # never match a photo with itself
    best = table.argmax(1)
    accepted = table.max(1) >= limit
    right = people[best] == people
    # Pretend each person is not registered: does anyone else's photo accept them?
    strangers = sum(table[k][people != people[k]].max() >= limit for k in range(len(people)))
    return {
        "photos": len(people),
        "right_name": int((accepted & right).sum()),
        "wrong_name": int((accepted & ~right).sum()),
        "unknown": int((~accepted).sum()),
        "stranger_given_a_name": int(strangers),
        "false_accepts": int((pairs[~same] >= limit).sum()), "different_pairs": int((~same).sum()),
        "false_rejects": int((pairs[same] < limit).sum()), "same_pairs": int(same.sum()),
    }


def held_out_threshold(encodings, people):
    """Choose the limit without one person, then test only on pairs that include that person."""
    _, pairs, same = pair_scores(encodings, people, True)
    i, j = np.triu_indices(len(people), 1)
    rows = {}
    for person in sorted(set(people)):
        new = (people[i] == person) | (people[j] == person)
        limit = (pairs[~new & same].min() + pairs[~new & ~same].max()) / 2
        rows[person] = {"limit": round(float(limit), 3),
                        "false_accepts": int((pairs[new & ~same] >= limit).sum()), "different_pairs": int((new & ~same).sum()),
                        "false_rejects": int((pairs[new & same] < limit).sum()), "same_pairs": int((new & same).sum())}
    return rows


def harder_versions():
    def rotate(im, angle):
        h, w = im.shape[:2]
        return cv2.warpAffine(im, cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1), (w, h))

    def cover(im, box):
        top, right, bottom, left = box
        im = im.copy()
        im[(top + bottom) // 2 + (bottom - top) // 10:bottom + (bottom - top) // 6, left:right] = (200, 160, 120)
        return im

    return {
        "original": lambda im, box: im,
        "40% light": lambda im, box: (im * 0.4).astype(np.uint8),
        "15% light": lambda im, box: (im * 0.15).astype(np.uint8),
        "blurred": lambda im, box: cv2.GaussianBlur(im, (0, 0), 4),
        "camera noise": lambda im, box: np.clip(im + np.random.default_rng(0).normal(0, 30, im.shape), 0, 255).astype(np.uint8),
        "quarter size": lambda im, box: cv2.resize(im, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA),
        "head tilted 25°": lambda im, box: rotate(im, 25),
        "lower face covered": cover,
    }


def test_one_change(name, photos, boxes, people, encodings):
    change = harder_versions()[name]
    kinds = ("right", "wrong", "unknown", "no_face")
    row = {f"{kind}{when}": 0 for when in ("", "_with_filter") for kind in kinds}
    for k, (photo, box) in enumerate(zip(photos, boxes)):
        others = np.arange(len(people)) != k  # the original of this photo is left out

        def result(faces):
            if not faces:
                return "no_face"
            answer = face_engine.identify(faces[0][1], encodings[others], people[others])
            return "unknown" if answer is None else "right" if answer == people[k] else "wrong"

        image = change(photo, box)
        faces = face_engine.find_faces(image, retry=False)
        row[result(faces)] += 1
        # The filter only runs when the first try finds nothing
        row[result(faces or face_engine.find_faces(image)) + "_with_filter"] += 1
    return row


def test_harder_photos(photos, boxes, people, encodings):
    with ProcessPoolExecutor(max_workers=3) as pool:
        jobs = {name: pool.submit(test_one_change, name, photos, boxes, people, encodings) for name in harder_versions()}
        return {name: job.result() for name, job in jobs.items()}


def time_stages(photos, encodings, people):
    stages = {"HOG detection": [], "landmarks, alignment and ArcFace": [], "compare with saved faces": []}
    for photo in photos:
        rgb = cv2.cvtColor(photo, cv2.COLOR_BGR2RGB)
        t0 = time.perf_counter()
        boxes = face_recognition.face_locations(rgb)
        t1 = time.perf_counter()
        encoding = face_engine._encode(rgb, face_recognition.face_landmarks(rgb, boxes)[0])
        t2 = time.perf_counter()
        face_engine.identify(encoding, encodings, people)
        t3 = time.perf_counter()
        for stage, seconds in zip(stages, (t1 - t0, t2 - t1, t3 - t2)):
            stages[stage].append(seconds * 1000)
    return {stage: {"median_ms": round(float(np.median(v)), 2), "slowest_5_percent_ms": round(float(np.percentile(v, 95)), 2)}
            for stage, v in stages.items()}


def encode_all(photos, people, boxes):
    """Keep photos with exactly one face, so a wrong face can never get a person's label."""
    keep, arc, dlib = [], [], []
    for k, found in enumerate(boxes):
        if len(found) != 1:
            continue
        rgb = cv2.cvtColor(photos[k], cv2.COLOR_BGR2RGB)
        encoding = face_engine._encode(rgb, face_recognition.face_landmarks(rgb, found)[0])
        if encoding is not None:
            keep.append(k)
            arc.append(encoding)
            dlib.append(face_recognition.face_encodings(rgb, found)[0])
    return keep, np.array(arc), np.array(dlib), people[keep]


def show(title, rows):
    print(f"\n{title}")
    columns = list(next(iter(rows.values())))
    print("  " + "".ljust(34) + "  ".join(c.replace("_", " ") for c in columns))
    for name, row in rows.items():
        print("  " + name.ljust(34) + "  ".join(str(row[c]).rjust(len(c)) for c in columns))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cnn", action="store_true", help="also test dlib's CNN detector (slow)")
    args = parser.parse_args()

    photos, people = load_photos()
    if len(set(people)) < 2:
        raise SystemExit("❌ Register at least two people first.")
    boxes = [face_recognition.face_locations(cv2.cvtColor(p, cv2.COLOR_BGR2RGB)) for p in photos]
    keep, arc, dlib, names = encode_all(photos, people, boxes)
    used = [photos[k] for k in keep]
    speed = time_stages(used, arc, names)  # first, while nothing else is running
    results = {
        "dataset": {p: {"photos": int((people == p).sum()), "usable": int((names == p).sum())} for p in sorted(set(people))},
        "threshold": config.MATCH_THRESHOLD,
        "same_photos_comparison": {"dlib, limit 0.6": score(dlib, names, 0.6, False),
                                   f"dlib, limit {DLIB_LIMIT}": score(dlib, names, DLIB_LIMIT, False),
                                   f"ArcFace, limit {config.MATCH_THRESHOLD}": score(arc, names, config.MATCH_THRESHOLD)},
        "limit_chosen_without_this_person": held_out_threshold(arc, names),
        "harder_photos": test_harder_photos(used, [boxes[k][0] for k in keep], names, arc),
        "speed": speed,
    }
    if args.cnn:
        with ProcessPoolExecutor(max_workers=3) as pool:  # each worker needs a lot of memory
            found, seconds = zip(*pool.map(detect_cnn, photos))
        cnn_keep, cnn_arc, _, cnn_names = encode_all(photos, people, found)
        results["detectors"] = {
            name: {"exactly_one_face": sum(len(b) == 1 for b in d), "no_face": sum(len(b) == 0 for b in d),
                   "more_than_one": sum(len(b) > 1 for b in d)} for name, d in (("HOG", boxes), ("CNN", found))}
        results["cnn_detector_then_arcface"] = {"CNN detector + ArcFace": score(cnn_arc, cnn_names, config.MATCH_THRESHOLD)}
        results["cnn_seconds_per_photo_3_at_once"] = round(float(np.median(seconds)), 2)

    for key, value in results.items():
        if isinstance(value, dict):
            show(key.replace("_", " ").upper(), value)
        else:
            print(f"\n{key.replace('_', ' ').upper()}: {value}")
    with open(config.BASE_DIR / "evaluation_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=1, ensure_ascii=False)
    print("\nSmall set of people: these scores show the pipeline works, not real-world accuracy.")


if __name__ == "__main__":
    main()
