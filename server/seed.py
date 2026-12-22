import json, os
from pathlib import Path
from sqlalchemy import select,func
from werkzeug.security import generate_password_hash
from app import create_app
from db import User,Course,Enrollment,Lesson,Attendance,Assessment
import ai
ROOT=Path(__file__).resolve().parent.parent
DEMO_PASSWORD=os.environ.get('CLASSSYNC_DEMO_PASSWORD','SmartTA-Demo-2026!')  # demo only; set env var outside local demo
def seed(app):
    with app.db_factory() as db:
        if db.scalar(select(func.count()).select_from(User)):return False
        data_dir=Path(os.environ.get('CLASSSYNC_DATA_DIR',ROOT/'data'))
        def load(name):return json.loads((data_dir/f'{name}.json').read_text())
        for row in load('teachers')+load('students'):db.add(User(**row,password=generate_password_hash(DEMO_PASSWORD)))
        db.flush()
        for row in load('courses'):db.add(Course(**row))
        db.flush()
        for row in load('enrollments'):db.add(Enrollment(**row))
        for row in load('lessons'):db.add(Lesson(**row))
        db.flush()
        for row in load('attendance'):db.add(Attendance(**row))
        for c in db.scalars(select(Course)):
            db.add(Assessment(course_id=c.id,title=c.code+' · Foundations quiz',kind='quiz',questions=json.dumps(ai.generate(c.syllabus,4,'quiz','easy')),published=True,provider='offline'))
        db.commit();return True
if __name__=='__main__':
    print('Demo dataset imported.' if seed(create_app()) else 'Database already contains users; seed skipped without changing records.')
    print('Teacher: teacher@smartta.test | Student: student@smartta.test | Password: '+DEMO_PASSWORD)
