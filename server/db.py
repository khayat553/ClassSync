from sqlalchemy import create_engine, Column, Integer, String, Text, ForeignKey, UniqueConstraint, Boolean, Float, event, inspect
from sqlalchemy.orm import declarative_base, sessionmaker
Base = declarative_base()
class User(Base):
    __tablename__='users'
    id=Column(Integer,primary_key=True)
    name=Column(String(120),nullable=False)
    email=Column(String(180),unique=True,nullable=False)
    password=Column(String(255),nullable=False)
    role=Column(String(20),nullable=False)
    registration=Column(String(50),unique=True)
    auth_version=Column(Integer,default=1,nullable=False)
class Course(Base):
    __tablename__='courses'
    id=Column(Integer,primary_key=True)
    title=Column(String(150),nullable=False)
    code=Column(String(30),unique=True,nullable=False)
    teacher_id=Column(Integer,ForeignKey('users.id'),nullable=False)
    syllabus=Column(Text(16777215),nullable=False)
class Enrollment(Base):
    __tablename__='enrollments'
    id=Column(Integer,primary_key=True)
    course_id=Column(Integer,ForeignKey('courses.id'),nullable=False)
    student_id=Column(Integer,ForeignKey('users.id'),nullable=False)
    enrolled_on=Column(String(10),nullable=False)
    __table_args__=(UniqueConstraint('course_id','student_id'),)
class Lesson(Base):
    __tablename__='lessons'
    id=Column(Integer,primary_key=True)
    course_id=Column(Integer,ForeignKey('courses.id'),nullable=False)
    date=Column(String(10),nullable=False)
    title=Column(String(150),nullable=False)
    closed=Column(Boolean,default=False,nullable=False)
class Attendance(Base):
    __tablename__='attendance'
    id=Column(Integer,primary_key=True)
    lesson_id=Column(Integer,ForeignKey('lessons.id'),nullable=False)
    student_id=Column(Integer,ForeignKey('users.id'),nullable=False)
    status=Column(String(12),nullable=False)
    method=Column(String(20),nullable=False)
    __table_args__=(UniqueConstraint('lesson_id','student_id'),)
class Assessment(Base):
    __tablename__='assessments'
    id=Column(Integer,primary_key=True)
    course_id=Column(Integer,ForeignKey('courses.id'),nullable=False)
    title=Column(String(150),nullable=False)
    kind=Column(String(20),nullable=False)
    questions=Column(Text(16777215),nullable=False)
    grading_instructions=Column(Text,default='',nullable=False)
    published=Column(Boolean,default=False,nullable=False)
    provider=Column(String(30),nullable=False)
class Submission(Base):
    __tablename__='submissions'
    id=Column(Integer,primary_key=True)
    assessment_id=Column(Integer,ForeignKey('assessments.id'),nullable=False)
    student_id=Column(Integer,ForeignKey('users.id'),nullable=False)
    answers=Column(Text(16777215),nullable=False)
    score=Column(Float)
    feedback=Column(Text(16777215),default='')
    approved=Column(Boolean,default=False,nullable=False)
    grading_status=Column(String(20),default='',nullable=False)
    grading_error=Column(Text,default='',nullable=False)
    grading_attempts=Column(Integer,default=0,nullable=False)
    __table_args__=(UniqueConstraint('assessment_id','student_id'),)
class Face(Base):
    __tablename__='faces'
    student_id=Column(Integer,ForeignKey('users.id'),primary_key=True)
    embedding=Column(Text(16777215),nullable=False)
    consent_at=Column(String(40),nullable=False)
class Audit(Base):
    __tablename__='audit'
    id=Column(Integer,primary_key=True)
    actor_id=Column(Integer,ForeignKey('users.id'),nullable=False)
    action=Column(String(100),nullable=False)
    detail=Column(Text(16777215),nullable=False)
    created_at=Column(String(40),nullable=False)
def connect(url):
    engine=create_engine(url,connect_args={'check_same_thread':False} if url.startswith('sqlite') else {},pool_pre_ping=True)
    if url.startswith('sqlite'):
        @event.listens_for(engine,'connect')
        def pragma(conn,_): conn.execute('PRAGMA foreign_keys=ON')
    Base.metadata.create_all(engine)
    # Migration: submissions grading-status columns (backs up the DB file first, once).
    sub_columns={c['name'] for c in inspect(engine).get_columns('submissions')}
    missing_sub=[c for c in ('grading_status','grading_error','grading_attempts') if c not in sub_columns]
    if missing_sub:
        if engine.dialect.name == 'sqlite':
            import sqlite3
            from pathlib import Path
            from datetime import datetime
            path=engine.url.database
            if path and path != ':memory:':
                backup=Path(path).with_name('before_grading_status_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.db')
                with sqlite3.connect(path) as source, sqlite3.connect(backup) as target:
                    source.backup(target)
        with engine.begin() as connection:
            for col,ddl in (('grading_status',"ALTER TABLE submissions ADD COLUMN grading_status VARCHAR(20) DEFAULT ''"),('grading_error',"ALTER TABLE submissions ADD COLUMN grading_error TEXT DEFAULT ''"),('grading_attempts',"ALTER TABLE submissions ADD COLUMN grading_attempts INTEGER DEFAULT 0")):
                if col in missing_sub:
                    connection.exec_driver_sql(ddl)
            connection.exec_driver_sql("UPDATE submissions SET grading_status = '' WHERE grading_status IS NULL")
            connection.exec_driver_sql("UPDATE submissions SET grading_error = '' WHERE grading_error IS NULL")
            connection.exec_driver_sql("UPDATE submissions SET grading_attempts = 0 WHERE grading_attempts IS NULL")
    columns={c['name'] for c in inspect(engine).get_columns('assessments')}
    if 'grading_instructions' not in columns:
        if engine.dialect.name == 'sqlite':
            import sqlite3
            from pathlib import Path
            from datetime import datetime
            path=engine.url.database
            if path and path != ':memory:':
                backup=Path(path).with_name('before_grading_instructions_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.db')
                with sqlite3.connect(path) as source, sqlite3.connect(backup) as target:
                    source.backup(target)
        with engine.begin() as connection:
            connection.exec_driver_sql("ALTER TABLE assessments ADD COLUMN grading_instructions TEXT")
            connection.exec_driver_sql("UPDATE assessments SET grading_instructions = '' WHERE grading_instructions IS NULL")
    return engine,sessionmaker(bind=engine,expire_on_commit=False)
