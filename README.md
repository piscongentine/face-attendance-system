<p align="center"><img src="assets/hero.svg" alt="Face Attendance System: a face is scanned, encoded and marked present" width="100%"></p>

<p align="center">
<img alt="Python 3.13" src="https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white">
<img alt="OpenCV" src="https://img.shields.io/badge/OpenCV-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white">
<img alt="dlib face detection" src="https://img.shields.io/badge/dlib-face__detection-0E7490?style=for-the-badge">
<img alt="ArcFace on ONNX Runtime" src="https://img.shields.io/badge/ArcFace-ONNX_Runtime-7C3AED?style=for-the-badge&logo=onnx&logoColor=white">
<img alt="MySQL 8.4" src="https://img.shields.io/badge/MySQL-8.4-4479A1?style=for-the-badge&logo=mysql&logoColor=white">
<img alt="pandas" src="https://img.shields.io/badge/pandas-150458?style=for-the-badge&logo=pandas&logoColor=white">
<img alt="Tkinter" src="https://img.shields.io/badge/Tkinter-GUI-1F6FEB?style=for-the-badge">
</p>

Run a one-minute session with a webcam or phone camera. The system recognises registered students,
says their names, records attendance in MySQL and Excel, and can email absent students (off by default).
Students log in to see their month and download it as a PDF.

## The hybrid engine

<p align="center"><img src="assets/hybrid-engine.svg" alt="Training with HOG or CNN detection, then live matching with HOG" width="100%"></p>

"Hybrid" means training can use a slower, more careful detector while live sessions use a fast one.
Either way, the face is straightened using its eyes, nose and mouth, and **ArcFace** (ResNet-100) turns it
into a 512-number encoding. That makes training and live faces directly comparable.

| | `f` mode | `h` mode (hybrid) | Live session |
|---|---|---|---|
| **Face detector** | HOG | CNN | HOG |
| **Blurry photos** | Kept | Skipped | Not checked |
| **Best for** | Quick training | Difficult angles, sharp photos | Speed on a normal CPU |

A face is matched to the most similar stored encoding, and only if the cosine similarity is **0.45** or more.
Anyone else is shown as "Unknown". Recognition and speech run in the background, so the video stays smooth.

### How it performed

| Test | Correct person | Closest wrong person |
|---|---|---|
| 31 registered photos of 3 people | 0.69 or higher | 0.37 or lower |
| Live webcam, 1 person, 24 checks | 0.61 to 0.78 | Never matched |

These are small tests, so check the threshold on your own class before relying on it. Students need to
face the camera: with the head down, no face is found.

CNN runs on the CPU here and can take several seconds per photo.

## Screenshots

The live webcam pictures are published with the consent of the person shown. The other screenshots
use a drawn face, made-up names and made-up numbers. They were taken before the switch to ArcFace;
the windows look the same.

### Live on a webcam

| Registration guide | Recognised |
|:---:|:---:|
| <img src="assets/live-register.png" alt="Live webcam: face inside a green oval, Good: press SPACE to capture" height="320"> | <img src="assets/live-recognition.png" alt="Live webcam: recognised face in a green box with the student's name" height="320"> |

### 1. Register: get your face in the frame

The oval changes colour as you move. The guide is only on screen, never in the saved photo.

| No face | Off centre | Ready |
|:---:|:---:|:---:|
| <img src="assets/register-no-face.png" alt="Red oval: No face found, look at the camera"> | <img src="assets/register-move.png" alt="Orange oval: Move your face into the oval"> | <img src="assets/register-ready.png" alt="Green oval: Good, press SPACE to capture"> |

It also says "Come closer" when a face is too small, and "One person at a time" when it sees several.

### 2. Recognise: name on screen, attendance saved

<p align="center"><img src="assets/recognition.png" alt="Recognised face in a green box labelled Asha Demo" width="60%"></p>

### 3. Student dashboard

**Student login**

<img src="assets/dashboard-login.png" alt="Login window with roll number, password and month" width="100%">

**Monthly attendance**

<img src="assets/dashboard-attendance.png" alt="Attendance by day with an 88.24% total" width="100%">

<details><summary><b>Exported PDF report</b></summary><br><img src="assets/pdf-report.png" alt="PDF attendance report" width="70%"></details>

## Tech stack

| Layer | Technology |
|---|---|
| Camera and image processing | OpenCV |
| Face detection | `face_recognition`, dlib (HOG, CNN) |
| Face encoding | ArcFace ResNet-100 on ONNX Runtime |
| Storage | MySQL 8.4 |
| Logs and reports | pandas, openpyxl, ReportLab |
| Student dashboard | Tkinter |
| Voice and email | pyttsx3, Gmail SMTP |

## Project files

| File | Purpose |
|---|---|
| `face_engine.py` | Finds, straightens, encodes and matches faces |
| `config.py` | Shared settings, including `MATCH_THRESHOLD` |
| `setup_db.py` | Creates the MySQL tables |
| `register.py` | Registers students and trains encodings |
| `attendence_marker.py` | Runs live attendance |
| `admin.py`, `Studen_dashboard.py` | Admin menu and student dashboard |
| `verify.py` | Compares encodings with photo folders |

## Setup

For Windows with Python 3.13 and MySQL 8.4.

**1. Install**

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pip install --no-deps face_recognition
Copy-Item .env.example .env
```

**2. Add the ArcFace model.** It is too large for GitHub, so it is not included. Save an ArcFace ONNX model
as `model.onnx` in this folder, or set `ARCFACE_MODEL` in `.env` to its path. It must take a `1x3x112x112` RGB
face scaled to about -1 to 1 and return 512 numbers. Check the model's licence: many public ArcFace models
are for non-commercial research only.

<details><summary>SHA-256 of the model this was tested with</summary>

`4ab1d6435d639628a6f3e5008dd4f929edf4c4124b1a7169e1048f9fef534cdf`

</details>

**3. Create the database**, then put the same password in `.env`:

```sql
CREATE DATABASE face_recog CHARACTER SET utf8mb4;
CREATE USER 'face_app'@'localhost' IDENTIFIED BY 'choose-a-password';
GRANT ALL PRIVILEGES ON face_recog.* TO 'face_app'@'localhost';
```

**4. Create the tables**

```powershell
.venv\Scripts\python setup_db.py
```

## Daily use

| Step | Command | What it does |
|---|---|---|
| 1 | `python admin.py` | Add students, update subjects, then refresh attendance each month |
| 2 | `python register.py` | Capture photos and train encodings |
| 3 | `python attendence_marker.py` | Run a 60-second attendance session |
| 4 | `python Studen_dashboard.py` | View attendance and export a PDF |
| Check | `python verify.py` | Confirm encodings and photo folders match |

After changing the face model, run `register.py` and choose **3. Train all faces** again.

Dashboard logins are rows in the `login_student` table. Absence emails are off by default.
To use them, set `SEND_EMAILS=true`, `SMTP_USER` and `SMTP_PASSWORD` in `.env`.

## Privacy and limits

- Registered photos, encodings, attendance records and credentials are git-ignored and are not in this repository.
- Get consent before registering anyone's face.
- There is no liveness check, so a printed photo may be accepted.
- Dashboard passwords are stored in plain text. Hash them before any real deployment.
