import json
from datetime import date,timedelta
from sqlalchemy import select,func
from db import *
from conftest import Client
import ai,faces

def draft(teacher,kind='quiz'):
    r=teacher.call('/courses/1/generate','POST',{'title':'Practice','kind':kind,'difficulty':'medium','count':4,'provider':'offline'})
    assert r.status_code==201,r.json
    return r.json['id']

def test_seed_counts_and_idempotence(app):
    from seed import seed
    assert seed(app) is False
    with app.db_factory() as d:
        assert d.scalar(select(func.count()).select_from(User))==26
        assert d.scalar(select(func.count()).select_from(Attendance))==144
        assert d.scalar(select(func.count()).select_from(Enrollment))==24
        assert all(not u.password.startswith('SmartTA') for u in d.scalars(select(User)))
def test_unauthenticated(app):assert Client(app).call('/courses').status_code==401
def test_csrf(app):assert app.test_client().post('/api/login',json={}).status_code==403
def test_bad_login(app):assert Client(app).call('/login','POST',{'email':'teacher@smartta.test','password':'wrong'}).status_code==401
def test_login_throttle(app):
    c=Client(app)
    for _ in range(10):assert c.call('/login','POST',{'email':'bad@test.test','password':'wrong'}).status_code==401
    assert c.call('/login','POST',{'email':'bad@test.test','password':'wrong'}).status_code==429
def test_role_and_course_isolation(teacher,student):
    assert teacher.call('/courses/3/students').status_code==404
    assert student.call('/courses/1/students').status_code==403
    assert student.call('/courses','POST',{}).status_code==403
    assert len(teacher.call('/courses').json['courses'])==1
    assert len(student.call('/courses').json['courses'])==1

def test_attendance_denominator(app,teacher,student):
    before=student.call('/courses').json['courses'][0]['attendance']
    r=teacher.call('/courses/1/lessons','POST',{'title':'Today','date':str(date.today())});lid=r.json['id']
    assert student.call('/courses').json['courses'][0]['attendance']==before
    assert teacher.call(f'/lessons/{lid}/attendance','POST',{'student_id':3,'status':'present'}).status_code==200
    assert teacher.call(f'/lessons/{lid}/close','POST',{}).status_code==200
    after=student.call('/courses').json['courses'][0]['attendance']
    assert after['held']==before['held']+1 and after['present']==before['present']+1
    assert after['percentage']==round(after['present']/after['held']*100,1)
    teacher.call(f'/lessons/{lid}/attendance','POST',{'student_id':3,'status':'absent'})
    assert student.call('/courses').json['courses'][0]['attendance']['present']==before['present']

def test_future_session(teacher):
    lid=teacher.call('/courses/1/lessons','POST',{'title':'Future','date':str(date.today()+timedelta(days=1))}).json['id']
    assert teacher.call(f'/lessons/{lid}/close','POST',{}).status_code==400
    assert teacher.call(f'/lessons/{lid}/attendance','POST',{'student_id':3,'status':'present'}).status_code==400

def test_quiz_full_workflow(teacher,student):
    aid=draft(teacher)
    assert student.call(f'/assessments/{aid}').status_code==404
    full=teacher.call(f'/assessments/{aid}').json
    assert teacher.call(f'/assessments/{aid}/publish','POST',{}).status_code==200
    visible=student.call(f'/assessments/{aid}').json
    assert all('answer' not in q and 'source' not in q for q in visible['questions'])
    answers=[q['answer'] for q in full['questions']]
    r=student.call(f'/assessments/{aid}/submit','POST',{'answers':answers})
    assert r.status_code==201 and r.json['score']==100
    assert student.call(f'/assessments/{aid}/submit','POST',{'answers':answers}).status_code==409
    assert teacher.call(f'/assessments/{aid}','PUT',{'title':'x','questions':full['questions']}).status_code==400

def test_partial_answers_rejected(teacher,student):
    aid=draft(teacher);teacher.call(f'/assessments/{aid}/publish','POST',{})
    for answers in [[],[None]*4,[True]*4,[5]*4]:assert student.call(f'/assessments/{aid}/submit','POST',{'answers':answers}).status_code==400

def test_assignment_review(teacher,student,app):
    aid=draft(teacher,'assignment');teacher.call(f'/assessments/{aid}/publish','POST',{})
    assert student.call(f'/assessments/{aid}/submit','POST',{'answers':['A written answer with an example.']*4}).json['score'] is None
    s=teacher.call(f'/assessments/{aid}/submissions').json['submissions'][0]
    other=Client(app,'teacher2@smartta.test')
    assert other.call(f"/submissions/{s['id']}/grade",'POST',{'score':80,'feedback':'Good work.'}).status_code==403
    assert teacher.call(f"/submissions/{s['id']}/grade",'POST',{'score':80,'feedback':'Good work.'}).status_code==200
    result=student.call(f'/assessments/{aid}').json['submission'];assert result['approved'] and result['score']==80

def test_draft_edit(teacher):
    aid=draft(teacher);a=teacher.call(f'/assessments/{aid}').json;a['questions'][0]['prompt']='Updated question prompt?'
    assert teacher.call(f'/assessments/{aid}','PUT',{'title':'Revised','questions':a['questions']}).status_code==200
    a['questions'][0]['source']='invented evidence'
    assert teacher.call(f'/assessments/{aid}','PUT',{'title':'Revised','questions':a['questions']}).status_code==400

def test_enrollment_and_login(teacher,app):
    r=teacher.call('/courses/1/students','POST',{'name':'New Student','email':'new@smartta.test','registration':'NEW-1'})
    assert r.status_code==201
    c=Client(app);assert c.call('/login','POST',{'email':'new@smartta.test','password':r.json['temporary_password']}).status_code==200
    assert c.call('/courses/2/lessons').status_code==404
    assert teacher.call('/courses/1/students','POST',{'name':'New Student','email':'new@smartta.test','registration':'NEW-1'}).status_code==409

def test_face_consent_and_delete(student,monkeypatch,app):
    assert student.call('/face','POST',{'image':'invalid','consent':False}).status_code==400
    monkeypatch.setattr(faces,'embedding',lambda _: [1.,0.,0.])
    assert student.call('/face','POST',{'image':'test-frame','consent':True}).status_code==200
    assert student.call('/face').json['enrolled']
    assert student.call('/face','DELETE',{}).status_code==200
    assert not student.call('/face').json['enrolled']

def test_face_match_pipeline_and_duplicate_guard(teacher,student,monkeypatch):
    # Isolates business workflow; actual image/model behavior is tested separately.
    monkeypatch.setattr(faces,'embedding',lambda _:[1.,0.,0.])
    student.call('/face','POST',{'image':'fixture','consent':True})
    lid=teacher.call('/courses/1/lessons','POST',{'title':'Scan','date':str(date.today())}).json['id']
    assert teacher.call(f'/lessons/{lid}/scan','POST',{'image':'fixture'}).status_code==200
    assert teacher.call(f'/lessons/{lid}/scan','POST',{'image':'fixture'}).status_code==409
    teacher.call(f'/lessons/{lid}/close','POST',{})
    assert teacher.call(f'/lessons/{lid}/scan','POST',{'image':'fixture'}).status_code==400

def test_unknown_face(teacher,monkeypatch):
    monkeypatch.setattr(faces,'embedding',lambda _:[1.,0.,0.])
    lid=teacher.call('/courses/1/lessons','POST',{'title':'Scan','date':str(date.today())}).json['id']
    assert teacher.call(f'/lessons/{lid}/scan','POST',{'image':'fixture'}).status_code==422

def test_password_logout(teacher,app):
    assert teacher.call('/password','POST',{'current':'wrong','new':'A-secure-new-password'}).status_code==403
    assert teacher.call('/password','POST',{'current':'SmartTA-Demo-2026!','new':'A-secure-new-password'}).status_code==200
    teacher.call('/logout','POST',{});assert teacher.call('/courses').status_code==401
    c=Client(app);assert c.call('/login','POST',{'email':'teacher@smartta.test','password':'A-secure-new-password'}).status_code==200

def test_audit_and_headers(teacher):
    draft(teacher)
    assert teacher.call('/audit').json['events'][0]['action']=='assessment.generated'
    r=teacher.call('/courses');assert r.headers['Cache-Control']=='no-store' and 'frame-ancestors' in r.headers['Content-Security-Policy']

def test_generator_requires_evidence():
    import pytest
    with pytest.raises(ValueError):ai.generate('One: an insufficient syllabus.',4,'quiz','medium')

def test_generator_unique_sources(teacher):
    aid=draft(teacher);q=teacher.call(f'/assessments/{aid}').json['questions']
    assert len({x['source'] for x in q})==4

def test_bad_input_returns_json(teacher):
    for data in [{'title':'x','kind':'quiz','difficulty':'medium','count':True},{'title':'x','kind':'unknown','difficulty':'medium','count':4}]:
        r=teacher.call('/courses/1/generate','POST',data);assert r.status_code==400 and 'error' in r.json

def test_password_change_revokes_other_sessions(app,teacher):
    other=Client(app,'teacher@smartta.test')
    assert teacher.call('/password','POST',{'current':'SmartTA-Demo-2026!','new':'A-secure-new-password'}).status_code==200
    assert other.call('/courses').status_code==401
    assert teacher.call('/courses').status_code==200

def test_new_enrollment_excludes_past_sessions(teacher,app):
    r=teacher.call('/courses/1/students','POST',{'name':'Late arrival','email':'late@smartta.test','registration':'LATE-1'})
    c=Client(app);login=c.call('/login','POST',{'email':'late@smartta.test','password':r.json['temporary_password']});c.csrf=login.json['csrf']
    assert c.call('/courses').json['courses'][0]['attendance']=={'present':0,'held':0,'percentage':None}

    assert c.call('/courses/1/lessons').json['lessons']==[]
