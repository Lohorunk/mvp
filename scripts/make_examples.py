import csv,io
from pathlib import Path
root=Path(__file__).resolve().parents[1]
fields=['station','period','method','criterion','status','value','source']
def make(name,percent):
 out=io.StringIO();w=csv.writer(out);w.writerow(fields)
 for cid,v in [('demo_schedule_on_time','1'),('demo_schedule_completion',percent),('demo_workwear_on_time','1')]:w.writerow(['miass','2026-Q3','demo-3-v1',cid,'present',v,'Согласованный формат · учебные данные'])
 (root/'docs'/name).write_text(out.getvalue())
make('example-95.csv','95');make('example-80.csv','80')
(root/'docs/example-invalid.csv').write_text('station,period,method,criterion,status,value,source\nunknown,2026-Q9,demo-3-v1,demo_schedule_completion,present,101,Проверка ошибок\n')
