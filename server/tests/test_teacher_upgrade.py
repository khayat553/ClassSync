import json
from datetime import date
import pytest
import faces,grading
from db import Face,Submission,Attendance

def test_written_checker():
 q={'source':'Testing finds defects','key_concepts':['testing|verification','defects|bugs'],'max_marks':10}
 r=grading.check_written(q,'Testing finds bugs')
 assert r['suggested_marks']==10 and r['review_required']
 assert grading.check_written(q,'Not testing')['warning'].startswith('Possible negation')
 assert grading.check_written({'source':'Reference'},'Answer')['suggested_marks'] is None
 with pytest.raises(ValueError):grading.validate_parameters({'source':'x','max_marks':float('nan')})

def test_missing_quiz_counts(teacher,student):
 aid=teacher.call('/courses/1/generate','POST',{'title':'Quiz','kind':'quiz','difficulty':'easy','count':2}).json['id']
 qs=teacher.call(f'/assessments/{aid}').json['questions']
 teacher.call(f'/assessments/{aid}/publish','POST',{})
 student.call(f'/assessments/{aid}/submit','POST',{'answers':[qs[0]['answer'],(qs[1]['answer']+1)%4]})
 r=teacher.call(f'/assessments/{aid}/submissions').json
 assert r['submitted']==1 and r['not_submitted']==23
 assert r['submissions'][0]['breakdown']['correct']==1
 assert r['submissions'][0]['breakdown']['wrong']==1
 assert student.call(f'/assessments/{aid}/submissions').status_code==403

def test_suggestion_private_not_published(app,teacher,student):
 aid=teacher.call('/courses/1/generate','POST',{'title':'Assignment','kind':'assignment','difficulty':'easy','count':1}).json['id']
 a=teacher.call(f'/assessments/{aid}').json
 a['questions'][0].update(reference_answer='Testing finds defects',key_concepts=['testing','defects'],max_marks=10)
 assert teacher.call(f'/assessments/{aid}','PUT',{'title':a['title'],'questions':a['questions']}).status_code==200
 teacher.call(f'/assessments/{aid}/publish','POST',{})
 q=student.call(f'/assessments/{aid}').json['questions'][0]
 assert 'reference_answer' not in q and 'key_concepts' not in q
 student.call(f'/assessments/{aid}/submit','POST',{'answers':['Testing finds defects']})
 sid=teacher.call(f'/assessments/{aid}/submissions').json['submissions'][0]['id']
 assert teacher.call(f'/submissions/{sid}/suggest-grade','POST',{}).json['suggested_score']==100
 assert student.call(f'/submissions/{sid}/suggest-grade','POST',{}).status_code==403
 with app.db_factory() as db:
  s=db.get(Submission,sid);assert s.score is None and not s.approved

def test_class_photo_grouping_permissions_and_repeats(app,teacher,student,monkeypatch):
 with app.db_factory() as db:
  db.add(Face(student_id=3,embedding=json.dumps([[1,0,0],[.99,.01,0]]),consent_at='test'))
  db.add(Face(student_id=4,embedding=json.dumps([0,1,0]),consent_at='test'));db.commit()
 detections=[{'box':[0,0,100,100],'embedding':v} for v in ([1,0,0],[0,1,0],[1,0,0],[0,0,1],[.7,.7,0])]
 detections.append({'box':[0,0,20,20],'reason':'Face too small'})
 monkeypatch.setattr(faces,'class_embeddings',lambda _: {'width':600,'height':200,'faces':detections})
 lid=teacher.call('/courses/1/lessons','POST',{'title':'Group','date':date.today().isoformat()}).json['id']
 assert student.call(f'/lessons/{lid}/class-photo','POST',{'image':'x'}).status_code==403
 r=teacher.call(f'/lessons/{lid}/class-photo','POST',{'image':'x'})
 assert r.status_code==200 and r.json['marked']==2
 assert [x['status'] for x in r.json['results']]==['present','present','duplicate','review','review','review']
 assert teacher.call(f'/lessons/{lid}/class-photo','POST',{'image':'x'}).json['marked']==0
 with app.db_factory() as db:assert db.query(Attendance).filter_by(lesson_id=lid,status='present').count()==2
 teacher.call(f'/lessons/{lid}/close','POST',{})
 assert teacher.call(f'/lessons/{lid}/class-photo','POST',{'image':'x'}).status_code==400

def test_class_photo_wrong_course(teacher,monkeypatch):
 monkeypatch.setattr(faces,'class_embeddings',lambda _:pytest.fail('Detection must not run without authorization'))
 assert teacher.call('/lessons/99999/class-photo','POST',{'image':'x'}).status_code==404

def test_published_criteria_can_change_without_regrading(teacher,student):
 aid=teacher.call('/courses/1/generate','POST',{'title':'Criteria','kind':'assignment','difficulty':'easy','count':1}).json['id']
 teacher.call(f'/assessments/{aid}/publish','POST',{})
 data={'criteria':[{'reference_answer':'A reference definition','key_concepts':['definition'],'max_marks':5}]}
 assert student.call(f'/assessments/{aid}/checking-criteria','PUT',data).status_code==403
 assert teacher.call(f'/assessments/{aid}/checking-criteria','PUT',data).status_code==200
 data['criteria'][0]['max_marks']=-2
 assert teacher.call(f'/assessments/{aid}/checking-criteria','PUT',data).status_code==400
 assert teacher.call(f'/assessments/{aid}').json['questions'][0]['max_marks']==5
