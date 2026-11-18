import csv,io
from decimal import Decimal
from copy import deepcopy
import pytest
from sqlalchemy import select,func
from backend.db import Session,Indicator,Method
from backend.domain import calculate,validate_value
from backend.seed import EXPANDED_ID,EXPANDED_METHOD,seed

PARAMS={'period':'2026-Q3','method':EXPANDED_ID}
def result(client,station='miass',period='2026-Q3'):
 response=client.get(f'/api/stations/{station}/result',params={**PARAMS,'period':period})
 assert response.status_code==200
 return response.json()

def test_E1_excel_totals_and_category_reconciliation(clients):
 admin,chief=clients
 for station,points,total in [('flyusovaya','13','2.50'),('syrostan','22','4.70'),('khrebet','14','2.80')]:
  r=result(admin,station)
  assert len(r['rows'])==21 and len(r['categories'])==4
  assert r['point_sum']==points and r['total']==total and r['max_total']=='5.00'
  assert sum(Decimal(x['contribution']) for x in r['rows'])==Decimal(total)
  assert sum(Decimal(c['total']) for c in r['categories'])==Decimal(total)
  assert sum(Decimal(c['max_total']) for c in r['categories'])==Decimal('5.00')
  assert Decimal(r['achievement'])==Decimal(total)*20
 assert len({c['id'] for c in EXPANDED_METHOD['criteria']})==21
 assert [c['external'] for c in EXPANDED_METHOD['criteria'][-2:]]==['4.4','4.5']

def test_E2_station_population_seed_idempotence_and_history(clients):
 admin,chief=clients
 meta=admin.get('/api/meta').json()
 assert len(meta['stations'])==20 and len(meta['periods'])==4
 ranks=chief.get('/api/stations/miass/ranking',params=PARAMS).json()
 assert len(ranks)==19 and 'other' not in [x['station'] for x in ranks]
 with Session() as db:count=db.scalar(select(func.count()).select_from(Indicator))
 seed();seed()
 with Session() as db:assert db.scalar(select(func.count()).select_from(Indicator))==count
 a=chief.get('/api/stations/miass/analytics',params=PARAMS)
 assert a.status_code==200
 d=a.json();assert len(d['trend'])==3 and len(d['matrix'])==19
 assert [x['period'] for x in d['trend']]==['2026-Q1','2026-Q2','2026-Q3']
 assert len({x['total'] for x in d['trend']})>1
 assert d['traffic_light']['green_min']==80 and d['traffic_light']['yellow_min']==50
 assert len(chief.get('/api/stations/miass/analytics',params={**PARAMS,'period':'2026-Q4'}).json()['trend'])==4
 assert chief.get('/api/stations/syrostan/analytics',params=PARAMS).status_code==403
 assert chief.get('/api/stations/other/analytics',params=PARAMS).status_code==403

def test_E3_missing_na_and_exclusion_not_hidden_by_charts(clients):
 admin,chief=clients
 for station in ['review','polevaya']:
  r=result(admin,station)
  assert r['status']=='pending' and r['achievement'] is None and r['rank'] is None
  assert any(c['achievement'] is None for c in r['categories'])
  assert r['total'] is not None
 r=result(admin,'tihaya');assert r['status']=='excluded' and r['rank'] is None
 assert result(admin,'khrebet')['status']=='excluded'


def test_E4_score_validation_and_import_full_template(clients):
 admin,chief=clients
 for c in EXPANDED_METHOD['criteria']:
  for score in c['allowed_scores']:assert validate_value(c,'present',str(score))==str(score)
  for bad in ['-1','3','1.5','NaN','Infinity']:
   with pytest.raises(ValueError):validate_value(c,'present',bad)
 response=admin.get('/api/import/template',params={'method':EXPANDED_ID});assert response.status_code==200
 rows=list(csv.DictReader(io.StringIO(response.text)));assert len(rows)==21
 assert {r['method'] for r in rows}=={EXPANDED_ID}
 b=admin.post('/api/import',files={'file':('max.csv',response.content,'text/csv')}).json()
 assert b['status']=='accepted'
 r=result(chief);assert r['total']=='5.00' and r['achievement']=='100.0'
 assert all(c['achievement']=='100.0' for c in r['categories'])
 again=admin.post('/api/import',files={'file':('max.csv',response.content,'text/csv')}).json();assert again['repeated']
 for row in rows:row['value']='0'
 out=io.StringIO();w=csv.DictWriter(out,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
 assert admin.post('/api/import',files={'file':('zero.csv',out.getvalue(),'text/csv')}).json()['status']=='accepted'
 r=result(chief);assert r['total']=='0.00' and r['achievement']=='0.0' and r['status']=='ready'


def test_E5_reproduction_and_version_isolation(clients):
 admin,chief=clients
 old=admin.post('/api/calculate',json={'station':'miass',**PARAMS}).json()
 assert old['method']==EXPANDED_ID
 with Session.begin() as db:
  x=db.scalar(select(Indicator).where(Indicator.station=='miass',Indicator.method==EXPANDED_ID,Indicator.period=='2026-Q3'))
  x.data={**x.data,'value':'0' if x.data['value']!='0' else x.data['value']}
 assert admin.post(f"/api/results/{old['id']}/reproduce").json()['matches']
 assert chief.get('/api/stations/miass/result',params={'period':'2026-Q3','method':'demo-3-v1'}).json()['total']=='0.80'
 snapshot=chief.get(f"/api/results/{old['id']}").json();assert len(snapshot['rows'])==21 and snapshot['method_snapshot']['max_total']=='5.00'
