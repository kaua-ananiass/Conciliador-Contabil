"""Registra vínculos locais sem copiar lançamentos nem criar planilhas vazias."""
from sqlalchemy import select
from .models import Company,Plan
from .domain import normalize


def register(service,bundle):
    if bundle.get('read_only') is not True:raise ValueError('Catálogo contábil não validado.')
    digits=lambda value:''.join(c for c in str(value or '') if c.isdigit())
    created=0;linked=0;warnings=[]
    with service.db.Session.begin() as session:
        for remote in bundle['companies']:
            code=str(remote['external_company']);name=remote['company_name'];tax=str(remote.get('tax_id') or '')
            locals=list(session.scalars(select(Company)))
            exact=[c for c in locals if c.external_code==code]
            if len(exact)>1:
                warnings.append(f'Empresa {code}: há vínculos locais duplicados.');continue
            candidate=exact[0] if exact else None
            if candidate and digits(candidate.tax_id) and digits(tax)!=digits(candidate.tax_id):
                warnings.append(f'Empresa {code}: CNPJ diferente do cadastro local.');continue
            if not candidate:
                matches=[c for c in locals if digits(tax) and digits(c.tax_id)==digits(tax)]
                if not matches:matches=[c for c in locals if not c.tax_id and not c.external_code and normalize(c.name)==normalize(name)]
                # Different remote codes remain separate even when the CNPJ is shared.
                unlinked=[c for c in matches if not c.external_code]
                candidate=unlinked[0] if len(unlinked)==1 else None
            if candidate and not candidate.active:
                warnings.append(f'Empresa {code}: cadastro local inativo mantido.');continue
            if not candidate:
                candidate=Company(name=name,tax_id=tax,external_code=code);session.add(candidate);session.flush();created+=1
            else:
                candidate.external_code=code
                if not candidate.tax_id:candidate.tax_id=tax
                linked+=1
            plans=list(session.scalars(select(Plan).where(Plan.company_id==candidate.id)))
            for info in remote.get('plans',[]):
                external=str(info['external_plan']);title=info['plan_name']
                if any(p.external_id==external for p in plans):continue
                same=next((p for p in plans if p.name==title and not p.external_id),None)
                if same:same.external_id=external
                elif any(p.name==title for p in plans):warnings.append(f'Empresa {code}: plano {title} requer revisão de vínculo.')
                else:
                    row=Plan(company_id=candidate.id,name=title,external_id=external);session.add(row);plans.append(row)
            if not plans:session.add(Plan(company_id=candidate.id,name='Plano a confirmar'))
    return dict(created=created,linked=linked,total=created+linked,warnings=warnings)
