import os
import cv2
import numpy as np
import face_recognition
import threading
import pickle
import datetime
import pandas as pd
import time
from tkinter import simpledialog, Tk
from pathlib import Path
import pyttsx3
import config
from tqdm import tqdm  # ✅ Progress bar for training

tts_lock = threading.Lock()

def speak(text):
    def _speak():
        # Windows speech is tied to the thread that creates it, so build the engine here
        with tts_lock:
            try:
                engine = pyttsx3.Engine()
                engine.say(text)
                engine.runAndWait()
            except Exception as e:
                print(f"[TTS] Skipped speaking '{text}': {e}")
    # daemon: a stuck voice must never stop the program from exiting
    threading.Thread(target=_speak, daemon=True).start()

# Paths
register_path = config.REGISTER_DIR
known_faces_path = os.path.join(register_path, "known_faces.pkl")
backup_dir = os.path.join(register_path, "backups")
log_path = os.path.join(register_path, "Face data.xlsx")

os.makedirs(register_path, exist_ok=True)
os.makedirs(backup_dir, exist_ok=True)

# Helper functions
def get_face_encodings(image, mode="hog"):
    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    boxes = face_recognition.face_locations(rgb, model=mode)
    return face_recognition.face_encodings(rgb, boxes)

def is_image_valid(image):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    return cv2.Laplacian(gray, cv2.CV_64F).var() > 100

def draw_frame_guide(frame):
    """Return a copy of the frame with a face guide; the saved photo stays clean."""
    view = frame.copy()
    h, w = frame.shape[:2]
    center, axes = (w // 2, h // 2), (int(h * 0.27), int(h * 0.38))

    # Half size keeps the preview responsive
    small = cv2.cvtColor(cv2.resize(frame, (0, 0), fx=0.5, fy=0.5), cv2.COLOR_BGR2RGB)
    faces = [[v * 2 for v in loc] for loc in face_recognition.face_locations(small)]

    color = (0, 170, 255)
    if not faces:
        message, color = "No face found: look at the camera", (60, 60, 230)
    elif len(faces) > 1:
        message = "One person at a time"
    else:
        top, right, bottom, left = faces[0]
        dx = ((left + right) / 2 - center[0]) / axes[0]
        dy = ((top + bottom) / 2 - center[1]) / axes[1]
        if dx * dx + dy * dy > 0.15:
            message = "Move your face into the oval"
        elif bottom - top < h * 0.22:
            message = "Come closer"
        else:
            message, color = "Good: press SPACE to capture", (80, 200, 60)

    cv2.ellipse(view, center, axes, 0, 0, 360, color, 3)
    for top, right, bottom, left in faces:
        cv2.rectangle(view, (left, top), (right, bottom), color, 1)
    cv2.rectangle(view, (0, h - 44), (w, h), (25, 25, 25), -1)
    cv2.putText(view, message, (16, h - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2, cv2.LINE_AA)
    return view

def register_new_student():
    root = Tk(); root.withdraw()
    name = simpledialog.askstring("Input", "Enter student name:")
    roll_no = simpledialog.askstring("Input", "Enter roll number:")
    if not name or not roll_no:
        print("❌ Registration cancelled."); return

    folder = os.path.join(register_path, roll_no)
    os.makedirs(folder, exist_ok=True)

    cap = cv2.VideoCapture(0)
    print("Press SPACE to capture, Q to quit, ESC to cancel registration...")
    count = 0

    while True:
        ret, frame = cap.read()
        if not ret: break

        cv2.imshow("Registering Face", draw_frame_guide(frame))
        key = cv2.waitKey(1)

        if key == 27:
            print("❌ Registration cancelled."); break
        elif key == ord("q"):
            print("✅ Done capturing."); break
        elif key == 32:
            img_path = os.path.join(folder, f"{name}_{count}.jpg")
            cv2.imwrite(img_path, frame)
            count += 1
            print(f"Captured image {count}")

    cap.release(); cv2.destroyAllWindows()
    print(f"🎓 Captured {count} images for {name} ({roll_no}).")

def register_from_existing_folder():
    root = Tk(); root.withdraw()
    path = simpledialog.askstring("Input", "Enter full path to folder with quotes:")
    if not path or not os.path.isdir(path):
        print("❌ Invalid folder path."); return

    name = simpledialog.askstring("Input", "Enter student name:")
    roll_no = simpledialog.askstring("Input", "Enter roll number:")
    if not name or not roll_no:
        print("❌ Registration cancelled."); return

    dest = os.path.join(register_path, roll_no)
    os.makedirs(dest, exist_ok=True)

    count = 0
    for file in os.listdir(path):
        if file.lower().endswith((".jpg", ".jpeg", ".png")):
            src = os.path.join(path, file)
            dst = os.path.join(dest, f"{name}_{count}.jpg")
            cv2.imwrite(dst, cv2.imread(src))
            count += 1

    print(f"📁 {count} images copied to {dest}.")

def train_folder(folder_path, encodings, ids, mode, progress_list, index):
    count = 0
    image_files = [file for file in os.listdir(folder_path) if file.lower().endswith((".jpg", ".jpeg", ".png"))]
    for file in tqdm(image_files, desc=f"Training {os.path.basename(folder_path)}", position=index):
        img_path = os.path.join(folder_path, file)
        image = cv2.imread(img_path)
        if image is None: continue
        if mode == "h" and not is_image_valid(image): continue

        try:
            faces = get_face_encodings(image, "cnn" if mode == "h" else "hog")
            for face_encoding in faces:
                encodings.append(face_encoding)
                ids.append(os.path.basename(folder_path))
                count += 1
        except Exception as e:
            print(f"⚠️ Error in {img_path}: {e}")
    progress_list[index] = 1
    speak(f"{os.path.basename(folder_path)} trained.")

def train_all_faces():
    if os.path.exists(known_faces_path):
        os.remove(known_faces_path)
        print("🗑️ Old known_faces.pkl deleted.")

    folders = [f for f in os.listdir(register_path)
               if os.path.isdir(os.path.join(register_path, f)) and not f.startswith("backups")]

    encodings, ids = [], []
    threads, progress = [], [0] * len(folders)
    folder_modes = {}

    for folder in folders:
        folder_path = os.path.join(register_path, folder)
        images = [img for img in os.listdir(folder_path) if img.lower().endswith((".jpg", ".jpeg", ".png"))]
        if not images:
            print(f"{folder} ➤ Skipped (No valid images)")
            progress[folders.index(folder)] = 1
            continue
        mode = input(f"📸 Enter mode for {folder} — 'h' for hybrid, 'f' for HOG: ").strip().lower()
        if mode not in ("h", "f"): mode = "f"
        folder_modes[folder] = mode

    for i, folder in enumerate(folders):
        if progress[i] == 1: continue
        folder_path = os.path.join(register_path, folder)
        mode = folder_modes.get(folder, "f")
        t = threading.Thread(target=train_folder, args=(folder_path, encodings, ids, mode, progress, i))
        t.start()
        threads.append(t)

    for t in threads: t.join()

    with open(known_faces_path, "wb") as f:
        pickle.dump((encodings, ids), f)

    print(f"\n✅ Training complete. {len(encodings)} encodings saved to known_faces.pkl")
    speak("Training completed successfully.")

    data = {"Roll No": ids, "Total Encodings": [ids.count(i) for i in ids]}
    df = pd.DataFrame(data).drop_duplicates(subset=["Roll No"])
    df.to_excel(log_path, index=False)
    print(f"🗂️ Log saved to {log_path}")

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = os.path.join(backup_dir, f"known_faces_backup_{timestamp}.pkl")
    with open(backup_path, "wb") as f:
        pickle.dump((encodings, ids), f)
    print(f"📦 Backup saved to {backup_path}")

def train_single_student():
    root = Tk(); root.withdraw()
    roll_no = simpledialog.askstring("Input", "Enter roll number to train:")
    folder_path = os.path.join(register_path, roll_no)
    if not os.path.exists(folder_path):
        print("❌ Folder not found.")
        return

    mode = input(f"📸 Enter mode for {roll_no} — 'h' for hybrid, 'f' for HOG: ").strip().lower()
    if mode not in ("h", "f"): mode = "f"

    encodings, ids = [], []
    progress = [0]
    t = threading.Thread(target=train_folder, args=(folder_path, encodings, ids, mode, progress, 0))
    t.start()
    t.join()

    if os.path.exists(known_faces_path):
        with open(known_faces_path, "rb") as f:
            old_enc, old_ids = pickle.load(f)
        encodings = old_enc + encodings
        ids = old_ids + ids

    with open(known_faces_path, "wb") as f:
        pickle.dump((encodings, ids), f)

    print(f"\n✅ Training done for {roll_no}. Total encodings now: {len(encodings)}")
    speak(f"Training done for {roll_no}")

def delete_or_update_student_folder():
    root = Tk(); root.withdraw()
    roll = simpledialog.askstring("Input", "Enter roll number to delete or update:")
    folder = os.path.join(register_path, roll)
    if not os.path.exists(folder):
        print("❌ Folder does not exist.")
        return

    choice = simpledialog.askstring("Input", "Type 'd' to delete, 'u' to update with new images:")
    if choice == "d":
        for file in os.listdir(folder):
            os.remove(os.path.join(folder, file))
        os.rmdir(folder)
        print(f"🗑️ Deleted folder: {folder}")
    elif choice == "u":
        path = simpledialog.askstring("Input", "Enter full path to new folder with quotes:")
        if os.path.exists(path):
            for file in os.listdir(path):
                if file.lower().endswith((".jpg", ".jpeg", ".png")):
                    dst = os.path.join(folder, file)
                    cv2.imwrite(dst, cv2.imread(os.path.join(path, file)))
            print(f"📂 Updated {roll}'s folder.")
        else:
            print("❌ Path invalid.")
    else:
        print("⚠️ Cancelled.")

def main():
    while True:
        speak("Welcome to the Face Registration and Training System.")
        print("\n🔵 FACE REGISTRATION & TRAINING MENU 🔵")
        print("1. Register via camera")
        print("2. Register via existing folder")
        print("3. Train all faces")
        print("4. Train specific student (manual)")
        print("5. Delete/Update student folder")
        print("6. Exit")
        choice = input("Choose an option: ")

        if choice == "1": register_new_student()
        elif choice == "2": register_from_existing_folder()
        elif choice == "3": train_all_faces()
        elif choice == "4": train_single_student()
        elif choice == "5": delete_or_update_student_folder()
        elif choice == "6": break
        else: print("❌ Invalid input.")

if __name__ == "__main__":
    main()



