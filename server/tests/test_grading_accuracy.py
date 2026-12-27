"""Grading accuracy guards (2026-12-27): model choice, cap, empty, no-zero."""
import json, os, sys, threading, time
from http.server import BaseHTTPRequestHandler, HTTPServer
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import grading
import pytest

Q = {'prompt': 'Define software testing and its purpose', 'max_marks': 10,
     'key_concepts': ['finding defects', 'quality'],
     'reference_answer': 'Software testing finds defects to improve quality.'}
THEORY = 'Testing checks software to find defects and improve quality before release.'

def item(mark): return [{'suggested_marks': mark, 'reasoning': 'ok feedback', 'evidence': []}]

def test_empty_answer_cannot_get_marks():
    with pytest.raises(ValueError): grading._validate_items(item(5), [Q], ['  '])

def test_empty_answer_zero_ok():
    assert grading._validate_items(item(0), [Q], [''])[0]['suggested_marks'] == 0

def test_relevant_theory_never_zero():
    with pytest.raises(ValueError): grading._validate_items(item(0), [Q], [THEORY])

def test_paraphrase_relevant_never_zero():
    q = dict(Q, key_concepts=[], reference_answer='')
    with pytest.raises(ValueError):
        grading._validate_items(item(0), [q], ['Software testing purpose is checking programs carefully.'])

def test_wrong_answer_zero_allowed():
    assert grading._validate_items(item(0), [Q], ['Cricket is played with bat and ball.'])[0]['suggested_marks'] == 0

def test_cap_is_ceiling_not_zero():
    rows = grading._validate_items(item(9), [Q], [THEORY], 'No example = max 6 marks')
    assert rows[0]['suggested_marks'] == 6

def test_cap_lifted_with_example():
    rows = grading._validate_items(item(9), [Q], [THEORY + ' For example, login testing.'],
                                   'No example = max 6 marks')
    assert rows[0]['suggested_marks'] == 9

def test_half_marks_rounding():
    assert grading._validate_items(item(6.3), [Q], [THEORY])[0]['suggested_marks'] == 6.5

def test_over_max_rejected():
    with pytest.raises(ValueError): grading._validate_items(item(11), [Q], [THEORY])

class FakeOllama(BaseHTTPRequestHandler):
    seen = {}
    def log_message(self, *a): pass
    def do_GET(self):
        body = json.dumps({'models': [{'name': 'llama3.2:3b'}, {'name': 'qwen2.5:7b'}]}).encode()
        self.send_response(200); self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        FakeOllama.seen = payload
        content = json.dumps({'questions': item(6)})
        body = json.dumps({'message': {'content': content}, 'done_reason': 'stop', 'eval_count': 40}).encode()
        self.send_response(200); self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)

def test_suggest_picks_qwen_and_think_off(monkeypatch):
    srv = HTTPServer(('127.0.0.1', 0), FakeOllama)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.delenv('OLLAMA_MODEL', raising=False)
    monkeypatch.setenv('OLLAMA_URL', f'http://127.0.0.1:{srv.server_address[1]}')
    t = time.monotonic()
    out = grading.suggest([Q], [THEORY], 'No example = max 6', provider='ollama')
    elapsed = time.monotonic() - t
    srv.shutdown()
    assert FakeOllama.seen['model'] == 'qwen2.5:7b'      # not llama default
    assert FakeOllama.seen['think'] is False
    assert out['questions'][0]['suggested_marks'] == 6
    assert elapsed < 58

def test_fast2_payload_small(monkeypatch):
    srv = HTTPServer(('127.0.0.1', 0), FakeOllama)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.delenv('OLLAMA_MODEL', raising=False)
    monkeypatch.setenv('OLLAMA_URL', f'http://127.0.0.1:{srv.server_address[1]}')
    grading.suggest([Q], [THEORY], 'No example = max 6', provider='ollama')
    srv.shutdown()
    opts = FakeOllama.seen['options']
    assert opts['num_predict'] == 128          # was 208 live timeout
    assert opts['num_ctx'] == 1024             # was 2048
    assert FakeOllama.seen['keep_alive'] == '30m'
    assert len(FakeOllama.seen['messages'][0]['content']) < 900  # short system

def test_timeout_single_attempt(monkeypatch):
    import urllib.request, io
    calls = {'post': 0}
    class Resp(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): pass
    def fake_urlopen(req, timeout=None):
        url = req.full_url if hasattr(req, 'full_url') else req
        if url.endswith('/api/tags'):
            return Resp(json.dumps({'models': [{'name': 'qwen2.5:7b'}]}).encode())
        calls['post'] += 1
        raise TimeoutError('timed out')
    monkeypatch.setattr(urllib.request, 'urlopen', fake_urlopen)
    monkeypatch.delenv('OLLAMA_MODEL', raising=False)
    with pytest.raises(ValueError, match='No grades were changed'):
        grading.suggest([Q], [THEORY], provider='ollama')
    assert calls['post'] == 1   # no second full attempt after timeout
