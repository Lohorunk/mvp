import csv,io,json
from copy import deepcopy
from decimal import Decimal
from sqlalchemy import select,func
from backend.db import Session,Indicator,Audit,Method,Station,Event
from backend.domain import METHOD,METHOD_ID,calculate,assign_ranks,validate_value

def get(client,s='miass',p='2026-Q3',m=METHOD_ID):
 r=client.get(f'/api/stations/{s}/result',params={'period':p,'method':m});assert r.status_code==200;return r.json()
def upload(client,values=('1','95','1'),station='miass',period='2026-Q3',statuses=None,source='Приёмочный CSV'):
 out=io.StringIO();w=csv.writer(out);w.writerow(['station','period','method','criterion','status','value','source'])
 for i,(c,v) in enumerate(zip(METHOD['criteria'],values)):w.writerow([station,period,METHOD_ID,c['id'],(statuses or ['present']*3)[i],v,source])
 return client.post('/api/import',files={'file':('data.csv',out.getvalue().encode(),'text/csv')})
def run(client,s='miass'):
 r=client.post('/api/calculate',json={'station':s,'period':'2026-Q3','method':METHOD_ID});assert r.status_code==200;return r.json()

def test_R1_decimal_control_and_revision(clients):
 a,c=clients;r=get(c);assert r['total']=='0.80';assert [x['contribution'] for x in r['rows']]==['0.10','0.40','0.30']
 assert sum(Decimal(x['contribution']) for x in r['rows'])==Decimal(r['total'])
 assert upload(a,('1','80','1')).json()['status']=='accepted'
 r=get(c);assert r['total']=='0.60';assert r['rows'][1]['points']=='1';assert r['rows'][1]['contribution']=='0.20'

def test_R2_exclusion_and_responsibility(clients):
 a,c=clients;r=get(a,'khrebet');assert r['status']=='excluded' and r['rank'] is None and 'ответственности' in r['reasons'][0]
 rating=c.get('/api/stations/miass/ranking').json();assert next(x for x in rating if x['station']=='khrebet')['rank'] is None
 with Session.begin() as db:
  e=db.scalar(select(Event));e.data={**e.data,'responsibility':'Иная'}
 assert get(a,'khrebet')['status']=='ready'
 with Session.begin() as db:
  e=db.scalar(select(Event));e.data={**e.data,'responsibility':'Д','confirmed':False}
 assert get(a,'khrebet')['status']=='ready'
 with Session.begin() as db:
  e=db.scalar(select(Event));e.data={**e.data,'kind':'securing','confirmed':True,'responsibility':None}
 assert get(a,'khrebet')['status']=='excluded'

def test_R3_missing_zero_na(clients):
 a,c=clients;r=get(a,'flyusovaya');assert r['rows'][0]['value']=='0' and r['rows'][0]['points']=='0'
 assert r['rows'][1]['value'] is None and r['rows'][1]['status']=='missing' and r['rows'][1]['points'] is None
 assert r['status']=='pending' and r['rank'] is None
 r=get(a,'review');assert r['rows'][1]['status']=='not_applicable' and r['rank'] is None and 'согласования' in r['reasons'][0]
 assert upload(a,('1','','1'),statuses=['present','missing','present']).json()['status']=='accepted'
 assert get(c)['rank'] is None

def test_R4_backend_authorization(clients):
 a,c=clients
 assert get(c)['station']=='miass'
 assert c.post('/api/calculate',json={'station':'miass','period':'2026-Q3'}).status_code==403
 assert upload(c).status_code==403
 assert c.get('/api/admin/history').status_code==403
 assert c.get('/api/import/template').status_code==403
 assert c.get('/api/stations/syrostan/result').status_code==403
 assert c.get('/api/stations/other/ranking').status_code==403
 assert c.get('/api/meta').json()['stations']==[{'id':'miass','name':'Миасс 1','class':4,'group':'demo-A'}]
 from fastapi.testclient import TestClient
 from backend.main import app
 with TestClient(app) as anon:
  assert anon.get('/api/meta').status_code==401
  assert anon.post('/api/login',json={'username':'chief','password':'bad'}).status_code==401
 c.post('/api/logout');assert c.get('/api/me').status_code==401

def test_R5_idempotency_history_snapshots(clients):
 a,c=clients;old=run(a);assert old['total']=='0.80'
 b=upload(a).json();b2=upload(a).json();assert b['id']==b2['id'] and b2['repeated']
 with Session() as db:n=db.scalar(select(func.count()).select_from(Indicator));hist=db.scalar(select(func.count()).select_from(Audit).where(Audit.data.is_not(None)))
 corrected=upload(a,('1','80','1')).json();assert corrected['updated']==1
 assert get(c)['fresh'] is False
 new=run(a);assert new['total']=='0.60' and get(c)['fresh'] is True
 assert a.post(f"/api/results/{old['id']}/reproduce").json()=={'matches':True,'total':'0.80','result_id':old['id']}
 assert c.get(f"/api/results/{old['id']}").json()['input_snapshot']['demo_schedule_completion']['value']=='95'
 with Session() as db:
  assert db.scalar(select(func.count()).select_from(Indicator))==n
  changes=[x.data for x in db.scalars(select(Audit)) if x.data['action']=='indicator_changed']
  assert changes[-1]['before']['value']=='95' and changes[-1]['after']['value']=='80'

def test_R6_boundaries_and_invalid_values(clients):
 a,c=clients
 for value,points in [('0','0'),('69','0'),('70','1'),('89','1'),('90','2'),('100','2')]:
  assert upload(a,('1',value,'1')).json()['status']=='accepted'
  assert get(c)['rows'][1]['points']==points
 for value in ['-1','101','89.5','NaN','Infinity','hello','']:
  b=upload(a,('1',value,'1')).json();assert b['status']=='rejected';assert b['errors'][0]['line']==3
 assert upload(a,('2','95','1')).json()['status']=='rejected'

def test_R7_ties_period_group_method(clients):
 a,c=clients
 assert upload(a,('1','95','1'),station='syrostan').json()['status']=='accepted'
 ranks=c.get('/api/stations/miass/ranking').json()
 assert [x['rank'] for x in ranks if x['station'] in ('miass','syrostan')]==[1,1]
 assert 'other' not in [x['station'] for x in ranks]
 assert get(c,p='2026-Q4')['status']=='pending';assert get(c,p='2026-Q4')['total'] is None
 assert upload(a,period='2026-Q4').json()['status']=='accepted';assert get(c,p='2026-Q4')['total']=='0.80'
 assert upload(a,('1','80','1')).json()['status']=='accepted';assert get(c,p='2026-Q4')['total']=='0.80'
 with Session.begin() as db:
  method=deepcopy(METHOD);method['id']='demo-3-v2';db.add(Method(id='demo-3-v2',data=method))
 assert get(c,m='demo-3-v2')['status']=='pending'
 items=[{'status':'ready','total':v} for v in ['0.80','0.60','0.60','0.10']]
 assert [x['rank'] for x in assign_ranks(items)]==[1,2,2,4]

def test_R8_import_errors_atomicity(clients):
 a,c=clients;template=a.get('/api/import/template');assert template.status_code==200
 good=template.text
 bad=good.replace('miass','unknown',1).replace('2026-Q3','2026-Q9',1).replace('demo_schedule_on_time','unknown',1)
 bad+='miass,2026-Q3,demo-3-v1,demo_schedule_completion,present,80,Correction\n'
 b=a.post('/api/import',files={'file':('bad.csv',bad,'text/csv')}).json()
 assert b['status']=='rejected' and {'station','period','criterion'} <= {e['field'] for e in b['errors']}
 assert get(c)['total']=='0.80'
 for raw in [b'wrong,header\n',b'\xff\xfe',b'station,period,method,criterion,status,value,source\n',good.replace('Учебный CSV','').encode()]:
  b=a.post('/api/import',files={'file':('bad.csv',raw,'text/csv')}).json();assert b['status']=='rejected'
 assert a.post('/api/import',files={'file':('large.csv',b'x'*1_000_001,'text/csv')}).status_code==413
 hist=a.get('/api/admin/history').json();assert hist['batches'] and hist['audit']

def test_R9_original_customer_table():
 from pathlib import Path
 rows=json.loads(Path('docs/sources/customer-criteria.json').read_text())
 assert len(rows)==21 and len({x['id'] for x in rows})==21
 assert sum(x['external']=='4.5' for x in rows)==2
 scores=[sum(Decimal(x['points'][i]) for x in rows) for i in range(3)]
 totals=[sum(Decimal(x['points'][i])*Decimal(x['weight']) for x in rows) for i in range(3)]
 assert scores==[12,22,15];assert totals==[Decimal('2.35'),Decimal('4.70'),Decimal('3.05')]
