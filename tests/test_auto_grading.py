import json, time
import pytest
from conftest import Client

def wait_graded(client, aid, timeout=10):
    deadline=time.time()+timeout
    while time.time()<deadline:
        sub=client.call(f'/assessments/{aid}').json['submission']
        if sub and (sub['approved'] or sub.get('grading_status')=='failed'):
            return sub
        time.sleep(0.1)
    raise AssertionError(f'grading did not finish: {sub}')
from test_requested_changes import assignment, mock_llm

def publish(teacher):
    aid=assignment(teacher,'Give partial marks; no example means zero example marks.')
    teacher.call(f'/assessments/{aid}/publish','POST',{})
    return aid

def good_model(payload):
    context=json.loads(payload['messages'][1]['content'])
    assert context['overall_teacher_instructions']=='Give partial marks; no example means zero example marks.'
    return {'questions':[{'suggested_marks':6,'reasoning':'Accurate concept, but no worked example.','evidence':['Testing finds defects.']}]}

def test_submit_automatically_releases_grade(teacher,student,monkeypatch):
    aid=publish(teacher)
    mock_llm(monkeypatch,good_model)
    response=student.call(f'/assessments/{aid}/submit','POST',{'answers':['Testing finds defects.']})
    assert response.status_code==201
    # Grading is background now: submission is saved first, grade follows.
    assert response.json['score'] is None and not response.json['approved']
    submission=wait_graded(student,aid)
    assert submission['score']==60
    assert submission['score']==60 and 'no worked example' in submission['feedback']
    assert teacher.call(f'/assessments/{aid}/submissions').json['submissions'][0]['approved']
    assert teacher.call('/audit').json['events'][0]['action']=='assessment.published' # student actor owns automatic audit
    assert student.call(f'/assessments/{aid}/submit','POST',{'answers':['Another answer']}).status_code==409

def test_saved_on_failure_then_student_can_retry(app,teacher,student,monkeypatch):
    aid=publish(teacher)
    import urllib.request
    def fail(*args,**kwargs):raise OSError('unavailable')
    monkeypatch.setattr(urllib.request,'urlopen',fail)
    response=student.call(f'/assessments/{aid}/submit','POST',{'answers':['Testing finds defects.']})
    assert response.status_code==201 and not response.json['approved']
    submission=wait_graded(student,aid)
    assert submission['grading_status']=='failed'
    assert 'saved' in submission['feedback']
    sid=submission['id']
    other=Client(app,'student2@smartta.test')
    assert other.call(f'/submissions/{sid}/auto-grade','POST',{}).status_code==403
    mock_llm(monkeypatch,good_model)
    student.call(f'/submissions/{sid}/auto-grade','POST',{})
    assert wait_graded(student,aid)['score']==60
    teacher.call(f'/submissions/{sid}/grade','POST',{'score':75,'feedback':'Teacher correction'})
    assert student.call(f'/submissions/{sid}/auto-grade','POST',{}).json['score']==75

def test_incomplete_ai_result_not_released(teacher,student,monkeypatch):
    aid=publish(teacher)
    mock_llm(monkeypatch,lambda _: {'questions':[{'suggested_marks':None,'reasoning':'Insufficient evidence','evidence':[]}]})
    r=student.call(f'/assessments/{aid}/submit','POST',{'answers':['Testing finds defects.']})
    assert r.status_code==201 and r.json['score'] is None and not r.json['approved']
    sub=wait_graded(student,aid)
    assert sub['score'] is None and not sub['approved'] and sub['grading_status']=='failed'
