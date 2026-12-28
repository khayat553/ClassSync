import os, json, secrets, time, logging, threading, hashlib, socket, io, base64
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(name)s %(levelname)s %(message)s')
from pathlib import Path
from datetime import datetime, timezone, timedelta, date
from functools import wraps
from flask import Flask, request, session, jsonify, g, render_template
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException
from db import *
import ai, faces, grading
ROOT=Path(__file__).resolve().parent.parent  # project root; this file lives in server/

def create_app(config=None):
    app=Flask(__name__,template_folder=str(ROOT/'client'/'templates'),static_folder=str(ROOT/'client'/'static'))
    (ROOT/'instance').mkdir(exist_ok=True)
    secret=os.environ.get('SECRET_KEY')
    if not secret:
        path=ROOT/'instance'/'secret.key'
        if not path.exists():
            try:
                with path.open('x') as f: f.write(secrets.token_hex(32))
                path.chmod(0o600)
            except FileExistsError: pass
        secret=path.read_text()
    app.config.update(SECRET_KEY=secret,MAX_CONTENT_LENGTH=18*1024*1024,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',SESSION_COOKIE_SECURE=os.environ.get('COOKIE_SECURE')=='1',PERMANENT_SESSION_LIFETIME=timedelta(hours=8),DATABASE_URL=os.environ.get('DATABASE_URL','sqlite:///'+str(ROOT/'instance'/'smart_ta.db')))
    if config: app.config.update(config)
    engine, factory=connect(app.config['DATABASE_URL']);app.db_factory=factory
    attempts={}
    capture_tokens={};capture_lock=threading.Lock()
    def fail(message,status=400):
        from flask import abort
        abort(status,description=message)
    @app.before_request
    def before():
        g.db=factory();g.user=g.db.get(User,session.get('uid')) if session.get('uid') else None
        if g.user and session.get('auth_version')!=g.user.auth_version:
            session.clear();g.user=None
        if request.path.startswith('/api/') and not request.path.startswith('/api/capture/') and request.method not in ('GET','HEAD','OPTIONS'):
            token=request.headers.get('X-CSRF-Token','')
            if not session.get('csrf') or not secrets.compare_digest(token,session['csrf']): fail('Invalid CSRF token. Refresh and retry.',403)
    @app.teardown_request
    def teardown(exc):
        if hasattr(g,'db'): g.db.close()
    @app.after_request
    def headers(r):
        r.headers['X-Content-Type-Options']='nosniff';r.headers['X-Frame-Options']='DENY'
        r.headers['Content-Security-Policy']="default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; connect-src 'self'; media-src 'self' blob:; frame-ancestors 'none'"
        if request.path.startswith('/api/'): r.headers['Cache-Control']='no-store'
        return r
    @app.errorhandler(HTTPException)
    def http_error(e): return jsonify(error=e.description),e.code
    @app.errorhandler(ValueError)
    def bad_value(e): return jsonify(error=str(e)),400
    @app.errorhandler(IntegrityError)
    def conflict(e):
        g.db.rollback();return jsonify(error='This record already exists or references an invalid record.'),409
    def auth(role=None):
        def decorate(fn):
            @wraps(fn)
            def wrapped(*args,**kwargs):
                if not g.user: fail('Please sign in.',401)
                if role and g.user.role!=role: fail('You do not have permission.',403)
                return fn(*args,**kwargs)
            return wrapped
        return decorate
    def body():
        d=request.get_json(silent=True)
        if not isinstance(d,dict): fail('JSON object required.')
        return d
    def text(d,key,limit=150):
        value=d.get(key)
        if not isinstance(value,str) or not value.strip() or len(value)>limit: fail(f'{key} must contain 1–{limit} characters.')
        return value.strip()
    def instructions(d):
        value=d.get('grading_instructions','')
        if not isinstance(value,str) or len(value)>10000: fail('Overall checking instructions must be text up to 10000 characters.')
        return value.strip()
    def integer(d,key,low=1,high=1000000):
        n=d.get(key)
        if type(n)!=int or not low<=n<=high: fail(f'{key} must be an integer between {low} and {high}.')
        return n
    def course_access(cid):
        c=g.db.get(Course,cid)
        if not c: fail('Course not found.',404)
        allowed=c.teacher_id==g.user.id if g.user.role=='teacher' else g.db.scalar(select(Enrollment).where(Enrollment.course_id==cid,Enrollment.student_id==g.user.id)) is not None
        if not allowed: fail('Course access denied.',403)
        return c
    def lesson_access(lid):
        l=g.db.get(Lesson,lid)
        if not l: fail('Session not found.',404)
        course_access(l.course_id);return l
    def assessment_access(aid):
        a=g.db.get(Assessment,aid)
        if not a: fail('Assessment not found.',404)
        course_access(a.course_id)
        if g.user.role=='student' and not a.published: fail('Assessment not published.',404)
        return a
    def audit(action,detail,actor_id=None): g.db.add(Audit(actor_id=actor_id if actor_id is not None else g.user.id,action=action,detail=json.dumps(detail),created_at=datetime.now(timezone.utc).isoformat()))
    def user_json(u): return {'id':u.id,'name':u.name,'email':u.email,'role':u.role,'registration':u.registration}
    def attendance_summary(cid,sid):
        enrollment=g.db.scalar(select(Enrollment).where(Enrollment.course_id==cid,Enrollment.student_id==sid))
        lessons=g.db.scalars(select(Lesson).where(Lesson.course_id==cid,Lesson.closed==True,Lesson.date>=enrollment.enrolled_on)).all()
        ids=[x.id for x in lessons]
        present=g.db.scalar(select(func.count()).select_from(Attendance).where(Attendance.lesson_id.in_(ids),Attendance.student_id==sid,Attendance.status=='present')) or 0
        return {'held':len(ids),'present':present,'percentage':round(100*present/len(ids),1) if ids else None}
    def check_enrolled(cid,sid):
        if not g.db.scalar(select(Enrollment).where(Enrollment.course_id==cid,Enrollment.student_id==sid)): fail('Student is not enrolled in this course.',400)
    def mark(l,sid,status,method,actor_id=None):
        check_enrolled(l.course_id,sid)
        row=g.db.scalar(select(Attendance).where(Attendance.lesson_id==l.id,Attendance.student_id==sid))
        if row and method=='face' and (row.status=='present' or row.method=='manual'): fail('Attendance already recorded for this student and session.',409)
        if not row: row=Attendance(lesson_id=l.id,student_id=sid);g.db.add(row)
        row.status=status;row.method=method
        audit('attendance.recorded',{'lesson':l.id,'student':sid,'status':status,'method':method},actor_id=actor_id)
    @app.get('/')
    def index(): return render_template('index.html')
    @app.get('/api/health')
    def health(): return jsonify(status='ok',face_models=faces.ready(),offline_generator=True)
    @app.get('/api/me')
    def me():
        if 'csrf' not in session: session['csrf']=secrets.token_urlsafe(32)
        return jsonify(user=user_json(g.user) if g.user else None,csrf=session['csrf'])
    @app.post('/api/login')
    def login():
        d=body();email=text(d,'email',180).lower();password=text(d,'password',200)
        key=(request.remote_addr,email);now=time.monotonic()
        if len(attempts)>10000: attempts.clear()
        history=[t for t in attempts.get(key,[]) if now-t<300]
        if len(history)>=10: fail('Too many attempts. Try again in five minutes.',429)
        u=g.db.scalar(select(User).where(User.email==email))
        if not u or not check_password_hash(u.password,password):
            attempts[key]=history+[now];fail('Invalid email or password.',401)
        attempts.pop(key,None);session.clear();session['uid']=u.id;session['auth_version']=u.auth_version;session['csrf']=secrets.token_urlsafe(32);session.permanent=True
        return jsonify(user=user_json(u),csrf=session['csrf'])
    @app.post('/api/logout')
    def logout(): session.clear();return jsonify(ok=True)
    @app.post('/api/password')
    @auth()
    def password():
        d=body();old=text(d,'current',200);new=text(d,'new',200)
        if not check_password_hash(g.user.password,old): fail('Current password is incorrect.',403)
        if len(new)<12: fail('Use at least 12 characters.')
        g.user.password=generate_password_hash(new);g.user.auth_version+=1;session['auth_version']=g.user.auth_version;audit('password.changed',{});g.db.commit();return jsonify(ok=True)
    @app.get('/api/courses')
    @auth()
    def courses():
        query=select(Course).where(Course.teacher_id==g.user.id) if g.user.role=='teacher' else select(Course).join(Enrollment).where(Enrollment.student_id==g.user.id)
        result=[]
        for c in g.db.scalars(query):
            row={'id':c.id,'title':c.title,'code':c.code,'syllabus':c.syllabus}
            if g.user.role=='student': row['attendance']=attendance_summary(c.id,g.user.id)
            row['students']=g.db.scalar(select(func.count()).select_from(Enrollment).where(Enrollment.course_id==c.id))
            result.append(row)
        return jsonify(courses=result)
    @app.post('/api/courses')
    @auth('teacher')
    def create_course():
        d=body();c=Course(title=text(d,'title'),code=text(d,'code',30),syllabus=text(d,'syllabus',20000),teacher_id=g.user.id)
        g.db.add(c);g.db.flush();audit('course.created',{'id':c.id});g.db.commit();return jsonify(id=c.id),201
    @app.put('/api/courses/<int:cid>/syllabus')
    @auth('teacher')
    def syllabus(cid):
        c=course_access(cid);c.syllabus=text(body(),'syllabus',20000);audit('syllabus.updated',{'course':cid});g.db.commit();return jsonify(ok=True)
    @app.get('/api/courses/<int:cid>/students')
    @auth('teacher')
    def students(cid):
        course_access(cid)
        return jsonify(students=[dict(user_json(u),attendance=attendance_summary(cid,u.id)) for u in g.db.scalars(select(User).join(Enrollment,Enrollment.student_id==User.id).where(Enrollment.course_id==cid))])
    @app.post('/api/courses/<int:cid>/students')
    @auth('teacher')
    def add_student(cid):
        course_access(cid);d=body();email=text(d,'email',180).lower()
        if '@' not in email: fail('Valid email required.')
        u=g.db.scalar(select(User).where(User.email==email));temporary=None
        if not u:
            temporary=secrets.token_urlsafe(14)
            u=User(name=text(d,'name',120),email=email,password=generate_password_hash(temporary),role='student',registration=text(d,'registration',50));g.db.add(u);g.db.flush()
        if u.role!='student': fail('Only students may be enrolled.')
        g.db.add(Enrollment(course_id=cid,student_id=u.id,enrolled_on=date.today().isoformat()));audit('student.enrolled',{'course':cid,'student':u.id});g.db.commit()
        return jsonify(student=user_json(u),temporary_password=temporary),201
    @app.get('/api/courses/<int:cid>/lessons')
    @auth()
    def lessons(cid):
        course_access(cid);rows=[]
        query=select(Lesson).where(Lesson.course_id==cid)
        if g.user.role=='student':
            enrollment=g.db.scalar(select(Enrollment).where(Enrollment.course_id==cid,Enrollment.student_id==g.user.id))
            query=query.where(Lesson.date>=enrollment.enrolled_on)
        for l in g.db.scalars(query.order_by(Lesson.date.desc(),Lesson.id.desc())):
            r={'id':l.id,'date':l.date,'title':l.title,'closed':l.closed}
            if g.user.role=='student':
                att=g.db.scalar(select(Attendance).where(Attendance.lesson_id==l.id,Attendance.student_id==g.user.id));r['status']=att.status if att else 'absent'
            rows.append(r)
        return jsonify(lessons=rows)
    @app.post('/api/courses/<int:cid>/lessons')
    @auth('teacher')
    def new_lesson(cid):
        course_access(cid);d=body();day=text(d,'date',10);date.fromisoformat(day)
        l=Lesson(course_id=cid,date=day,title=text(d,'title'));g.db.add(l);g.db.flush()
        for enrollment in g.db.scalars(select(Enrollment).where(Enrollment.course_id==cid,Enrollment.enrolled_on<=day)):
            g.db.add(Attendance(lesson_id=l.id,student_id=enrollment.student_id,status='absent',method='initial'))
        audit('session.created',{'id':l.id});g.db.commit();return jsonify(id=l.id),201
    @app.post('/api/lessons/<int:lid>/close')
    @auth('teacher')
    def close(lid):
        l=lesson_access(lid)
        if date.fromisoformat(l.date)>date.today(): fail('A future session cannot be closed.')
        existing=set(g.db.scalars(select(Attendance.student_id).where(Attendance.lesson_id==lid)))
        for enrollment in g.db.scalars(select(Enrollment).where(Enrollment.course_id==l.course_id,Enrollment.enrolled_on<=l.date)):
            if enrollment.student_id not in existing:
                g.db.add(Attendance(lesson_id=lid,student_id=enrollment.student_id,status='absent',method='initial'))
        l.closed=True;audit('session.closed',{'id':lid});g.db.commit();return jsonify(ok=True)
    @app.get('/api/lessons/<int:lid>/attendance')
    @auth('teacher')
    def attendance(lid):
        l=lesson_access(lid)
        existing={a.student_id:a for a in g.db.scalars(select(Attendance).where(Attendance.lesson_id==lid))}
        records=[]
        for enrollment in g.db.scalars(select(Enrollment).where(Enrollment.course_id==l.course_id,Enrollment.enrolled_on<=l.date)):
            a=existing.get(enrollment.student_id)
            records.append({'student_id':enrollment.student_id,'status':a.status if a else 'absent','method':a.method if a else 'initial'})
        return jsonify(records=records)
    @app.post('/api/lessons/<int:lid>/attendance')
    @auth('teacher')
    def attendance_manual(lid):
        l=lesson_access(lid);d=body();sid=integer(d,'student_id');status=text(d,'status',12)
        if status not in ('present','absent'): fail('Status must be present or absent.')
        if date.fromisoformat(l.date)>date.today(): fail('Cannot mark future attendance.')
        mark(l,sid,status,'manual');g.db.commit();return jsonify(ok=True)
    @app.get('/api/face')
    @auth('student')
    def face_status(): return jsonify(enrolled=g.db.get(Face,g.user.id) is not None,models_ready=faces.ready())
    @app.post('/api/face')
    @auth('student')
    def enroll_face():
        d=body()
        if d.get('consent') is not True: fail('Explicit biometric consent is required.')
        vec=faces.embedding_samples(text(d,'image',2800000));f=g.db.get(Face,g.user.id)
        if not f: f=Face(student_id=g.user.id);g.db.add(f)
        f.embedding=json.dumps(vec);f.consent_at=datetime.now(timezone.utc).isoformat();audit('face.enrolled',{});g.db.commit();return jsonify(ok=True)
    @app.delete('/api/face')
    @auth('student')
    def delete_face():
        f=g.db.get(Face,g.user.id)
        if f:g.db.delete(f)
        audit('face.deleted',{});g.db.commit();return jsonify(ok=True)
    @app.post('/api/lessons/<int:lid>/scan')
    @auth('teacher')
    def scan(lid):
        l=lesson_access(lid)
        if l.closed or l.date!=date.today().isoformat(): fail('Scanning requires an open session dated today.')
        vec=faces.embedding(text(body(),'image',2800000));scores=[]
        for f in g.db.scalars(select(Face).join(Enrollment,Enrollment.student_id==Face.student_id).where(Enrollment.course_id==l.course_id)):
            scores.append((faces.similarity(vec,json.loads(f.embedding)),f.student_id))
        scores.sort(reverse=True)
        threshold=float(os.environ.get('FACE_THRESHOLD','0.50'))
        if not scores or scores[0][0]<threshold: fail('No confident match. Use supervised manual attendance.',422)
        if len(scores)>1 and scores[0][0]-scores[1][0]<0.08: fail('Ambiguous match; use manual attendance.',422)
        score,sid=scores[0];mark(l,sid,'present','face');g.db.commit()
        return jsonify(student=g.db.get(User,sid).name,similarity=round(score,3))
    def process_class_photo(l,image,source='laptop',actor_id=None):
        lid=l.id
        if l.closed or l.date!=date.today().isoformat():fail('Scanning requires an open session dated today.')
        data=faces.class_embeddings(image)
        enrolled=list(g.db.scalars(select(Face).join(Enrollment,Enrollment.student_id==Face.student_id).where(Enrollment.course_id==l.course_id,Enrollment.enrolled_on<=l.date)))
        threshold=float(os.environ.get('FACE_THRESHOLD','0.50'));results=[];seen=set()
        for index,detection in enumerate(data['faces'],1):
            row={'face':index,'box':detection['box'],'status':'review','reason':detection.get('reason','')}
            if 'embedding' in detection:
                scores=sorted([(faces.similarity(detection['embedding'],json.loads(f.embedding)),f.student_id) for f in enrolled],reverse=True)
                if not scores:row['reason']='Unknown or low-confidence face.'
                elif scores[0][0]<threshold:
                    if scores[0][0]>=0.40 and (len(scores)==1 or scores[0][0]-scores[1][0]>=0.08):row['reason']='Possible match: '+g.db.get(User,scores[0][1]).name+' (similarity '+str(round(scores[0][0],3))+') — below auto-mark threshold; confirm manually in the table below.'
                    else:row['reason']='Unknown or low-confidence face.'
                elif len(scores)>1 and scores[0][0]-scores[1][0]<0.08:row['reason']='Ambiguous match; teacher review needed.'
                else:
                    score,sid=scores[0];row.update(student_id=sid,name=g.db.get(User,sid).name,similarity=round(score,3))
                    existing=g.db.scalar(select(Attendance).where(Attendance.lesson_id==lid,Attendance.student_id==sid))
                    if sid in seen:row.update(status='duplicate',reason='Same student detected more than once.')
                    elif existing and (existing.status=='present' or existing.method=='manual'):row.update(status='already_recorded',reason='Existing '+existing.status+' record kept; use manual correction if needed.')
                    else:mark(l,sid,'present','face',actor_id=actor_id);row.update(status='present',reason='Marked present.')
                    seen.add(sid)
            results.append(row)
        audit('attendance.class_photo',{'lesson':lid,'faces':len(results),'marked':sum(r['status']=='present' for r in results),'source':source},actor_id=actor_id)
        g.db.commit()
        return {'width':data['width'],'height':data['height'],'results':results,'marked':sum(r['status']=='present' for r in results)}
    @app.post('/api/lessons/<int:lid>/class-photo')
    @auth('teacher')
    def class_photo(lid):
        return jsonify(process_class_photo(lesson_access(lid),text(body(),'image',16_100_000),'laptop'))
    def capture_record(token):
        key=hashlib.sha256(token.encode()).hexdigest()
        with capture_lock:
            rec=capture_tokens.get(key)
            if not rec or rec['expires']<time.time():
                capture_tokens.pop(key,None);return None
            return rec
    @app.post('/api/lessons/<int:lid>/capture-link')
    @auth('teacher')
    def capture_link(lid):
        l=lesson_access(lid)
        if l.closed or l.date!=date.today().isoformat():fail('Phone capture requires an open session dated today.')
        token=secrets.token_urlsafe(32);expires=time.time()+15*60
        with capture_lock:
            for k in [k for k,v in capture_tokens.items() if v['expires']<time.time()]:capture_tokens.pop(k,None)
            capture_tokens[hashlib.sha256(token.encode()).hexdigest()]={'lesson_id':lid,'teacher_id':g.user.id,'expires':expires,'uses':0}
        host=request.host
        if host.split(':')[0] in ('127.0.0.1','localhost'):
            try:
                sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);sock.connect(('8.8.8.8',80));lan=sock.getsockname()[0];sock.close()
            except OSError:lan='127.0.0.1'
            port=host.split(':')[1] if ':' in host else os.environ.get('PORT','8000')
            url=f'http://{lan}:{port}/capture/{token}'
        else:url=request.host_url.rstrip('/')+f'/capture/{token}'
        qr=None
        try:
            import segno;buf=io.BytesIO();segno.make(url,error='m').save(buf,kind='svg',scale=6,border=2);qr='data:image/svg+xml;base64,'+base64.b64encode(buf.getvalue()).decode()
        except Exception:pass
        audit('attendance.capture_link',{'lesson':lid});g.db.commit()
        return jsonify(url=url,qr=qr,expires_minutes=15,note='Phone and laptop must be on the same Wi-Fi. Start the server with HOST=0.0.0.0 so the phone can reach it.')
    @app.get('/capture/<token>')
    def capture_page(token):
        return render_template('capture.html',valid=capture_record(token) is not None)
    @app.get('/api/capture/<token>')
    def capture_info(token):
        rec=capture_record(token)
        if not rec:fail('This capture link has expired. Ask the teacher for a new QR code.',410)
        l=g.db.get(Lesson,rec['lesson_id']);c=g.db.get(Course,l.course_id) if l else None
        return jsonify(title=l.title if l else '',date=l.date if l else '',course=(c.code+' · '+c.title) if c else '',expires_in=max(0,int(rec['expires']-time.time())))
    @app.post('/api/capture/<token>/class-photo')
    def capture_class_photo(token):
        rec=capture_record(token)
        if not rec:fail('This capture link has expired. Ask the teacher for a new QR code.',410)
        with capture_lock:
            rec['uses']+=1
            if rec['uses']>20:fail('Too many photos on this link. Ask the teacher for a new QR code.',429)
        l=g.db.get(Lesson,rec['lesson_id'])
        if not l:fail('Session not found.',404)
        return jsonify(process_class_photo(l,text(body(),'image',16_100_000),'phone',actor_id=rec['teacher_id']))
    @app.get('/api/courses/<int:cid>/assessments')
    @auth()
    def assessments(cid):
        course_access(cid);q=select(Assessment).where(Assessment.course_id==cid)
        if g.user.role=='student':q=q.where(Assessment.published==True)
        rows=[]
        for a in g.db.scalars(q):
            row={'id':a.id,'title':a.title,'kind':a.kind,'published':a.published,'provider':a.provider}
            if g.user.role=='student':
                submission=g.db.scalar(select(Submission).where(Submission.assessment_id==a.id,Submission.student_id==g.user.id))
                row['status']='graded' if submission and submission.approved else (('grading failed' if (submission.grading_status or '')=='failed' else 'submitted') if submission else 'not submitted')
                row['score']=submission.score if submission and submission.approved else None
            rows.append(row)
        return jsonify(assessments=rows)
    @app.post('/api/courses/<int:cid>/generate')
    @auth('teacher')
    def generate(cid):
        c=course_access(cid);d=body();kind=text(d,'kind',20);difficulty=text(d,'difficulty',20)
        if kind not in ('quiz','assignment') or difficulty not in ('easy','medium','hard'): fail('Unsupported assessment type or difficulty.')
        count=integer(d,'count',1,10);provider=d.get('provider','offline')
        questions=ai.generate(c.syllabus,count,kind,difficulty,provider)
        a=Assessment(course_id=cid,title=text(d,'title'),kind=kind,questions=json.dumps(questions),provider=provider,grading_instructions=instructions(d) if kind=='assignment' else '')
        g.db.add(a);g.db.flush();audit('assessment.generated',{'id':a.id,'provider':provider});g.db.commit();return jsonify(id=a.id),201
    @app.get('/api/assessments/<int:aid>')
    @auth()
    def assessment(aid):
        a=assessment_access(aid);qs=json.loads(a.questions);s=None
        if g.user.role=='student':
            qs=[{k:v for k,v in q.items() if k not in ('answer','source','reference_answer','key_concepts')} for q in qs]
            s=g.db.scalar(select(Submission).where(Submission.assessment_id==aid,Submission.student_id==g.user.id))
        return jsonify(id=a.id,title=a.title,kind=a.kind,published=a.published,questions=qs,**({'grading_instructions':a.grading_instructions or ''} if g.user.role=='teacher' else {}),submission=({'id':s.id,'score':s.score if s.approved else None,'feedback':s.feedback if s.approved else (s.feedback or 'Submitted. Automatic grading is pending.'),'approved':s.approved,'grading_status':s.grading_status or '','grading_error':s.grading_error or ''} if s else None))
    @app.put('/api/assessments/<int:aid>')
    @auth('teacher')
    def edit_assessment(aid):
        a=assessment_access(aid)
        if a.published:fail('Published assessments cannot be edited.')
        d=body();qs=d.get('questions');c=g.db.get(Course,a.course_id)
        ai.validate(qs,len(json.loads(a.questions)),a.kind,c.syllabus);a.questions=json.dumps(qs);a.title=text(d,'title');a.grading_instructions=instructions(d) if 'grading_instructions' in d else a.grading_instructions;audit('assessment.edited',{'id':aid});g.db.commit();return jsonify(ok=True)
    @app.put('/api/assessments/<int:aid>/grading-instructions')
    @auth('teacher')
    def update_grading_instructions(aid):
        a=assessment_access(aid)
        if a.kind!='assignment': fail('Overall instructions apply to written assignments.')
        a.grading_instructions=instructions(body())
        audit('assessment.instructions_changed',{'id':aid})
        g.db.commit()
        return jsonify(ok=True)
    @app.put('/api/assessments/<int:aid>/checking-criteria')
    @auth('teacher')
    def checking_criteria(aid):
        a=assessment_access(aid)
        if a.kind!='assignment':fail('Written criteria apply to assignments only.')
        qs=json.loads(a.questions);criteria=body().get('criteria')
        if not isinstance(criteria,list) or len(criteria)!=len(qs):fail('Provide criteria for every question.')
        for q,entry in zip(qs,criteria):
            if not isinstance(entry,dict):fail('Invalid checking criteria.')
            for key in ('reference_answer','key_concepts','max_marks'):
                if key in entry: q[key]=entry[key]
            grading.validate_parameters(q)
        a.questions=json.dumps(qs);audit('assessment.criteria_changed',{'id':aid});g.db.commit()
        return jsonify(ok=True)
    @app.delete('/api/assessments/<int:aid>')
    @auth('teacher')
    def delete_draft(aid):
        a=assessment_access(aid)
        if a.published: fail('Only unpublished drafts can be deleted.',409)
        if g.db.scalar(select(Submission.id).where(Submission.assessment_id==aid).limit(1)) is not None:
            fail('This assessment has submissions and cannot be deleted.',409)
        audit('assessment.draft_deleted',{'id':aid,'course':a.course_id,'title':a.title})
        g.db.delete(a);g.db.commit()
        return jsonify(ok=True)
    @app.post('/api/assessments/<int:aid>/publish')
    @auth('teacher')
    def publish(aid):
        a=assessment_access(aid);a.published=True;audit('assessment.published',{'id':aid});g.db.commit();return jsonify(ok=True)
    _grading_inflight=set(); _grading_lock=threading.Lock()
    def auto_grade_submission(s,a):
        """Queue background grading. Returns immediately; never blocks the
        request, never overwrites a released/teacher-corrected grade, and
        never runs two jobs for the same submission."""
        if s.approved: return 'already_graded'
        with _grading_lock:
            if s.id in _grading_inflight: return 'already_running'
            _grading_inflight.add(s.id)
        factory=app.db_factory
        def worker(sid=s.id):
            import logging as _log
            logger=_log.getLogger('classsync.grading')
            db=factory()
            try:
                sub=db.get(Submission,sid)
                if sub is None or sub.approved: return
                asm=db.get(Assessment,sub.assessment_id); course=db.get(Course,asm.course_id)
                db.query(Submission).filter(Submission.id==sid,Submission.approved==False).update(
                    {Submission.grading_status:'running',Submission.grading_error:'',Submission.grading_attempts:(sub.grading_attempts or 0)+1},synchronize_session=False)
                db.commit()
                try:
                    result=grading.suggest(json.loads(asm.questions),json.loads(sub.answers),asm.grading_instructions or '',course.syllabus,'auto')
                    if result['suggested_score'] is None: raise ValueError('Incomplete grade: the model returned null marks for at least one question, so no grade was released.')
                    feedback='Automatically graded using the teacher instructions and course material.\n'+'\n\n'.join(
                        f"Question {i+1}: {r['suggested_marks']}/{r['max_marks']}\n{r['reasoning']}" for i,r in enumerate(result['questions']))
                    changed=db.query(Submission).filter(Submission.id==sid,Submission.approved==False).update(
                        {Submission.score:result['suggested_score'],Submission.feedback:feedback,Submission.approved:True,Submission.grading_status:'completed',Submission.grading_error:''},synchronize_session=False)
                    if changed: db.add(Audit(actor_id=sub.student_id,action='grade.automatic',detail=json.dumps({'submission':sid,'score':result['suggested_score'],'provider':'ollama'}),created_at=datetime.now(timezone.utc).isoformat()))
                    db.commit()
                except Exception as exc:
                    logger.exception('Automatic grading failed for submission %s',sid)
                    reason=str(exc)[:500]
                    db.rollback()
                    db.query(Submission).filter(Submission.id==sid,Submission.approved==False).update(
                        {Submission.grading_status:'failed',Submission.grading_error:reason,
                         Submission.feedback:'Your answers are saved. Automatic grading could not finish: '+reason},synchronize_session=False)
                    db.add(Audit(actor_id=sub.student_id,action='grade.automatic_failed',detail=json.dumps({'submission':sid,'error':reason}),created_at=datetime.now(timezone.utc).isoformat()))
                    db.commit()
            finally:
                db.close()
                with _grading_lock: _grading_inflight.discard(sid)
        # Persist the queued state before returning, so the UI is honest.
        g.db.query(Submission).filter(Submission.id==s.id,Submission.approved==False).update(
            {Submission.grading_status:'queued',Submission.grading_error:''},synchronize_session=False)
        g.db.commit(); g.db.refresh(s)
        threading.Thread(target=worker,daemon=True,name=f'grade-{s.id}').start()
        return 'queued'

    @app.post('/api/submissions/<int:sid>/auto-grade')
    @auth()
    def retry_auto_grade(sid):
        s=g.db.get(Submission,sid)
        if not s: fail('Submission not found.',404)
        if g.user.role=='student' and s.student_id!=g.user.id: fail('Access denied.',403)
        a=assessment_access(s.assessment_id)
        if a.kind!='assignment': fail('This assessment is already graded by its answer key.')
        status=auto_grade_submission(s,a)
        return jsonify(score=s.score if s.approved else None,approved=s.approved,feedback=s.feedback,grading_status=s.grading_status or '',grading_error=s.grading_error or '',queue=status)

    @app.post('/api/assessments/<int:aid>/submit')
    @auth('student')
    def submit(aid):
        a=assessment_access(aid);qs=json.loads(a.questions);answers=body().get('answers')
        if not isinstance(answers,list) or len(answers)!=len(qs):fail('Answer every question.')
        if a.kind=='quiz':
            if any(type(x)!=int or x not in range(4) for x in answers):fail('Choose one valid option per question.')
            score=round(sum(x==q['answer'] for x,q in zip(answers,qs))*100/len(qs),1)
        else:
            if any(not isinstance(x,str) or not x.strip() or len(x)>10000 for x in answers):fail('Each written answer must contain 1–10000 characters.')
            score=None
        s=Submission(assessment_id=aid,student_id=g.user.id,answers=json.dumps(answers),score=score,approved=a.kind=='quiz',feedback='Automatically graded against the answer key.' if a.kind=='quiz' else '')
        g.db.add(s);audit('assessment.submitted',{'id':aid});g.db.commit()
        if a.kind=='assignment': auto_grade_submission(s,a)
        return jsonify(score=s.score,approved=s.approved,feedback=s.feedback),201
    @app.get('/api/assessments/<int:aid>/submissions')
    @auth('teacher')
    def submissions(aid):
        a=assessment_access(aid);questions=json.loads(a.questions)
        rows=[];submitted_ids=set()
        for s in g.db.scalars(select(Submission).where(Submission.assessment_id==aid)):
            u=g.db.get(User,s.student_id);answers=json.loads(s.answers);submitted_ids.add(u.id)
            rows.append({'id':s.id,'student':u.name,'registration':u.registration,'answers':answers,'score':s.score,'feedback':s.feedback,'approved':s.approved,
                         'breakdown':grading.quiz_breakdown(questions,answers) if a.kind=='quiz' else None,'grading_status':s.grading_status or '','grading_error':s.grading_error or ''})
        roster=g.db.scalars(select(User).join(Enrollment,Enrollment.student_id==User.id).where(Enrollment.course_id==a.course_id)).all()
        missing=[{'id':u.id,'name':u.name,'registration':u.registration} for u in roster if u.id not in submitted_ids]
        return jsonify(submissions=rows,missing=missing,submitted=len(rows),not_submitted=len(missing),kind=a.kind,questions=questions)
    @app.post('/api/submissions/<int:sid>/suggest-grade')
    @auth('teacher')
    def suggest_grade(sid):
        s=g.db.get(Submission,sid)
        if not s:fail('Submission not found.',404)
        a=assessment_access(s.assessment_id)
        if a.kind!='assignment':fail('Written checking is for assignments only.')
        d=body()
        c=g.db.get(Course,a.course_id)
        result=grading.suggest(json.loads(a.questions),json.loads(s.answers),a.grading_instructions or '',c.syllabus,d.get('provider','offline'))
        audit('grade.suggested',{'submission':sid,'provider':result['provider']})
        g.db.commit()
        return jsonify(result)
    @app.post('/api/submissions/<int:sid>/grade')
    @auth('teacher')
    def grade(sid):
        s=g.db.get(Submission,sid)
        if not s:fail('Submission not found.',404)
        assessment_access(s.assessment_id);d=body();score=d.get('score')
        if type(score) not in (int,float) or not 0<=score<=100:fail('Score must be between 0 and 100.')
        s.score=score;s.feedback=text(d,'feedback',5000);s.approved=True;s.grading_status='completed';s.grading_error='';audit('grade.approved',{'submission':sid,'score':score});g.db.commit();return jsonify(ok=True)
    @app.get('/api/audit')
    @auth('teacher')
    def audits():return jsonify(events=[{'action':a.action,'detail':json.loads(a.detail),'time':a.created_at} for a in g.db.scalars(select(Audit).where(Audit.actor_id==g.user.id).order_by(Audit.id.desc()).limit(100))])
    return app

if __name__=='__main__':
    from waitress import serve
    grading.warmup()  # preload Ollama model so first grading is not cold
    serve(create_app(),host=os.environ.get('HOST','127.0.0.1'),port=int(os.environ.get('PORT','8000')),threads=4)
