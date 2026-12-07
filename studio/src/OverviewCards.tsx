import { ArrowDownLeft, Files, ShieldCheck } from 'lucide-react';
import { currency, type Entry } from './domain';

export default function OverviewCards({ entries }: { entries: Entry[] }) {
  const paid = entries.reduce((sum, entry) => sum + (entry.amount_cents || 0), 0);
  const reviewed = entries.filter(entry => entry.reviewed).length;
  const pending = entries.length - reviewed;
  return (
    <section className="overview-grid" aria-label="Resumo dos lançamentos filtrados">
      <article className="overview-card overview-card-paper">
        <div className="overview-top"><span>Valor dos pagamentos</span><span className="overview-icon"><ArrowDownLeft size={18} aria-hidden="true" /></span></div>
        <strong className="overview-value">{currency(paid)}</strong>
        <span className="overview-caption">Total no filtro selecionado</span>
      </article>
      <article className="overview-card">
        <div className="overview-top"><span>Pagamentos</span><span className="overview-icon"><Files size={18} aria-hidden="true" /></span></div>
        <strong className="overview-value">{entries.length.toLocaleString('pt-BR')}<span className="overview-unit">registros</span></strong>
        <span className="overview-caption">Organizados por data e documento</span>
      </article>
      <article className="overview-card">
        <div className="overview-top"><span>Conferência</span><span className="overview-icon"><ShieldCheck size={18} aria-hidden="true" /></span></div>
        <strong className="overview-value">{pending.toLocaleString('pt-BR')}<span className="overview-unit">a revisar</span></strong>
        <div className="overview-review"><span className="overview-caption">{reviewed} de {entries.length} conferidos</span><span className="overview-track" aria-hidden="true"><span style={{ width: `${entries.length ? reviewed / entries.length * 100 : 0}%` }} /></span></div>
      </article>
    </section>
  );
}
