# Update — 19 November 2026

Teacher submission tracking, correct/wrong quiz breakdowns, configurable written-answer checking, and whole-class photo attendance are now included. See TEACHER_UPGRADE.md for installation, algorithms, limitations and use.

Validation: 35 automated tests passed; existing desktop/mobile browser smoke and new teacher UI browser checks passed with no JS errors; supplied-photo import and synthetic five-face composite checks passed. Live classroom/camera accuracy remains unverified. Earlier test notes below describe the preceding release.

# Current project state — 18 November 2026

Resumed the 17 November checkpoint and completed the remaining local-demo verification work.

## Current result
- Backend, frontend, synthetic datasets, schema, pretrained face weights, seed/start scripts and automated tests are implemented.
- Final regression suite: **27 passed**.
- Actual Chromium desktop/mobile workflow: **passed**, including generate → edit → publish → student submit → score, with zero captured JavaScript errors.
- Real HTTP smoke: **passed**.
- Real face-image inference: **passed**, 128-dimensional embedding. Not a measured recognition-accuracy claim.
- API.md completed; final MySQL schema regenerated.
- Fixed student session history to exclude classes before their enrollment date, matching attendance calculations.

## Starting the application
Read README.md. With Python 3.12, create a venv, install requirements.txt, run seed.py, then app.py. Browse to http://127.0.0.1:8000.
Teacher: teacher@smartta.test; Student: student@smartta.test.
Demo password: SmartTA-Demo-2026!
All data is synthetic. No personal face data or private credentials are included.

## Remaining environment-dependent validation
- Run on the user's Windows laptop and test camera permission, supervised enrollment and check-in with consenting users.
- Install/run Ollama and a local model for real LLM-generated assessments. The offline generator is available immediately.
- Test MySQL deployment if choosing it over the already tested SQLite default.
- Calibrate facial thresholds on a separate consented dataset and measure errors before any real use. No liveness detection or unattended deployment claim.
- Before public deployment, address the hardening items in README.md; this package is a local FYP demonstration.

## Notes for future continuation
User authorized autonomous implementation and prefers “Your Majesty.” Preserve existing source; do not rebuild unnecessarily. Source directory is /workspace/scratch/4055b8a8211c/smart-ta. If workspace files are pruned, restore the latest saved project ZIP. Development databases/venv/secret key are omitted from the ZIP and recreated by setup/seed; model weights and licenses are included.

Browser testing works using project Playwright 1.51.0 with its installed Chromium and the self-contained scripts/browser_local.py. Do not use the cloud browser's localhost: it belongs to a different environment. See TEST_REPORT.md for the actual scope of validation.

## 22 December 2026

- Restructured into client/ (frontend: templates, static) and server/ (backend: Python modules, tests) folders. Flask template/static folders, seed/importer paths and docs updated; instance/, data/ and models/ stay at project root so the existing database keeps working. Test suite: 76 passed, 1 skipped. Includes the ClassSync navy/gold rebrand and facial pose-tolerance improvements from 21 Dec.
