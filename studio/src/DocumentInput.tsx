import { useEffect, useRef, useState } from 'react';
import { Search } from 'lucide-react';
import { api } from './api';
import { currency } from './domain';
import './document-input.css';

export default function DocumentInput({ value, onChange, onSearch, onSelect, company, plan, settings, password, selectedNumber }: any) {
  const [focused, setFocused] = useState(false);
  const [notes, setNotes] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [dismissed, setDismissed] = useState(false);
  const generation = useRef(0);
  const selected = selectedNumber != null && String(selectedNumber) === value;
  useEffect(() => {
    const request = ++generation.current;
    setNotes([]); setError(''); setLoading(false);
    if (!focused || dismissed || selected || value.trim().length < 2 || !password) return;
    const timer = window.setTimeout(() => {
      setLoading(true);
      api('fiscal', { company, plan, settings, password, document: value.trim(), document_prefix: true })
        .then(result => { if (request === generation.current) setNotes(result.notes || []); })
        .catch(e => { if (request === generation.current) setError(String(e)); })
        .finally(() => { if (request === generation.current) setLoading(false); });
    }, 350);
    return () => { window.clearTimeout(timer); ++generation.current; };
  }, [value, company, plan, settings, password, focused, dismissed, selected]);
  const open = focused && !dismissed && !selected && value.trim().length >= 2;
  function selectNote(note: any) {
    setDismissed(true);
    onSelect(note);
  }
  return <div className="document-picker">
    <div className="input-action">
      <input value={value} placeholder="Número da nota ou boleto" autoComplete="off"
        onFocus={() => setFocused(true)} onBlur={() => setFocused(false)}
        onChange={e => { setDismissed(false); onChange(e.target.value); }}
        onKeyDown={e => {
          if (e.nativeEvent.isComposing) return;
          if (e.key === 'Enter' && open && !loading && !error) {
            const note = notes.slice(0, 8).find(note => String(note.cancelled).toUpperCase() !== 'S');
            if (note) {
              e.preventDefault();
              e.stopPropagation();
              selectNote(note);
            }
          } else if (e.key === 'Escape') {
            setDismissed(true);
            e.stopPropagation();
          }
        }} />
      <button type="button" aria-label="Pesquisar nota no Fiscal" title="Pesquisar no Fiscal" onClick={onSearch}><Search size={17}/></button>
    </div>
    {open && <div className="document-results" aria-live="polite">
      {loading ? <p>Buscando notas…</p> : error ? <p>Não foi possível consultar. Use a lupa para tentar novamente.</p> : !password ? <p>Conecte o Fiscal para buscar as notas.</p> : notes.length ? notes.slice(0, 8).map(note =>
        <button type="button" key={note.record_key} disabled={String(note.cancelled).toUpperCase() === 'S'}
          onMouseDown={e => e.preventDefault()} onClick={() => selectNote(note)}>
          <span><strong>{note.number}</strong><small>{note.supplier}</small><small>{note.source}</small></span>
          <span>{currency(note.amount_cents || 0)}</span>
        </button>) : <p>Nenhuma nota encontrada para este número.</p>}
    </div>}
  </div>;
}
