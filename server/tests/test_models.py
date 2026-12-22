import base64,json,threading
from http.server import BaseHTTPRequestHandler,HTTPServer
import cv2,numpy as np,pytest
import faces,ai

def test_cosine_similarity():assert faces.similarity([1,0],[0,1])==0

def test_real_model_rejects_blank_frame():
    if not faces.ready():pytest.skip('Models not downloaded; run scripts/download_models.py')
    _,buf=cv2.imencode('.jpg',np.zeros((480,640,3),dtype=np.uint8))
    with pytest.raises(ValueError,match='Exactly one'):faces.embedding(base64.b64encode(buf).decode())

def test_ollama_adapter_contract(monkeypatch):
    # Local contract stub, not a claim of real model inference.
    source='Atomicity: All operations succeed or none take effect.'
    questions=[{'prompt':'Which term fits the definition?','options':['Atomicity','Index','View','Join'],'answer':0,'source':source}]
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            assert self.path=='/api/chat' and payload['stream'] is False
            self.send_response(200);self.end_headers();self.wfile.write(json.dumps({'message':{'content':json.dumps({'questions':questions})}}).encode())
        def log_message(self,*args):pass
    server=HTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    monkeypatch.setenv('OLLAMA_URL',f'http://127.0.0.1:{server.server_port}')
    try:assert ai.generate(source,1,'quiz','easy','ollama')==questions
    finally:server.shutdown();server.server_close()

def test_ollama_unavailable_is_explicit(monkeypatch):
    monkeypatch.setenv('OLLAMA_URL','http://127.0.0.1:1')
    with pytest.raises(ValueError,match='Ollama generation failed'):ai.generate('Text',1,'quiz','easy','ollama')
