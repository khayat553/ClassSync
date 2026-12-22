"""Run from the smart-ta folder with its virtual environment; stop app.py first."""
import csv
import os
from pathlib import Path
import secrets
import sqlite3
from datetime import date, datetime
from werkzeug.security import generate_password_hash

NAMES = ['Khayat', 'Rizwan', 'Haseeb', 'Umar', 'Gullam']

def update(root):
    path = root / 'instance' / 'smart_ta.db'
    if os.environ.get('DATABASE_URL'):
        raise RuntimeError('DATABASE_URL is configured. This updater supports the default local SQLite database only.')
    if not path.is_file():
        raise RuntimeError('Run this file from your smart-ta project folder. Existing database not found.')
    con = sqlite3.connect(path)
    con.execute('PRAGMA foreign_keys=ON')
    backup = path.with_name('smart_ta_before_roster_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '.db')
    with sqlite3.connect(backup) as destination:
        con.backup(destination)
    credentials = []
    try:
        con.execute('BEGIN IMMEDIATE')
        areeba = con.execute("SELECT id,name FROM users WHERE role='student' AND lower(email)='aj@ta'").fetchall()
        if len(areeba) != 1 or areeba[0][1].strip().lower() != 'areeba':
            raise RuntimeError('Areeba (aj@ta) was not found as expected. No records changed.')
        keep = {areeba[0][0]}
        for index, name in enumerate(NAMES, 1):
            email = name.lower() + '@smartta.test'
            registration = 'CUSTOM-' + str(index).zfill(3)
            existing = con.execute('SELECT id,name,role,registration FROM users WHERE email=?', (email,)).fetchone()
            if existing:
                if existing[1:] != (name, 'student', registration):
                    raise RuntimeError('Account collision for ' + email + '. No records changed.')
                student_id = existing[0]
            else:
                password = secrets.token_urlsafe(12)
                cursor = con.execute('INSERT INTO users(name,email,password,role,registration,auth_version) VALUES(?,?,?,?,?,1)',
                    (name,email,generate_password_hash(password,method='scrypt'),'student',registration))
                student_id = cursor.lastrowid
                credentials.append([name,email,registration,password])
            keep.add(student_id)
            for (course_id,) in con.execute('SELECT id FROM courses').fetchall():
                con.execute('INSERT OR IGNORE INTO enrollments(course_id,student_id,enrolled_on) VALUES(?,?,?)',
                            (course_id,student_id,date.today().isoformat()))
        removed = 0
        for (student_id,) in con.execute("SELECT id FROM users WHERE role='student'").fetchall():
            if student_id in keep:
                continue
            for table, column in [('attendance','student_id'),('submissions','student_id'),('faces','student_id'),('enrollments','student_id'),('audit','actor_id')]:
                con.execute(f'DELETE FROM {table} WHERE {column}=?', (student_id,))
            con.execute('DELETE FROM users WHERE id=?', (student_id,))
            removed += 1
        if con.execute('PRAGMA foreign_key_check').fetchall():
            raise RuntimeError('Database integrity check failed.')
        # Write generated passwords before committing so a file error rolls back the update.
        output = backup.with_name(backup.stem + '_logins.csv')
        if credentials:
            with output.open('x', newline='', encoding='utf-8') as handle:
                writer = csv.writer(handle)
                writer.writerow(['Name','Email','Temporary registration','Password'])
                writer.writerows(credentials)
        con.commit()
        print(f'Success: removed {removed} students. Kept Areeba and the five custom students.')
        print('Backup:', backup)
        if credentials:
            print('New student login details:', output)
        else:
            print('Custom accounts already exist; their passwords were preserved.')
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

if __name__ == '__main__':
    try:
        update(Path(__file__).resolve().parent.parent)
    except Exception as error:
        print('Update stopped:', error)
        raise SystemExit(1)
