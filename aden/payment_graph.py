"""Read-only graph of actual payment links, including inconsistent links."""
import json
from sqlalchemy import select
from .models import Entry, Company, Account
from .desktop_api import scope, payment_rows, plain


def payment_graph(service, payload):
    company,plan,_=scope(service,payload)
    selected, _=payment_rows(service,company,payload['id'])
    if selected.plan_id!=plan:raise ValueError('Pagamento fora do plano selecionado.')
    nodes=[];edges=[];warnings=[]
    with service.db.Session() as session:
        meta=json.loads(selected.formulas_json or '{}')
        root=selected
        if meta.get('intercompany_source'):
            origin=session.get(Entry,int(meta['intercompany_source']))
            if not origin or origin.deleted or origin.company_id!=meta.get('intercompany_source_company'):
                warnings.append('Pagamento de origem ausente ou excluído.')
            else:
                root,_=payment_rows(service,origin.company_id,origin.id)

        def block(row,key,x,y):
            owner=session.get(Company,row.company_id)
            metadata=json.loads(row.formulas_json or '{}')
            rows=list(session.scalars(select(Entry).where(Entry.company_id==row.company_id,Entry.plan_id==row.plan_id,Entry.group_id==row.group_id,Entry.deleted==False))) if row.group_id else [row]
            accounts={a.code:a.description for a in session.scalars(select(Account).where(Account.company_id==row.company_id,Account.plan_id==row.plan_id))}
            total=metadata.get('payment_total_cents',row.amount_cents or 0)
            nodes.append(dict(id=key,x=x,y=y,kind='payment',title=owner.name if owner else 'Empresa indisponível',supplier=row.supplier_name,document=metadata.get('payment_document',row.document),date=plain(row.payment_date),amount=total,bank=row.bank_name,company=row.company_id,plan=row.plan_id,workbook=row.workbook_id,entry=row.id))
            debit=credit=0
            for index,part in enumerate(rows):
                lines=[]
                for side,label in (('debit','Débito'),('credit','Crédito')):
                    code=getattr(part,side)
                    if code:lines.append(dict(side=label,code=code,name=accounts.get(code,'Conta sem descrição'),amount=part.amount_cents or 0))
                    if code and side=='debit':debit+=part.amount_cents or 0
                    if code and side=='credit':credit+=part.amount_cents or 0
                child=key+'-part-'+str(part.id)
                nodes.append(dict(id=child,x=x+370,y=y+index*170,kind='part',title='Partida contábil',lines=lines))
                edges.append(dict(source=key,target=child,state='ok'))
            balanced=debit==credit==total
            return max(1,len(rows))*170,balanced

        height,balanced=block(root,'origin',40,50)
        if not balanced:warnings.append('As partidas do pagamento não fecham com o total.')
        metadata=json.loads(root.formulas_json or '{}');link=metadata.get('intercompany_link') or {}
        destination=None;valid=True
        if link:
            linked=[]
            for identifier,revision in (link.get('rows') or {}).items():
                peer=session.get(Entry,int(identifier))
                if not peer or peer.deleted:valid=False;continue
                pm=json.loads(peer.formulas_json or '{}')
                if peer.company_id!=link.get('company') or pm.get('intercompany_source')!=root.id or pm.get('intercompany_source_company')!=root.company_id or peer.revision!=revision:valid=False
                linked.append(peer)
            destination=linked[0] if linked else None
            if len({(r.company_id,r.plan_id,r.group_id or r.id) for r in linked})>1:valid=False
            if len(linked)!=len(link.get('rows') or {}):valid=False
        elif root.id!=selected.id:
            destination=selected;valid=False
        if destination:
            _,peer_balanced=block(destination,'counterpart',40,height+160)
            valid=valid and balanced and peer_balanced and destination.amount_cents==metadata.get('payment_total_cents',root.amount_cents)
            if selected.id!=root.id and str(selected.id) not in (link.get('rows') or {}):valid=False
            edges.append(dict(source='origin',target='counterpart',state='ok' if valid else 'warning',label='Contrapartida vinculada' if valid else 'Conferir vínculo'))
            if not valid:warnings.append('O vínculo da contrapartida exige conferência: valores, revisões ou identificação divergentes.')
        elif link or metadata.get('intercompany_source'):
            nodes.append(dict(id='missing',x=40,y=height+160,kind='missing',title='Vínculo ausente',supplier='Origem ou contrapartida não disponível.'))
            edges.append(dict(source='origin',target='missing',state='error',label='Vínculo incompleto'))
        return dict(nodes=nodes,edges=edges,warnings=warnings,linked=bool(link or metadata.get('intercompany_source')))
