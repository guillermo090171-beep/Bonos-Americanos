#!/usr/bin/env python3
"""Solo lectura: inspecciona filas de precios FedInvest, sin publicar ni calcular YTM."""
from html.parser import HTMLParser
from datetime import datetime,timezone
from urllib.request import Request,urlopen
import json,re
from pathlib import Path
URL='https://www.treasurydirect.gov/GA-FI/FedInvest/todaySecurityPriceDetail'
CUSIPS=['91282CRX1','912810UZ9','912810UY2']
class Tables(HTMLParser):
 def __init__(self):
  super().__init__();self.tables=[];self.current=None;self.row=None;self.cell=None
 def handle_starttag(self,tag,attrs):
  if tag=='table':
   self.current=[];self.tables.append(self.current)
  elif tag=='tr' and self.current is not None:self.row=[];self.current.append(self.row)
  elif tag in ('td','th') and self.row is not None:self.cell=[]
 def handle_data(self,data):
  if self.cell is not None:self.cell.append(data)
 def handle_endtag(self,tag):
  if tag in ('td','th') and self.cell is not None and self.row is not None:
   self.row.append(' '.join(' '.join(self.cell).split()));self.cell=None
  elif tag=='tr':self.row=None
  elif tag=='table':self.current=None
report={'fecha_consulta_utc':datetime.now(timezone.utc).isoformat(),'url':URL,'estado':'pendiente','cusips':{c:[] for c in CUSIPS}}
try:
 req=Request(URL,headers={'User-Agent':'Mozilla/5.0 (TreasuryMarket research)','Accept':'text/html'})
 with urlopen(req,timeout=45) as response:
  body=response.read(4_000_000).decode('utf-8','replace');report['http_status']=response.status
 parser=Tables();parser.feed(body)
 report['tablas_detectadas']=len(parser.tables)
 for table in parser.tables:
  for i,row in enumerate(table):
   for cusip in CUSIPS:
    if any(cusip in cell for cell in row):
     report['cusips'][cusip].append({'fila':row,'encabezados_cercanos':table[:min(3,i)]})
 report['texto_fecha_cercana']=[s[:180] for s in re.findall(r'.{0,65}(?:December|Dec\.?|12/\d{1,2}/2026|2026-12-\d\d|as of|effective date).{0,65}',re.sub(r'<[^>]+>',' ',body),re.I)[:12]]
 report['estado']='html_recibido_sin_validacion_financiera'
except Exception as e:report['estado']='error';report['detalle']=str(e)
Path('informe_tres_bonos.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('Estado:',report['estado'])
for cusip,rows in report['cusips'].items():
 print(cusip, 'filas:',len(rows))
 for item in rows[:2]:print('  ',item['fila'])
print('Informe: informe_tres_bonos.json')
