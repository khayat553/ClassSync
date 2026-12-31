# ClassSync — Progress Log

Project period: **10 November 2026 – 15 May 2027**
Updated daily.

---

## 2026-12-30 — Documentation diagrams fixed to cloud grading
- On 29 December 2026 (after the previous daily update) the two documentation diagrams that still showed local Ollama were fixed to Groq cloud grading: the architecture diagram now shows 'CLOUD AI GRADING ENGINE (Groq llama-3.3-70b)' and the component diagram shows 'Groq API Client' / 'Cloud Groq Service', with diagram typos also corrected. Both the checked and PUCIT versions (DOCX and PDF) were updated and remain 60 pages each, so the documentation now matches the actual cloud grading model throughout, diagrams included.
- Next/blockers: set the free Groq key on the laptop and confirm a real live cloud grade with a marks screenshot; live class-photo test (phone or laptop camera) with measured accuracy still pending; install the mobile-responsive patch on the laptop.

## 2026-12-29 — Cloud grading, phone-camera attendance and mobile responsiveness; documentation checked to the WedWise reference
- Cloud grading (28 December evening, after the previous daily update): Khayat directed that Ollama grading was not happening and asked for ChatGPT-type, maximum-accuracy grading as soon as possible, replacing the local-only constraint. Cloud grading was added (Groq llama-3.3-70b free tier, or Gemini 2.5 Flash free as the configured alternative) following the teacher's marking instructions, with the cap ceiling, no-zero guard and semantic marking bands kept, no fabricated grade on cloud failure, and local Ollama only as fallback. Pushed to GitHub in commit 3d359269. It still needs Khayat's own free Groq API key set on his laptop (the key stays on the laptop, never in GitHub); only the written answer plus teacher marking instructions go to the cloud, while photographs, face data and records stay local. No live cloud grade on the laptop is confirmed yet.
- Phone-camera attendance (28 December): the teacher controls the session on the laptop and the phone takes the class photo through a QR link (valid 15 minutes, maximum 20 photos, same Wi-Fi); the laptop camera still works. Maximum-level testing found and fixed one real defect (a phone-photo audit crash because the phone has no teacher login); suite 93 passed, 1 skipped. Pushed to GitHub in commit 840dad88. Real class-photo live accuracy on the laptop is still unproven and not claimed.
- Mobile responsiveness (28 December): CSS-only fixes in `client/static/style.css` so phone access is properly mobile responsive — wrapping sidebar navigation with 44px tap targets, wrapping topbar/hero, 16px inputs to stop iOS zoom, tables scrolling inside their box, and dialog/QR fixes — verified with mobile and desktop screenshots across 5 pages, 93 tests passed, 1 skipped. The GitHub push of this CSS together with this progress entry is waiting on an approval tap; laptop installation is not yet confirmed.
- Live deployment was stopped at Khayat's direction on 28 December: ClassSync is NOT live on Render; the localhost code stays pushed on GitHub for anyone who wants to see it, and no deploy will happen until he says so. A ClassSync basics one-pager (components, model choice, accuracy guards, security and failure handling, in easy Roman English) was also delivered for forwarding.
- Documentation (29 December): the checked documentation was rebuilt to the WedWise FYP report as the exact reference (Letter page, 1-inch margins, Times New Roman body 12, headings 15/13 bold, WedWise-style title page and CHAPTER NO dividers, neat clickable table of contents with 53 entries and dot leaders), keeping the university-confirmed five chapters (1, 2, 3, 4 and chapter 6 renumbered as chapter 5, Software Design Specification; no cost-analysis chapter yet), proposal-exact names and roll numbers, and cloud grading described throughout. All 9 real frontend screenshots were added to section 5.3 User Interface Design (Figures 5.3-5.11, original files, no generated graphics); the checked PDF is 60 pages. A second copy with the PUCIT name and logo was also made (60 pages).
- Next/blockers: set the free Groq key on the laptop and confirm a real live cloud grade with a marks screenshot; live class-photo test (phone or laptop camera) with measured accuracy still pending; install the mobile-responsive patch on the laptop; architecture diagram label since fixed (see 2026-12-30 entry).

## 2026-12-28 — Grading warm-up (FAST3) pushed; Render deploy config and frontend screenshots
- Grading speed FAST3 (prepared 27 Dec night, pushed with this update): Ollama model warm-up at server start in the background (best-effort, `server/app.py` calls `grading.warmup()`) so the first grading is not a cold load — the live first run had timed out at 61.5s — plus a 10-minute model-pick cache in `server/grading.py`. FAST2 caps kept (num_predict=128, num_ctx=1024). Tests: 88 passed, 1 skipped. Live laptop timing under 1 minute still to verify; no grade is fabricated on timeout.
- Render free deploy config added and pushed earlier today (commit 825559f): `render.yaml`, `Procfile` and `DEPLOY_RENDER.md` for a live demo deploy from this repo. Honest limits noted in that file: SQLite demo data is ephemeral, Ollama grading and facial attendance do not run on the cloud demo, grading stays on the laptop.
- Nine real frontend screenshots of the current interface were captured today (login, teacher dashboard, courses, attendance, attendance session, assessment studio, grading submissions, student dashboard, student assessments).
- Next/blockers: install FAST3 patch on the laptop, restart so the model warms up, retry grading on the same submission and confirm under 60s with a marks screenshot; live class-photo test still pending, accuracy not claimed.

## 2026-12-27 — Grading speed fix after live qwen timeouts
- Live laptop test: qwen2.5:7b selected correctly but timed out at 61.5s, retry 72.1s (prompt 963 chars, num_predict=208, num_ctx=2048). No grade fabricated; answers stayed saved.
- Speed fix in `server/grading.py`: system prompt cut to ~750 chars, reasoning max 15 words, evidence always [], num_predict 128 for one question (was 208), num_ctx 1024 for typical prompts (was 2048), material cap 300 chars, keep_alive 30m kept. Timeout/slow failure no longer triggers a second full attempt; retry only for fast validation errors. Marking bands, cap ceiling, no-zero and empty-answer guards unchanged.
- Tests: grading accuracy file 12 passed (2 new: fast payload, single-attempt timeout); full suite 87 passed, 1 skipped, 1 known Ollama-absent race that passes alone.
- Next: install FAST2 patch on laptop, retry grading on the same submission, confirm under 60s with marks screenshot; live timing not yet claimed.

## 2026-12-27 — Grading accuracy run: qwen auto-selected, cap enforced
- Overall run: full suite **86 passed, 1 skipped** (10 new grading-accuracy tests). Real defects fixed in `server/grading.py`: default model was still llama3.2:3b, so grading now auto-picks the best installed model via Ollama `/api/tags` (qwen2.5:7b first, then qwen3:8b/4b, llama fallback; `OLLAMA_MODEL` still wins) and sends `think: false` so a thinking model cannot blow the 58-second budget.
- Accuracy guards: empty answer can no longer receive marks; teacher cap (e.g. 'no example = max 6') is now enforced in code as a ceiling and lifted when an example is present; no-zero guard also covers paraphrased theory sharing question vocabulary; marks rounded to teacher-style half marks. No grade is fabricated; 58s budget unchanged.
- Ollama update check (27 Dec): latest stable reported v0.40.26 (24 Dec 2026); qwen3:8b (5.2 GB) is the newer same-class model vs qwen2.5:7b (4.7 GB) — not downloaded (laptop storage), qwen2.5:7b stays the grading model until qwen3 timing is tested on the laptop.
- Next/blockers: install patch on laptop, update Ollama app if below 0.40.26, timed qwen grading retest + screenshot still pending; live accuracy not claimed.

## 2026-12-26 — Grading made teacher-style (ChatGPT-type behaviour, local model)
- Khayat asked for ChatGPT-type grading and maximum accuracy. `server/grading.py` prompt rewritten teacher-style: concept-coverage marking bands, partial marks, paraphrases count, relevant theory answer never zero for missing example/short length/grammar, teacher cap is a ceiling not a zero, feedback states what was correct plus the main missing point. `key_concepts` are now sent to the model, and a no-zero validation guard rejects a 0 mark for a relevant answer and retries instead of releasing it; no grade is ever fabricated and the 58-second budget is unchanged.
- Testing/accuracy run: full suite **76 passed, 1 skipped** (verified again in a clean venv). Face thresholds verified (auto-mark >= 0.50, margin >= 0.08, 0.40-0.50 possible match for teacher review); synthetic embedding benchmark only, live class-photo accuracy still unproven and not claimed.
- No cloud API, key or cost added: local qwen2.5:7b + this prompt is the best offline path; true ChatGPT cloud quality would need an API key, internet, per-call cost and sending student answers to a third party.
- Next/blockers: install the grading patch on the laptop, restart, test with qwen2.5:7b and share the released-grade screenshot with timing; live class-photo test still pending.

## 2026-12-24 — FYP documentation corrected to exact BinSense reference layout (44 pages)
- On 23 December 2026 night, after Khayat directed fixing the documentation against the supervisor's voice instructions and the reference chapter structure, the same FYP documentation PDF/DOCX files were corrected in place to the BinSense reference layout plus supervisor format, now 44 pages (superseding the 41-page version noted below): exact reference title page (FG Degree College logo, group members leader first, advisor Mr. Nabeel Afzal), chapter divider pages, reference-style clickable table of contents (49 entries, chapters/sections only), Executive Summary reduced to 3 sections, proper diagram figures, and grading timing updated to the 58-second budget.
- Chapters are 1–4 plus Software Design Specification as chapter 5 for now; the cost-analysis chapter is to be written and inserted in the final 8th-semester 9-chapter version. No declaration/acknowledgement/abstract/lists/references/appendices, because the reference has none.
- Next/blockers: laptop installation of the client/server, royal UI and fast-grading patches and a timed grading retest under 1 minute are still unconfirmed; live whole-class photo test and measured face-recognition accuracy still pending, not claimed.

## 2026-12-23 — Royal UI/logo, supervisor-format documentation and fast grading patch
- On 22 December 2026 night Khayat chose logo option 5 (students in a sync circle) and a premium royal professional interface was implemented in the client/ frontend (navy/royal gradient/gold, logo on login page, sidebar and favicon; visual change only, no logic changed) and pushed to GitHub (commit 830dd0e). Laptop installation of the client/server and royal UI patches is not yet confirmed.
- FYP documentation rebuilt in place (same PDF/DOCX) on 23 December 2026 to the supervisor format: FG Degree College logo title page, 5 chapters for now (cost-analysis chapter to be inserted in the final 8th-semester 9-chapter version), Times New Roman headings 16/body 14, left margin 1.5in and others 1in, clickable table of contents, now 41 pages.
- A laptop grading run succeeded on 23 December 2026 but took about 415 seconds (old UI still visible). Khayat requires grading in max 1 minute, so a fast-grading patch was prepared with a hard 58-second budget and no fabricated grade on timeout (76 passed, 1 skipped), pushed to GitHub as commit f4c2aff, with the patch zip ready for the laptop.
- Next/blockers: install the client/server, royal UI and fast-grading patches on the laptop and retest grading timed under 1 minute; live whole-class photo test and measured face-recognition accuracy still pending, not claimed.

## 2026-12-22 — Audit hardening, ClassSync rebrand and facial pose tolerance (work of 21 Dec night)
- Full audit/best-version pass on 21 December 2026: synthetic fixture dataset, 16 new edge/stress tests, a flaky race fixed and a clean security check — 70 passed, 0 failed, 1 skipped. Khayat copied the patch into his laptop smart-ta folder and his screenshot showed the server running with Assessment Studio open; the audit fixes and test suite were pushed to GitHub as commit eeae24c5.
- Smart TA interface redesigned to ClassSync navy/gold branding (templates/static only; demo smartta.test logins and the instance/smart_ta.db name deliberately kept), still 70 tests passing.
- Facial pose tolerance improved so a student looking slightly aside can still be identified: CLAHE/flip detection retries, a 1.5x multi-scale class-photo pass and flipped enrollment samples, with the auto-mark threshold unchanged at 0.50 — 76 passed, 0 failed, 1 skipped. The rebrand and pose-tolerance files are pushed with this update.
- FYP documentation updated in place (same PDF/DOCX, seniors' BinSense format), now 50 pages with the pose-tolerance/76-test status and all 92 TOC page numbers verified; a live Master Gantt for Dec 2026–May 2027 was also prepared.
- On 22 December 2026 the repository was restructured into client/ (frontend) and server/ (backend) folders (commit 76d2e9da, 76 tests passing), with the old root copies then removed; the rebrand and pose-tolerance files above are preserved in the new structure.
- Next/blockers: laptop install of the rebrand/pose patches is not yet confirmed, old face enrollments need re-enroll/re-import for the flipped samples, and no live side-pose accuracy is claimed yet (a turn beyond roughly 45 degrees may still miss). The qwen2.5:7b released-grade result and the live class-photo test are still pending.

## 2026-12-21 — Khayat confirms the complete ClassSync work is done
- On 20 December 2026 Khayat said his complete ClassSync work is done.
- Next: showcase the finished work in a 30-day daily 'Building ClassSync' series starting 21 December 2026, continuing the existing episode numbering (Episode 5 next).
- Note: no new qwen2.5:7b released-grade result or live class-photo attendance test result was reported with this update, so neither outcome is claimed here.

## 2026-12-17 — Repository made public; full ClassSync source code published
- Khayat turned the khayat553/ClassSync repository from private to public and asked for everything to be posted publicly going forward.
- The full ClassSync source code was published to the public repository (commit 6812432c): app/ai/db/faces/grading modules, static, templates, tests, requirements, docs and .gitignore — excluding instance/secret.key, the database, face models/photos and backups.
- Next: qwen2.5:7b released-grade result and the live class-photo attendance test are still pending; daily progress updates continue.

## 2026-12-10 — qwen2.5:7b grading test started
- Khayat started the qwen2.5:7b comparison test on the 'sdf' assessment with two designed answers: Q1 (defect life cycle) strong with a worked example — fair mark 8–10/10; Q2 (quality control) correct theory only, no example — fair mark 4–6/10, capped but not zero. This checks whether the bigger model gives fair partial marks where llama3.2:3b gave 0/10 on both questions.
- Result pending: released-grade screenshot still to come. If qwen2.5:7b still gives 0/near-0 on the theory-only answer, a prepared prompt-tuning patch (caps as ceilings, not zeros) is the next step.

## 2026-12-09 — First automatic grade released on the laptop 🎉
- Khayat ran install_classsync_fixes.ps1 (grounding fix + class-photo fix in one restart). The SQA Quiz written submission was then automatically graded and the grade RELEASED with per-question feedback — automatic grading now works end-to-end on his laptop with the real local model.
- Mark quality is the next problem: llama3.2:3b awarded 0/10 on both questions (0% overall) while its own reasoning cited the teacher's caps (max 6/10 without an example; at most 1/4 for an unexplained example) — the model is too harsh and inconsistent. Next: test qwen2.5:7b on a fresh submission and tune the prompt so caps act as maximums, not zeros.
- Class-photo attendance fix is installed; live test with a real class photo still pending.

## 2026-12-01 — First live grading run completed end-to-end; grounding fix prepared
- Live grading test on Khayat's laptop: a duplicate old server process (started 12:51) was splitting port 8000 with the patched server (13:03); the old pair was killed. Ollama had been mid-upgrade, then recovered (llama3.2:3b + qwen2.5:7b listed).
- With only the patched server running, submission 2 was graded by real llama3.2:3b (prompt 4720 chars, 229.0s, two attempts) and failed validation with the exact error "Model evidence is not grounded in the response" — the model's evidence quotes were not exact substrings of the student's answer. Answers stayed saved, no grade released, real error surfaced: the safety design worked.
- Grounding fix prepared (ClassSync_GRADING_GROUNDING_FIX_patch.zip): evidence accepted on exact, normalised (case/quotes/whitespace), or ≥85% in-order word overlap; ungroundable quotes are dropped and logged instead of failing the grade. Unit-tested. Next: install on the laptop and retest submission 2.
- Blocker: none for the pipeline itself; a released grade on the laptop is still the final proof.

## 2026-12-01 — Grading patch confirmed installed; whole-class photo attendance fix prepared
- Live check on Khayat's laptop confirmed the grading patch IS installed (grading.py has num_predict/num_ctx 8192, no timeout=600; app.py/db.py have grading_status; ai.py defaults to llama3.2:3b). App started successfully; real grading test paused because Ollama was mid-upgrade ("upgrade in progress").
- Khayat reported whole-class photo attendance marks only one student. Root cause found in faces.py: class-photo detection used a 0.9 detector threshold, shrank photos to 1920px, and skipped faces under 80px — settings tuned for close-up portraits.
- Fix prepared (ClassSync_CLASS_PHOTO_FIX_patch.zip): detector threshold 0.6, detection width 2560px, faces down to 40px matched; app.py now shows a named "Possible match" for 0.40–0.49 scores instead of "Unknown". Auto-mark threshold (0.50 + margin) unchanged. Verified with simulated detector and class-photo submission tests.
- Next: Khayat installs the class-photo patch, retests with a real class photo; grading live test resumes once Ollama finishes upgrading.
- Blocker: real-model grading and real-photo attendance both still need live proof on his laptop.

## 2026-11-26 — Automatic grading fix implemented (pending laptop install/test)
- Inspected Khayat's uploaded ClassSync source and confirmed the blocker: default model qwen2.5:3b (not installed), full syllabus sent in one unbounded Ollama request, 600s timeout inside the browser request, generic error hiding, and frontend buttons stuck on "Grading…".
- Implemented the fix directly in the source: llama3.2:3b default, JSON-schema output, bounded generation, relevant-syllabus-only prompts, background grading with queued/running/completed/failed statuses, real error logging, and frontend status polling.
- Verified with mocked Ollama against the real app code; delivered ClassSync_GRADING_FIX_patch.zip with step-by-step PowerShell install instructions.
- Next: Khayat installs the patch on his laptop and tests with a real submission against real llama3.2:3b.
- Blocker: real-model accuracy/speed on his CPU-only laptop is still unproven.

## 2026-11-26 — Repository created
- Created the ClassSync GitHub repository to store all FYP progress in one place.
- Set up automatic progress updates every 3 days until 15 May 2027.

<!-- New entries are added at the top. Format:
## YYYY-MM-DD — Short title
- What was done
- What is next
- Any blocker
-->

---

## Appendix — earlier source-tree progress notes (Nov 2026, preserved from the source PROGRESS.md)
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

## 27 December 2026 (night)
- Grading speed: Ollama model warmup at server start (background, best-effort) so the first grading is not a cold load (live first run timed out at 61.5s), plus 10-minute model-pick cache. FAST2 caps kept (num_predict=128, num_ctx=1024). Tests: 88 passed, 1 skipped. Live laptop timing still to verify.
