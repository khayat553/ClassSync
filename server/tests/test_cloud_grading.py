import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import grading

Q=[{'prompt':'Explain QA with example','max_marks':10,'key_concepts':['quality','process']}]
A=['Quality assurance is a planned process that prevents defects in software development.']

class Resp:
    def __init__(self,obj): self.obj=obj
    def read(self): return json.dumps(self.obj).encode()
    def __enter__(self): return self
    def __exit__(self,*a): pass

def mock_cloud(monkeypatch, marks=6):
    import urllib.request
    def fake(req, timeout=None):
        assert 'Authorization' in req.headers or 'Authorization' in str(req.headers)
        content=json.dumps({'questions':[{'suggested_marks':marks,'reasoning':'Good theory, no example.','evidence':[]}]})
        return Resp({'choices':[{'message':{'content':content}}]})
    monkeypatch.setattr(urllib.request,'urlopen',fake)

def test_cloud_groq_cap(monkeypatch):
    monkeypatch.setenv('GROQ_API_KEY','test-key')
    mock_cloud(monkeypatch, marks=9)
    r=grading.suggest(Q,A,'No example = max 6','','cloud')
    assert r['provider']=='groq' and r['questions'][0]['suggested_marks']<=6

def test_cloud_no_key(monkeypatch):
    for k in ('GROQ_API_KEY','GEMINI_API_KEY','CLOUD_API_KEY'): monkeypatch.delenv(k,raising=False)
    try:
        grading.suggest(Q,A,'','','cloud'); assert False
    except ValueError as e: assert 'not configured' in str(e)

def test_cloud_failure_no_fabrication(monkeypatch):
    monkeypatch.setenv('GEMINI_API_KEY','test-key')
    import urllib.request
    monkeypatch.setattr(urllib.request,'urlopen',lambda req,timeout=None: (_ for _ in ()).throw(OSError('down')))
    try:
        grading.suggest(Q,A,'','','cloud'); assert False
    except ValueError as e: assert 'No grades were changed' in str(e)
