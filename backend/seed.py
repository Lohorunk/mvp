import hashlib, secrets
from sqlalchemy import select
from .db import Session, User, Station, Period, Method, Indicator, Event, Audit, now
from .domain import METHOD, METHOD_ID

def hash_password(password,salt=None):
 salt=salt or secrets.token_hex(16)
 return salt+':'+hashlib.pbkdf2_hmac('sha256',password.encode(),salt.encode(),240000).hex()
def verify(password,stored): return secrets.compare_digest(hash_password(password,stored.split(':')[0]),stored)
def seed():
 with Session.begin() as db:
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
if __name__=='__main__':seed()
