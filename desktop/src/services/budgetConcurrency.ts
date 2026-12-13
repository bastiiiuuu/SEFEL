import type { Budget, BudgetLine } from '../types/api';

export interface BudgetEditingSnapshot {
  budgetId: number;
  header: Budget;
  lines: BudgetLine[];
  originalRevision: string;
  localChanges: (Partial<Budget> & { client_id?: number | null }) | null;
  conflictState: {
    hasConflict: boolean;
    serverRevision?: string;
    message?: string;
  };
  status:
    | 'idle'
    | 'ready'
    | 'editing'
    | 'desynced'
    | 'conflict_409'
    | 'missing_revision'
    | 'reload_failed'
    | 'write_pending';
  pendingWrite?: boolean;
  editingLineId?: number | null;
  originalLineQuantity?: string | null;
}

export interface ConcurrencyValidationResult {
  canWrite: boolean;
  reason?: string;
}

export interface ServerBudgetDetailResult {
  budget: Budget;
  revision: string | null;
}

export interface ServerBudgetLinesResult {
  budgetId: number;
  lines: BudgetLine[];
  revision: string | null;
}

interface ServerSnapshotState {
  header: Budget;
  lines: BudgetLine[];
  revision: string;
  sequence: number;
  receivedAt: number;
}

interface EditingSessionState {
  budgetId: number;
  originalHeader: Budget;
  originalLines: BudgetLine[];
  originalRevision: string;
  startedAt: number;
  editingLineId?: number | null;
  originalLineQuantity?: string | null;
}

export class BudgetConcurrencyManager {
  private serverSnapshot: ServerSnapshotState | null = null;
  private editingSession: EditingSessionState | null = null;
  private localChanges: (Partial<Budget> & { client_id?: number | null }) | null = null;
  private conflictState: {
    hasConflict: boolean;
    serverRevision?: string;
    message?: string;
  } = { hasConflict: false };
  private status: BudgetEditingSnapshot['status'] = 'idle';
  private pendingWrite: boolean = false;
  private requiresExplicitReload = false;
  private currentSequence: number = 0;

  // Secuencia de peticiones de origen por presupuesto para evitar carreras out-of-order
  private latestProcessedRequestId: Map<number, number> = new Map();
  private requestCounter: number = 0;

  // Seguimiento de última cabecera conocida para snapshot coherente ante errores de validación
  private lastKnownBudgetId: number = 0;
  private lastKnownHeader: Budget | null = null;
  private lastKnownLines: BudgetLine[] = [];
  private lastKnownRevision: string = '';

  /**
   * Genera un identificador monotónico de solicitud para asociar peticiones con su presupuesto.
   */
  public createRequestId(_budgetId: number): number {
    this.requestCounter += 1;
    return this.requestCounter;
  }

  /**
   * Actualiza la fotografía del servidor protegiéndose contra respuestas desordenadas
   * y respuestas pertenecientes a peticiones obsoletas.
   * Si existe una sesión de edición activa, NO reemplaza su originalRevision; en caso de
   * detectar cambio de revisión en el servidor, marca estado de conflicto 409.
   */
  public updateServerSnapshot(
    budgetId: number,
    headerResult: ServerBudgetDetailResult | null,
    linesResult: ServerBudgetLinesResult | null,
    sequence: number = 0,
    requestId?: number
  ): BudgetEditingSnapshot | null {
    if (requestId !== undefined) {
      const latest = this.latestProcessedRequestId.get(budgetId) ?? 0;
      if (requestId < latest) {
        // Descartar respuestas que correspondan a peticiones obsoletas
        return this.getSnapshot();
      }
      this.latestProcessedRequestId.set(budgetId, requestId);
    }

    if (sequence < this.currentSequence) {
      // Descartar respuestas que lleguen fuera de orden en la secuencia general
      return this.getSnapshot();
    }
    this.currentSequence = sequence;

    if (!budgetId || !headerResult || !linesResult) {
      this.closeSession();
      return null;
    }

    if (headerResult.budget.id !== budgetId || linesResult.budgetId !== budgetId) {
      this.closeSession();
      return null;
    }

    const headerRev = headerResult.revision;
    const linesRev = linesResult.revision;

    this.lastKnownBudgetId = budgetId;
    this.lastKnownHeader = headerResult.budget;
    this.lastKnownLines = linesResult.lines;
    this.lastKnownRevision = headerRev || linesRev || '';

    // Verificar que ambas revisiones existan y no sean cadenas vacías
    if (!headerRev || !linesRev || headerRev.trim() === '' || linesRev.trim() === '') {
      this.status = 'missing_revision';
      this.conflictState = {
        hasConflict: true,
        message:
          'Falta la revisión de concurrencia X-SEFEL-Budget-Revision del servidor en la respuesta.',
      };
      return this.getSnapshot();
    }

    // Verificar que ambas revisiones coincidan exactamente
    if (headerRev !== linesRev) {
      this.status = 'desynced';
      this.conflictState = {
        hasConflict: true,
        serverRevision: linesRev,
        message: `Desincronización de revisiones: cabecera presenta revisión "${headerRev}" y partidas "${linesRev}".`,
      };
      return this.getSnapshot();
    }

    // Un fallo previo requiere una recarga explícita, incluso tras respuestas intermedias incoherentes.
    if (this.requiresExplicitReload) {
      this.status = 'reload_failed';
      this.conflictState = { hasConflict: true, message: 'La recarga anterior falló. Recargue los datos explícitamente.' };
      return this.getSnapshot();
    }

    // Datos del servidor coherentes y sincronizados
    this.serverSnapshot = {
      header: headerResult.budget,
      lines: linesResult.lines,
      revision: headerRev,
      sequence,
      receivedAt: Date.now(),
    };

    // Evaluar impacto en sesión de edición activa si existe para este presupuesto
    if (this.editingSession && this.editingSession.budgetId === budgetId) {
      if (this.editingSession.originalRevision !== headerRev) {
        // Conflicto de fondo: el servidor fue modificado mientras el formulario estaba abierto
        this.status = 'conflict_409';
        this.conflictState = {
          hasConflict: true,
          serverRevision: headerRev,
          message: `El presupuesto fue modificado en el servidor mientras se editaba (revisión original: "${this.editingSession.originalRevision}", servidor: "${headerRev}").`,
        };
      } else {
        // La revisión del servidor no ha cambiado
        if (this.pendingWrite) {
          this.status = 'write_pending';
        } else if (!this.conflictState.hasConflict) {
          this.status = 'editing';
        }
      }
    } else if (!this.requiresExplicitReload) {
      // Una recarga fallida exige reconciliación explícita, incluso sin formulario abierto.
      this.conflictState = { hasConflict: false };
      this.status = this.pendingWrite ? 'write_pending' : 'ready';
    }

    return this.getSnapshot();
  }

  /**
   * Alias retrocompatible para abrir o actualizar sesión.
   */
  public openSession(
    budgetId: number,
    headerResult: ServerBudgetDetailResult | null,
    linesResult: ServerBudgetLinesResult | null,
    sequence: number = 0,
    requestId?: number
  ): BudgetEditingSnapshot | null {
    return this.updateServerSnapshot(budgetId, headerResult, linesResult, sequence, requestId);
  }

  /**
   * Inicia formalmente una sesión de edición local para capturar la fotografía y congelar originalRevision.
   */
  public startEditSession(
    budgetId: number,
    header?: Budget,
    lines?: BudgetLine[],
    revision?: string
  ): BudgetEditingSnapshot | null {
    if (!budgetId) return null;

    if (
      this.status === 'missing_revision' ||
      this.status === 'desynced' ||
      this.status === 'reload_failed' ||
      this.conflictState.hasConflict
    ) {
      return this.getSnapshot();
    }

    const activeHeader = header || this.serverSnapshot?.header || this.lastKnownHeader;
    const activeLines = lines || this.serverSnapshot?.lines || this.lastKnownLines || [];
    const activeRevision = revision || this.serverSnapshot?.revision || this.lastKnownRevision || '';

    if (!activeHeader || !activeRevision) {
      return this.getSnapshot();
    }

    this.editingSession = {
      budgetId,
      originalHeader: activeHeader,
      originalLines: activeLines,
      originalRevision: activeRevision,
      startedAt: Date.now(),
      editingLineId: this.editingSession?.editingLineId ?? null,
      originalLineQuantity: this.editingSession?.originalLineQuantity ?? null,
    };
    this.status = 'editing';

    return this.getSnapshot();
  }

  /**
   * Congela una sesión de edición específica para la cubicación de una partida,
   * garantizando que la revisión capturada no sea pisada por lecturas posteriores.
   */
  public startLineEditSession(
    budgetId: number,
    lineId: number,
    originalQuantity: string
  ): BudgetEditingSnapshot | null {
    if (!budgetId || !lineId) return null;

    if (
      this.status === 'missing_revision' ||
      this.status === 'desynced' ||
      this.status === 'reload_failed' ||
      this.conflictState.hasConflict
    ) {
      return this.getSnapshot();
    }

    const activeHeader = this.serverSnapshot?.header || this.lastKnownHeader;
    const activeLines = this.serverSnapshot?.lines || this.lastKnownLines || [];
    const activeRevision = this.serverSnapshot?.revision || this.lastKnownRevision || '';

    if (!activeHeader || !activeRevision) {
      return this.getSnapshot();
    }

    this.editingSession = {
      budgetId,
      originalHeader: activeHeader,
      originalLines: activeLines,
      originalRevision: activeRevision,
      startedAt: Date.now(),
      editingLineId: lineId,
      originalLineQuantity: originalQuantity,
    };
    this.status = 'editing';

    return this.getSnapshot();
  }

  /**
   * Cancela la edición activa de una partida.
   */
  public discardLineEdit(): BudgetEditingSnapshot | null {
    if (this.editingSession) {
      this.editingSession.editingLineId = null;
      this.editingSession.originalLineQuantity = null;
      if (!this.localChanges) {
        this.editingSession = null;
        if (
          this.serverSnapshot &&
          this.status !== 'desynced' &&
          this.status !== 'missing_revision' &&
          this.status !== 'reload_failed'
        ) {
          this.status = 'ready';
          this.conflictState = { hasConflict: false };
        }
      }
    }
    return this.getSnapshot();
  }

  /**
   * Aplica y registra modificaciones locales del formulario incluyendo client_id.
   */
  public applyLocalChanges(changes: (Partial<Budget> & { client_id?: number | null }) | null): void {
    if (this.status === 'ready' && (this.serverSnapshot || this.lastKnownHeader) && !this.editingSession) {
      this.startEditSession(this.serverSnapshot?.header.id ?? this.lastKnownBudgetId);
    }
    this.localChanges = changes;
    if (
      this.status !== 'conflict_409' &&
      this.status !== 'missing_revision' &&
      this.status !== 'desynced' &&
      this.status !== 'reload_failed' &&
      this.status !== 'write_pending'
    ) {
      this.status = 'editing';
    }
  }

  public setLocalChanges(changes: (Partial<Budget> & { client_id?: number | null }) | null): void {
    this.applyLocalChanges(changes);
  }

  /**
   * Marca si hay una mutación de escritura en tránsito para evitar dobles clics o ejecuciones simultáneas.
   */
  public markWritePending(pending: boolean): void {
    this.pendingWrite = pending;
    if (pending) {
      this.status = 'write_pending';
    } else {
      if (this.status === 'write_pending') {
        this.status = this.editingSession ? 'editing' : 'ready';
      }
    }
  }

  public handleConflict409(serverRevision?: string, message?: string): void {
    this.status = 'conflict_409';
    this.conflictState = {
      hasConflict: true,
      serverRevision,
      message:
        message || 'Conflicto 409: El presupuesto fue modificado por otra sesión en el servidor.',
    };
  }

  /**
   * Registra estado cuando una escritura se confirmó en el servidor pero falló la recarga
   * posterior de verificación, bloqueando nuevas escrituras hasta sincronizar.
   */
  public handlePostWriteReloadFailure(message?: string): void {
    this.requiresExplicitReload = true;
    this.status = 'reload_failed';
    this.conflictState = {
      hasConflict: true,
      message:
        message ||
        'La operación se completó en el servidor, pero falló la recarga posterior de verificación. La escritura está bloqueada hasta recargar exitosamente.',
    };
  }

  /**
   * Valida si el estado actual permite ejecutar mutaciones de escritura, comprobando
   * opcionalmente la correspondencia con el presupuesto objetivo.
   */
  public validateWrite(targetBudgetId?: number): ConcurrencyValidationResult {
    const snap = this.getSnapshot();
    if (!snap) {
      return { canWrite: false, reason: 'No hay ninguna sesión de presupuesto abierta.' };
    }

    if (targetBudgetId && snap.budgetId && snap.budgetId !== targetBudgetId) {
      return {
        canWrite: false,
        reason: `Operación bloqueada: el identificador de presupuesto solicitado (${targetBudgetId}) no coincide con la sesión activa (${snap.budgetId}).`,
      };
    }

    if (this.pendingWrite || this.status === 'write_pending') {
      return { canWrite: false, reason: 'Hay una operación de guardado en curso. Espere a que finalice.' };
    }

    if (snap.status === 'reload_failed') {
      return {
        canWrite: false,
        reason:
          'La última operación se guardó pero falló la recarga del servidor. Recargue los datos antes de continuar.',
      };
    }

    if (snap.status === 'missing_revision' || !snap.originalRevision) {
      return {
        canWrite: false,
        reason: 'Falta la revisión obligatoria del servidor (X-SEFEL-Budget-Revision). Recargue los datos.',
      };
    }

    if (snap.status === 'desynced') {
      return {
        canWrite: false,
        reason: 'Las revisiones de cabecera y partidas están desincronizadas. Recargue los datos.',
      };
    }

    if (snap.status === 'conflict_409' || snap.conflictState.hasConflict) {
      return {
        canWrite: false,
        reason: 'Existe un conflicto 409 sin resolver. Debe recargar explícitamente antes de guardar.',
      };
    }

    if (snap.status !== 'ready' && snap.status !== 'editing') {
      return {
        canWrite: false,
        reason: `Estado de concurrencia no válido para escritura (${snap.status}).`,
      };
    }

    return { canWrite: true };
  }

  /**
   * Valida la emisión comparando la revisión capturada al abrir el modal con el estado actual.
   */
  public validateEmission(capturedRevision: string, targetBudgetId?: number): ConcurrencyValidationResult {
    const writeCheck = this.validateWrite(targetBudgetId);
    if (!writeCheck.canWrite) return writeCheck;

    const snap = this.getSnapshot();
    if (!snap || snap.originalRevision !== capturedRevision) {
      return {
        canWrite: false,
        reason:
          'La revisión del presupuesto cambió concurrentemente mientras confirmaba la emisión. Operación abortada por seguridad.',
      };
    }
    return { canWrite: true };
  }

  /**
   * Reconciliación explícita con datos frescos del servidor: limpia cambios locales,
   * partidas en edición, cubicaciones y conflicto.
   */
  public reconcileWithServer(
    newHeaderResult: ServerBudgetDetailResult,
    newLinesResult: ServerBudgetLinesResult,
    sequence: number = 0
  ): BudgetEditingSnapshot | null {
    this.editingSession = null;
    this.localChanges = null;
    this.conflictState = { hasConflict: false };
    this.status = 'idle';
    this.requiresExplicitReload = false;
    const nextSeq = Math.max(this.currentSequence + 1, sequence);
    this.currentSequence = nextSeq;
    return this.updateServerSnapshot(newHeaderResult.budget.id, newHeaderResult, newLinesResult, nextSeq);
  }

  /**
   * Descarta cambios locales y vuelve al estado del servidor sin mutaciones pendientes,
   * preservando el estado de error si el servidor ya estaba desincronizado.
   */
  public discardEditing(): BudgetEditingSnapshot | null {
    this.editingSession = null;
    this.localChanges = null;
    if (
      this.serverSnapshot &&
      this.status !== 'desynced' &&
      this.status !== 'missing_revision' &&
      this.status !== 'reload_failed'
    ) {
      this.status = 'ready';
      this.conflictState = { hasConflict: false };
    }
    return this.getSnapshot();
  }

  /**
   * Cierra completamente la sesión activa al deseleccionar o cambiar de presupuesto.
   */
  public closeSession(): void {
    this.requiresExplicitReload = false;
    this.serverSnapshot = null;
    this.editingSession = null;
    this.localChanges = null;
    this.conflictState = { hasConflict: false };
    this.status = 'idle';
    this.pendingWrite = false;
    this.currentSequence = 0;
    this.lastKnownBudgetId = 0;
    this.lastKnownHeader = null;
    this.lastKnownLines = [];
    this.lastKnownRevision = '';
  }

  /**
   * Obtiene la instantánea unificada de edición y estado.
   */
  public getSnapshot(): BudgetEditingSnapshot | null {
    const budgetId =
      this.serverSnapshot?.header.id ??
      this.editingSession?.budgetId ??
      this.lastKnownBudgetId ??
      0;
    if (!budgetId && this.status === 'idle') {
      return null;
    }

    const header =
      this.editingSession?.originalHeader ??
      this.serverSnapshot?.header ??
      this.lastKnownHeader;
    const lines =
      this.editingSession?.originalLines ??
      this.serverSnapshot?.lines ??
      this.lastKnownLines ??
      [];
    const originalRevision =
      this.editingSession?.originalRevision ??
      this.serverSnapshot?.revision ??
      this.lastKnownRevision ??
      '';

    if (!header) {
      return null;
    }

    return {
      budgetId,
      header,
      lines,
      originalRevision,
      localChanges: this.localChanges,
      conflictState: { ...this.conflictState },
      status: this.status,
      pendingWrite: this.pendingWrite,
      editingLineId: this.editingSession?.editingLineId ?? null,
      originalLineQuantity: this.editingSession?.originalLineQuantity ?? null,
    };
  }
}
