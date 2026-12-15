import { useRef, useState } from 'react';
import type { FormEvent } from 'react';
import type { Contact } from '../types/api';

/** Recoge los datos iniciales; la persistencia y sus permisos corresponden al servidor. */
export function NewProjectForm({ clients, onCreate, onCancel }: {
  clients: Contact[];
  onCreate: (name: string, clientId: number | null) => Promise<void>;
  onCancel: () => void;
}) {
  const [name, setName] = useState('');
  const [clientId, setClientId] = useState('');
  const [pending, setPending] = useState(false);
  const submitting = useRef(false);
  const [error, setError] = useState('');
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (submitting.current) return;
    const value = name.trim();
    if (!value) { setError('Ingresa el nombre del proyecto.'); return; }
    submitting.current = true; setError(''); setPending(true);
    try { await onCreate(value, clientId ? Number(clientId) : null); }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'No se pudo crear el proyecto.'); }
    finally { submitting.current = false; setPending(false); }
  };
  return <form onSubmit={(event) => void submit(event)} className="space-y-4 text-[var(--cx-ink)]">
    <p className="text-sm text-[var(--cx-muted)]">El proyecto se creará sin presupuesto. Los costos estarán disponibles cuando se asocie un presupuesto base.</p>
    <label className="block" htmlFor="new-project-name">Nombre del proyecto</label>
    <input id="new-project-name" value={name} maxLength={180} required onChange={(event) => setName(event.target.value)} className="w-full rounded border border-[var(--cx-line)] bg-[var(--cx-panel)] p-2" />
    <label className="block" htmlFor="new-project-client">Cliente (opcional)</label>
    <select id="new-project-client" value={clientId} onChange={(event) => setClientId(event.target.value)} className="w-full rounded border border-[var(--cx-line)] bg-[var(--cx-panel)] p-2">
      <option value="">Sin cliente</option>{clients.filter((client) => client.active).map((client) => <option key={client.id} value={client.id}>{client.name}</option>)}
    </select>
    {error && <p role="alert">{error}</p>}
    <div className="flex gap-2"><button type="submit" disabled={pending} className="rounded bg-red-700 px-4 py-2 text-white disabled:opacity-50">Crear proyecto</button><button type="button" disabled={pending} onClick={onCancel} className="rounded border border-[var(--cx-line)] px-4 py-2">Cancelar</button></div>
  </form>;
}
