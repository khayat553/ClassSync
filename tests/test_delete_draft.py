import pytest
from conftest import Client
from db import Assessment, Submission

def draft(teacher,kind='assignment'):
    r=teacher.call('/courses/1/generate','POST',{'title':'Discard this draft','kind':kind,'difficulty':'easy','count':1})
    assert r.status_code==201
    return r.json['id']

@pytest.mark.parametrize('kind',['quiz','assignment'])
def test_owner_can_delete_draft_and_audit_remains(app,teacher,kind):
    aid=draft(teacher,kind)
    assert teacher.call(f'/assessments/{aid}','DELETE').status_code==200
    assert teacher.call(f'/assessments/{aid}').status_code==404
    assert aid not in [a['id'] for a in teacher.call('/courses/1/assessments').json['assessments']]
    assert teacher.call('/audit').json['events'][0]['action']=='assessment.draft_deleted'

def test_delete_rejects_students_other_teachers_and_missing_csrf(app,teacher,student):
    aid=draft(teacher)
    assert student.call(f'/assessments/{aid}','DELETE').status_code==403
    other=Client(app,'teacher2@smartta.test')
    assert other.call(f'/assessments/{aid}','DELETE').status_code==403
    assert teacher.client.delete(f'/api/assessments/{aid}').status_code==403
    assert teacher.call(f'/assessments/{aid}').status_code==200

def test_published_assessment_cannot_be_deleted(teacher):
    aid=draft(teacher)
    teacher.call(f'/assessments/{aid}/publish','POST',{})
    assert teacher.call(f'/assessments/{aid}','DELETE').status_code==409
    assert teacher.call(f'/assessments/{aid}').json['published']

def test_draft_with_submission_is_preserved(app,teacher):
    aid=draft(teacher)
    with app.db_factory() as db:
        db.add(Submission(assessment_id=aid,student_id=3,answers='["Existing work"]',approved=False))
        db.commit()
    assert teacher.call(f'/assessments/{aid}','DELETE').status_code==409
    with app.db_factory() as db:
        assert db.get(Assessment,aid) is not None
        assert db.query(Submission).filter_by(assessment_id=aid).count()==1
