"""Bounded, manual local file import/export. No macros, external links or web."""
import json,hashlib
from pathlib import Path
from .ledger import LedgerError,canon,sha,MAX_BATCH,display
from .report_verify import verify_snapshot,strict_json,excel_value,COLS,SUMMARY,MAX_REPORT_ROWS
FIELDS=['record_id','account','currency','day','description','amount','kind','category']
MAX_FILE=2*1024*1024
def parse_import(path):
    p=Path(path)
    if not p.is_file() or p.stat().st_size>MAX_FILE:raise LedgerError('Arquivo inválido ou excede 2 MiB')
    data=p.read_bytes();source=hashlib.sha256(data).hexdigest()
    if p.suffix.lower()=='.json':
        obj=strict_json(data)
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
    p=Path(path);verify_snapshot(preview);payload=canon(preview)
    if len(payload.encode('utf8'))>MAX_FILE*10:raise LedgerError('Snapshot excede limite de exportação')
    if p.suffix.lower()=='.json':
        content=(json.dumps(preview,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf8')
        if len(content)>MAX_FILE*10:raise LedgerError('Relatório excede limite de exportação')
        with p.open('xb') as f:f.write(content)
    elif p.suffix.lower()=='.xlsx':
        from openpyxl import Workbook
        from openpyxl.styles import Font,PatternFill
        from io import BytesIO
        wb=Workbook();ws=wb.active;ws.title='Histórico'
        cols=COLS
        ws.append(cols)
        for r in preview['rows']:
            ws.append([r.get(k) for k in cols])
            for cell in ws[ws.max_row]:
                if isinstance(cell.value,str):cell.data_type='s'
        ws.freeze_panes='A2';ws.auto_filter.ref=ws.dimensions
        for cell in ws[1]:cell.font=Font(bold=True,color='FFFFFF');cell.fill=PatternFill('solid',fgColor='0A807B')
        sm=wb.create_sheet('Resumo')
        keys=['currency',*SUMMARY];sm.append(keys)
        for currency,vals in sorted(preview['summary'].items()):sm.append([currency]+[excel_value(vals[k]) for k in keys[1:]])
        meta=wb.create_sheet('Proveniência');meta.append(['schema',preview['schema']]);meta.append(['period',preview['period']]);meta.append(['sha256',preview['sha256']])
        # Complete JSON snapshot as chunks preserves reviews and proof without truncation.
        for i in range(0,len(payload),16000):
            meta.append(['snapshot',payload[i:i+16000]]);meta.cell(meta.max_row,2).data_type='s'
        buffer=BytesIO();wb.save(buffer);wb.close();raw=buffer.getvalue()
        import zipfile
        with zipfile.ZipFile(BytesIO(raw)) as z:
            if len(raw)>MAX_FILE*10 or sum(i.file_size for i in z.infolist())>40*1024*1024:raise LedgerError('XLSX excede limite de exportação')
        with p.open('xb') as f:f.write(raw)
    else:raise LedgerError('Extensão inválida')
    return hashlib.sha256(p.read_bytes()).hexdigest()
def read_report(path):
    """Read only; compare every visible cell with independently reconciled snapshot."""
    p=Path(path)
    if not p.is_file() or p.stat().st_size>MAX_FILE*10:raise LedgerError('Relatório excede limite de leitura')
    data=p.read_bytes()
    if p.suffix.lower()=='.json':return verify_snapshot(strict_json(data))
    if p.suffix.lower()!='.xlsx':raise LedgerError('Formato inválido')
    from openpyxl import load_workbook
    from openpyxl.utils.exceptions import InvalidFileException
    from io import BytesIO
    import zipfile,re,xml.etree.ElementTree as ET
    try:
        with zipfile.ZipFile(BytesIO(data)) as z:
            infos=z.infolist();names=[i.filename for i in infos]
            if len(infos)>100 or len(set(names))!=len(names) or sum(i.file_size for i in infos)>40*1024*1024 or any(i.flag_bits&1 or 'externalLink' in i.filename or 'vbaProject' in i.filename or any(k in ('','.','..') for k in i.filename.split('/')) for i in infos):raise LedgerError('Arquivo XLSX fora do contrato')
            # Ignore reported worksheet dimensions: inspect every actual XML cell before workbook read.
            sheets=[n for n in names if re.fullmatch(r'xl/worksheets/sheet[0-9]+\.xml',n)]
            if len(sheets)!=3:raise LedgerError('Conjunto de abas divergente')
            from openpyxl.utils.cell import coordinate_to_tuple
            actual={}
            for n in sheets:
                root=ET.fromstring(z.read(n));cells=set()
                for e in root.iter():
                    tag=e.tag.rsplit('}',1)[-1]
                    if tag=='f':raise LedgerError('Fórmula em relatório')
                    if tag in ('row','col') and e.attrib.get('hidden') in ('1','true'):raise LedgerError('Linha ou coluna oculta no relatório')
                    if tag=='c':
                        ref=e.attrib.get('r','');rc=coordinate_to_tuple(ref)
                        if rc in cells or not 1<=rc[0]<=MAX_REPORT_ROWS+100 or not 1<=rc[1]<=len(COLS):raise LedgerError('Célula fora do contrato')
                        cells.add(rc)
                actual[n]=cells
        wb=load_workbook(BytesIO(data),read_only=True,data_only=False,keep_links=False)
        try:
            if wb.sheetnames!=['Histórico','Resumo','Proveniência'] or any(wb[n].sheet_state!='visible' for n in wb.sheetnames):raise LedgerError('Abas divergentes')
            def rows(ws,maxcol,nrows):
                if ws.max_column!=maxcol or ws.max_row!=nrows:raise LedgerError('Dimensão de aba divergente')
                out=[]
                for row in ws.iter_rows(min_row=1,max_row=nrows,max_col=maxcol):
                    if any(c.value is not None and (c.data_type=='f' or c.number_format!='General') for c in row):raise LedgerError('Formato ou fórmula de célula divergente')
                    out.append([c.value for c in row])
                return out
            meta=wb['Proveniência']
            if meta.max_column!=2 or not 4<=meta.max_row<=MAX_REPORT_ROWS+100:raise LedgerError('Metadados inválidos')
            m=rows(meta,2,meta.max_row)
            if m[0]!=['schema','financeiro.export.v1'] or m[1][0]!='period' or m[2][0]!='sha256' or any(a!='snapshot' or type(b) is not str for a,b in m[3:]):raise LedgerError('Proveniência divergente')
            payload=''.join(b for _,b in m[3:]);out=verify_snapshot(strict_json(payload))
            if payload!=canon(out) or m[1][1]!=out['period'] or m[2][1]!=out['sha256']:raise LedgerError('Snapshot/proveniência divergente')
            expected_hist=[COLS]+[[r.get(k) for k in COLS] for r in out['rows']]
            expected_sum=[['currency',*SUMMARY]]+[[currency]+[excel_value(v[k]) for k in SUMMARY] for currency,v in sorted(out['summary'].items())]
            def same(a,b):return len(a)==len(b) and all(type(x) is type(y) and x==y for rr,ss in zip(a,b) for x,y in zip(rr,ss))
            if not same(rows(wb['Histórico'],len(COLS),len(expected_hist)),expected_hist) or not same(rows(wb['Resumo'],len(SUMMARY)+1,len(expected_sum)),expected_sum):raise LedgerError('Células visíveis divergem do snapshot conciliado')
            # Export always writes these sheets in fixed order. Reject hidden extra cells beyond declared dimensions.
            for n,expected,ncols in [('xl/worksheets/sheet1.xml',expected_hist,len(COLS)),('xl/worksheets/sheet2.xml',expected_sum,len(SUMMARY)+1),('xl/worksheets/sheet3.xml',m,2)]:
                if n not in actual or any(rr>len(expected) or cc>ncols for rr,cc in actual[n]):raise LedgerError('Células extras fora da dimensão')
            return out
        finally:wb.close()
    except LedgerError:raise
    except (ValueError,TypeError,KeyError,AttributeError,OSError,zipfile.BadZipFile,ET.ParseError,InvalidFileException,IndexError,RuntimeError,OverflowError) as e:raise LedgerError('Relatório XLSX inválido') from e
