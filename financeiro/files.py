"""Bounded, manual local file import/export. No macros, external links or web."""
import json,hashlib
from pathlib import Path
from .ledger import LedgerError,canon,sha,MAX_BATCH,display
FIELDS=['record_id','account','currency','day','description','amount','kind','category']
MAX_FILE=2*1024*1024
def parse_import(path):
    p=Path(path)
    if not p.is_file() or p.stat().st_size>MAX_FILE:raise LedgerError('Arquivo inválido ou excede 2 MiB')
    data=p.read_bytes();source=hashlib.sha256(data).hexdigest()
    if p.suffix.lower()=='.json':
        obj=json.loads(data)
        if not isinstance(obj,dict) or set(obj)!={'schema','movements'} or obj['schema']!='financeiro.import.v1':raise LedgerError('Schema de importação inválido; relatório histórico é somente leitura')
        rows=obj['movements']
    elif p.suffix.lower()=='.xlsx':
        from openpyxl import load_workbook
        from io import BytesIO
        import zipfile
        with zipfile.ZipFile(BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist())>10*1024*1024:raise LedgerError('XLSX descompactado excede limite')
        wb=load_workbook(BytesIO(data),read_only=True,data_only=False,keep_links=False)
        try:
            if 'Entrada' not in wb.sheetnames:raise LedgerError('Aba Entrada ausente')
            ws=wb['Entrada']
            if ws.max_row is None or ws.max_row>MAX_BATCH+1 or ws.max_column!=len(FIELDS):raise LedgerError('Dimensões da aba fora do contrato')
            rows_iter=ws.iter_rows()
            if [c.value for c in next(rows_iter)]!=FIELDS:raise LedgerError('Cabeçalho inválido')
            rows=[]
            for line in rows_iter:
                if any(c.data_type=='f' for c in line):raise LedgerError('Fórmula não importada')
                vals=[c.value for c in line]
                if all(x is None for x in vals):continue
                # amount must be exact textual decimal, or integer
                rows.append({k:v for k,v in zip(FIELDS,vals) if v is not None})
        finally:wb.close()
    else:raise LedgerError('Apenas JSON ou XLSX')
    if not isinstance(rows,list) or not 1<=len(rows)<=MAX_BATCH:raise LedgerError('Quantidade de movimentos inválida')
    return rows,source
def write_report(preview,path):
    p=Path(path);obj={k:v for k,v in preview.items() if k!='sha256'}
    if sha(obj)!=preview.get('sha256'):raise LedgerError('Prévia de exportação adulterada')
    if p.suffix.lower()=='.json':
        with p.open('x',encoding='utf-8') as f: f.write(json.dumps(preview,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    elif p.suffix.lower()=='.xlsx':
        from openpyxl import Workbook
        from openpyxl.styles import Font,PatternFill
        from io import BytesIO
        wb=Workbook();ws=wb.active;ws.title='Histórico'
        cols=['id','day','account','currency','description','amount_minor','kind','effective_category','effective_review','reversal_of','event_hash']
        ws.append(cols)
        for r in preview['rows']:
            ws.append([r.get(k) for k in cols])
            for cell in ws[ws.max_row]:
                if isinstance(cell.value,str):cell.data_type='s'
        ws.freeze_panes='A2';ws.auto_filter.ref=ws.dimensions
        for cell in ws[1]:cell.font=Font(bold=True,color='FFFFFF');cell.fill=PatternFill('solid',fgColor='0A807B')
        sm=wb.create_sheet('Resumo')
        keys=['currency','income_minor','expense_minor','reversal_minor','balance_minor','pending','count'];sm.append(keys)
        for currency,vals in sorted(preview['summary'].items()):sm.append([currency]+[vals[k] for k in keys[1:]])
        meta=wb.create_sheet('Proveniência');meta.append(['schema',preview['schema']]);meta.append(['period',preview['period']]);meta.append(['sha256',preview['sha256']])
        # Complete JSON snapshot as chunks preserves reviews and proof without truncation.
        payload=canon(preview)
        for i in range(0,len(payload),16000):
            meta.append(['snapshot',payload[i:i+16000]]);meta.cell(meta.max_row,2).data_type='s'
        buffer=BytesIO();wb.save(buffer);wb.close()
        with p.open('xb') as f:f.write(buffer.getvalue())
    else:raise LedgerError('Extensão inválida')
    return hashlib.sha256(p.read_bytes()).hexdigest()
def read_report(path):
    p=Path(path)
    if p.stat().st_size>MAX_FILE*10:raise LedgerError('Relatório excede limite de leitura')
    if p.suffix.lower()=='.json':out=json.loads(p.read_text(encoding='utf-8'))
    elif p.suffix.lower()=='.xlsx':
        from openpyxl import load_workbook
        wb=load_workbook(p,read_only=True,data_only=False,keep_links=False)
        try:out=json.loads(''.join(str(b) for a,b in wb['Proveniência'].values if a=='snapshot'))
        finally:wb.close()
    else:raise LedgerError('Formato inválido')
    if out.get('schema')!='financeiro.export.v1' or sha({k:v for k,v in out.items() if k!='sha256'})!=out.get('sha256'):raise LedgerError('Relatório inválido')
    return out
