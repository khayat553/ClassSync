"""Import the supplied labeled dataset into existing student accounts."""
import base64
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import faces

ROOT = Path(__file__).resolve().parent.parent

def run(root=ROOT):
    if os.environ.get('DATABASE_URL'):
        raise RuntimeError('This importer supports the default SQLite database only.')
    path = root / 'instance' / 'smart_ta.db'
    if not path.is_file():
        raise RuntimeError('Place this script in your existing smart-ta folder.')
    students = json.loads((root / 'dataset' / 'manifest.json').read_text())
    templates, report = {}, []
    for student in students:
        vectors = []
        for sample in student['samples']:
            source = (root / sample['path']).resolve()
            if not source.is_relative_to((root / 'dataset').resolve()):
                raise RuntimeError('Invalid dataset path.')
            try:
                samples = faces.embedding_samples(base64.b64encode(source.read_bytes()).decode())
                vectors = faces.augment_samples(vectors, samples)
                report.append({'name':student['name'], 'pose':sample['pose'], 'status':'accepted'})
            except ValueError as error:
                report.append({'name':student['name'], 'pose':sample['pose'], 'status':'rejected', 'reason':str(error)})
        if not vectors:
            raise RuntimeError('No usable photos for ' + student['name'] + '. No database changes made.')
        templates[student['email']] = vectors
    stamp = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S_%f')
    con = sqlite3.connect(path)
    con.execute('PRAGMA foreign_keys=ON')
    backup = path.with_name('smart_ta_before_faces_' + stamp + '.db')
    try:
        with sqlite3.connect(backup) as destination:
            con.backup(destination)
        con.execute('BEGIN IMMEDIATE')
        for student in students:
            row = con.execute('SELECT id,name,role FROM users WHERE email=?', (student['email'],)).fetchone()
            if not row or row[1:] != (student['name'], 'student'):
                raise RuntimeError('Expected student account missing: ' + student['email'] + '. Run update_students.py first. No face records changed.')
            con.execute('INSERT INTO faces(student_id,embedding,consent_at) VALUES(?,?,?) '
                        'ON CONFLICT(student_id) DO UPDATE SET embedding=excluded.embedding,consent_at=excluded.consent_at',
                        (row[0],json.dumps(templates[student['email']]),datetime.now(timezone.utc).isoformat()))
        report_path = root / 'instance' / ('face_import_report_' + stamp + '.json')
        report_path.write_text(json.dumps(report,indent=2),encoding='utf-8')
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
    for student in students:
        print(student['name'] + ': ' + str(len(templates[student['email']])) + ' face sample(s) imported')
    for entry in report:
        if entry['status']=='rejected':
            print('Skipped:',entry['name'],entry['pose'],'-',entry['reason'])
    print('Areeba and all unrelated records were left unchanged.')
    print('Backup:',backup)
    print('Report:',report_path)
    return report

if __name__=='__main__':
    try:
        run()
    except Exception as error:
        print('Import stopped:',error)
        raise SystemExit(1)
