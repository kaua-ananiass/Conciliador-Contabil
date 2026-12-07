"""Índice local dos históricos do Alterdata; nunca grava movimentos no servidor."""
import re
from datetime import datetime
from sqlalchemy import select,delete,insert,text as sql_text
from .models import AlterdataHistory,AlterdataHistorySync,Account,Company,Plan
from .domain import normalize,parse_date

STOP={'de','da','do','das','dos','e','ltda','limitada','me','epp','sa','s','a'}
GENERIC={'comercial','distribuidora','renovadora','servicos','empresa','posto','postos','energia'}
OPERATION_LABELS={'payments':'Pagamentos / baixa de boletos','purchases':'Compras / entrada de notas','unknown':'Outros / não identificados','all':'Todos os históricos'}

def history_operation(row,accounts):
    """Classificação indicativa; preserva os lados originais e não inventa pares."""
    history=row['history_normalized']
    if re.search(r'\b(compra\w*|entrada\w*|bonifica\w*|credito\w* fiscal\w*|apropria\w*)\b',history):return 'purchases'
    if re.search(r'\b(vlr ref|valor ref|receb\w*|venda\w*|estorn\w*|devolu\w*)\b',history):return 'unknown'
    if re.search(r'\b(pgto|pagto|pagamento\w*|pago|baixa\w*|quitacao)\b',history):return 'payments'
    # NF/parcelas sem verbo: evidência na conta financeira do próprio movimento
    # ou na contrapartida real, nunca em uma linha vizinha.
    codes=[row['account_code'],row['contra_code']]
    descriptions=[normalize(accounts[c].description) for c in codes if c in accounts]
    financial=any(re.search(r'\b(banco\w*|bancaria\w*|caixa|emprestimo\w*|financiamento\w*)\b',d) for d in descriptions)
    if financial and re.search(r'\b(nf|nota|parc\w*|boleto\w*|juro\w*)\b',history):return 'payments'
    return 'unknown'
def search_expression(name):
    words=[w for w in normalize(name).split() if len(w)>=3 and w not in STOP]
    words=list(dict.fromkeys(words))[:10]
    if not words or len(words)==1 and (len(words[0])<5 or words[0] in GENERIC):return ''
    words=[w[:-1] if len(w)>4 and w.endswith('s') else w for w in words]
    return ' AND '.join('"'+w.replace('"','')+'"*' for w in words)

class HistorySuggestionsMixin:
    def sync_alterdata_history(self,company,plan,bundle):
        if bundle.get('read_only') is not True:raise ValueError('O servidor não confirmou leitura apenas.')
        start,end=parse_date(bundle['start_date']),parse_date(bundle['end_date']);rows=bundle['movements']
        if not start or not end or start>end or len(rows)>300000:raise ValueError('Período ou quantidade de movimentos inválida.')
        prepared=[];identifiers=set()
        for item in rows:
            if item['movement_id'] in identifiers:raise ValueError('Há movimentos duplicados na resposta; sincronização cancelada.')
            identifiers.add(item['movement_id']);day=parse_date(item['payment_date'])
            if not start<=day<=end or item['side'] not in ('debit','credit') or not item['account_code'] or item['amount_cents']<=0:raise ValueError('Movimento fora do período ou com classificação inválida.')
            prepared.append({k:item[k] for k in ('movement_id','posting_key','history','document','side','account_code','account_description','contra_code','amount_cents')}|dict(company_id=company,plan_id=plan,payment_date=day,history_normalized=normalize(item['history'])))
        self.db.backup('antes_sincronizar_historicos_alterdata')
        with self.db.Session.begin() as s:
            local_company=s.get(Company,company)
            if not local_company:raise ValueError('Empresa não encontrada.')
            local_plan=self._plan(s,company,plan)
            if str(local_company.external_code)!=str(bundle['external_company']) or str(local_plan.external_id)!=str(bundle['external_plan']):raise ValueError('Empresa/plano diferente do vínculo atual. Importe o plano correto antes de sincronizar os históricos.')
            s.execute(delete(AlterdataHistory).where(AlterdataHistory.company_id==company,AlterdataHistory.plan_id==plan))
            for i in range(0,len(prepared),1000):s.execute(insert(AlterdataHistory),prepared[i:i+1000])
            record=s.scalar(select(AlterdataHistorySync).where(AlterdataHistorySync.company_id==company,AlterdataHistorySync.plan_id==plan))
            if not record:record=AlterdataHistorySync(company_id=company,plan_id=plan);s.add(record)
            record.external_company=str(bundle['external_company']);record.external_plan=str(bundle['external_plan']);record.start_date=start;record.end_date=end;record.count=len(prepared);record.synced_at=datetime.now()
            s.execute(sql_text("INSERT INTO alterdata_history_fts(alterdata_history_fts) VALUES('rebuild')"))
        return len(prepared)

    def alterdata_history_status(self,company,plan):
        with self.db.Session() as s:
            local_plan=self._plan(s,company,plan);local_company=s.get(Company,company)
            record=s.scalar(select(AlterdataHistorySync).where(AlterdataHistorySync.company_id==company,AlterdataHistorySync.plan_id==plan))
            return record if record and local_company and record.external_company==str(local_company.external_code) and record.external_plan==str(local_plan.external_id) else None

    def suggest_history_accounts(self,company,plan,supplier,operation='payments'):
        if operation not in OPERATION_LABELS:raise ValueError('Filtro de operação inválido.')
        expression=search_expression(supplier);result=dict(debit=[],credit=[],sync=self.alterdata_history_status(company,plan),expression=expression,operation=operation,available_sides={'debit':False,'credit':False})
        if not expression or not result['sync']:return result
        params=dict(query=expression,company=company,plan=plan)
        base=' FROM alterdata_history_fts JOIN alterdata_history h ON h.id=alterdata_history_fts.rowid WHERE alterdata_history_fts MATCH :query AND h.company_id=:company AND h.plan_id=:plan '
        with self.db.Session() as s:
            self._plan(s,company,plan)
            accounts={a.code:a for a in s.scalars(select(Account).where(Account.company_id==company,Account.plan_id==plan))}
            rows=s.execute(sql_text('SELECT h.*'+base+' ORDER BY h.payment_date DESC,h.id DESC'),params).mappings().all()
            grouped={}
            for row in rows:
                result['available_sides'][row['side']]=True
                if operation!='all' and history_operation(row,accounts)!=operation:continue
                key=(row['side'],row['account_code'])
                group=grouped.setdefault(key,dict(side=key[0],account_code=key[1],occurrences=0,last_date=row['payment_date'],examples=[]))
                group['occurrences']+=1
                if len(group['examples'])<5:group['examples'].append({k:row[k] for k in ('payment_date','history','document','amount_cents','contra_code')})
            ordered=sorted(grouped.values(),key=lambda g:g['account_code'])
            ordered.sort(key=lambda g:(g['occurrences'],g['last_date']),reverse=True)
            for group in ordered:
                side=group['side']
                if len(result[side])>=8:continue
                code=group['account_code'];account=accounts.get(code)
                result[side].append(dict(code=code,description=account.description if account else 'Conta fora do plano atual',occurrences=group['occurrences'],last_date=group['last_date'],can_apply=bool(account and account.active and account.verified),examples=group['examples']))
        return result
