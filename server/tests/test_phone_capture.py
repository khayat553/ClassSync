import json
from datetime import date
import faces
from db import Face, Attendance

def _lesson(teacher):
    return teacher.call('/courses/1/lessons','POST',{'title':'Phone','date':date.today().isoformat()}).json['id']

def test_capture_link_and_phone_photo(app,teacher,student,monkeypatch):
    with app.db_factory() as db:
        db.add(Face(student_id=3,embedding=json.dumps([1,0,0]),consent_at='test'));db.commit()
    monkeypatch.setattr(faces,'class_embeddings',lambda _: {'width':100,'height':100,'faces':[{'box':[0,0,50,50],'embedding':[1,0,0]}]})
    lid=_lesson(teacher)
    assert student.call(f'/lessons/{lid}/capture-link','POST',{}).status_code==403
    r=teacher.call(f'/lessons/{lid}/capture-link','POST',{})
    assert r.status_code==200 and '/capture/' in r.json['url'] and r.json['expires_minutes']==15
    token=r.json['url'].rstrip('/').split('/')[-1]
    anon=app.test_client()
    assert anon.get(f'/capture/{token}').status_code==200
    assert b'Take class photo' in anon.get(f'/capture/{token}').data
    assert b'capture="environment"' in anon.get(f'/capture/{token}').data
    info=anon.get(f'/api/capture/{token}')
    assert info.status_code==200 and info.json['title']=='Phone'
    # phone submits without login/CSRF, same endpoint logic
    res=anon.post(f'/api/capture/{token}/class-photo',json={'image':'x'})
    assert res.status_code==200 and res.json['marked']==1
    # repeat does not duplicate
    res2=anon.post(f'/api/capture/{token}/class-photo',json={'image':'x'})
    assert res2.json['marked']==0 and res2.json['results'][0]['status']=='already_recorded'
    with app.db_factory() as db:
        assert db.query(Attendance).filter_by(lesson_id=lid,status='present').count()==1

def test_capture_bad_token_and_closed(app,teacher):
    anon=app.test_client()
    assert anon.get('/api/capture/nope').status_code==410
    assert anon.post('/api/capture/nope/class-photo',json={'image':'x'}).status_code==410
    assert b'Link expired' in anon.get('/capture/nope').data
    lid=_lesson(teacher)
    token=teacher.call(f'/lessons/{lid}/capture-link','POST',{}).json['url'].rstrip('/').split('/')[-1]
    teacher.call(f'/lessons/{lid}/close','POST',{})
    assert anon.post(f'/api/capture/{token}/class-photo',json={'image':'x'}).status_code==400
    assert teacher.call(f'/lessons/{lid}/capture-link','POST',{}).status_code==400
