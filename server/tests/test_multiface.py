import json
from datetime import date
import pytest
import faces
from db import Face

def test_legacy_and_multi_sample_scores():
    assert faces.similarity([1.,0.],[1.,0.]) == 1
    assert faces.similarity([1.,0.],[[0.,1.],[1.,0.]]) == 1
    with pytest.raises(ValueError):
        faces.similarity([1.,0.],[[1.,0.,0.]])

def test_multiple_samples_are_one_student(app, teacher, student, monkeypatch):
    monkeypatch.setattr(faces,'embedding',lambda _: [1.,0.,0.])
    assert student.call('/face','POST',{'image':'fixture','consent':True}).status_code == 200
    with app.db_factory() as db:
        record = db.get(Face,3)
        record.embedding=json.dumps([[1.,0.,0.],[0.99,0.1,0.]])
        db.commit()
    response=teacher.call('/courses/1/lessons','POST',{'title':'Multiple samples','date':date.today().isoformat()})
    assert response.status_code in (200,201)
    lid=response.json['id']
    assert teacher.call(f'/lessons/{lid}/scan','POST',{'image':'fixture'}).status_code==200
