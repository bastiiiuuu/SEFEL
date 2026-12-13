import { useQueryClient } from '@tanstack/react-query';
import { useRef, useState } from 'react';
import { Modal } from '../components/ui/Modal';
import { useAuth } from '../hooks/useAuth';
import * as api from '../services/api';
import { uncertainFinancialResult } from '../services/financialUncertainty';
import type { BudgetSummary } from '../types/api';

type Props = { sourceId: number; sourceCode: string; onCreated: (id: number) => void; mode?: 'duplicate' | 'revision' };

export function DuplicateBudgetDialog({ sourceId, sourceCode, onCreated, mode = 'duplicate' }: Props) {
  const isRevision = mode === 'revision';
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const markerKey = user ? `sefel_${isRevision ? 'revision' : 'duplicate'}_pending_${encodeURIComponent(api.getApiBaseUrl())}_${encodeURIComponent(user.name.toLowerCase())}_${sourceId}` : null;
  const [open, setOpen] = useState(false);
  const [date, setDate] = useState('');
  const [revision, setRevision] = useState<number | null>(null);
  const [baseline, setBaseline] = useState<number[]>([]);
  const [pending, setPending] = useState(false);
  const [uncertain, setUncertain] = useState(false);
  const [candidates, setCandidates] = useState<BudgetSummary[] | null>(null);
  const [error, setError] = useState('');
  const inFlight = useRef(false);

  const prepare = async () => {
    setOpen(true);
    if (uncertain) return;
    try {
      if (!markerKey) throw new Error();
      const saved = localStorage.getItem(markerKey);
      if (saved !== null) {
        const ids: unknown = JSON.parse(saved);
        if (!Array.isArray(ids) || !ids.every((id) => Number.isSafeInteger(id) && id > 0)) throw new Error();
        setBaseline(ids);
        setUncertain(true);
        setError('No se pudo confirmar el resultado anterior. Revise la lista antes de volver a intentar.');
        return;
      }
    } catch {
      setUncertain(true);
      setError('No se pudo recuperar el estado de la operación. Revise los presupuestos antes de continuar.');
      return;
    }
    setDate('');
    setError('');
    setRevision(null);
    setPending(true);
    try {
      const rows = await api.getBudgetSummaries();
      const current = await api.getRevision();
      if (!Number.isSafeInteger(current) || current < 0)
        throw new Error('Revisión global no disponible.');
      setBaseline(rows.map((row) => row.id));
      setRevision(current);
    } catch {
      setError('No se pudo preparar la operación. Cierre y vuelva a abrir el diálogo.');
    } finally {
      setPending(false);
    }
  };

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (inFlight.current || pending || uncertain || revision === null || !date) return;
    inFlight.current = true;
    setPending(true);
    setError('');
    try {
      if (!markerKey || localStorage.getItem(markerKey) !== null) throw new Error();
      const saved = JSON.stringify(baseline);
      localStorage.setItem(markerKey, saved);
      if (localStorage.getItem(markerKey) !== saved) throw new Error();
    } catch {
      setError(isRevision ? 'No se pudo proteger la operación. No se envió la revisión.' : 'No se pudo proteger la operación. No se envió la duplicación.');
      setPending(false);
      inFlight.current = false;
      return;
    }
    try {
      const id = await (isRevision ? api.createBudgetRevision(sourceId, date, revision) : api.duplicateBudget(sourceId, date, revision));
      await queryClient.invalidateQueries({ queryKey: ['budgets'] });
      localStorage.removeItem(markerKey);
      if (localStorage.getItem(markerKey) !== null) throw new Error();
      setOpen(false);
      onCreated(id);
    } catch (err) {
      if (
        err instanceof api.APIError &&
        !uncertainFinancialResult(err)
      ) {
        try {
          localStorage.removeItem(markerKey);
          if (localStorage.getItem(markerKey) !== null) throw new Error();
        } catch {
          setUncertain(true);
          setError('No se pudo registrar el resultado. Revise la lista antes de volver a intentar.');
          return;
        }
        setError(
          err.status === 404
            ? `${isRevision ? 'El servidor no ofrece la revisión' : 'El servidor no ofrece la duplicación'} de presupuestos. Contacte al administrador para actualizarlo.`
            : err.status === 409
            ? 'El catálogo o los presupuestos cambiaron. Cierre y vuelva a abrir el diálogo para revisar los datos.'
            : err.message
        );
        if (err.status === 404 || err.status === 409) setRevision(null);
      } else {
        setUncertain(true);
        setCandidates(null);
        setError(
          'No se pudo confirmar el resultado. El borrador podría haberse creado: revise la lista antes de volver a intentar.'
        );
      }
    } finally {
      inFlight.current = false;
      setPending(false);
    }
  };

  const reconcile = async () => {
    setPending(true);
    try {
      const rows = await api.getBudgetSummaries();
      setCandidates(rows.filter((row) => !baseline.includes(row.id)));
      await queryClient.invalidateQueries({ queryKey: ['budgets'] });
    } catch {
      setError('No se pudo consultar la lista. No vuelva a enviar hasta comprobarla.');
    } finally {
      setPending(false);
    }
  };

  return (
    <>
      <button
        type="button"
        onClick={() => void prepare()}
        className="rounded-lg border border-white/20 px-3 py-1.5 text-xs font-semibold text-white hover:bg-white/10"
      >
        {isRevision ? 'Crear revisión' : 'Duplicar presupuesto'}
      </button>
      <Modal
        isOpen={open}
        onClose={() => {
          if (!pending && !uncertain) setOpen(false);
        }}
        title={isRevision ? 'Crear revisión' : 'Duplicar presupuesto'}
        closeOnEscape={!pending && !uncertain}
        closeOnOverlayClick={!pending && !uncertain}
        showCloseButton={!pending && !uncertain}
      >
        <form onSubmit={(event) => void submit(event)} className="space-y-4 text-sm">
          <p>
            Se creará un borrador de {sourceCode} {isRevision ? 'con los precios y composiciones del documento emitido' : 'con precios vigentes'}. El documento original no cambia.
          </p>
          <label className="block" htmlFor="duplicate-date">
            Fecha del nuevo presupuesto
          </label>
          <input
            id="duplicate-date"
            type="date"
            required
            value={date}
            onChange={(event) => setDate(event.target.value)}
            disabled={pending || uncertain}
            className="rounded border border-[var(--cx-line)] bg-[var(--cx-panel)] p-2"
          />
          {error && <p role="alert">{error}</p>}
          {uncertain && (
            <div className="space-y-2">
              <button
                type="button"
                disabled={pending}
                onClick={() => void reconcile()}
                className="rounded-lg border border-[var(--cx-line)] px-3 py-2 font-semibold hover:bg-[var(--cx-glow)] disabled:opacity-50"
              >
                Consultar presupuestos nuevos
              </button>
              {candidates && (
                <>
                  <p>
                    Registros posteriores a la consulta inicial; compruebe cuáles corresponden a su
                    operación:
                  </p>
                  <ul className="max-h-32 list-inside list-disc overflow-y-auto rounded-lg border border-[var(--cx-line)] p-3">
                    {candidates.map((row) => (
                      <li key={row.id}>
                        {row.code} · {row.project} · {row.date}
                      </li>
                    ))}
                  </ul>
                  {candidates.length === 0 && (
                    <p>No aparecen presupuestos nuevos en la consulta.</p>
                  )}
                  <button
                    type="button"
                    className="rounded-lg border border-[var(--cx-line)] px-3 py-2 font-semibold hover:bg-[var(--cx-glow)]"
                    onClick={() => {
                      try {
                        if (!markerKey) throw new Error();
                        localStorage.removeItem(markerKey);
                        if (localStorage.getItem(markerKey) !== null) throw new Error();
                        setUncertain(false);
                        setOpen(false);
                      } catch {
                        setError('No se pudo registrar la revisión. No vuelva a intentar todavía.');
                      }
                    }}
                  >
                    Ya revisé la lista
                  </button>
                </>
              )}
            </div>
          )}
          <button
            type="submit"
            disabled={pending || uncertain || revision === null || !date}
            className="rounded bg-red-700 px-3 py-2 font-semibold text-white disabled:opacity-50"
          >
            {pending ? 'Consultando…' : isRevision ? 'Crear revisión' : 'Crear copia'}
          </button>
        </form>
      </Modal>
    </>
  );
}
