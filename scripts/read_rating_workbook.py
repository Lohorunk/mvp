"""Read-only OOXML extraction and a normalized, source-traceable criterion catalog."""
import json,re,hashlib,zipfile,sys,xml.etree.ElementTree as ET
from pathlib import Path
from decimal import Decimal
ROOT=Path(__file__).resolve().parents[1]
INPUT=Path(sys.argv[1]) if len(sys.argv)>1 else Path('/home/illi/Downloads/Telegram Desktop/Пример_расчета_рейтинга_на_трех_станциях.xlsx')
NS={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
SHORT=['Квартальные графики','Выход по графику','Приказы по оплате труда','Ведомости спецодежды','Запасы ТМЦ','Комиссионные осмотры','Ответы в АСУ','Ревизорские меры','Зона риска АС ФА','График отправления поездов','Контроль охраны труда','Подтверждающие документы','Изменения документации','Исполнительская дисциплина','Ознакомление с документацией','Качество актов АОФ','Медицинские осмотры','Укомплектованность штата','Качество стажировки','Курсы СДО','Техническая учёба в ЦПО']
CATEGORIES=[('labor','Труд и финансы'),('safety','Безопасность и охрана труда'),('operations','Работа станции'),('people','Персонал и обучение')]
def extract():
 with zipfile.ZipFile(INPUT) as z:
  strings=[''.join(t.itertext()) for t in ET.fromstring(z.read('xl/sharedStrings.xml'))]
  rows=[]
  for r in ET.fromstring(z.read('xl/worksheets/sheet1.xml')).findall('.//m:row',NS):
   cells={}
   for c in r.findall('m:c',NS):
    v=c.find('m:v',NS)
    if v is None:continue
    value=v.text
    if c.get('t')=='s':value=strings[int(value)]
    cells[re.sub(r'\d+','',c.get('r'))]=value
   if cells:rows.append((int(r.get('r')),cells))
 criteria=[];cat=None;current=None
 for row,cells in rows:
  a=cells.get('A','').strip()
  if re.match(r'^\d+\. ',a):cat=CATEGORIES[int(a[0])-1][0]
  if re.fullmatch(r'\d+\.\d+',a):
   current={'id':'xlsx_'+a.replace('.','_'),'external':a,'name':SHORT[len(criteria)],'full_name':cells['B'].strip(),'category':cat,'weight':cells['E'],'kind':'score','source_system':cells['C'].strip(),'source_cell':f'Лист1!A{row}:J{row}','rules':[],'scores':{},'required':True}
   current['subcategory']='Организация труда' if cat=='labor' and float(a)<1.4 else 'Материальные ресурсы' if cat=='labor' else 'Безопасность движения' if cat=='safety' and float(a)<2.6 else 'Охрана труда' if cat=='safety' else 'Документация и дисциплина' if cat=='operations' and float(a)<3.4 else 'Коммерческая работа' if cat=='operations' else 'Кадровая работа' if cat=='people' and float(a)<4.4 else 'Обучение'
   criteria.append(current)
  if current and 'G' in cells and re.fullmatch(r'\d+',cells['G']):
   current['rules'].append({'points':cells['G'],'condition':cells.get('F','').strip()})
   for col,name in [('H','flyusovaya'),('I','syrostan'),('J','khrebet')]:
    if col in cells:
     if name in current['scores']:raise ValueError('Duplicate source score')
     current['scores'][name]=cells[col]
 for c in criteria:
  c['allowed_scores']=sorted({int(x['points']) for x in c['rules']});c['max_points']=str(max(c['allowed_scores']))
  c['rule']='; '.join(f"{x['points']} — {x['condition']}" for x in c['rules'])
 assert len(criteria)==21
 max_total=sum(Decimal(c['max_points'])*Decimal(c['weight']) for c in criteria)
 data={'id':'demo-21-v1','title':'21 показатель · Excel','approved':False,'scope':'Демонстрационная методика по 21 показателю из Excel. Добавленные станции и история — учебные.','rounding':'Вклад = балл × вес. Итог = сумма вкладов. Округление до 0,01, ROUND_HALF_UP.','tie_rule':'Равный итог — одинаковое место (1, 2, 2, 4).','categories':[{'id':i,'name':n} for i,n in CATEGORIES],'max_total':f'{max_total:.2f}','input_mode':'Готовые баллы из источника; исходные производственные метрики в Excel не приведены.','criteria':criteria,'source_file':INPUT.name,'source_sha256':hashlib.sha256(INPUT.read_bytes()).hexdigest()}
 (ROOT/'backend/expanded_method.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
 lines=['# Сверка расширенного расчёта по Excel','','Версия demo-21-v1 использует баллы и веса из Лист1. Входные значения Excel — уже начисленные баллы; исходные производственные метрики не восстанавливаются по догадке. Новые вымышленные станции и квартальная история создаются отдельно как учебные данные.','','| Критерий | Вес | Максимальный балл | Флюсовая | Сыростан | Хребет |','|---|---|---|---|---|---|']
 for c in criteria:lines.append(f"| {c['external']} {c['name']} | {c['weight']} | {c['max_points']} | {c['scores']['flyusovaya']} | {c['scores']['syrostan']} | {c['scores']['khrebet']} |")
 lines+=['','| Станция | Сумма баллов | Взвешенная сумма |','|---|---|---|']
 for name in ['flyusovaya','syrostan','khrebet']:
  points=sum(Decimal(c['scores'][name]) for c in criteria);total=sum(Decimal(c['scores'][name])*Decimal(c['weight']) for c in criteria)
  lines.append(f'| {name} | {points} | {total:.2f} |');print(name,points,total)
 lines+=['',f'Максимум: {max_total:.2f}. Процент для графиков = взвешенная сумма / {max_total:.2f} × 100. Он не заменяет взвешенный балл.','', 'Отличия от DOCX: Флюсовая 2,50 вместо 2,35 (2.5 = 1); Хребет 2,80 вместо 3,05 (2.6 = 1 вместо 2). В XLSX СДО имеет номер 4.4, ЦПО — 4.5. Обе версии источников сохранены отдельно. Формула H52 ссылается на G3 вместо H3, но в этом примере оба значения равны 1. Суммирование баллов в строке 51 не включает некоторые ячейки нулевых правил; независимое суммирование всех 21 критериев даёт те же 13/22/14.']
 (ROOT/'docs/workbook-audit.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':extract()
