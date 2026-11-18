import hashlib, secrets, json
from pathlib import Path
from decimal import Decimal
from sqlalchemy import select
from .db import Session, User, Station, Period, Method, Indicator, Event, Audit, now
from .domain import METHOD, METHOD_ID

def hash_password(password,salt=None):
 salt=salt or secrets.token_hex(16)
 return salt+':'+hashlib.pbkdf2_hmac('sha256',password.encode(),salt.encode(),240000).hex()
def verify(password,stored): return secrets.compare_digest(hash_password(password,stored.split(':')[0]),stored)
def seed():
 with Session.begin() as db:
  seed_legacy(db)
  seed_expanded(db)

def seed_legacy(db):
  if db.get(Method,METHOD_ID):return
  db.add(Method(id=METHOD_ID,data=METHOD))
  db.add_all([Period(id=p) for p in ['2026-Q3','2026-Q4']])
  db.add_all([User(id='chief',password=hash_password('chief-demo'),role='chief',station='miass'),User(id='admin',password=hash_password('admin-demo'),role='admin',station=None)])
  stations=[('miass','Миасс 1',4,'demo-A'),('syrostan','Сыростан',4,'demo-A'),('khrebet','Хребет',4,'demo-A'),('flyusovaya','Флюсовая',4,'demo-A'),('review','Учебная',4,'demo-A'),('other','Другая группа',5,'demo-B')]
  db.add_all([Station(id=i,name=n,station_class=c,group_id=g) for i,n,c,g in stations]);db.flush()
  for station,values in [('miass',[1,95,1]),('syrostan',[1,80,1]),('khrebet',[1,95,1]),('flyusovaya',[0,None,1]),('review',[1,'NA',1]),('other',[1,95,1])]:
   for c,v in zip(METHOD['criteria'],values):
    db.add(Indicator(station=station,period='2026-Q3',method=METHOD_ID,criterion=c['id'],data={'value':None if v in (None,'NA') else str(v),'status':'missing' if v is None else 'not_applicable' if v=='NA' else 'present','source':'Синтетические данные MVP · '+c['source_system'],'loaded_at':now(),'batch_id':None}))
  db.add(Event(station='khrebet',period='2026-Q3',data={'kind':'safety','confirmed':True,'responsibility':'Д','description':'Учебное событие с подтверждённой ответственностью работников станции. Не реальный инцидент.','source':'Демонстрационный акт № DEMO-1'}))
  db.add(Audit(data={'action':'seed','actor':'system','at':now(),'description':'Синтетические классы, группы и события; требуют согласования для реального применения'}))

EXPANDED_METHOD=json.loads(Path(__file__).with_name('expanded_method.json').read_text())
EXPANDED_ID=EXPANDED_METHOD['id']
NEW_STATIONS=[('sosnovaya','Сосновая'),('berezovaya','Берёзовая'),('lesnaya','Лесная'),('severnaya','Северная'),('yuzhnaya','Южная'),('ozernaya','Озёрная'),('polevaya','Полевая'),('gornaya','Горная'),('stepnaya','Степная'),('rechnoe','Речная'),('dolina','Долинная'),('lugovaya','Луговая'),('zarechnaya','Заречная'),('tihaya','Тихая')]

def seed_expanded(db):
 if db.get(Method,EXPANDED_ID):return
 db.add(Method(id=EXPANDED_ID,data=EXPANDED_METHOD))
 for period in ['2026-Q1','2026-Q2','2026-Q3','2026-Q4']:
  if not db.get(Period,period):db.add(Period(id=period))
 for sid,name in NEW_STATIONS:
  if not db.get(Station,sid):db.add(Station(id=sid,name=name,station_class=4,group_id='demo-A'))
 db.flush()
 stations=list(db.scalars(select(Station).order_by(Station.id)))
 for index,station in enumerate(stations):
  for quarter in range(1,5):
   period=f'2026-Q{quarter}'
   for ci,c in enumerate(EXPANDED_METHOD['criteria']):
    cap=int(c['max_points'])
    if quarter==3 and station.id in ('flyusovaya','syrostan','khrebet'):
     value=c['scores'][station.id];source='Excel заказчика · '+c['source_cell']
    else:
     # Stable synthetic variation across stations, categories and quarters.
     target=max(10,min(95,38+(index*13)%55+(quarter-1)*7-(ci%4)*5))
     selector=(index*31+ci*17+quarter*11)%100
     points=cap if selector<target else 1 if cap==2 and selector<target+25 else 0
     if station.id=='miass':points=cap if (ci+quarter)%7!=0 else 0
     value=str(points);source='Синтетические данные · '+c['source_system']
    status='present'
    if station.id=='review' and quarter==3 and ci in (3,7):status='not_applicable';value=None
    if station.id=='polevaya' and quarter==3 and ci in (2,5,9):status='missing';value=None
    db.add(Indicator(station=station.id,period=period,method=EXPANDED_ID,criterion=c['id'],data={'value':value,'status':status,'source':source,'loaded_at':now(),'batch_id':None,'origin':'workbook' if source.startswith('Excel') else 'synthetic'}))
 # A separate invented station illustrates exclusion; the original legacy event remains intact.
 db.add(Event(station='tihaya',period='2026-Q3',data={'kind':'securing','confirmed':True,'responsibility':'Д','description':'Учебный пример нарушения норм закрепления.','source':'Синтетическое событие DEMO-2'}))
 db.add(Audit(data={'action':'seed_expanded','actor':'system','at':now(),'description':'21 показатель Excel; 20 станций, 4 квартала. Дополнительные станции и история синтетические.'}))

if __name__=='__main__':seed()

