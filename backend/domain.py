from decimal import Decimal, ROUND_HALF_UP
from copy import deepcopy

VERSION='0.2.0'
METHOD_ID='demo-3-v1'
EXCLUSION_TEXT='При наличии случаев на станции событий по ответственности за работниками станции (Д), при наличии травматических случае с работниками станции (Д), при выявлении случаев нарушений норм закрепления подвижного состава за отчетный период, станция снимается с участия в соревнованиях.'
METHOD={
 'id':METHOD_ID, 'title':'Демонстрационный расчёт · 3 критерия', 'approved':False,
 'scope':'Сокращённый пример. Не является полным рейтингом заказчика.',
 'rounding':'Decimal: сумма точных вкладов, затем 0,01, ROUND_HALF_UP',
 'tie_rule':'Предлагаемое правило: 1, 2, 2, 4',
 'criteria':[
  {'id':'demo_schedule_on_time','external':'1.1','name':'Квартальный график','weight':'0.1','kind':'binary','source_system':'ЕК АСУТР','rule':'1 — своевременно; 0 — несвоевременно','required':True},
  {'id':'demo_schedule_completion','external':'1.2','name':'Выполнение графика','weight':'0.2','kind':'percent','source_system':'ЕК АСУТР','rule':'90–100% → 2; 70–89% → 1; менее 70% → 0. Только целые проценты в деморежиме.','required':True},
  {'id':'demo_workwear_on_time','external':'1.4','name':'Ведомость спецодежды','weight':'0.3','kind':'binary','source_system':'ТФС','rule':'1 — своевременно; 0 — несвоевременно','required':True}
 ]}
EVENT_RULES={
 'safety':'событий по ответственности за работниками станции (Д)',
 'injury':'травматических случае с работниками станции (Д)',
 'securing':'нарушений норм закрепления подвижного состава'
}
def exclusion(events):
 return [e for e in events if e.get('confirmed') is True and e.get('kind') in EVENT_RULES and (e['kind']=='securing' or e.get('responsibility')=='Д')]

def validate_value(criterion,status,value):
 if status not in ('present','missing','not_applicable'): raise ValueError('Статус: present, missing или not_applicable')
 if status!='present':
  if value not in ('',None): raise ValueError('Для пропуска и неприменимости значение должно быть пустым')
  return None
 try: d=Decimal(str(value))
 except Exception: raise ValueError('Ожидается десятичное число')
 if not d.is_finite(): raise ValueError('Число должно быть конечным')
 if criterion['kind']=='binary' and d not in (0,1): raise ValueError('Допустимы 0 или 1')
 if criterion['kind']=='percent' and (d<0 or d>100 or d!=d.to_integral_value()): raise ValueError('Допустимы целые проценты от 0 до 100; дробные границы требуют согласования')
 if criterion['kind']=='score' and (d!=d.to_integral_value() or int(d) not in criterion['allowed_scores']): raise ValueError('Допустимые баллы: '+', '.join(map(str,criterion['allowed_scores'])))
 return str(d)

def calculate(method, inputs, events):
 rows=[]; total=Decimal(0); pending=[]
 for c in method['criteria']:
  x=deepcopy(inputs.get(c['id'],{'status':'missing','value':None,'source':'Нет данных','loaded_at':None}))
  row={**c,**x,'points':None,'contribution':None}
  if x['status']=='missing':pending.append(f"{c['external']}: отсутствуют обязательные данные")
  elif x['status']=='not_applicable':pending.append(f"{c['external']}: обработка неприменимости требует согласования")
  else:
   d=Decimal(x['value']); p=d if c['kind'] in ('binary','score') else Decimal(2 if d>=90 else 1 if d>=70 else 0)
   contribution=p*Decimal(c['weight']); total+=contribution
   row.update(points=str(p),contribution=f'{contribution:.2f}')
  rows.append(row)
 excluded=exclusion(events)
 status='excluded' if excluded else 'pending' if pending else 'ready'
 reasons=[f"Подтверждено: {EVENT_RULES[e['kind']]}. {e.get('description','')}" for e in excluded] if excluded else pending
 result={'status':status,'reasons':reasons,'total':f'{total.quantize(Decimal("0.01"),rounding=ROUND_HALF_UP):.2f}' if any(r['points'] is not None for r in rows) else None, 'rows':rows,'method_snapshot':deepcopy(method),'events_snapshot':deepcopy(events),'input_snapshot':deepcopy(inputs)}

 maximum=sum(Decimal(c.get('max_points','2' if c['kind']=='percent' else '1'))*Decimal(c['weight']) for c in method['criteria'])
 groups=[]
 category_defs=method.get('categories',[{'id':'overall','name':'Все показатели'}])
 for category in category_defs:
  members=[r for r in rows if r.get('category','overall')==category['id']]
  amount=sum((Decimal(r['contribution']) for r in members if r['contribution'] is not None),Decimal(0))
  cap=sum((Decimal(r.get('max_points','2' if r['kind']=='percent' else '1'))*Decimal(r['weight']) for r in members),Decimal(0))
  complete=all(r['status']=='present' for r in members)
  groups.append({**category,'total':f'{amount:.2f}' if any(r['points'] is not None for r in members) else None,'max_total':f'{cap:.2f}','achievement':percent(amount,cap) if complete else None,'present':sum(r['status']=='present' for r in members),'count':len(members)})
 result.update(max_total=f'{maximum:.2f}',achievement=percent(total,maximum) if not pending else None,categories=groups,point_sum=str(sum((Decimal(r['points']) for r in rows if r['points'] is not None),Decimal(0))),max_points=str(sum(Decimal(c.get('max_points','2' if c['kind']=='percent' else '1')) for c in method['criteria'])))
 return result

def percent(value,maximum):
 return f'{(value/maximum*100).quantize(Decimal("0.1"),rounding=ROUND_HALF_UP):.1f}' if maximum else None


def assign_ranks(items):
 eligible=sorted([x for x in items if x['status']=='ready'],key=lambda x:Decimal(x['total']),reverse=True)
 previous=None; rank=0
 for i,x in enumerate(eligible,1):
  if x['total']!=previous:rank=i
  x['rank']=rank; previous=x['total']
 for x in items:
  if x['status']!='ready':x['rank']=None
 return items
