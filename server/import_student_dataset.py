"""Import explicitly labelled enrollment samples into the existing local project."""
import argparse
import base64
import csv
import json
import math
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ACCOUNTS = {'Khayat': 29, 'Abdullah': 34}

def encode_photo(raw, encode):
    # Preserve previously usable inputs; retry detection at the verified smaller size.
    data_url = lambda data: 'data:image/jpeg;base64,' + base64.b64encode(data).decode('ascii')
    try:
        return encode(data_url(raw))
    except ValueError as original_error:
        import cv2
        import numpy as np
        image=cv2.imdecode(np.frombuffer(raw,dtype=np.uint8),cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError('Photo could not be decoded.') from original_error
        height,width=image.shape[:2]
        if width<=640:
            raise original_error
        resized=cv2.resize(image,(640,round(height*640/width)),interpolation=cv2.INTER_AREA)
        success,buffer=cv2.imencode('.jpg',resized,[cv2.IMWRITE_JPEG_QUALITY,95])
        if not success:
            raise ValueError('Could not prepare smaller detection image.') from original_error
        try:
            return encode(data_url(buffer.tobytes()))
        except ValueError as retry_error:
            raise ValueError('Original and 640-pixel detection attempts failed: '+str(retry_error)) from retry_error

def run(root, encode, consent_confirmed=False):
    if not consent_confirmed:
        raise ValueError('Confirm both students agreed to facial attendance before using --consent-confirmed.')
    if os.environ.get('DATABASE_URL'):
        raise ValueError('DATABASE_URL is configured. This importer supports the default local SQLite database only.')
    root = Path(root)
    database = root / 'instance' / 'smart_ta.db'
    if not database.is_file():
        raise ValueError('Place this script beside app.py in your existing smart-ta folder.')
    folder = root / 'student_face_dataset'
    with (folder / 'labels.csv').open(newline='', encoding='utf-8-sig') as handle:
        rows = list(csv.DictReader(handle))
    if set(r['student_name'] for r in rows) != set(ACCOUNTS):
        raise ValueError('Unexpected student labels. No changes made.')
    con = sqlite3.connect(database)
    try:
        con.execute('PRAGMA foreign_keys=ON')
        for name, sid in ACCOUNTS.items():
            user = con.execute('SELECT name,role FROM users WHERE id=?', (sid,)).fetchone()
            if not user or user[0].strip().casefold() != name.casefold() or user[1] != 'student':
                raise ValueError(f'Account ID {sid} does not match student {name}. No changes made.')
        collected = {name: [] for name in ACCOUNTS}
        front_ok = set()
        skipped = []
        for row in rows:
            name = row['student_name']
            photo = (folder / row['relative_path']).resolve()
            if not photo.is_relative_to(folder.resolve()) or not photo.is_file():
                raise ValueError('Dataset photo missing or invalid: ' + row['relative_path'])
            try:
                raw = photo.read_bytes()
                vector = encode_photo(raw, encode)
                if not isinstance(vector,list) or not vector or any(type(v) not in (int,float) or not math.isfinite(v) for v in vector):
                    raise ValueError('Invalid face template')
                collected[name].append(vector)
                if row['angle']=='front':
                    front_ok.add(name)
            except ValueError as exc:
                skipped.append((row['relative_path'], str(exc)))
        for name in ACCOUNTS:
            if name not in front_ok:
                raise ValueError(f'{name}: front photo could not be processed. No changes made. Details: {skipped}')
        stamp = datetime.now(timezone.utc).isoformat()
        backup = database.with_name('before_student_faces_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '.db')
        with sqlite3.connect(backup) as destination:
            con.backup(destination)
        con.execute('BEGIN IMMEDIATE')
        totals = {}
        for name,sid in ACCOUNTS.items():
            existing = con.execute('SELECT embedding FROM faces WHERE student_id=?',(sid,)).fetchone()
            vectors = json.loads(existing[0]) if existing else []
            if vectors and isinstance(vectors[0], (int,float)):
                vectors = [vectors]
            for vector in collected[name]:
                if vectors and any(len(v)!=len(vector) for v in vectors):
                    raise ValueError(f'{name}: existing templates use a different model. No records changed.')
                if vector not in vectors:
                    vectors.append(vector)
            if len(vectors)>10:
                raise ValueError(f'{name} would exceed the current 10-sample limit. No records changed.')
            con.execute('INSERT INTO faces(student_id,embedding,consent_at) VALUES(?,?,?) ON CONFLICT(student_id) DO UPDATE SET embedding=excluded.embedding',
                        (sid,json.dumps(vectors),stamp))
            totals[name] = {'accepted':len(collected[name]),'total_samples':len(vectors)}
        if con.execute('PRAGMA foreign_key_check').fetchall():
            raise ValueError('Database relationship check failed; import rolled back.')
        con.commit()
        for name,result in totals.items():
            print(f"{name} (ID {ACCOUNTS[name]}): {result['accepted']} uploaded photos accepted; {result['total_samples']} total samples stored.")
        for path,reason in skipped:
            print(f'SKIPPED {path}: {reason}')
        print('Backup:', backup)
        print('Import completed. Other students, passwords, attendance and grades were unchanged.')
        return totals
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--consent-confirmed',action='store_true',help='Confirm both students agreed to facial attendance enrollment.')
    args=parser.parse_args()
    try:
        import faces
        if not faces.ready():
            raise ValueError('Face models are missing. Run .\\.venv\\Scripts\\python.exe scripts/download_models.py first.')
        run(Path(__file__).resolve().parent.parent, faces.embedding,args.consent_confirmed)
    except Exception as exc:
        print('IMPORT FAILED:', exc)
        raise SystemExit(1)
