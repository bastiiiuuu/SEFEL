import { useEffect, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { Search } from 'lucide-react';
import { globalSearch, type GlobalSearchResult } from '../../services/api';
import { Modal } from './Modal';
import { SearchInput } from './SearchInput';

const labels: Record<GlobalSearchResult['kind'], string> = { resource: 'Recurso', item: 'Partida', apu: 'APU', budget: 'Presupuesto', contact: 'Contacto', project: 'Proyecto' };
const routes: Record<GlobalSearchResult['kind'], string> = { resource: '/resources', item: '/items', apu: '/apu', budget: '/budgets', contact: '/contacts', project: '/projects' };

export function GlobalSearch() {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState('');
  const [term, setTerm] = useState('');
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  useEffect(() => {
    const keydown = (event: KeyboardEvent) => {
      if (!event.repeat && !event.isComposing && (event.ctrlKey || event.metaKey) && !event.altKey && event.key.toLowerCase() === 'k') {
        event.preventDefault(); setOpen(true);
      }
    };
    window.addEventListener('keydown', keydown);
    return () => window.removeEventListener('keydown', keydown);
  }, []);
  useEffect(() => {
    const timer = window.setTimeout(() => setTerm(text.trim()), 250);
    return () => window.clearTimeout(timer);
  }, [text]);
  const query = useQuery({ queryKey: ['global-search', term], queryFn: () => globalSearch(term), enabled: open && term.length >= 2 && term.length <= 100, retry: false, gcTime: 0, staleTime: 0, refetchInterval: false });
  const close = () => {
    setOpen(false); setText(''); setTerm('');
    void queryClient.cancelQueries({ queryKey: ['global-search'] }).then(() => queryClient.removeQueries({ queryKey: ['global-search'] }));
  };
  function choose(row: GlobalSearchResult) {
    close();
    void navigate(routes[row.kind], { state: { search: row.code, contactKind: row.contact_kind } });
  }
  return <>
    <button type="button" onClick={() => setOpen(true)} aria-label="Buscar en SEFEL" title="Buscar en SEFEL (Ctrl+K)"><Search size={18} /></button>
    <Modal isOpen={open} onClose={close} title="Buscar en SEFEL" description="Busca por nombre o código en la información autorizada." size="lg">
      <SearchInput aria-label="Buscar por nombre o código" value={text} onChange={event => setText(event.target.value)} onClear={() => setText('')} maxLength={100} />
      {text.trim().length < 2 && <p className="mt-4 text-sm">Escribe al menos dos caracteres.</p>}
      {text.trim() === term && term.length >= 2 && query.isFetching && <p className="mt-4" role="status">Buscando…</p>}
      {text.trim() === term && term.length >= 2 && query.isError && <p className="mt-4" role="alert">No se pudo completar la búsqueda.</p>}
      {text.trim() === term && term.length >= 2 && query.isSuccess && !query.isFetching && <ul className="mt-4 space-y-2" aria-label="Resultados de búsqueda">
        {query.data.map(row => <li key={`${row.kind}-${row.id}`}><button type="button" onClick={() => choose(row)} className="w-full rounded-lg border border-[var(--cx-line)] p-3 text-left hover:bg-white/5"><span className="text-sm">{labels[row.kind]} · {row.code}</span><strong className="block break-words">{row.name}</strong></button></li>)}
        {query.data.length === 0 && <li>No se encontraron resultados autorizados.</li>}
      </ul>}
    </Modal>
  </>;
}
