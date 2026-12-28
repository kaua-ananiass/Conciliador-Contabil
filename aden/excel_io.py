"""Importação não destrutiva e exportação das nove colunas do escritório."""
import ast,csv,hashlib,json,re
from copy import copy
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from openpyxl import load_workbook,Workbook
from openpyxl.styles import Font,PatternFill,Alignment
from openpyxl.worksheet.table import Table,TableStyleInfo
from openpyxl.worksheet.filters import AutoFilter
from openpyxl.workbook.properties import CalcProperties
from openpyxl.utils.cell import column_index_from_string
from .domain import HEADERS,FIELDS,normalize,text,money,parse_date
from .row_colors import EXPORT_GROUP_COLORS,entry_color_styles

def header_row(sheet):
    wanted={normalize(h):i for i,h in enumerate(HEADERS)}
    for row in sheet.iter_rows(max_row=min(sheet.max_row,30)):
        mapping={wanted[normalize(c.value)]:c.column for c in row if normalize(c.value) in wanted}
        if len(mapping)==9:return row[0].row,mapping
    return None,None

def identifier(cell):
    value=cell.value
    if isinstance(value,(int,float)) and re.fullmatch('0+',cell.number_format or ''):
        return f'{int(value):0{len(cell.number_format)}d}'
    return text(value)

def arithmetic(formula,sheet,seen=None):
    """Somente aritmética explícita; nunca eval, macros ou funções externas."""
    seen=set(seen or [])
    def reference(match):
        key=match.group(0).replace('$','')
        if key in seen:raise ValueError('Referência circular.')
        value=sheet[key].value
        if isinstance(value,str) and value.startswith('='):return str(arithmetic(value,sheet,seen|{key}))
        if value is None:return '0'
        return str(Decimal(str(value)))
    raw=re.sub(r'\$?[A-Z]{1,3}\$?\d+',reference,formula[1:])
    def solve(node):
        if isinstance(node,ast.Expression):return solve(node.body)
        if isinstance(node,ast.Constant) and type(node.value) in (int,float):return Decimal(str(node.value))
        if isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.USub,ast.UAdd)):return -solve(node.operand) if isinstance(node.op,ast.USub) else solve(node.operand)
        if isinstance(node,ast.BinOp) and isinstance(node.op,(ast.Add,ast.Sub,ast.Mult,ast.Div)):
            a,b=solve(node.left),solve(node.right)
            if isinstance(node.op,ast.Add):return a+b
            if isinstance(node.op,ast.Sub):return a-b
            if isinstance(node.op,ast.Mult):return a*b
            return a/b
        raise ValueError('Fórmula sem resultado em cache; abra e salve no Excel antes de importar.')
    return solve(ast.parse(raw,mode='eval'))

def read_ledger(path,period=None):
    path=Path(path);formula_book=load_workbook(path,data_only=False);value_book=load_workbook(path,data_only=True)
    rows=[];sheets=[];issues=[]
    try:
        for sheet in formula_book:
            start,mapping=header_row(sheet)
            if start is None:continue
            sheets.append({'name':sheet.title,'header_row':start,'rows':sheet.max_row,'tables':list(sheet.tables)})
            for number in range(start+1,sheet.max_row+1):
                cells=[sheet.cell(number,mapping[i]) for i in range(9)]
                # Fórmulas de histórico pré-preenchidas não criam lançamentos vazios.
                if not any(cells[i].value is not None for i in (0,1,2,4,5,6,7,8)):continue
                if str(cells[5].value or '').upper().startswith('=SUM') and not any(cells[i].value for i in (0,1,4,6,7,8)):continue
                data={};formulas={};original={}
                for i,(key,cell) in enumerate(zip(FIELDS,cells)):
                    original[key]={'value':str(cell.value) if cell.value is not None else None,'format':cell.number_format}
                    value=cell.value
                    if cell.data_type=='f':
                        formulas[key]=value
                        value=value_book[sheet.title][cell.coordinate].value
                        if value is None and key=='amount':
                            try:value=arithmetic(cell.value,sheet)
                            except Exception as error:issues.append(f'{sheet.title}!{cell.coordinate}: {error}')
                    try:
                        if key=='payment_date':data[key]=parse_date(value)
                        elif key=='amount':data['amount_cents']=money(value)
                        elif key in ('document','debit','credit') and cell.data_type!='f':data[key]=identifier(cell)
                        else:data[key]=text(value)
                    except ValueError as error:
                        raise ValueError(f'{path.name}, {sheet.title}!{cell.coordinate}: {error}') from error
                inferred=period
                if not inferred:
                    match=re.search(r'(0[1-9]|1[0-2])[.\-_](20\d{2})',path.stem)
                    inferred=f'{match[2]}-{match[1]}' if match else data['payment_date'].strftime('%Y-%m') if data['payment_date'] else None
                if not inferred:raise ValueError('Informe a competência para as linhas sem data.')
                rows.append(dict(data,period=inferred,source_sheet=sheet.title,source_row=number,original_json=json.dumps(original,ensure_ascii=False),formulas_json=json.dumps(formulas,ensure_ascii=False)))
        if not sheets:raise ValueError('Não encontrei as nove colunas obrigatórias. Confira os cabeçalhos da planilha.')
        return {'rows':rows,'sheets':sheets,'issues':issues,'hash':hashlib.sha256(path.read_bytes()).hexdigest()}
    finally:formula_book.close();value_book.close()

def group_ledger_rows(entries):
    """Keep each scoped payment contiguous at its first occurrence, including late parts."""
    groups={}
    for index,entry in enumerate(entries):
        key=('group',*(getattr(entry,field,None) for field in ('company_id','plan_id','workbook_id','period','group_id'))) if entry.group_id else ('single',index)
        groups.setdefault(key,[]).append(entry)
    return [entry for rows in groups.values() for entry in rows]


def compact_ledger_rows(entries):
    """Present a simple D/C pair as one Excel row; never modify stored entries."""
    entries=group_ledger_rows(entries);groups={};replacements={};removed=set()
    for index,entry in enumerate(entries):
        if not entry.group_id:continue
        key=tuple(getattr(entry,field,None) for field in ('company_id','plan_id','workbook_id','period','group_id'))
        groups.setdefault(key,[]).append((index,entry))
    common=('payment_date','supplier_name','description','history','document','bank_name')
    for items in groups.values():
        # Multiple accounts require their own rows; do not invent allocation pairs.
        if len(items)!=2:continue
        (first_index,first),(second_index,second)=items
        if type(first.amount_cents) is not int or first.amount_cents<=0 or first.amount_cents!=second.amount_cents:continue
        first_debit=bool(first.debit) and not first.credit;first_credit=bool(first.credit) and not first.debit
        second_debit=bool(second.debit) and not second.credit;second_credit=bool(second.credit) and not second.debit
        if not (first_debit and second_credit or first_credit and second_debit):continue
        if any(getattr(first,field)!=getattr(second,field) for field in common):continue
        meta_first=json.loads(first.formulas_json or '{}');meta_second=json.loads(second.formulas_json or '{}')
        if (bool(meta_first.get('history_auto')),meta_first.get('history'))!=(bool(meta_second.get('history_auto')),meta_second.get('history')):continue
        fields=(*common,'id','amount_cents','group_id','formulas_json')
        values={field:getattr(first,field) for field in fields}
        values.update({field:getattr(first,field,None) for field in ('company_id','plan_id','workbook_id','period')})
        values.update(debit=first.debit or second.debit,credit=first.credit or second.credit,
            installment_id=getattr(first,'installment_id',None) or getattr(second,'installment_id',None))
        replacements[first_index]=SimpleNamespace(**values);removed.add(second_index)
    return [replacements.get(index,entry) for index,entry in enumerate(entries) if index not in removed]


def write_ledger(path,entries,template=None):
    entries=compact_ledger_rows(entries)
    color_styles=entry_color_styles(entries)
    destination=Path(path).resolve()
    if template and destination==Path(template).resolve():raise ValueError('Escolha um destino diferente do modelo original.')
    book=load_workbook(template) if template else Workbook()
    sheet=None;start=1
    for candidate in book:
        row,mapping=header_row(candidate)
        if row:
            if mapping!={i:i+1 for i in range(9)}:raise ValueError('O modelo de saída precisa usar as nove colunas na ordem A a I.')
            sheet=candidate;start=row;break
    if sheet is None:sheet=book.active;sheet.title='Lançamentos'
    style=[copy(sheet.cell(start+1,i)._style) for i in range(1,10)]
    row_height=sheet.row_dimensions[start+1].height
    # Notas fora de A:I são preservadas em uma aba auxiliar, nunca exportadas como colunas contábeis.
    if sheet.max_column>9:
        notes=[(c.row,c.column,copy(c._style),c.value) for row in sheet for c in row if c.column>9 and c.value is not None]
        if notes:
            for _,_,_,value in notes:
                if isinstance(value,str) and value.startswith('='):
                    references=re.findall(r'\$?([A-Z]{1,3})\$?\d+',value)
                    if any(column_index_from_string(c)<=9 for c in references) or '!' in value or '[' in value:
                        raise ValueError('Anotação fora de A:I depende dos lançamentos; revise o modelo antes de exportar.')
            extra=book.create_sheet('Anotações do modelo')
            # Mesmas coordenadas na aba auxiliar: =L29+L30 continua válido.
            for row,col,st,value in notes:extra.cell(row,col,value)._style=st
        sheet.delete_cols(10,sheet.max_column-9)
    for row in sheet.iter_rows(min_row=start+1):
        for cell in row:cell.value=None
    for col,name in enumerate(HEADERS,1):sheet.cell(start,col,name)
    table=next(iter(sheet.tables.values()),None)
    table_name=table.name if table else 'LancamentosAden'
    for index,entry in enumerate(entries,start+1):
        values=[entry.payment_date,entry.supplier_name,entry.description,entry.history,entry.document,Decimal(entry.amount_cents)/100 if entry.amount_cents is not None else None,entry.bank_name,entry.debit,entry.credit]
        formulas=json.loads(entry.formulas_json or '{}')
        for col,value in enumerate(values,1):
            cell=sheet.cell(index,col);cell._style=copy(style[col-1]);cell.value=value
            # A cor de uma linha do modelo não é uma classificação do novo lançamento.
            fill,foreground=color_styles.get(entry.id,('FFFFFF','000000'))
            cell.fill=PatternFill('solid',fgColor=fill)
            font=copy(cell.font);font.color=foreground;cell.font=font
            if col in (2,3,4,5,7,8,9) and value is not None:cell.data_type='s'  # Texto não se transforma em fórmula.
            if col==4 and formulas.get('history_auto'):
                b,c,e=f'B{index}',f'C{index}',f'E{index}'
                cell.value=f'=TRIM(IF({e}<>"","NF "&{e},"")&IF({b}<>"",IF({e}<>""," - ","")&{b},"")&IF({c}<>"",IF(OR({e}<>"",{b}<>"")," - ","")&{c},""))'
            elif col==4 and formulas.get('history'):
                formula=formulas['history']
                formula=re.sub(r'\b[A-Za-z_][\w. ]*(?=\[\[)',table_name,formula)
                cell.value=formula
            if col==1:cell.number_format='dd/mm/yyyy'
            if col==6:cell.number_format='#,##0.00'
            if col in (5,8,9):cell.number_format='@'
        sheet.row_dimensions[index].height=row_height or 24
        sheet.row_dimensions[index].hidden=False;sheet.row_dimensions[index].outlineLevel=0;sheet.row_dimensions[index].collapsed=False
    end=max(start+1,start+len(entries))
    # Remove linhas antigas para não deixar centenas de linhas vazias aparentes.
    if sheet.max_row>end:sheet.delete_rows(end+1,sheet.max_row-end)
    if table:
        table.ref=f'A{start}:I{end}'
        table.autoFilter=AutoFilter(ref=table.ref);table.sortState=None
    else:
        table=Table(displayName=table_name,ref=f'A{start}:I{end}')
        table.tableStyleInfo=TableStyleInfo(name='TableStyleMedium2',showRowStripes=True)
        sheet.add_table(table)
    # O Excel preserva filtros de tabela e linhas ocultas mesmo com novos valores.
    table.autoFilter=AutoFilter(ref=table.ref);table.sortState=None
    sheet.auto_filter=AutoFilter();sheet.sheet_properties.filterMode=False;sheet.sheet_format.zeroHeight=False
    for dimension in sheet.row_dimensions.values():
        dimension.hidden=False;dimension.outlineLevel=0;dimension.collapsed=False
    for col in range(1,10):sheet.column_dimensions[chr(64+col)].hidden=False
    for view in sheet.views.sheetView:
        view.topLeftCell='A1'
        for selection in view.selection:selection.activeCell=f'A{start+1}';selection.sqref=f'A{start+1}'
    for validation in sheet.data_validations.dataValidation:
        # A lista de bancos é a validação identificada no modelo auditado.
        if any(r.min_col==7 and r.max_col==7 for r in validation.ranges.ranges):validation.sqref=f'G{start+1}:G{max(end,1000)}'
    sheet.freeze_panes=f'C{start+1}'
    sheet.print_area=f'A{start}:I{end}'
    if not template:
        for i,width in enumerate((14,34,38,48,22,19,42,18,18),1):sheet.column_dimensions[chr(64+i)].width=width
        for c in sheet[start]:c.fill=PatternFill('solid',fgColor='103043');c.font=Font(color='FFFFFF',bold=True);c.alignment=Alignment(wrap_text=True)
    book.calculation=CalcProperties(calcId=191029,fullCalcOnLoad=True)
    destination.parent.mkdir(parents=True,exist_ok=True)
    book.save(destination);book.close()
    check=load_workbook(destination,data_only=False)
    try:
        output=check[sheet.title]
        if tuple(output.cell(start,i).value for i in range(1,10))!=HEADERS or output.max_column!=9:raise ValueError('A validação do arquivo exportado falhou.')
        if output.max_row!=end or any(output.row_dimensions[i].hidden for i in range(start+1,end+1)):raise ValueError('A exportação contém linhas ausentes ou ocultas.')
        if output.auto_filter.filterColumn or any(t.autoFilter and t.autoFilter.filterColumn for t in output.tables.values()):raise ValueError('A exportação manteve filtros ativos do modelo.')
        for index,entry in enumerate(entries,start+1):
            if (output.cell(index,5).value or '')!=(entry.document or '') or (output.cell(index,8).value or '')!=(entry.debit or '') or (output.cell(index,9).value or '')!=(entry.credit or ''):raise ValueError('A conferência dos lançamentos exportados falhou.')
            actual=output.cell(index,6).value
            if (money(actual) if actual is not None else None)!=entry.amount_cents:raise ValueError('Um valor exportado difere do lançamento salvo.')
    finally:check.close()
    return destination

def read_catalog(path,mapping=None):
    path=Path(path)
    if path.suffix.lower() in ('.csv','.txt'):
        raw=path.read_text(encoding='utf-8-sig')
        dialect=csv.Sniffer().sniff(raw[:8192],delimiters=';,\t|')
        rows=list(csv.reader(raw.splitlines(),dialect))
    else:
        book=load_workbook(path,data_only=True)
        rows=[[identifier(c) for c in row] for row in book.active.iter_rows()];book.close()
    if not rows:return []
    aliases={'code':('codigo reduzido','codigo de chamada','codigo de acesso','reduzido','codigo','conta'),'description':('descricao','nome da conta','denominacao'),'classification':('classificacao','classificacao contabil'),'nature':('natureza',),'active':('ativo','situacao')}
    detected={key:next((i for i,c in enumerate(rows[0]) if normalize(c) in choices),None) for key,choices in aliases.items()}
    detected.update(mapping or {})
    if detected.get('code') is None or detected.get('description') is None:raise ValueError('O cadastro precisa de Código e Descrição. Use os cabeçalhos Código reduzido, Descrição, Classificação e Natureza.')
    result=[]
    for row in rows[1:]:
        get=lambda key:text(row[detected[key]]) if detected.get(key) is not None and detected[key]<len(row) else ''
        if get('code'):result.append({'code':get('code'),'description':get('description'),'classification':get('classification'),'nature':get('nature'),'active':normalize(get('active')) not in ('inativo','nao','0','false')})
    seen={}
    for item in result:
        if item['code'] in seen and seen[item['code']]!=item:
            raise ValueError(f"O código {item['code']} aparece com cadastros diferentes. Separe o arquivo por empresa/plano antes de importar.")
        seen[item['code']]=item
    for name in ('empresa','plano','plano de contas'):
        index=next((i for i,c in enumerate(rows[0]) if normalize(c)==name),None)
        if index is not None and len({text(r[index]) for r in rows[1:] if len(r)>index and text(r[index])})>1:
            raise ValueError(f'O arquivo contém mais de um valor em {name}. Importe um cadastro de empresa/plano por vez.')
    return list(seen.values())
