# ClassSync — Progress Log

Project period: **10 November 2026 – 15 May 2027**
Updated every 3 days.

---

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
