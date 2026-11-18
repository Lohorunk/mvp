import csv, io, hashlib, secrets
from datetime import datetime, timezone, timedelta
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Response, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import select
from .db import Session, User, LoginSession, Station, Period, Method, Indicator, Event, Result, Audit, Batch, now
from .domain import METHOD_ID, VERSION, validate_value, calculate, assign_ranks
from .seed import seed, verify

@asynccontextmanager
async def lifespan(app):
 seed()
 yield
app=FastAPI(title='Р191 · Рейтинг сотрудника', version=VERSION, lifespan=lifespan)
def get_db():
 with Session() as db:yield db

def current(request:Request,db=Depends(get_db)):
 token=request.cookies.get('r191_session')
 session=db.get(LoginSession,hashlib.sha256(token.encode()).hexdigest()) if token else None
 if not session or session.expires<now():raise HTTPException(401,'Войдите в систему')
 return db.get(User,session.user_id)
def admin(user=Depends(current)):
 if user.role!='admin':raise HTTPException(403,'Требуются права администратора')
 return user

def log(db,user,action,**data):db.add(Audit(data={'actor':user.id,'action':action,'at':now(),**data}))
def check_station(db,user,station,details=True):
 s=db.get(Station,station)
 if not s:raise HTTPException(404,'Станция не найдена')
 own=db.get(Station,user.station) if user.station else None
 if user.role!='admin' and (station!=user.station if details else s.group_id!=own.group_id):raise HTTPException(403,'Доступ к станции запрещён')
 return s

def context(db,period,method):
 if not db.get(Period,period):raise HTTPException(422,'Неизвестный отчётный период')
 m=db.get(Method,method)
 if not m:raise HTTPException(422,'Неизвестная методика')
 return m.data

def compute(db,s,period,method):
 m=context(db,period,method)
 inputs={x.criterion:x.data for x in db.scalars(select(Indicator).where(Indicator.station==s.id,Indicator.period==period,Indicator.method==method))}
 events=[x.data for x in db.scalars(select(Event).where(Event.station==s.id,Event.period==period))]
 data=calculate(m,inputs,events)
 data.update(station=s.id,station_name=s.name,group_id=s.group_id,station_class=s.station_class,period=period,method=method,rank=None)
 return data

def ranking(db,s,period,method):
 return assign_ranks([compute(db,x,period,method) for x in db.scalars(select(Station).where(Station.group_id==s.group_id).order_by(Station.id))])
class Login(BaseModel):
 username:str=Field(max_length=100)
 password:str=Field(max_length=200)
@app.post('/api/login')
def login(body:Login,response:Response,db=Depends(get_db)):
 user=db.get(User,body.username)
 if not user or not verify(body.password,user.password):raise HTTPException(401,'Неверный логин или пароль')
 token=secrets.token_urlsafe(32)
 db.add(LoginSession(id=hashlib.sha256(token.encode()).hexdigest(),user_id=user.id,expires=(datetime.now(timezone.utc)+timedelta(hours=8)).isoformat()))
 log(db,user,'login');db.commit()
 response.set_cookie('r191_session',token,httponly=True,samesite='strict',max_age=28800)
 return {'username':user.id,'role':user.role,'station':user.station}
@app.post('/api/logout')
def logout(request:Request,response:Response,db=Depends(get_db)):
 token=request.cookies.get('r191_session')
 if token:
  s=db.get(LoginSession,hashlib.sha256(token.encode()).hexdigest())
  if s:db.delete(s);db.commit()
 response.delete_cookie('r191_session');return {'ok':True}
@app.get('/api/me')
def me(user=Depends(current)):return {'username':user.id,'role':user.role,'station':user.station}
@app.get('/api/meta')
def meta(user=Depends(current),db=Depends(get_db)):
 stations=list(db.scalars(select(Station).order_by(Station.name)))
 if user.role!='admin':stations=[s for s in stations if s.id==user.station]
 return {'version':VERSION,'stations':[{'id':s.id,'name':s.name,'class':s.station_class,'group':s.group_id} for s in stations],'periods':list(db.scalars(select(Period.id).order_by(Period.id))),'methods':[m.data for m in db.scalars(select(Method))]}
@app.get('/api/stations/{station}/result')
def result(station:str,period:str='2026-Q3',method:str=METHOD_ID,user=Depends(current),db=Depends(get_db)):
 s=check_station(db,user,station)
 data=next(x for x in ranking(db,s,period,method) if x['station']==station)
 saved=db.scalars(select(Result).where(Result.station==station,Result.period==period,Result.method==method).order_by(Result.id.desc())).first()
 fresh=bool(saved and saved.data['input_snapshot']==data['input_snapshot'] and saved.data['events_snapshot']==data['events_snapshot'] and saved.data['method_snapshot']==data['method_snapshot'])
 data.update(saved_result_id=saved.id if saved else None,calculated_at=saved.data['calculated_at'] if saved else None,fresh=fresh)
 return data
@app.get('/api/stations/{station}/ranking')
def rating(station:str,period:str='2026-Q3',method:str=METHOD_ID,user=Depends(current),db=Depends(get_db)):
 s=check_station(db,user,station,False)
 rows=ranking(db,s,period,method)
 return [{k:x[k] for k in ['station','station_name','station_class','group_id','period','method','status','reasons','total','rank','max_total','achievement','categories']} for x in sorted(rows,key=lambda x:(x['rank'] is None,x['rank'] or 999,x['station_name']))]
@app.get('/api/stations/{station}/analytics')
def analytics(station:str,period:str='2026-Q3',method:str=METHOD_ID,user=Depends(current),db=Depends(get_db)):
 s=check_station(db,user,station)
 context(db,period,method)
 trend=[]
 for p in db.scalars(select(Period.id).where(Period.id<=period).order_by(Period.id)):
  d=compute(db,s,p,method)
  trend.append({k:d[k] for k in ['period','total','max_total','achievement','status','categories']})
 matrix=rating(station,period,method,user,db)
 return {'trend':trend,'matrix':matrix,'traffic_light':{'green_min':80,'yellow_min':50,'description':'Доля от максимального балла: зелёный ≥80%, жёлтый 50–79,9%, красный <50%; серый — нет полного результата. Цвет — визуальная шкала, не допуск к рейтингу.'}}

class Run(BaseModel):
 station:str
 period:str
 method:str=METHOD_ID
@app.post('/api/calculate')
def run(body:Run,user=Depends(admin),db=Depends(get_db)):
 s=check_station(db,user,body.station);data=compute(db,s,body.period,body.method)
 data['calculated_at']=now();r=Result(station=s.id,period=body.period,method=body.method,data=data);db.add(r);db.flush();log(db,user,'calculate',result_id=r.id,station=s.id,period=body.period);db.commit()
 return {'id':r.id,**data}
@app.get('/api/results/{result_id}')
def snapshot(result_id:int,user=Depends(current),db=Depends(get_db)):
 r=db.get(Result,result_id)
 if not r:raise HTTPException(404,'Расчёт не найден')
 check_station(db,user,r.station)
 return {'id':r.id,**r.data}
@app.post('/api/results/{result_id}/reproduce')
def reproduce(result_id:int,user=Depends(admin),db=Depends(get_db)):
 r=db.get(Result,result_id)
 if not r:raise HTTPException(404,'Расчёт не найден')
 d=calculate(r.data['method_snapshot'],r.data['input_snapshot'],r.data['events_snapshot'])
 return {'matches':all(d[k]==r.data[k] for k in ['total','status','rows','reasons']),'total':d['total'],'result_id':r.id}
FIELDS=['station','period','method','criterion','status','value','source']
@app.get('/api/import/template')
def template(method:str=METHOD_ID,user=Depends(admin),db=Depends(get_db)):
 out=io.StringIO();w=csv.writer(out);w.writerow(FIELDS)
 m=db.get(Method,method)
 if not m:raise HTTPException(422,'Неизвестная методика')
 for c in m.data['criteria']:
  value='95' if c['kind']=='percent' else c.get('max_points','1')
  w.writerow(['miass','2026-Q3',method,c['id'],'present',value,'Учебный CSV'])
 return Response(out.getvalue(),media_type='text/csv; charset=utf-8',headers={'Content-Disposition':'attachment; filename="r191-example.csv"'})
@app.post('/api/import')
async def import_csv(file:UploadFile=File(...),user=Depends(admin),db=Depends(get_db)):
 raw=await file.read(1_000_001)
 if len(raw)>1_000_000:raise HTTPException(413,'Максимальный размер CSV — 1 МБ')
 digest=hashlib.sha256(raw).hexdigest();old=db.scalar(select(Batch).where(Batch.digest==digest))
 if old:return {'id':old.id,**old.data,'repeated':True}
 errors=[]; parsed=[]; seen=set()
 try:
  reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')),strict=True)
  if reader.fieldnames!=FIELDS:errors.append({'line':1,'field':'header','reason':'Ожидаются столбцы: '+','.join(FIELDS)})
  else:
   for line,row in enumerate(reader,2):
    row={k:v.strip() if isinstance(v,str) else v for k,v in row.items()}
    def error(field,reason):errors.append({'line':line,'field':field,'reason':reason})
    if None in row or any(v is None for v in row.values()):error('row','Количество полей не соответствует заголовку');continue
    before=len(errors)
    for field in ['station','period','method','criterion','status','source']:
     if not row[field]:error(field,'Обязательное поле')
    if len(row['source'])>500:error('source','Не более 500 символов')
    if not db.get(Station,row['station']):error('station','Неизвестная станция')
    if not db.get(Period,row['period']):error('period','Неизвестный отчётный период')
    m=db.get(Method,row['method']);c=next((c for c in m.data['criteria'] if c['id']==row['criterion']),None) if m else None
    if not m:error('method','Неизвестная методика')
    if not c:error('criterion','Неизвестный внутренний ID критерия')
    if c:
     try:row['value']=validate_value(c,row['status'],row['value'])
     except ValueError as ex:error('value',str(ex))
    key=tuple(row[k] for k in ['station','period','method','criterion'])
    if key in seen:error('criterion','Повторная или противоречивая строка для станции, периода, методики и критерия')
    seen.add(key)
    if len(errors)==before:parsed.append(row)
   if not seen:errors.append({'line':2,'field':'row','reason':'Файл не содержит данных'})
 except (UnicodeDecodeError,csv.Error) as ex:errors.append({'line':1,'field':'file','reason':'Ожидается корректный CSV UTF-8: '+str(ex)})
 batch=Batch(digest=digest,data={'filename':(file.filename or 'upload.csv')[:200],'at':now(),'actor':user.id,'status':'rejected' if errors else 'accepted','errors':errors,'rows':len(parsed),'updated':0})
 db.add(batch);db.flush();updated=0
 if not errors:
  for row in parsed:
   filters=[getattr(Indicator,k)==row[k] for k in ['station','period','method','criterion']]
   item=db.scalar(select(Indicator).where(*filters));old_data=item.data if item else None
   data={k:row[k] for k in ['value','status','source']}
   if old_data and all(old_data[k]==data[k] for k in data):continue
   data.update(loaded_at=now(),batch_id=batch.id)
   if item:item.data=data
   else:db.add(Indicator(**{k:row[k] for k in ['station','period','method','criterion']},data=data))
   log(db,user,'indicator_changed',key={k:row[k] for k in ['station','period','method','criterion']},before=old_data,after=data,batch_id=batch.id);updated+=1
 batch.data={**batch.data,'updated':updated};log(db,user,'import',batch_id=batch.id,status=batch.data['status']);db.commit()
 return {'id':batch.id,**batch.data,'repeated':False}
@app.get('/api/admin/history')
def history(user=Depends(admin),db=Depends(get_db)):
 return {'audit':[{'id':x.id,**x.data} for x in db.scalars(select(Audit).order_by(Audit.id.desc()).limit(200))],'batches':[{'id':x.id,**x.data} for x in db.scalars(select(Batch).order_by(Batch.id.desc()).limit(50))],'results':[{'id':x.id,'station':x.station,'period':x.period,'method':x.method,'total':x.data['total'],'at':x.data['calculated_at']} for x in db.scalars(select(Result).order_by(Result.id.desc()).limit(50))]}
@app.get('/api/health')
def health(db=Depends(get_db)):
 db.execute(select(1));return {'status':'ok','version':VERSION}
DIST=Path(__file__).resolve().parents[1]/'frontend'/'dist'
if DIST.exists():
 app.mount('/assets',StaticFiles(directory=DIST/'assets'),name='assets')
 @app.get('/')
 def index():return FileResponse(DIST/'index.html')
