"""Review a complete local payment without changing its accounting composition."""
from datetime import datetime
from .models import Entry


def set_payment_review(service, payload):
    from .desktop_api import scope, payment_rows
    company, plan, _ = scope(service, payload)
    if type(payload.get('reviewed')) is not bool:
        raise ValueError('Informe o estado de conferência.')
    anchor, rows = payment_rows(service, company, payload['id'])
    if anchor.plan_id != plan:
        raise ValueError('Pagamento de outro plano.')
    if payload.get('revision') != anchor.revision:
        raise ValueError('O pagamento mudou. Atualize a lista antes de conferir.')
    reviewed = payload['reviewed']
    revisions = {}
    with service.db.Session.begin() as session:
        session.connection().exec_driver_sql('BEGIN IMMEDIATE')
        service._plan(session, company, plan)
        current = [session.get(Entry, row.id) for row in rows]
        if any(not row or row.deleted or row.company_id != company or row.plan_id != plan
               or row.revision != previous.revision for row, previous in zip(current, rows)):
            raise ValueError('O pagamento mudou. Atualize a lista antes de conferir.')
        for row in current:
            if row.reviewed != reviewed:
                service._audit(session, row, 'reviewed', row.reviewed, reviewed, 'Conferência na lista de pagamentos')
                row.reviewed = reviewed
                row.revision += 1
                row.updated_at = datetime.now()
            revisions[row.id] = row.revision
    return dict(ids=list(revisions), reviewed=reviewed, revisions=revisions)
