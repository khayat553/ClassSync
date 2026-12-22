import json
import sqlite3
from datetime import date
from pathlib import Path
import pytest
from sqlalchemy import select
from db import Attendance, Face, Submission
from conftest import Client
import faces
import grading

def assignment(teacher, instructions=''):
    r=teacher.call('/courses/1/generate','POST',{'title':'Overall guidance','kind':'assignment','difficulty':'medium','count':1,'grading_instructions':instructions})
    assert r.status_code==201, r.json
    return r.json['id']

def submit(teacher,student,aid):
    assert teacher.call(f'/assessments/{aid}/publish','POST',{}).status_code==200
    assert student.call(f'/assessments/{aid}/submit','POST',{'answers':['Correct reasoning with a practical example.']}).status_code==201
    return teacher.call(f'/assessments/{aid}/submissions').json['submissions'][0]['id']

def test_everyone_absent_then_only_matches_present(app,teacher,monkeypatch):
    lid=teacher.call('/courses/1/lessons','POST',{'title':'Today','date':date.today().isoformat()}).json['id']
    initial=teacher.call(f'/lessons/{lid}/attendance').json['records']
    assert len(initial)==24 and all(r['status']=='absent' for r in initial)
    with app.db_factory() as db:
        db.add(Face(student_id=3,embedding='[1,0]',consent_at='test'));db.commit()
        assert len(list(db.scalars(select(Attendance).where(Attendance.lesson_id==lid))))==24
    monkeypatch.setattr(faces,'class_embeddings',lambda _: {'width':400,'height':300,'faces':[{'box':[0,0,50,50],'embedding':[1,0]},{'box':[100,0,50,50],'embedding':[0,1]}]})
    result=teacher.call(f'/lessons/{lid}/class-photo','POST',{'image':'test'}).json
    assert result['marked']==1 and result['results'][1]['status']=='review'
    records=teacher.call(f'/lessons/{lid}/attendance').json['records']
    assert [r['student_id'] for r in records if r['status']=='present']==[3]
    assert sum(r['status']=='absent' for r in records)==23
    assert teacher.call(f'/lessons/{lid}/class-photo','POST',{'image':'test'}).json['marked']==0
    teacher.call(f'/lessons/{lid}/attendance','POST',{'student_id':3,'status':'absent'})
    assert teacher.call(f'/lessons/{lid}/class-photo','POST',{'image':'test'}).json['marked']==0
    assert all(r['status']=='absent' for r in teacher.call(f'/lessons/{lid}/attendance').json['records'])

@pytest.mark.parametrize('instructions',['','Accept paraphrases; prioritize practical examples.'])
def test_overall_instructions_persist_private_and_optional(app,teacher,student,instructions):
    aid=assignment(teacher,instructions)
    # A separate login/connection sees the saved text.
    other=Client(app,'teacher@smartta.test')
    assert other.call(f'/assessments/{aid}').json['grading_instructions']==instructions
    updated='Give partial marks for sound reasoning.'
    assert teacher.call(f'/assessments/{aid}/grading-instructions','PUT',{'grading_instructions':updated}).status_code==200
    assert other.call(f'/assessments/{aid}').json['grading_instructions']==updated
    sid=submit(teacher,student,aid)
    assert 'grading_instructions' not in student.call(f'/assessments/{aid}').json
    assert student.call(f'/assessments/{aid}/grading-instructions','PUT',{'grading_instructions':''}).status_code==403
    assert teacher.call(f'/submissions/{sid}/suggest-grade','POST',{'provider':'offline'}).json['suggested_score'] is None
    assert teacher.call(f'/submissions/{sid}/grade','POST',{'score':73,'feedback':'Reviewed reasoning and example.'}).status_code==200
    assert student.call(f'/assessments/{aid}').json['submission']['score']==73
    assert teacher.call(f'/assessments/{aid}/grading-instructions','PUT',{'grading_instructions':''}).status_code==200
    assert student.call(f'/assessments/{aid}').json['submission']['score']==73

def test_no_per_question_configuration_needed(teacher,student):
    aid=assignment(teacher)
    a=teacher.call(f'/assessments/{aid}').json
    q=a['questions'][0]
    for key in ('rubric','reference_answer','key_concepts'):
        q.pop(key,None)
    assert teacher.call(f'/assessments/{aid}','PUT',{'title':a['title'],'questions':[q]}).status_code==200
    sid=submit(teacher,student,aid)
    assert teacher.call(f'/submissions/{sid}/suggest-grade','POST',{'provider':'offline'}).status_code==200

def mock_llm(monkeypatch,callback):
    import urllib.request
    class Response:
        def __init__(self,value):self.value=value
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def read(self):return json.dumps({'message':{'content':json.dumps(self.value)}}).encode()
    def call(request,**kwargs):
        payload=json.loads(request.data)
        return Response(callback(payload))
    monkeypatch.setattr(urllib.request,'urlopen',call)

def test_ai_receives_overall_rules_and_never_publishes(app,teacher,student,monkeypatch):
    aid=assignment(teacher,'Prioritize practical examples.')
    sid=submit(teacher,student,aid)
    # Background auto-grading (no Ollama in tests) must finish failing first,
    # otherwise it can pick up the mock below and release a grade (race).
    import time
    for _ in range(100):
        sub=student.call(f'/assessments/{aid}').json['submission']
        if sub and sub.get('grading_status')=='failed':break
        time.sleep(0.1)
    captured=[]
    def model(payload):
        context=json.loads(payload['messages'][1]['content']);captured.append(context)
        return {'questions':[{'suggested_marks':7,'reasoning':'Partial credit: explanation needs detail.','evidence':['practical example']}]}
    mock_llm(monkeypatch,model)
    response=teacher.call(f'/submissions/{sid}/suggest-grade','POST',{'provider':'ollama'})
    assert response.status_code==200 and response.json['suggested_score']==70
    assert captured[0]['overall_teacher_instructions']=='Prioritize practical examples.'
    assert captured[0]['official_material'] and captured[0]['questions'][0]['question']
    with app.db_factory() as db:
        s=db.get(Submission,sid);assert s.score is None and not s.approved
    assert student.call(f'/assessments/{aid}').json['submission']['score'] is None

@pytest.mark.parametrize('marks,evidence',[(11,['example']),(float('nan'),['example']),(True,['example'])])
def test_ai_rejects_invalid_marks_and_fabricated_evidence(monkeypatch,marks,evidence):
    mock_llm(monkeypatch,lambda _: {'questions':[{'suggested_marks':marks,'reasoning':'Reason','evidence':evidence}]})
    with pytest.raises(ValueError,match='No grades were changed'):
        grading.suggest([{'prompt':'Explain testing','max_marks':10}],['example'],'','material','ollama')

def test_ai_fabricated_evidence_is_dropped_not_fatal(monkeypatch):
    # Grounding fix 2026-12-01: ungroundable evidence is dropped+logged,
    # marks/reasoning validation still applies; grade is not failed.
    mock_llm(monkeypatch,lambda _: {'questions':[{'suggested_marks':5,'reasoning':'Reason','evidence':['fabricated evidence']}]})
    result=grading.suggest([{'prompt':'Explain testing','max_marks':10}],['example'],'','material','ollama')
    assert result['questions'][0]['evidence']==[]
    assert result['questions'][0]['suggested_marks']==5

def test_ai_unavailable_does_not_fabricate_score(monkeypatch):
    import urllib.request
    def unavailable(*args,**kwargs):raise OSError('offline')
    monkeypatch.setattr(urllib.request,'urlopen',unavailable)
    with pytest.raises(ValueError,match='No grades were changed'):
        grading.suggest([{'prompt':'Explain testing'}],['An answer'],'Use examples','','ollama')

def test_existing_database_migration_preserves_assessment(tmp_path):
    from db import connect
    path=tmp_path/'old.db'
    with sqlite3.connect(path) as c:
        c.execute('CREATE TABLE assessments (id INTEGER PRIMARY KEY, course_id INTEGER, title TEXT, kind TEXT, questions TEXT, published BOOLEAN, provider TEXT)')
        c.execute("INSERT INTO assessments VALUES (7,1,'Old work','assignment','[]',0,'offline')")
    engine,_=connect('sqlite:///'+str(path));engine.dispose()
    with sqlite3.connect(path) as c:
        assert c.execute('SELECT title,grading_instructions FROM assessments').fetchall()==[('Old work','')]
    backups=list(tmp_path.glob('before_grading_instructions_*.db'))
    assert len(backups)==1
    engine,_=connect('sqlite:///'+str(path));engine.dispose()
    assert len(list(tmp_path.glob('before_grading_instructions_*.db')))==1

def test_student_list_status_changes_only_after_approval(teacher,student):
    aid=assignment(teacher)
    teacher.call(f'/assessments/{aid}/publish','POST',{})
    def row():return next(r for r in student.call('/courses/1/assessments').json['assessments'] if r['id']==aid)
    assert row()['status']=='not submitted' and row()['score'] is None
    sid=submit(teacher,student,aid)
    assert row()['status']=='submitted' and row()['score'] is None
    teacher.call(f'/submissions/{sid}/grade','POST',{'score':80,'feedback':'Reviewed'})
    assert row()['status']=='graded' and row()['score']==80
