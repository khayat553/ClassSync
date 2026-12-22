# Update — 19 November 2026

Teacher submission tracking, correct/wrong quiz breakdowns, configurable written-answer checking, and whole-class photo attendance are now included. See TEACHER_UPGRADE.md for installation, algorithms, limitations and use.

Validation: 35 automated tests passed; existing desktop/mobile browser smoke and new teacher UI browser checks passed with no JS errors; supplied-photo import and synthetic five-face composite checks passed. Live classroom/camera accuracy remains unverified. Earlier test notes below describe the preceding release.

# Smart TA — Academic workspace

A runnable FYP application with a Python/Flask backend, SQLAlchemy database layer, responsive HTML/CSS/ES-module JavaScript frontend, and real OpenCV YuNet/SFace integration. All example students and records are synthetic. Nothing is sent to an external AI service by default.

## Run on Windows

Install **Python 3.12**. Extract this project, open PowerShell in `smart-ta`, then:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe server\seed.py
.\.venv\Scripts\python.exe server\app.py
```

Open **http://127.0.0.1:8000**. Keep the terminal running. Ctrl+C stops the server.
If your PowerShell policy permits local scripts, `./start.ps1` performs the same steps.
Do not open `index.html` directly: authentication and data require the server.

On macOS/Linux: `bash start.sh` (Python 3.12 recommended).

| Role | Email | Demo password |
|---|---|---|
| Teacher, SQA and DBMS | teacher@smartta.test | SmartTA-Demo-2026! |
| Teacher, Web Development | teacher2@smartta.test | SmartTA-Demo-2026! |
| Student, all three courses | student@smartta.test | SmartTA-Demo-2026! |

Additional students use `student2@smartta.test` through `student24@smartta.test` with the same demo password. These are deliberately public demo credentials, not production accounts. The seed script runs only when the users table is empty. It never resets an existing database.

## What works

- Signed HTTP-only session cookies, CSRF protection, scrypt password hashing, login throttling, logout, password changes and invalidation of other sessions after password changes.
- Teacher ownership checks on every course resource; student access limited to enrolled courses and their own submissions, grades and attendance. No public role-selecting signup.
- Course creation, syllabus editing and plain-text import, student creation and enrollment. New student passwords are randomly generated and displayed once.
- Teaching sessions, manual present/absent marking and corrections, closing sessions, per-course and session-weighted overall percentages. Only closed sessions on/after enrollment count; unmarked students are absent when a session closes. Future sessions cannot be marked or closed.
- Consented face enrollment, embedding deletion, one-face detection, supervised teacher scanning, cosine matching, rejection thresholds and duplicate prevention. Original frames are not persisted. No biometric records are seeded.
- Offline syllabus-based MCQ/assignment generation, plus an optional real Ollama HTTP adapter. Draft review/edit/publish, server-side MCQ grading, written submissions, teacher grade approval and feedback.
- Activity log for course, assessment, attendance, biometric and grading operations.

## Demo walkthrough

1. Sign in as the first teacher. Overview shows two courses; My courses shows the syllabus and roster.
2. Assessment studio → Generate assessment → use Offline, four questions → Generate draft. Review the answers/evidence, optionally edit, then Approve & publish.
3. Sign out and sign in as the student. My assessments → Open → answer → Submit. The score is calculated on the server; the browser never receives the answer key.
4. Generate a written assignment with the teacher, publish it, and submit as the student. Teacher → Review submissions → enter score/feedback → Approve grade. The student then sees the approved result.
5. Attendance → New session → today's date → Manage session. Mark students, then Close session. Percentages update on the next view load. Closed sessions can be manually corrected, and changes are audited.
6. For face scanning, enroll a consenting student under My account with the instructor present. Sign in as the teacher, create today's session and use the camera scanner. Use manual attendance if recognition is uncertain.

## AI engines and limitations

**Offline** is a transparent extractive/template generator, not a neural language model. It works immediately without keys, downloads or internet. Syllabus format is one `Term: definition` line per concept, at least four distinct terms. Each question includes an exact source quote. It samples distinct facts and distractors. Offline quiz difficulty changes wording only; it does not establish exam-level cognitive difficulty. Assignment difficulty changes the requested task.

**Ollama** performs real local LLM generation through `/api/chat`. Install Ollama from its official source, run `ollama pull qwen2.5:3b`, then run `ollama serve` if the installed app is not already serving. Choose Ollama in the UI. No API key is needed. Configure a different installed model with `OLLAMA_MODEL`, and the server URL with `OLLAMA_URL`. JSON shape, answer validity and verbatim evidence are validated before saving. A source quote alone does not prove pedagogical correctness: review every question. Model failures return an error, not a simulated success. This environment tested the adapter contract with a local HTTP fixture; real LLM inference was not run.

Written answers are **graded by the instructor**. The system does not claim to provide validated AI essay scoring, and never executes student code.

## Facial recognition

The download package includes `models/yunet.onnx` and `models/sface.onnx`, model-source/hash manifest and their licenses. If models are missing, run:

```powershell
.\.venv\Scripts\python.exe scripts/download_models.py
```

Camera access requires localhost or HTTPS and browser permission. One face at a time, at least 80 pixels across. Default cosine threshold is 0.50 with a 0.08 best-vs-second-best margin; set `FACE_THRESHOLD` to tune on a separate consented dataset. These are demo settings, not a measured guarantee. The model check below accepts a real image path and never stores embeddings:

```text
python scripts/check_face_models.py path/to/consented-face.jpg
python scripts/evaluate_faces.py pairs.csv --threshold 0.50
```

Evaluation CSV headers are `image_a,image_b,same_person`; labels are 1 for genuine pairs and 0 for different people. Paths are relative to the CSV. Use separate consented calibration and held-out test sets, varied lighting and camera distances, and report false acceptance/rejection rates and unusable pairs. Do not generate fictitious accuracy numbers.

**No liveness/spoof detection is implemented.** A photograph may fool recognition. This is a supervised FYP demonstration, not an unattended or high-stakes attendance deployment. Self-enrollment must be supervised to prevent a student enrolling someone else's face. Manual attendance is available without biometric participation. Embeddings are sensitive and are stored in the database without application-layer encryption; protect the host/database, restrict access, define retention and obtain institutional approval before real deployment.

## Data and MySQL

The default is SQLite in `instance/smart_ta.db`, so no separate database server is needed for the first run. The same SQLAlchemy models support **MySQL**, and `data/schema.mysql.sql` contains the complete schema. MongoDB is not used.

Generated records: 2 teachers, 24 students, 3 courses, 72 enrollments, 18 closed sessions and 432 attendance logs. `data/syllabus_templates.json` contains three full subject templates. `scripts/generate_data.py` regenerates the JSON fixtures; `seed.py` ingests them into an empty database and creates three published sample quizzes. A rerun leaves existing data intact.

For MySQL with Docker Desktop (optional), generate independent credentials in PowerShell:

```powershell
$env:MYSQL_PASSWORD = py -3.12 -c "import secrets; print(secrets.token_hex(24))"
$env:MYSQL_ROOT_PASSWORD = py -3.12 -c "import secrets; print(secrets.token_hex(24))"
$env:SECRET_KEY = py -3.12 -c "import secrets; print(secrets.token_hex(32))"
docker compose up --build -d
docker compose exec app python seed.py
```

Keep the generated credentials securely for subsequent container starts; do not rotate them while reusing the existing database volume without updating the MySQL accounts. The database has no host-published port. The web port binds only to localhost. `docker compose down` keeps the named data volume. The MySQL schema was compiled, but Docker/MySQL were unavailable for an integration run here.

To use an existing MySQL server, set `DATABASE_URL` to a valid SQLAlchemy `mysql+pymysql` connection URL before running `server/seed.py` and `server/app.py`. The target database must already exist. SQLAlchemy creates tables but does not migrate an existing schema; back up data and add reviewed migrations for future structural changes.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/http_smoke.py
```

Tests use temporary seeded databases and do not modify your demo data. Coverage includes authorization, CSRF, wrong credentials/throttling, data ingestion/idempotence, attendance denominators and corrections, enrollment timing, draft visibility, question validation, publish/submit/score, duplicate submissions, grade approval, biometric consent/deletion, mocked recognition business flow, actual model rejection of blank images, Ollama adapter contract and session invalidation.

Optional self-contained browser test (starts its own temporary server/database):

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe scripts/browser_local.py
```

Set `TEST_URL` for a non-default server and `BROWSER_PATH` for a system Chromium executable. Browser test checks both logins, roster, quiz UI, attendance page, mobile overflow and JavaScript errors, and saves local QA screenshots to `artifacts/`.

See `TEST_REPORT.md` for what was actually verified in the build environment, including any limitations.

## Structure

- `client/`: frontend — `client/templates/index.html`, `client/static/` responsive UI and ES modules.
- `server/`: backend — `server/app.py` (validation, authentication, authorization, API routes), `server/db.py` (entities, constraints, database connection), `server/ai.py`, `server/faces.py`, `server/grading.py` (generation, face-recognition and automatic-grading pipelines), import/seed scripts.
- `server/tests/`: regression tests.
- `data/`: complete JSON fixtures, syllabus templates and MySQL schema.
- `models/`: downloaded pretrained weights, source manifest and licenses.
- `API.md`: route contract and data flow.

## Deployment scope

Designed for a local FYP demo. Before an internet deployment, add HTTPS (`COOKIE_SECURE=1`), managed secrets/backups, shared rate-limit storage for multiple workers, account recovery, real-user provisioning, database migrations, monitoring, and institution-approved biometric controls. Demo credentials must not be exposed publicly. The included Waitress server binds to localhost by default. `SECRET_KEY` is generated into a private local file when not supplied and is intentionally excluded from the downloadable package.

## Primary implementation references

- Flask security: https://flask.palletsprojects.com/en/stable/web-security/
- OpenCV face detection/recognition: https://docs.opencv.org/4.12.0/d0/dd4/tutorial_dnn_face.html
- OpenCV Zoo model sources and licenses: https://github.com/opencv/opencv_zoo
- Ollama API: https://github.com/ollama/ollama/blob/main/docs/api.md
