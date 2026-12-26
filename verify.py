import os
import pickle

from config import ENCODINGS_FILE, REGISTER_DIR as REGISTER_CV_DIR

KNOWN_FACES_PATH = os.path.join(REGISTER_CV_DIR, ENCODINGS_FILE)

def load_known_faces():
    if not os.path.exists(KNOWN_FACES_PATH):
        print(f"[❌] {KNOWN_FACES_PATH} not found.")
        return [], []
    with open(KNOWN_FACES_PATH, "rb") as f:
        data = pickle.load(f)
        if not isinstance(data, tuple) or len(data) != 2:
            print("[❌] Invalid format in " + ENCODINGS_FILE)
            return [], []
        encodings, ids = data
        return encodings, ids

def list_student_folders():
    all_items = os.listdir(REGISTER_CV_DIR)
    return sorted([
        name for name in all_items
        if os.path.isdir(os.path.join(REGISTER_CV_DIR, name)) and not name.startswith(".") and name != "backups"
    ])

def verify():
    encodings, ids = load_known_faces()
    ids_set = set(ids)
    folders_set = set(list_student_folders())

    matched = ids_set & folders_set
    enc_only = ids_set - folders_set
    folder_only = folders_set - ids_set

    print("\n✅ VALID ROLL NUMBERS (encoding + folder):")
    for name in sorted(matched):
        print(f"   - {name}")

    print("\n❌ ENCODINGS WITHOUT FOLDERS:")
    for name in sorted(enc_only):
        print(f"   - {name}")

    print("\n📂 FOLDERS WITHOUT ENCODINGS:")
    for name in sorted(folder_only):
        print(f"   - {name}")

    print("\n🔍 Summary:")
    print(f"   Total encodings: {len(encodings)}")
    print(f"   Unique IDs in encodings: {len(ids_set)}")
    print(f"   Student folders found: {len(folders_set)}")
    print(f"   Matches: {len(matched)}")
    print(f"   Orphan encodings: {len(enc_only)}")
    print(f"   Unused folders: {len(folder_only)}")

if __name__ == "__main__":
    verify()
