#!/usr/bin/env python3
"""Diagnostico de conectividad y cobertura FedInvest. Solo lectura.
No modifica archivos de TreasuryMarket ni publica cotizaciones.
"""
import json, urllib.request, urllib.error, datetime, pathlib
CUSIPS=['91282CSC6','91282CSD4','91282CRX1','912810UZ9','912810UY2']
URLS={
 'API_FedInvest':'https://api.transparency.treasury.gov/services/api/fiscal_service/v1/accounting/od/fip_rates_prices?page%5Bsize%5D=10000',
 'Pagina_FedInvest':'https://www.treasurydirect.gov/GA-FI/FedInvest/todaySecurityPriceDetail',
}
report={'fecha_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'cusips':CUSIPS,'resultados':{}}
for name,url in URLS.items():
 entry={'url':url,'estado':'sin_verificar'}
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'TreasuryMarket diagnostic (read-only)','Accept':'application/json,text/html,*/*'})
  with urllib.request.urlopen(req,timeout=35) as r:
   raw=r.read(12_000_000); entry['http_status']=r.status;entry['bytes']=len(raw)
   text=raw.decode('utf-8','replace')
   entry['cusips_en_respuesta']={c:(c in text) for c in CUSIPS}
   try:
    obj=json.loads(text)
    entry['campos_primera_fila']=list(obj.get('data',[{}])[0].keys()) if isinstance(obj,dict) and obj.get('data') else []
    entry['total_registros_declarados']=obj.get('meta',{}).get('total-count') if isinstance(obj,dict) else None
   except (ValueError,IndexError,AttributeError):pass
   entry['estado']='respuesta_recibida_no_validada'
 except Exception as ex:entry['estado']='error';entry['detalle']=str(ex)
 report['resultados'][name]=entry
 print(name,entry['estado'],entry.get('http_status'),entry.get('cusips_en_respuesta',entry.get('detalle')))
path=pathlib.Path('diagnostico_fedinvest.json');path.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
print('Informe:',path)
