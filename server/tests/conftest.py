import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))  # server/
import os,pytest
os.environ.setdefault('CLASSSYNC_DATA_DIR',str(Path(__file__).parent/'fixtures'/'data_test'))
from app import create_app
from seed import seed
@pytest.fixture(scope='session')
def seeded(tmp_path_factory):
    path=tmp_path_factory.mktemp('seed')/'base.db'
    app=create_app({'TESTING':True,'DATABASE_URL':'sqlite:///'+str(path),'SECRET_KEY':'test-only-secret'})
    seed(app)
    return path
@pytest.fixture
def app(tmp_path,seeded):
    import shutil
    path=tmp_path/'test.db';shutil.copy(seeded,path)
    return create_app({'TESTING':True,'DATABASE_URL':'sqlite:///'+str(path),'SECRET_KEY':'test-only-secret'})
class Client:
    def __init__(self,app,email=None):
        self.client=app.test_client();self.csrf=self.client.get('/api/me').json['csrf']
        if email:
            r=self.call('/login','POST',{'email':email,'password':'SmartTA-Demo-2026!'})
            assert r.status_code==200;self.csrf=r.json['csrf']
    def call(self,path,method='GET',data=None):return self.client.open('/api'+path,method=method,json=data,headers={'X-CSRF-Token':self.csrf})
@pytest.fixture
def teacher(app):return Client(app,'teacher@smartta.test')
@pytest.fixture
def student(app):return Client(app,'student@smartta.test')
