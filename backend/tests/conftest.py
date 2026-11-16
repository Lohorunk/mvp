import os
# Dedicated test database is required; never erase the application database.
os.environ['DATABASE_URL']=os.environ.get('TEST_DATABASE_URL','postgresql+psycopg://rating:rating_local@127.0.0.1:5432/rating_test')
import pytest
from fastapi.testclient import TestClient
from backend.db import Base, engine
from backend.main import app
@pytest.fixture(autouse=True)
def reset_database():
 if not str(engine.url).endswith('/rating_test'):raise RuntimeError('Tests require isolated rating_test database')
 Base.metadata.drop_all(engine);Base.metadata.create_all(engine)
 yield
@pytest.fixture
def clients():
 with TestClient(app) as admin, TestClient(app) as chief:
  assert admin.post('/api/login',json={'username':'admin','password':'admin-demo'}).status_code==200
  assert chief.post('/api/login',json={'username':'chief','password':'chief-demo'}).status_code==200
  yield admin,chief
