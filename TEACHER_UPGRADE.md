# Teacher portal and class-photo upgrade — 19 November 2026

## Install over your existing Windows project

Stop server/app.py with Ctrl+C. Copy the contents of this archive's smart-ta folder into
your existing smart-ta folder, allowing code files to be replaced. Keep your
existing .venv and instance folders: this archive contains neither. Your local
students, passwords, grades, attendance and Areeba's face remain in instance.
Do not run server/seed.py again.

Run from PowerShell in the existing smart-ta folder:

```powershell
.\.venv\Scripts\python.exe server\app.py
```

Open http://127.0.0.1:8000/ in Chrome and press Ctrl+F5 to load the changed UI.
No new runtime dependencies or database schema migrations are required.

If you have NOT applied the earlier custom student roster and face import:
stop the server, run update_students.py then import_student_faces.py with the
same virtual-environment Python, then restart. The roster script removes all
students other than Areeba and the five custom accounts; do not rerun it if you
have since created additional students you want to keep. Import scripts back up
the database. The face importer preserves Areeba and reports rejected samples.
Import the supplied labeled photos only with those students' permission.

## Whole-class photo attendance

Teacher > Attendance > choose course > create today's session > Manage session.
Use Start camera then Capture class from camera, or select a JPEG/PNG and click
Check uploaded class photo. A high-resolution uploaded photo is useful when a
laptop webcam cannot show every face clearly. Maximum: 12 MB, 6000 pixels on a
side, 24 megapixels, 100 detected faces per photo.

The image preview numbers each detected face. Results show marked present,
unknown/ambiguous, too small, duplicate, or already recorded. Only confident
matches among that course's enrolled face records are marked present. Multiple
samples for one student count as one candidate. Repeated photos cannot duplicate
attendance. Existing manual absent records are preserved for teacher correction.
Use another photo for missed faces. Close the session only after review: unmarked
students count as absent then, not when a photo is uploaded. Photos are processed
in memory and are not stored by this endpoint.

Hidden, blurred or very small faces cannot be reliably recognized. This build
has no liveness detection and requires teacher supervision.

## Submissions, marks and written checking

Assessment studio > Review > Review submissions shows submitted and not-submitted
counts, a named missing list with registrations, and students' answers. For quizzes,
it shows correct/wrong totals and the correct option for each wrong answer.
Scores remain percentages (correct answers / question count * 100).

For assignments choose Configure checking criteria. For each question set:
- Expected definition/reference answer.
- Maximum marks (0 < marks <= 100).
- Key concepts separated by semicolons. Alternatives use |, e.g.
  `software testing|testing; defects|bugs`.

Then Review submissions > Check definition & concepts. This highlights matched
and missing phrases and reference word overlap. Each configured concept carries
equal weight within that question. Suggested marks = question maximum times
matched concepts / configured concepts. Aggregate suggestion = earned marks /
maximum marks * 100. Without concepts for every question there is no aggregate
suggestion. Negation words trigger a review warning. Teachers check the full
meaning, rubric, examples and reasoning themselves, enter marks and feedback,
and click Approve grade. Suggestions never publish or change grades automatically.
Changing criteria never recalculates existing approved grades.

This is an explainable lexical aid, not a semantic AI evaluator. A student may
mention the right phrases while giving a wrong answer. Reference overlap is not
a correctness score. Students cannot retrieve reference answers or key concepts
through the assessment endpoint; only teachers can request checking suggestions.

## Models, algorithms and design choices for the FYP

| Component | Implemented approach | Reason and limitation |
|---|---|---|
| Face detection | OpenCV YuNet ONNX, detection threshold 0.9 | Locates visible faces; detects at up to 1920 pixels along the longer image dimension. Small/occluded faces can be missed. |
| Face representation | OpenCV SFace ONNX, aligned crop, normalized 128-number embedding | Uses the existing supplied models locally. No training on this five-student dataset is claimed. |
| Face matching | Cosine dot product; best sample per enrolled student | Threshold defaults to 0.50 and margin over second student to 0.08. These are configurable demo settings, not a validated universal operating point. |
| Duplicate control | Student/session uniqueness plus per-photo student tracking | Prevents repeated detections and repeated uploads from marking twice. |
| Quiz marking | Exact comparison with reviewed answer key | Deterministic; equal weight per question. |
| Written checking | Tokenized phrase matching with configured alternatives and word-set Jaccard overlap | Explainable, offline and editable; cannot establish semantic correctness. Teacher approval required. |
| Assessment generation | Offline syllabus templates; optional Ollama HTTP provider | Offline generation works without a model service. Ollama must be installed/configured separately; no real-model evaluation is claimed here. |
| Application architecture | Flask application factory, route authorization, separate face/AI/grading modules, SQLAlchemy persistence | Modular layers support reuse of backend routes by a future mobile client. This is not a full implementation of every MVC/Strategy pattern. |

A better model must be selected through evaluation, not its name alone. For face
recognition, collect separate enrollment and classroom test images with consent;
measure false matches, missed matches, unknown-person rejection, lighting/pose
failures and latency. Tune thresholds on validation images, then test on untouched
images. Assess alternative detectors/embeddings against the same data and laptop.

For written answers, compare this lexical baseline with a sentence-embedding
model or local LLM rubric checker using independently teacher-marked answers.
Include paraphrases, negation, copied keywords with wrong meaning, incomplete
answers and examples. Measure agreement with teachers and review time. Do not
replace teacher approval based on a few successful examples. Liveness, better
photo capture and explicit review may matter as much as a different face model.

## Verification and remaining limits

35 automated tests passed, including existing workflows, multi-sample matching,
class-photo permissions, duplicate handling, unknown/ambiguous faces, missing
submission lists, correct/wrong quiz counts, private checking parameters, and
suggestions not changing grades. Supplied-photo import tests previously accepted
13 of 15 photos: three each for Rizwan, Haseeb, Gullam and Umar; Khayat front only.
Khayat's side poses need replacement images.

A synthetic composite of the five supplied front photos produced five detected
and correctly matched labeled candidates at the configured threshold/margin.
This reuses enrollment photographs and is NOT independent classroom accuracy.
Real classroom photos and the user's live camera remain to be tested. No MySQL
server or Windows execution was available in this environment.

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe scripts\test_face_dataset.py
```

Optional browser checks need requirements-dev.txt and Playwright Chromium:
`python scripts/browser_local.py` and `python scripts/browser_teacher_upgrade.py`.
