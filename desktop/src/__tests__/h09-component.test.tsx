import React, { useState } from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import {
  BudgetConcurrencyManager,
  type BudgetEditingSnapshot,
  type ServerBudgetDetailResult,
  type ServerBudgetLinesResult,
} from '../services/budgetConcurrency';
import type { Budget, BudgetLine } from '../types/api';
import { Decimal } from 'decimal.js';

interface BudgetFormH09Props {
  initialBudget: Budget;
  initialLines: BudgetLine[];
  initialRevision: string;
  onSave: (payload: { bid: number; project: string; revision: string }) => Promise<void>;
}

const BudgetFormH09TestComponent: React.FC<BudgetFormH09Props> = ({
  initialBudget,
  initialLines,
  initialRevision,
  onSave,
}) => {
  const [manager] = useState(() => {
    const mgr = new BudgetConcurrencyManager();
    const detail: ServerBudgetDetailResult = {
      budget: initialBudget,
      revision: initialRevision,
    };
    const lines: ServerBudgetLinesResult = {
      budgetId: initialBudget.id,
      lines: initialLines,
      revision: initialRevision,
    };
    mgr.openSession(initialBudget.id, detail, lines, 1);
    mgr.startEditSession(initialBudget.id, initialBudget, initialLines, initialRevision);
    return mgr;
  });
  const [snapshot, setSnapshot] = useState<BudgetEditingSnapshot | null>(() => manager.getSnapshot());
  const [formData, setFormData] = useState({ project: initialBudget.project });
  const [saveError, setSaveError] = useState<string>('');

  const handleProjectChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const nextVal = e.target.value;
    setFormData({ project: nextVal });
    manager.applyLocalChanges({ project: nextVal });
    setSnapshot(manager.getSnapshot());
  };

  const handleSimulateBackgroundDesync = (newServerRev: string) => {
    manager.updateServerSnapshot(
      initialBudget.id,
      { budget: { ...initialBudget, project: 'Modificado en Servidor' }, revision: newServerRev },
      { budgetId: initialBudget.id, lines: initialLines, revision: newServerRev },
      2
    );
    setSnapshot(manager.getSnapshot());
  };

  const handleReconcile = () => {
    const newRev = 'rev-fresh-after-reconcile';
    const reconciled = manager.reconcileWithServer(
      { budget: { ...initialBudget, project: 'Servidor Actualizado' }, revision: newRev },
      { budgetId: initialBudget.id, lines: initialLines, revision: newRev },
      3
    );
    setSnapshot(reconciled);
    setFormData({ project: 'Servidor Actualizado' });
    setSaveError('');
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaveError('');
    const writeCheck = manager.validateWrite();
    if (!writeCheck.canWrite || !snapshot?.originalRevision) {
      setSaveError(writeCheck.reason || 'Escritura bloqueada por concurrencia');
      return;
    }

    try {
      manager.markWritePending(true);
      setSnapshot(manager.getSnapshot());
      await onSave({
        bid: initialBudget.id,
        project: formData.project,
        revision: snapshot.originalRevision,
      });
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Error 409';
      manager.handleConflict409('rev-409-server', msg);
      setSnapshot(manager.getSnapshot());
      setSaveError(msg);
    } finally {
      manager.markWritePending(false);
      setSnapshot(manager.getSnapshot());
    }
  };

  const isWriteBlocked =
    !snapshot ||
    (snapshot.status !== 'ready' && snapshot.status !== 'editing') ||
    !snapshot.originalRevision ||
    snapshot.conflictState.hasConflict ||
    !!snapshot.pendingWrite;

  return (
    <div>
      <h2 data-testid="status-display">{snapshot?.status}</h2>
      <p data-testid="revision-display">{snapshot?.originalRevision}</p>
      {snapshot?.conflictState.hasConflict && (
        <div data-testid="conflict-alert">{snapshot.conflictState.message}</div>
      )}
      {saveError && <div data-testid="error-alert">{saveError}</div>}

      <form
        onSubmit={(e) => {
          void handleSubmit(e);
        }}
      >
        <input
          data-testid="project-input"
          value={formData.project}
          onChange={handleProjectChange}
        />
        <button
          type="submit"
          data-testid="save-btn"
          disabled={isWriteBlocked}
        >
          {snapshot?.pendingWrite ? 'Guardando...' : 'Guardar Presupuesto'}
        </button>
      </form>

      <button
        data-testid="simulate-bg-btn"
        onClick={() => handleSimulateBackgroundDesync('rev-modified-concurrently')}
      >
        Simular Desincronización de Fondo
      </button>

      <button
        data-testid="reconcile-btn"
        onClick={handleReconcile}
      >
        Recargar y Reconciliar
      </button>
    </div>
  );
};

describe('H09 Integración de Componentes React — Concurrencia de Presupuestos', () => {
  const mockBudget: Budget = {
    id: 42,
    code: 'PRE-2026-042',
    date: '2026-11-28',
    project: 'Hospital Regional',
    client: 'Servicio de Salud',
    client_id: 5,
    status: 'En elaboración',
    issued_at: null,
    client_snapshot: {},
  };

  const mockLines: BudgetLine[] = [
    {
      id: 1,
      budget_id: 42,
      item_id: 200,
      code: 'EST-001',
      name: 'Estructura Metálica',
      unit: 'kg',
      quantity: new Decimal('100.0000'),
      unit_price: new Decimal('2500.00'),
      breakdown: '{}',
      subtotal: new Decimal('250000.00'),
    },
  ];

  it('1. Renderiza formulario con revisión inicial válida y envía la revisión correcta en la mutación', () => {
    const saveMock = vi.fn().mockResolvedValue(undefined);

    render(
      <BudgetFormH09TestComponent
        initialBudget={mockBudget}
        initialLines={mockLines}
        initialRevision="rev-initial-42"
        onSave={saveMock}
      />
    );

    expect(screen.getByTestId('status-display')).toHaveTextContent('editing');
    expect(screen.getByTestId('revision-display')).toHaveTextContent('rev-initial-42');

    const saveBtn = screen.getByTestId('save-btn');
    expect(saveBtn).not.toBeDisabled();

    // Modificar campo de formulario
    const input = screen.getByTestId('project-input');
    fireEvent.change(input, { target: { value: 'Hospital Regional Torre B' } });

    // Guardar
    fireEvent.click(saveBtn);

    expect(saveMock).toHaveBeenCalledTimes(1);
    expect(saveMock).toHaveBeenCalledWith({
      bid: 42,
      project: 'Hospital Regional Torre B',
      revision: 'rev-initial-42',
    });
  });

  it('2. Bloquea el botón de guardar y muestra alerta si llega una actualización de fondo concurrente', () => {
    const saveMock = vi.fn().mockResolvedValue(undefined);

    render(
      <BudgetFormH09TestComponent
        initialBudget={mockBudget}
        initialLines={mockLines}
        initialRevision="rev-initial-42"
        onSave={saveMock}
      />
    );

    // Simular que el servidor recibe una escritura concurrente de otro usuario
    fireEvent.click(screen.getByTestId('simulate-bg-btn'));

    expect(screen.getByTestId('status-display')).toHaveTextContent('conflict_409');
    expect(screen.getByTestId('conflict-alert')).toBeInTheDocument();
    expect(screen.getByTestId('conflict-alert')).toHaveTextContent(/modificado en el servidor/i);

    // El botón debe quedar bloqueado para proteger la integridad de datos
    const saveBtn = screen.getByTestId('save-btn');
    expect(saveBtn).toBeDisabled();
    expect(saveMock).not.toHaveBeenCalled();
  });

  it('3. Maneja error 409 del servidor, muestra el mensaje y bloquea reintentos ciegos', async () => {
    const saveMock = vi.fn().mockRejectedValue(new Error('Conflicto 409: Versión obsoleta'));

    render(
      <BudgetFormH09TestComponent
        initialBudget={mockBudget}
        initialLines={mockLines}
        initialRevision="rev-stale-99"
        onSave={saveMock}
      />
    );

    const saveBtn = screen.getByTestId('save-btn');
    fireEvent.click(saveBtn);

    expect(saveMock).toHaveBeenCalledTimes(1);

    // Tras el 409 devuelto por la API
    expect(await screen.findByTestId('error-alert')).toHaveTextContent('Conflicto 409: Versión obsoleta');
    expect(screen.getByTestId('status-display')).toHaveTextContent('conflict_409');
    expect(screen.getByTestId('save-btn')).toBeDisabled();
  });

  it('4. Permite reconciliar con el servidor, desbloquea la edición y adopta la nueva revisión fresca', () => {
    const saveMock = vi.fn().mockResolvedValue(undefined);

    render(
      <BudgetFormH09TestComponent
        initialBudget={mockBudget}
        initialLines={mockLines}
        initialRevision="rev-initial-42"
        onSave={saveMock}
      />
    );

    // Desincronizar
    fireEvent.click(screen.getByTestId('simulate-bg-btn'));
    expect(screen.getByTestId('save-btn')).toBeDisabled();

    // Reconciliar explícitamente
    fireEvent.click(screen.getByTestId('reconcile-btn'));

    expect(screen.getByTestId('status-display')).toHaveTextContent('ready');
    expect(screen.getByTestId('revision-display')).toHaveTextContent('rev-fresh-after-reconcile');
    expect(screen.getByTestId('project-input')).toHaveValue('Servidor Actualizado');
    expect(screen.queryByTestId('conflict-alert')).not.toBeInTheDocument();
    expect(screen.getByTestId('save-btn')).not.toBeDisabled();
  });
});
