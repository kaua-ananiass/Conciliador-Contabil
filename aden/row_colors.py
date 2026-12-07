"""Cores compartilhadas pela tabela do Aden e pela exportação Excel."""
import re
from .domain import normalize

EXPORT_GROUP_COLORS=(
    ('2F75B5','9DC3E6'),
    ('3D6B35','C6E0B4'),
    ('7030A0','D9C2E9'),
    ('A65E1A','F8CBAD'),
    ('217A78','B7DEE0'),
    ('A64B56','EDC1C8'),
)

def installment_key(entry):
    description=getattr(entry,'description','') or ''
    marked=bool(getattr(entry,'installment_id',None)) or bool(re.search(r'\b(?:parcelamento|parcela)\s+\d+\s*/\s*\d+\b',description,re.I)) or bool(re.fullmatch(r'\s*\d+\s*/\s*\d+\s*',description))
    if not marked:return None
    document=getattr(entry,'document','') or '';hint=re.fullmatch(r'\s*(\d+)\s*-\s*\d+\s*/\s*\d+\s*',document)
    document=hint[1] if hint else document
    key=normalize(document)
    if key.isdigit():key=key.lstrip('0') or '0'
    # Campos vazios não devem juntar parcelamentos independentes.
    if not key:return ('parcela',entry.id)
    return ('parcela',getattr(entry,'company_id',None),getattr(entry,'plan_id',None),key,normalize(getattr(entry,'supplier_name','')))

def entry_color_styles(entries):
    entries=list(entries);families={};keys={};groups={}
    for entry in entries:
        if entry.group_id:groups.setdefault(entry.group_id,[]).append(entry)
    for group,rows in groups.items():
        family=next((installment_key(e) for e in rows if installment_key(e)),('grupo',group))
        for entry in rows:keys[entry.id]=family
    styles={}
    for entry in entries:
        key=keys.get(entry.id) or installment_key(entry)
        if key is None:continue
        if key not in families:families[key]=EXPORT_GROUP_COLORS[len(families)%len(EXPORT_GROUP_COLORS)]
        styles[entry.id]=(families[key][1],'000000')
    return styles
