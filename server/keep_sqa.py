"""Run from the smart-ta folder with the application stopped."""
import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path

def update(root):
    if os.environ.get("DATABASE_URL"):
        raise RuntimeError("DATABASE_URL is configured. No changes made; this updater supports the default SQLite database.")
    root = Path(root)
    path = root / "instance" / "smart_ta.db"
    if not path.is_file():
        raise RuntimeError("Run this file from your existing smart-ta folder. Database not found.")
    data = root / "data"
    datasets = {p.name: json.loads(p.read_text(encoding="utf-8")) for p in data.glob("*.json")}
    courses = datasets.get("courses.json", [])
    keep = [c for c in courses if c["code"].strip().upper() == "SQA"]
    if len(keep) != 1:
        raise RuntimeError("Expected exactly one SQA course in data/courses.json. No changes made.")
    course_ids = {c["id"] for c in keep}
    lessons = [r for r in datasets.get("lessons.json", []) if r["course_id"] in course_ids]
    lesson_ids = {r["id"] for r in lessons}
    replacements = {
        "courses.json": keep,
        "enrollments.json": [r for r in datasets.get("enrollments.json", []) if r["course_id"] in course_ids],
        "lessons.json": lessons,
        "attendance.json": [r for r in datasets.get("attendance.json", []) if r["lesson_id"] in lesson_ids],
    }
    if "syllabus_templates.json" in datasets:
        replacements["syllabus_templates.json"] = [r for r in datasets["syllabus_templates.json"] if r["code"].strip().upper() == "SQA"]
    generator = root / "scripts" / "generate_data.py"
    source = generator.read_text(encoding="utf-8") if generator.exists() else None
    if source and "subjects = {'SQA': subjects['SQA']}" not in source:
        if "\nteachers=" not in source:
            raise RuntimeError("Unrecognized data generator. No changes made.")
        source = source.replace("\nteachers=", "\nsubjects = {'SQA': subjects['SQA']}\nteachers=", 1)
        source = source.replace("print('Generated 26 users, 3 courses, 72 enrollments, 18 sessions and 432 attendance records.')", "print(f'Generated {len(courses)} course(s), {len(enrollments)} enrollments and {len(lessons)} sessions.')")
    con = sqlite3.connect(path)
    con.execute("PRAGMA foreign_keys=ON")
    rows = con.execute("SELECT id FROM courses WHERE UPPER(TRIM(code))='SQA'").fetchall()
    if len(rows) != 1:
        con.close()
        raise RuntimeError("Expected exactly one SQA course in your database. No changes made.")
    backup = root / "instance" / ("before_sqa_only_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
    backup.mkdir()
    with sqlite3.connect(backup / "smart_ta.db") as target:
        con.backup(target)
    original_files = {}
    for name in replacements:
        p = data / name
        original_files[p] = p.read_bytes()
        (backup / name).write_bytes(original_files[p])
    if source is not None:
        original_files[generator] = generator.read_bytes()
        (backup / "generate_data.py").write_bytes(original_files[generator])
    try:
        con.execute("BEGIN IMMEDIATE")
        cid = rows[0][0]
        con.execute("DELETE FROM submissions WHERE assessment_id IN (SELECT id FROM assessments WHERE course_id != ?)", (cid,))
        con.execute("DELETE FROM assessments WHERE course_id != ?", (cid,))
        con.execute("DELETE FROM attendance WHERE lesson_id IN (SELECT id FROM lessons WHERE course_id != ?)", (cid,))
        con.execute("DELETE FROM lessons WHERE course_id != ?", (cid,))
        con.execute("DELETE FROM enrollments WHERE course_id != ?", (cid,))
        con.execute("DELETE FROM courses WHERE id != ?", (cid,))
        if con.execute("PRAGMA foreign_key_check").fetchall():
            raise RuntimeError("Database integrity check failed.")
        for name, rows in replacements.items():
            (data / name).write_text(json.dumps(rows, indent=2), encoding="utf-8")
        if source is not None:
            generator.write_text(source, encoding="utf-8")
        con.commit()
    except Exception:
        con.rollback()
        for p, content in original_files.items():
            p.write_bytes(content)
        raise
    finally:
        con.close()
    print("Done: SQA is the only course. SQA records, accounts and faces preserved.")
    print("Backup:", backup)

if __name__ == "__main__":
    update(Path(__file__).resolve().parent.parent)
