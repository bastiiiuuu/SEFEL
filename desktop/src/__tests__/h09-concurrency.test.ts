import { describe, it, expect, beforeEach } from 'vitest';
import {
  BudgetConcurrencyManager,
  type ServerBudgetDetailResult,
  type ServerBudgetLinesResult,
} from '../services/budgetConcurrency';
import { formatMoney, formatResourcePrice, formatUnitCost, formatCubication } from '../utils/money';
import { Decimal } from 'decimal.js';
import type { Budget, BudgetLine } from '../types/api';

describe('H09 Concurrencia de Presupuestos — Gestión Real de Instantáneas (BudgetConcurrencyManager)', () => {
  let manager: BudgetConcurrencyManager;

  const mockBudget: Budget = {
    id: 10,
    code: 'PRE-2026-001',
    date: '2026-11-28',
    project: 'Edificio Central',
    client: 'Constructora Alfa',
    client_id: 1,
    status: 'En elaboración',
    issued_at: null,
    client_snapshot: {},
  };

  const mockLines: BudgetLine[] = [
    {
      id: 1,
      budget_id: 10,
      item_id: 101,
      code: 'OBR-001',
      name: 'Excavación de cimientos',
      unit: 'm3',
      quantity: new Decimal('25.5000'),
      unit_price: new Decimal('12500.00'),
      breakdown: '{}',
      subtotal: new Decimal('318750.00'),
    },
  ];

  beforeEach(() => {
    manager = new BudgetConcurrencyManager();
  });

  it('1. Bloquea escrituras si falta la revisión requerida (X-SEFEL-Budget-Revision es nula o vacía)', () => {
    const headerResult: ServerBudgetDetailResult = {
      budget: mockBudget,
      revision: null, // Sin revisión de servidor
    };
    const linesResult: ServerBudgetLinesResult = {
      budgetId: 10,
      lines: mockLines,
      revision: '',
    };

    const snap = manager.openSession(10, headerResult, linesResult);
    expect(snap?.status).toBe('missing_revision');
    expect(snap?.conflictState.hasConflict).toBe(true);

    const validation = manager.validateWrite();
    expect(validation.canWrite).toBe(false);
    expect(validation.reason).toContain('X-SEFEL-Budget-Revision');
  });

  it('2. Detecta desincronización y bloquea escrituras si las revisiones de cabecera y partidas difieren', () => {
    const headerResult: ServerBudgetDetailResult = {
      budget: mockBudget,
      revision: 'rev-header-100',
    };
    const linesResult: ServerBudgetLinesResult = {
      budgetId: 10,
      lines: mockLines,
      revision: 'rev-lines-200',
    };

    const snap = manager.openSession(10, headerResult, linesResult);
    expect(snap?.status).toBe('desynced');
    expect(snap?.conflictState.hasConflict).toBe(true);
    expect(snap?.conflictState.message).toContain('Desincronización de revisiones');

    const validation = manager.validateWrite();
    expect(validation.canWrite).toBe(false);
    expect(validation.reason).toContain('desincronizadas');
  });

  it('3. Limpia la fotografía y el estado residual al cambiar de presupuesto o cerrar la sesión', () => {
    const headerResult: ServerBudgetDetailResult = {
      budget: mockBudget,
      revision: 'rev-100',
    };
    const linesResult: ServerBudgetLinesResult = {
      budgetId: 10,
      lines: mockLines,
      revision: 'rev-100',
    };

    manager.openSession(10, headerResult, linesResult);
    expect(manager.getSnapshot()).not.toBeNull();
    expect(manager.validateWrite().canWrite).toBe(true);

    // Cierre o cambio
    manager.closeSession();
    expect(manager.getSnapshot()).toBeNull();
    expect(manager.validateWrite().canWrite).toBe(false);
  });

  it('4. Preserva cambios locales si ocurre una recarga de fondo durante la edición activa', () => {
    const headerResult: ServerBudgetDetailResult = {
      budget: mockBudget,
      revision: 'rev-100',
    };
    const linesResult: ServerBudgetLinesResult = {
      budgetId: 10,
      lines: mockLines,
      revision: 'rev-100',
    };

    manager.openSession(10, headerResult, linesResult);
    manager.setLocalChanges({ project: 'Proyecto Modificado por Usuario A' });

    // Llega actualización del servidor con la misma revisión
    manager.openSession(10, headerResult, linesResult);

    const snap = manager.getSnapshot();
    expect(snap?.localChanges?.project).toBe('Proyecto Modificado por Usuario A');
    expect(snap?.originalRevision).toBe('rev-100');
  });

  it('5. Descarta respuestas que llegan fuera de orden (out-of-order) sin sobreescribir la sesión más reciente', () => {
    const initialHeader: ServerBudgetDetailResult = {
      budget: mockBudget,
      revision: 'rev-101',
    };
    const initialLines: ServerBudgetLinesResult = {
      budgetId: 10,
      lines: mockLines,
      revision: 'rev-101',
    };

    // Secuencia 2 llega primero
    manager.openSession(10, initialHeader, initialLines, 2);
    expect(manager.getSnapshot()?.originalRevision).toBe('rev-101');

    // Secuencia 1 llega tardíamente con revisión anterior
    const staleHeader: ServerBudgetDetailResult = {
      budget: mockBudget,
      revision: 'rev-100',
    };
    const staleLines: ServerBudgetLinesResult = {
      budgetId: 10,
      lines: mockLines,
      revision: 'rev-100',
    };
    manager.openSession(10, staleHeader, staleLines, 1);

    // Debe conservar rev-101 de la secuencia 2
    expect(manager.getSnapshot()?.originalRevision).toBe('rev-101');
  });

  it('6. Ante conflicto 409, retiene los cambios locales y bloquea escrituras hasta recarga explícita', () => {
    const headerResult: ServerBudgetDetailResult = {
      budget: mockBudget,
      revision: 'rev-100',
    };
    const linesResult: ServerBudgetLinesResult = {
      budgetId: 10,
      lines: mockLines,
      revision: 'rev-100',
    };

    manager.openSession(10, headerResult, linesResult);
    manager.setLocalChanges({ project: 'Proyecto Editado Localmente' });

    // Se produce conflicto 409
    manager.handleConflict409('rev-server-changed', 'El presupuesto fue modificado concurrentemente.');

    const snap = manager.getSnapshot();
    expect(snap?.status).toBe('conflict_409');
    expect(snap?.conflictState.hasConflict).toBe(true);
    // Cambios locales se mantienen intactos para que el usuario no pierda su trabajo
    expect(snap?.localChanges?.project).toBe('Proyecto Editado Localmente');

    // Escritura bloqueada
    const validation = manager.validateWrite();
    expect(validation.canWrite).toBe(false);
    expect(validation.reason).toContain('conflicto 409');
  });

  it('7. Reconciliación explícita con el servidor limpia el estado de conflicto y adopta datos frescos', () => {
    const headerResult: ServerBudgetDetailResult = {
      budget: mockBudget,
      revision: 'rev-100',
    };
    const linesResult: ServerBudgetLinesResult = {
      budgetId: 10,
      lines: mockLines,
      revision: 'rev-100',
    };

    manager.openSession(10, headerResult, linesResult);
    manager.handleConflict409('rev-101');
    expect(manager.validateWrite().canWrite).toBe(false);

    // Usuario pulsa "Recargar" explícitamente
    const freshHeader: ServerBudgetDetailResult = {
      budget: { ...mockBudget, project: 'Proyecto Actualizado por Servidor' },
      revision: 'rev-101',
    };
    const freshLines: ServerBudgetLinesResult = {
      budgetId: 10,
      lines: mockLines,
      revision: 'rev-101',
    };

    const reconciled = manager.reconcileWithServer(freshHeader, freshLines);
    expect(reconciled?.status).toBe('ready');
    expect(reconciled?.conflictState.hasConflict).toBe(false);
    expect(reconciled?.originalRevision).toBe('rev-101');
    expect(reconciled?.localChanges).toBeNull();
    expect(manager.validateWrite().canWrite).toBe(true);
  });

  it('8. Detecta condición de carrera en la confirmación de emisión si la revisión cambió en el intertanto', () => {
    const headerResult: ServerBudgetDetailResult = {
      budget: mockBudget,
      revision: 'rev-initial-at-dialog-open',
    };
    const linesResult: ServerBudgetLinesResult = {
      budgetId: 10,
      lines: mockLines,
      revision: 'rev-initial-at-dialog-open',
    };

    manager.openSession(10, headerResult, linesResult);
    const capturedRevisionAtOpen = 'rev-initial-at-dialog-open';

    // Antes de que el usuario haga clic en "Confirmar", llega una modificación concurrente
    const modifiedHeader: ServerBudgetDetailResult = {
      budget: mockBudget,
      revision: 'rev-modified-by-another-session',
    };
    const modifiedLines: ServerBudgetLinesResult = {
      budgetId: 10,
      lines: mockLines,
      revision: 'rev-modified-by-another-session',
    };
    manager.openSession(10, modifiedHeader, modifiedLines);

    // La validación de emisión debe abortar por cambio de revisión
    const emissionValidation = manager.validateEmission(capturedRevisionAtOpen);
    expect(emissionValidation.canWrite).toBe(false);
    expect(emissionValidation.reason).toContain('cambió concurrentemente');
  });

  it('9. Soporta escrituras consecutivas adoptando la nueva instantánea generada por cada mutación', () => {
    // 1. Carga inicial
    manager.openSession(
      10,
      { budget: mockBudget, revision: 'rev-1' },
      { budgetId: 10, lines: mockLines, revision: 'rev-1' }
    );
    expect(manager.validateWrite().canWrite).toBe(true);

    // 2. Primera escritura (guardado exitoso avanza a rev-2)
    manager.openSession(
      10,
      { budget: mockBudget, revision: 'rev-2' },
      { budgetId: 10, lines: mockLines, revision: 'rev-2' }
    );
    expect(manager.getSnapshot()?.originalRevision).toBe('rev-2');
    expect(manager.validateWrite().canWrite).toBe(true);

    // 3. Segunda escritura consecutiva (agregar partida exitosa avanza a rev-3)
    manager.openSession(
      10,
      { budget: mockBudget, revision: 'rev-3' },
      { budgetId: 10, lines: mockLines, revision: 'rev-3' }
    );
    expect(manager.getSnapshot()?.originalRevision).toBe('rev-3');
    expect(manager.validateWrite().canWrite).toBe(true);
  });

  it('10. Una actualización de fondo NO reemplaza originalRevision si hay una sesión de edición activa y detecta conflicto 409', () => {
    // Sesión abierta inicialmente con rev-100
    manager.openSession(
      10,
      { budget: mockBudget, revision: 'rev-100' },
      { budgetId: 10, lines: mockLines, revision: 'rev-100' }
    );
    // Usuario inicia edición formal
    manager.startEditSession(10);
    manager.applyLocalChanges({ project: 'Proyecto Editado por Usuario Local' });

    // Llega actualización de fondo del servidor con rev-101 (otro usuario guardó en el servidor)
    const backgroundHeader: ServerBudgetDetailResult = {
      budget: { ...mockBudget, project: 'Proyecto Guardado por Otro Usuario' },
      revision: 'rev-101',
    };
    const backgroundLines: ServerBudgetLinesResult = {
      budgetId: 10,
      lines: mockLines,
      revision: 'rev-101',
    };
    manager.updateServerSnapshot(10, backgroundHeader, backgroundLines, 10);

    const snap = manager.getSnapshot();
    // CRÍTICO: La revisión original de la edición NO debe ser pisada silenciosamente
    expect(snap?.originalRevision).toBe('rev-100');
    expect(snap?.status).toBe('conflict_409');
    expect(snap?.conflictState.hasConflict).toBe(true);
    expect(snap?.conflictState.serverRevision).toBe('rev-101');
    expect(snap?.localChanges?.project).toBe('Proyecto Editado por Usuario Local');

    // La escritura debe quedar bloqueada
    const writeCheck = manager.validateWrite();
    expect(writeCheck.canWrite).toBe(false);
    expect(writeCheck.reason).toContain('conflicto 409');
  });

  it('11. discardEditing limpia cambios locales y la sesión de edición, restaurando el estado limpio del servidor', () => {
    manager.openSession(
      10,
      { budget: mockBudget, revision: 'rev-100' },
      { budgetId: 10, lines: mockLines, revision: 'rev-100' }
    );
    manager.startEditSession(10);
    manager.applyLocalChanges({ project: 'Borrador Temporal No Deseado' });

    expect(manager.getSnapshot()?.localChanges).not.toBeNull();
    expect(manager.getSnapshot()?.status).toBe('editing');

    // Usuario cancela o descarta
    manager.discardEditing();

    const snap = manager.getSnapshot();
    expect(snap?.localChanges).toBeNull();
    expect(snap?.status).toBe('ready');
    expect(snap?.conflictState.hasConflict).toBe(false);
    expect(manager.validateWrite().canWrite).toBe(true);
  });

  it('12. markWritePending bloquea escrituras concurrentes o dobles clics en tránsito', () => {
    manager.openSession(
      10,
      { budget: mockBudget, revision: 'rev-100' },
      { budgetId: 10, lines: mockLines, revision: 'rev-100' }
    );

    expect(manager.validateWrite().canWrite).toBe(true);

    // Se inicia mutación en vuelo
    manager.markWritePending(true);
    expect(manager.getSnapshot()?.status).toBe('write_pending');
    expect(manager.getSnapshot()?.pendingWrite).toBe(true);

    const writeCheck = manager.validateWrite();
    expect(writeCheck.canWrite).toBe(false);
    expect(writeCheck.reason).toContain('operación de guardado en curso');

    // Mutación finaliza
    manager.markWritePending(false);
    expect(manager.getSnapshot()?.pendingWrite).toBe(false);
    expect(manager.validateWrite().canWrite).toBe(true);
  });

  it('mantiene el bloqueo de recarga fallida ante una actualización de fondo', () => {
    const header = { budget: mockBudget, revision: 'rev-1' };
    const lines = { budgetId: 10, lines: mockLines, revision: 'rev-1' };
    manager.openSession(10, header, lines);
    manager.handlePostWriteReloadFailure('Recarga fallida');
    manager.updateServerSnapshot(10, header, { ...lines, revision: 'rev-otra' }, 1);
    expect(manager.validateWrite().canWrite).toBe(false);
    manager.updateServerSnapshot(10, header, lines, 2);
    expect(manager.getSnapshot()?.status).toBe('reload_failed');
    expect(manager.validateWrite().canWrite).toBe(false);
    manager.reconcileWithServer(header, lines, 3);
    expect(manager.getSnapshot()?.status).toBe('ready');
    expect(manager.validateWrite().canWrite).toBe(true);
  });

  it('13. startEditSession no inicia sobre estado corrupto o desincronizado', () => {
    manager.openSession(
      10,
      { budget: mockBudget, revision: 'rev-head' },
      { budgetId: 10, lines: mockLines, revision: 'rev-lines-diff' }
    );
    expect(manager.getSnapshot()?.status).toBe('desynced');

    // Intentar iniciar edición sobre datos desincronizados
    manager.startEditSession(10);
    expect(manager.getSnapshot()?.status).toBe('desynced');
    expect(manager.validateWrite().canWrite).toBe(false);
  });
});

describe('D-01 Precisión Monetaria y Decimales Extendidos', () => {
  it('formatea precio de recurso adaptativamente de 2 a 4 decimales', () => {
    expect(formatResourcePrice(1500)).toBe('$ 1.500,00');
    expect(formatResourcePrice('1500.5')).toBe('$ 1.500,50');
    expect(formatResourcePrice('1500.555')).toBe('$ 1.500,555');
    expect(formatResourcePrice('1500.5555')).toBe('$ 1.500,5555');
  });

  it('costo unitario preserva hasta 16 decimales significativos sin truncar a cero', () => {
    const smallCost = '0.0049000098000049';
    const formatted = formatUnitCost(smallCost);
    expect(formatted).toBe('$ 0,0049000098000049');
    expect(formatted).not.toBe('$ 0,00');
  });

  it('ejecuta caso académico D-01: insumo pequeño x consumos x cantidad 100 da $ 0,49', () => {
    const price = new Decimal('0.0049');
    const factor = new Decimal('1.000001');
    const consumption = new Decimal('1.000001');
    const qty = new Decimal('100');

    const unitCost = price.times(factor).times(consumption);
    const subtotal = unitCost.times(qty).toDecimalPlaces(2, Decimal.ROUND_HALF_UP);

    expect(formatUnitCost(unitCost)).toBe('$ 0,0049000098000049');
    expect(formatMoney(subtotal)).toBe('$ 0,49');
  });

  it('formatea cubicación con hasta 4 decimales', () => {
    expect(formatCubication('25.5')).toBe('25,5000');
    expect(formatCubication('25.5555')).toBe('25,5555');
  });
});
