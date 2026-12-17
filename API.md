# Smart TA API

All routes use JSON under `/api`. Errors return `{"error":"message"}`. Clients first GET `/api/me`, retain the session cookie and send its returned `csrf` value in `X-CSRF-Token` on every POST, PUT and DELETE, including login. After login, replace the token with the new returned token. Cookies are HTTP-only and SameSite=Lax. No bearer token or public role selection is used.

## Authentication

| Method | Path | Input / result |
|---|---|---|
| GET | /health | Service and face-model availability |
| GET | /me | Current public user fields or null, plus CSRF token |
| POST | /login | email, password → user and new CSRF token |
| POST | /logout | Clear session |
| POST | /password | current, new (12+ characters); other sessions invalidated |

## Courses and attendance

Teachers can manage only their own courses; students can read only enrolled courses.

| Method | Path | Input / result |
|---|---|---|
| GET | /courses | Accessible courses; students also receive attendance summaries |
| POST | /courses | Teacher: title, code, syllabus |
| PUT | /courses/{id}/syllabus | Teacher: syllabus, at most 20,000 characters |
| GET | /courses/{id}/students | Teacher: roster and attendance summaries |
| POST | /courses/{id}/students | Teacher: email, name, registration; creates account if absent, returns one-time temporary password |
| GET | /courses/{id}/lessons | Sessions; students see only their own attendance status |
| POST | /courses/{id}/lessons | Teacher: title, date (YYYY-MM-DD) |
| POST | /lessons/{id}/close | Teacher: close a non-future session |
| GET | /lessons/{id}/attendance | Teacher: recorded statuses and methods |
| POST | /lessons/{id}/attendance | Teacher: student_id, status (present or absent); audited correction allowed |
| GET | /face | Student: own enrollment and model availability |
| POST | /face | Student: consent=true, image (base64 JPEG/PNG data URL) |
| DELETE | /face | Student: delete own biometric embedding |
| POST | /lessons/{id}/scan | Teacher: image; open session dated today required |

Attendance counts closed sessions on/after enrollment. Unmarked students count as absent in closed sessions. Overall percentage is sum of attended sessions / sum of held sessions, not an unweighted average of course percentages. Facial attendance is unique per student/session; manual marking updates the existing record.

## Assessments

| Method | Path | Input / result |
|---|---|---|
| GET | /courses/{id}/assessments | Teacher sees all drafts; student sees published only |
| POST | /courses/{id}/generate | Teacher: title, kind (quiz/assignment), difficulty (easy/medium/hard), count (1–10), provider (offline/ollama) |
| GET | /assessments/{id} | Questions; students never receive correct-answer indices or source quotes; own result if submitted |
| PUT | /assessments/{id} | Teacher: title, questions; unpublished only, preserve count and valid source evidence |
| POST | /assessments/{id}/publish | Teacher approval makes the assessment available |
| POST | /assessments/{id}/submit | Student: answers array; MCQs use zero-based option indices, assignments use strings |
| GET | /assessments/{id}/submissions | Teacher: answers, score, feedback and approval state |
| POST | /submissions/{id}/grade | Teacher: score (0–100), feedback; immediately approves result |
| GET | /audit | Teacher: latest 100 events performed by that teacher |

Quiz question shape: `prompt`, `options` (four distinct strings), `answer` (0–3), `source` (verbatim syllabus quote). Assignment shape: `prompt`, `rubric`, `source`. Written grades remain unavailable to students until approved. One submission per assessment/student is enforced by a database unique constraint.

## Example: generate a draft

After login, with the returned cookie and CSRF token, POST to `/api/courses/1/generate`:

```json
{"title":"SQA practice","kind":"quiz","difficulty":"medium","count":4,"provider":"offline"}
```

Response: HTTP 201 with the generated assessment's numeric `id`. GET that ID to review, PUT it to edit, then POST its `/publish` route.

## Status codes

- 400: invalid input or workflow state; unavailable generator/model errors also return a readable error.
- 401: authentication required or wrong credentials.
- 403: CSRF, ownership or role violation.
- 404: missing resource or unpublished assessment hidden from students.
- 409: uniqueness conflict, duplicate submission or duplicate facial attendance.
- 413: request over the 3 MiB body limit.
- 422: no confident or unambiguous face match.
- 429: login throttling.

For automated examples, see `tests/conftest.py`, `tests/test_workflows.py` and `scripts/http_smoke.py`. Never expose the demo account set publicly.


## Teacher upgrade routes
- POST /api/lessons/<id>/class-photo: {image: base64 data URL}. Teacher ownership, today/open session, CSRF required. Returns width, height, marked count and per-face boxes/status/reasons. Idempotent for recorded students; does not overwrite manual records.
- GET /api/assessments/<id>/submissions: now includes missing roster, counts, teacher-only questions and quiz answer breakdowns.
- PUT /api/assessments/<id>/checking-criteria: {criteria: [{reference_answer, key_concepts, max_marks}, ...]}. Owner teacher only; does not change approved grades.
- POST /api/submissions/<id>/suggest-grade: owner teacher only. Written-answer lexical suggestions; no database grade mutation.
