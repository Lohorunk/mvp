"""Recheck customer rows without guessing absent values or weights."""
import json,re,hashlib
from pathlib import Path
from decimal import Decimal
root=Path(__file__).resolve().parents[1]
path=root/'docs/sources/Пример_расчета_рейтинга_на_трех_станциях.json'
tables=json.loads(path.read_text());criteria=[];current=None;used={}
for table in tables:
 for row in table:
  if len(row)!=10:continue
  num=re.sub(r'\s','',row[0])
  if re.fullmatch(r'\d+\.\d+',num):
   used[num]=used.get(num,0)+1
   internal='customer_'+num.replace('.','_')
   if num=='4.5':internal+='_'+('sdo' if used[num]==1 else 'cpo')
   current={'id':internal,'external':num,'name':row[1],'source':row[2],'weight':row[4].replace(',','.'),'rules':[],'points':[None]*3};criteria.append(current)
  if current and (not num or re.fullmatch(r'\d+\.\d+',num)):
   current['rules'].append({'condition':row[5],'points_text':row[6]})
   for i in range(3):
    v=row[7+i].strip()
    if v!='':
     if current['points'][i] is not None:raise ValueError('Ambiguous station points')
     current['points'][i]=v
lines=['# Построчная сверка примера заказчика','','Источник: «Пример_расчета_рейтинга_на_трех_станциях.docx». Порядок колонок в оригинале: Флюсовая, Сыростан, Хребет. Значения в ячейках — уже баллы, а не исходные метрики. Пустая ячейка строки правила не заменяется нулём: берётся единственная заполненная ячейка станции среди строк данного критерия.','','| ID / исходный № | Вес | Флюсовая: балл × вес | Сыростан: балл × вес | Хребет: балл × вес |','|---|---|---|---|---|']
sums=[Decimal(0)]*3;points=[Decimal(0)]*3
for c in criteria:
 vals=[]
 for i,v in enumerate(c['points']):
  if v is None:raise ValueError('Missing score '+c['id'])
  d=Decimal(v);w=Decimal(c['weight']);points[i]+=d;sums[i]+=d*w;vals.append(f'{d} × {w} = {d*w:.2f}')
 lines.append(f"| {c['id']} / {c['external']} | {c['weight']} | "+' | '.join(vals)+' |')
lines+=['','| Станция | Сумма баллов построчно | В документе | Итог построчно | В документе |','|---|---|---|---|---|']
for n,p,s,expectedp,expecteds in zip(['Флюсовая','Сыростан','Хребет'],points,sums,[12,22,16],['2.35','4.70','3.05']):
 lines.append(f'| {n} | {p} | {expectedp} | {s:.2f} | {expecteds} |')
lines+=['','Взвешенные итоги воспроизведены арифметически по 21 критерию. Найдено расхождение: сумма невзвешенных баллов Хребта равна 15, в итоговой строке документа указано 16. Взвешенный итог Хребта 3,05 совпадает. Нельзя корректировать баллы ради совпадения итоговой строки. Это проверка таблицы, а не валидация исходных данных или утверждение методики. Два разных критерия 4.5 сохранены с уникальными ID.','','В перечне «показатели для ДС 3–5 класса» 27 критериев и пустые веса; структура и номера отличаются от примера. Например, спецодежда: 2.2 в перечне и 1.4 в примере; КМО: 3.1.1 и 2.1. Автоматически объединять эти версии нельзя.']
(root/'docs/customer-example-audit.md').write_text('\n'.join(lines)+'\n')
(root/'docs/sources/customer-criteria.json').write_text(json.dumps(criteria,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'criteria':len(criteria),'points':[str(x) for x in points],'totals':[f'{x:.2f}' for x in sums]},ensure_ascii=False))
