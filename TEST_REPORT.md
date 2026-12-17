# Update — 19 November 2026

Teacher submission tracking, correct/wrong quiz breakdowns, configurable written-answer checking, and whole-class photo attendance are now included. See TEACHER_UPGRADE.md for installation, algorithms, limitations and use.

Validation: 35 automated tests passed; existing desktop/mobile browser smoke and new teacher UI browser checks passed with no JS errors; supplied-photo import and synthetic five-face composite checks passed. Live classroom/camera accuracy remains unverified. Earlier test notes below describe the preceding release.

# Verification report — 18 November 2026

## Passed

- **27 pytest tests passed in 5.68 seconds** on the final code. No skipped tests in that run.
- **Real HTTP smoke passed:** served HTML, CSS/JS modules, session/CSRF login and authenticated course data.
- **Chromium desktop/mobile workflow passed:** teacher login, 24-student roster, assessment review, generated draft, draft editing, approval/publication, logout, student login, answering/submitting the generated quiz, displaying the result, attendance page and mobile overview.
- **Zero captured JavaScript runtime errors** in that workflow; no mobile horizontal overflow at 390 px viewport width.
- Desktop and mobile screenshots were visually reviewed for layout and readable content. They are internal QA artifacts, not included in the distribution.
- **Actual neural inference passed:** a public scikit-image astronaut sample produced one detected face, a 128-dimensional SFace embedding, and a self-similarity of approximately 1.0. The image and embedding were not stored in the application database or distribution. This verifies inference plumbing, not identification accuracy.
- **Actual blank-frame rejection passed** using downloaded YuNet/SFace model files.
- JavaScript syntax checks passed; MySQL schema regenerated from the final models.

## Regression coverage

Data counts/idempotence, password hashing, unauthorized access, CSRF, bad credentials/throttling, teacher ownership/student role isolation, attendance denominator/corrections, future-session checks, enrollment-date exclusions in both summaries and session history, unpublished assessment access, answer-key filtering, generation/validation, draft editing, publication, scoring, invalid/duplicate submissions, written-grade approval, enrollment/account creation, biometric consent/deletion, recognition-business-flow duplicate/no-match rejection, password changes, revocation of other sessions, audit/security headers, and Ollama contract/unavailable-server behavior.

## Explicit limits

- Facial-match business-flow tests inject an embedding; the separate sample-image test exercises real inference. Live webcam enrollment/check-in, multiple-person discrimination, spoof resistance and false acceptance/rejection rates have NOT been evaluated. There is no liveness detector.
- Ollama HTTP contract tested with a local test server; a real Ollama language model has NOT been installed/run here. Offline generation is a working template/extractive engine, not a neural language model.
- MySQL DDL generated and connection support implemented; MySQL/Docker integration NOT run because those services are unavailable in the build environment. SQLite paths were exercised.
- Windows startup script provided but NOT executed on Windows. Python 3.12/Linux was used for verification.
- Browser coverage is a focused workflow test, not exhaustive accessibility, cross-browser or performance certification.

## Reproduce

```text
python -m pytest -q
python scripts/http_smoke.py
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python scripts/browser_local.py
```

`browser_local.py` starts an isolated temporary seeded database/server and runs the browser checks without changing the normal demo database. For an already running server, use `scripts/browser_smoke.py`.
