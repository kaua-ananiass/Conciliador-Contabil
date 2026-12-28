"""Read-only supplier reports based on payment roots, never summed accounting parts."""
from collections import defaultdict
from datetime import datetime
from html import escape
import json
from pathlib import Path
from .domain import normalize, parse_date, br_money
from .desktop_api import scope, plain


def report_data(service,payload):
    company,plan,owner=scope(service,payload)
    start=parse_date(payload['date_from']) if payload.get('date_from') else None
    end=parse_date(payload['date_to']) if payload.get('date_to') else None
    if start and end and start>end:raise ValueError('A data inicial deve ser anterior à final.')
    query=normalize(str(payload.get('search','')))
    payments=[];groups={};daily=defaultdict(int)
    for row in service.entries(company):
        if row.plan_id!=plan:continue
        meta=json.loads(row.formulas_json or '{}')
        if meta.get('payment_v1') and not meta.get('payment_root'):continue
        if meta.get('split_role') and meta.get('split_role')!='total':continue
        if (start or end) and not row.payment_date:continue
        if start and row.payment_date<start or end and row.payment_date>end:continue
        if query and query not in normalize(f'{row.supplier_name} {row.document} {row.bank_name}'):continue
        value=meta.get('payment_total_cents',row.amount_cents) or 0
        name=row.supplier_name or 'Fornecedor não informado';key=normalize(name)
        payment=dict(id=row.id,supplier=name,key=key,document=meta.get('payment_document',row.document),date=plain(row.payment_date),amount=value,bank=row.bank_name,reviewed=row.reviewed,description=meta.get('payment_description',row.description))
        payments.append(payment)
        group=groups.setdefault(key,dict(key=key,name=name,total=0,count=0,reviewed=0))
        group['total']+=value;group['count']+=1;group['reviewed']+=int(bool(row.reviewed))
        daily[payment['date'] or 'Sem data']+=value
    return dict(company=owner.name,payments=payments,suppliers=sorted(groups.values(),key=lambda item:(-item['total'],item['name'])),daily=[dict(date=key,total=value) for key,value in sorted(daily.items())],total=sum(row['amount'] for row in payments),count=len(payments),date_from=plain(start),date_to=plain(end))


def export_report(service,payload):
    data=report_data(service,payload)
    path=Path(payload['path']).resolve()
    if path.suffix.lower()!='.html':raise ValueError('Escolha um arquivo .html para o relatório.')
    if service.db.directory.resolve() in path.parents:raise ValueError('Salve fora da pasta de dados do programa.')
    money=lambda cents:'R$ '+br_money(cents)
    rows=''.join(f'<tr><td>{escape(row["name"])}</td><td>{row["count"]}</td><td class="number">{money(row["total"])}</td></tr>' for row in data['suppliers'])
    payments=''.join(f'<tr><td>{escape(row["date"] or "Sem data")}</td><td>{escape(row["supplier"])}</td><td>{escape(row["document"] or "—")}</td><td>{escape(row["bank"] or "—")}</td><td class="number">{money(row["amount"])}</td></tr>' for row in data['payments'])
    maximum=max((row['total'] for row in data['suppliers']),default=1) or 1
    bars=''.join(f'<div class="bar-row"><span>{escape(row["name"])}</span><div><i style="width:{max(0,row["total"])/maximum*100:.3f}%"></i></div><b>{money(row["total"])}</b></div>' for row in data['suppliers'])
    html=f'''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>Relatório de pagamentos</title><style>
    *{{box-sizing:border-box}}body{{font:13px/1.6 system-ui,sans-serif;color:#17293a;max-width:1100px;margin:40px auto;padding:0 28px}}header{{border-bottom:3px solid #128b91;padding-bottom:18px}}h1{{font-size:30px;letter-spacing:-1px;margin:0}}small{{color:#63778c}}.totals{{display:flex;gap:40px;padding:24px 0}}.totals b{{display:block;font-size:24px;color:#075a61}}h2{{font-size:18px;margin-top:32px}}table{{width:100%;border-collapse:collapse;table-layout:fixed}}td,th{{padding:10px;border-bottom:1px solid #d9e3e9;text-align:left;overflow-wrap:anywhere}}th{{background:#edf4f6;font-size:11px}}.number{{text-align:right;white-space:nowrap}}.bar-row{{display:grid;grid-template-columns:250px 1fr 140px;gap:12px;align-items:center;margin:10px 0;font-size:11px}}.bar-row>div{{background:#edf4f6;height:16px;border-radius:5px;overflow:hidden}}i{{display:block;height:100%;background:linear-gradient(90deg,#128b91,#55bec8)}}footer{{margin-top:32px;border-top:1px solid #d9e3e9;padding-top:12px;color:#63778c}}@media print{{body{{margin:0;max-width:none;padding:0}}thead{{display:table-header-group}}tr,.bar-row{{break-inside:avoid}}@page{{size:A4 landscape;margin:14mm}}}}
    </style><header><small>CONCILIADOR CONTÁBIL · RELATÓRIO DE PAGAMENTOS</small><h1>{escape(data['company'])}</h1><p>{escape(data['date_from'] or 'Início do histórico')} até {escape(data['date_to'] or 'Fim do histórico')}</p></header>
    <div class="totals"><div>Total pago<b>{money(data['total'])}</b></div><div>Pagamentos<b>{data['count']}</b></div><div>Fornecedores<b>{len(data['suppliers'])}</b></div></div>
    <h2>Pagamentos por fornecedor</h2>{bars}<table><thead><tr><th>Fornecedor</th><th>Pagamentos</th><th class="number">Total pago</th></tr></thead><tbody>{rows}</tbody></table>
    <h2>Detalhamento dos pagamentos</h2><table><thead><tr><th>Data</th><th>Fornecedor</th><th>Documento</th><th>Conta pagadora</th><th class="number">Valor</th></tr></thead><tbody>{payments}</tbody></table><footer>Gerado em {datetime.now():%d/%m/%Y %H:%M} · Base local do Conciliador. Totais por pagamento, sem somar novamente suas partidas contábeis.<br>Abra no navegador e use Imprimir para imprimir ou salvar como PDF.</footer></html>'''
    path.write_text(html,encoding='utf-8')
    return dict(path=str(path),count=data['count'])
