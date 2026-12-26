<p align="center"><img src="assets/hero.svg" alt="Face Attendance System: a face is scanned, encoded and marked present" width="100%"></p>

<p align="center">
<img alt="Python 3.13" src="https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white">
<img alt="OpenCV" src="https://img.shields.io/badge/OpenCV-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white">
<img alt="dlib face recognition" src="https://img.shields.io/badge/dlib-face__recognition-0E7490?style=for-the-badge">
<img alt="MySQL 8.4" src="https://img.shields.io/badge/MySQL-8.4-4479A1?style=for-the-badge&logo=mysql&logoColor=white">
<img alt="pandas" src="https://img.shields.io/badge/pandas-150458?style=for-the-badge&logo=pandas&logoColor=white">
<img alt="Tkinter" src="https://img.shields.io/badge/Tkinter-GUI-1F6FEB?style=for-the-badge">
</p>

Run a one-minute session with a webcam or phone camera. The system recognises registered students,
says their names, records attendance in MySQL and Excel, and can email the students who were absent.
Students log in to see their month and download it as a PDF.

## The hybrid engine

<p align="center"><img src="assets/hybrid-engine.svg" alt="Training with HOG or CNN detection, then live matching with HOG" width="100%"></p>

"Hybrid" means training can use a slower, more careful detector while live sessions use a fast one.
Both produce the same kind of 128-number encoding, so they can be compared directly.

| | `f` mode | `h` mode (hybrid) | Live session |
|---|---|---|---|
| **Face detector** | HOG | CNN | HOG |
| **Blurry photos** | Kept | Skipped | Not checked |
| **Best for** | Quick training | Difficult angles, sharp photos | Speed on a normal CPU |

A face is matched to the closest stored encoding, and only if the distance is below **0.5**.
Anyone else is shown as "Unknown". CNN runs on the CPU here and can take several seconds per photo.

## Screenshots

The live webcam pictures are published with the consent of the person shown. The other screenshots
use a drawn face, made-up names and made-up numbers.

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
| Face detection and encoding | `face_recognition`, dlib (HOG, CNN, ResNet) |
| Storage | MySQL 8.4 |
| Logs and reports | pandas, openpyxl, ReportLab |
| Student dashboard | Tkinter |
| Voice and email | pyttsx3, Gmail SMTP |

## Setup

For Windows with Python 3.13 and MySQL 8.4.

**1. Install**

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pip install --no-deps face_recognition
Copy-Item .env.example .env
```

**2. Create the database**, then put the same password in `.env`:

```sql
CREATE DATABASE face_recog CHARACTER SET utf8mb4;
CREATE USER 'face_app'@'localhost' IDENTIFIED BY 'choose-a-password';
GRANT ALL PRIVILEGES ON face_recog.* TO 'face_app'@'localhost';
```

**3. Create the tables**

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

Dashboard logins are rows in the `login_student` table. Absence emails stay off until
`SMTP_USER` and `SMTP_PASSWORD` are set in `.env`.

## Privacy and limits

- Registered photos, encodings, attendance records and credentials are git-ignored and are not in this repository.
- Get consent before registering anyone's face.
- There is no liveness check, so a printed photo may be accepted.
- Dashboard passwords are stored in plain text. Hash them before any real deployment.
