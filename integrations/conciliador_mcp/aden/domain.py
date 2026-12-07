"""Valores e regras de domínio. Sem dependência de interface ou de Excel."""
import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

HEADERS = ('Data Pgto','Fornecedor','Descrição','Complemento Historico','Nro Documento','Valor Principal','Conta','Conta Debito','Conta Credito')
FIELDS = ('payment_date','supplier_name','description','history','document','amount','bank_name','debit','credit')
VARIABLE_FIELDS = {'payment_date','document','amount','bank_name'}

def compose_history(supplier='',document='',description=''):
    """Equivalente à concatenação condicional da planilha, sem separadores vazios."""
    clean=lambda value:' '.join(str(value or '').split())
    supplier,document,description=map(clean,(supplier,document,description))
    return ' - '.join(part for part in (f'NF {document}' if document else '',supplier,description) if part)

def normalize(value):
    text = unicodedata.normalize('NFKD', str(value or '')).casefold()
    return ' '.join(re.sub(r'[^\w\s]', ' ', ''.join(c for c in text if not unicodedata.combining(c))).split())

def text(value):
    if value is None: return ''
    if isinstance(value, float) and value.is_integer(): return str(int(value))
    return str(value).strip()

def money(value):
    if value is None or str(value).strip() == '': return None
    if isinstance(value, bool): raise ValueError('Valor monetário inválido.')
    raw = str(value).strip().replace('R$', '').replace(' ', '').replace('\u00a0','')
    if isinstance(value,str) and ',' not in raw and re.fullmatch(r'-?\d{1,3}(?:\.\d{3})+',raw):
        raw=raw.replace('.','')
    if ',' in raw:
        if not re.fullmatch(r'-?(?:\d{1,3}(?:\.\d{3})*|\d+),\d{1,2}', raw): raise ValueError('Use um valor como 1.234,56.')
        raw = raw.replace('.','').replace(',','.')
    try:
        number = Decimal(raw)
        if not number.is_finite(): raise InvalidOperation
        return int((number * 100).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
    except (InvalidOperation, ValueError): raise ValueError('Valor monetário inválido.')

def br_money(cents):
    if cents is None: return ''
    return f'{Decimal(cents)/100:,.2f}'.replace(',','_').replace('.',',').replace('_','.')

def parse_date(value):
    if value is None or value == '': return None
    if isinstance(value, datetime): return value.date()
    if isinstance(value, date): return value
    for fmt in ('%Y-%m-%d','%d/%m/%Y','%d/%m/%y'):
        try: return datetime.strptime(str(value).strip(),fmt).date()
        except ValueError: pass
    raise ValueError('Data inválida. Use DD/MM/AAAA.')

def operation_type(description):
    n = normalize(description)
    for kind, keys in [('juros',('juros',)),('multa',('multa',)),('tarifa',('tarifa','taxa bancaria')),('desconto',('desconto',))]:
        if any(key in n for key in keys): return kind
    return 'principal' if not n else n

def validate_period(period):
    if not re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])',str(period or '')): raise ValueError('Competência inválida.')
    return period
