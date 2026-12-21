import { MemoryRouter } from 'react-router-dom';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BudgetsPage } from '../pages/BudgetsPage';
import { useToastStore } from '../hooks/useToast';
import * as api from '../services/api';
import { Decimal } from 'decimal.js';
import type { Budget, BudgetLine, BudgetSummary } from '../types/api';

vi.mock('../hooks/useAuth', () => ({ useAuth: () => ({ user: { name: 'auditoria' } }) }));

vi.mock('../services/api', async () => {
  const actual = await vi.importActual<typeof api>('../services/api');
  return {
    ...actual,
    getBudgetSummaries: vi.fn(),
    getBudget: vi.fn(),
    getLines: vi.fn(),
    getTotalSnapshot: vi.fn(),
    getContacts: vi.fn(),
    getItems: vi.fn(),
    getProjects: vi.fn(),
    getBudgetProject: vi.fn(),
    getRevision: vi.fn(),
    linkProjectBudget: vi.fn(),
    assignProjectBudget: vi.fn(),
    saveBudget: vi.fn(),
    addLine: vi.fn(),
    removeLine: vi.fn(),
    issueBudgetWithValidity: vi.fn(),
    getClientCapabilities: vi.fn(),
    markSent: vi.fn(),
  };
});

describe('H09 BudgetsPage — Integración del Componente Real', () => {
  let queryClient: QueryClient;

  const mockSummary: BudgetSummary = {
    id: 10,
    code: 'PRE-2026-001',
    date: '2026-11-28',
    project: 'Edificio Los Aromos',
    client: 'Constructora Central SpA',
    status: 'En elaboración',
    total: new Decimal('500000.00'),
  };

  const mockBudget: Budget = {
    id: 10,
    code: 'PRE-2026-001',
    date: '2026-11-28',
    project: 'Edificio Los Aromos',
    client: 'Constructora Central SpA',
    client_id: 1,
    status: 'En elaboración',
    issued_at: null,
    client_snapshot: {},
  };

  const mockLine: BudgetLine = {
    id: 101,
    budget_id: 10,
    item_id: 50,
    code: 'PAR-001',
    name: 'Hormigón H25',
    unit: 'm3',
    quantity: new Decimal('10.0000'),
    unit_price: new Decimal('50000.00'),
    breakdown: '{}',
    subtotal: new Decimal('500000.00'),
  };

  beforeEach(() => {
    const values = new Map<string, string>();
    vi.spyOn(localStorage, 'getItem').mockImplementation((key) => values.get(key) ?? null);
    vi.spyOn(localStorage, 'setItem').mockImplementation((key, value) => { values.set(key, value); });
    vi.spyOn(localStorage, 'removeItem').mockImplementation((key) => { values.delete(key); });
    useToastStore.setState({ toasts: [] });
    queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false, gcTime: 0 },
        mutations: { retry: false },
      },
    });
    vi.clearAllMocks();

    vi.mocked(api.getClientCapabilities).mockResolvedValue(['quote-validity-explicit-v1']);
    vi.mocked(api.getBudgetSummaries).mockResolvedValue([mockSummary]);
    vi.mocked(api.getBudget).mockResolvedValue({
      budget: mockBudget,
      revision: 'rev-budget-10-alpha',
    });
    vi.mocked(api.getLines).mockResolvedValue({
      budgetId: 10,
      lines: [mockLine],
      revision: 'rev-budget-10-alpha',
    });
    vi.mocked(api.getTotalSnapshot).mockResolvedValue({ total: new Decimal('500000.00'), revision: 'rev-budget-10-alpha' });
    vi.mocked(api.getContacts).mockResolvedValue([]);
    vi.mocked(api.getProjects).mockResolvedValue([]);
    vi.mocked(api.getBudgetProject).mockResolvedValue(null);
    vi.mocked(api.getItems).mockResolvedValue([
      { id: 50, code: 'PAR-001', name: 'Hormigón H25', description: 'Hormigón H25', unit: 'm3', active: 1, apu_id: null, apu_count: 0 },
      { id: 51, code: 'PAR-002', name: 'Enfierradura', description: 'Enfierradura', unit: 'kg', active: 1, apu_id: null, apu_count: 0 },
    ]);
  });

  const renderComponent = () =>
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter><BudgetsPage /></MemoryRouter>
      </QueryClientProvider>
    );

  const openBudget10 = async () => {
    expect(await screen.findByText('PRE-2026-001')).toBeInTheDocument();
    const openBtns = screen.getAllByRole('button', { name: /abrir/i });
    fireEvent.click(openBtns[0]);
    await screen.findByText('Hormigón H25');
  };

  it('1. Carga presupuesto seleccionado y habilita controles con revisión H09 consistente', async () => {
    renderComponent();
    await openBudget10();

    expect((await screen.findAllByText('Edificio Los Aromos')).length).toBeGreaterThan(0);
    const editBtn = screen.getByRole('button', { name: /editar borrador/i });
    expect(editBtn).not.toBeDisabled();
  });

  it('2. Edición de cabecera envía datos modificados junto con la revisión original en If-Match', async () => {
    vi.mocked(api.saveBudget).mockResolvedValue(10);
    renderComponent();
    await openBudget10();

    // Abrir modal de edición
    const editBtn = screen.getByRole('button', { name: /editar borrador/i });
    fireEvent.click(editBtn);

    // Modificar campo de proyecto
    const projectInput = screen.getByLabelText(/nombre del proyecto/i);
    fireEvent.change(projectInput, { target: { value: 'Edificio Los Aromos Etapa 2' } });

    // Guardar cambios
    const saveBtn = screen.getByRole('button', { name: /guardar cambios/i });
    fireEvent.click(saveBtn);

    await waitFor(() => {
      expect(api.saveBudget).toHaveBeenCalledTimes(1);
    });

    // Validar argumentos (code, date, project, client, bid, clientId, options.ifMatch)
    expect(api.saveBudget).toHaveBeenCalledWith(
      'PRE-2026-001',
      '2026-11-28',
      'Edificio Los Aromos Etapa 2',
      'Constructora Central SpA',
      10,
      1,
      { ifMatch: 'rev-budget-10-alpha' }
    );
  });

  it('3. Congela la revisión al iniciar la edición de cubicación en línea y envía la revisión exacta', async () => {
    vi.mocked(api.addLine).mockResolvedValue(101);
    renderComponent();
    await openBudget10();

    // Clic en editar cubicación de partida
    const editQtyBtn = screen.getByTitle('Modificar cubicación');
    fireEvent.click(editQtyBtn);

    // Modificar cantidad
    const qtyInput = screen.getByDisplayValue('10');
    fireEvent.change(qtyInput, { target: { value: '15.5' } });

    // Guardar cubicación
    const checkBtn = screen.getByTitle('Guardar cubicación');
    fireEvent.click(checkBtn);

    await waitFor(() => {
      expect(api.addLine).toHaveBeenCalledTimes(1);
    });

    expect(api.addLine).toHaveBeenCalledWith(
      10,
      50,
      new Decimal('15.5'),
      { ifMatch: 'rev-budget-10-alpha' }
    );
  });

  it('4. Bloquea escrituras ante desincronización de fondo si la revisión de cabecera y partidas difieren', async () => {
    vi.mocked(api.getBudget).mockResolvedValue({
      budget: mockBudget,
      revision: 'rev-header-diff',
    });
    vi.mocked(api.getLines).mockResolvedValue({
      budgetId: 10,
      lines: [mockLine],
      revision: 'rev-lines-diff',
    });

    renderComponent();
    expect(await screen.findByText('PRE-2026-001')).toBeInTheDocument();
    const openBtns = screen.getAllByRole('button', { name: /abrir/i });
    fireEvent.click(openBtns[0]);

    // Debe mostrar la alerta de desincronización en la interfaz
    expect(await screen.findByText(/desincronización de revisión detectada/i)).toBeInTheDocument();

    // Las acciones de escritura deben estar deshabilitadas
    const editBtn = screen.getByRole('button', { name: /editar borrador/i });
    expect(editBtn).toBeDisabled();

    const cubicarBtn = screen.getByRole('button', { name: /cubicar/i });
    expect(cubicarBtn).toBeDisabled();
  });

  it('5. Ante error HTTP 409 del servidor, abre modal de conflicto y retiene edición hasta reconciliar', async () => {
    const error409 = new Error('HTTP 409: Conflicto de concurrencia en servidor');
    (error409 as { status?: number }).status = 409;
    vi.mocked(api.saveBudget).mockRejectedValue(error409);

    renderComponent();
    await openBudget10();

    // Abrir modal y guardar
    fireEvent.click(screen.getByRole('button', { name: /editar borrador/i }));
    fireEvent.click(screen.getByRole('button', { name: /guardar cambios/i }));

    // Modal de conflicto 409 abierto
    expect(await screen.findByText(/conflicto de concurrencia \(http 409\)/i)).toBeInTheDocument();

    // Simular que el usuario pulsa "Recargar datos del servidor"
    vi.mocked(api.getBudget).mockResolvedValue({
      budget: { ...mockBudget, project: 'Edificio Los Aromos Servidor Actualizado' },
      revision: 'rev-budget-10-beta',
    });
    vi.mocked(api.getLines).mockResolvedValue({
      budgetId: 10,
      lines: [mockLine],
      revision: 'rev-budget-10-beta',
    });
    vi.mocked(api.getTotalSnapshot).mockResolvedValue({ total: new Decimal('500000.00'), revision: 'rev-budget-10-beta' });

    const reloadBtn = screen.getByRole('button', { name: /recargar datos del servidor/i });
    fireEvent.click(reloadBtn);

    // Conflicto cerrado y datos actualizados
    await waitFor(() => {
      expect(screen.queryByText(/conflicto de concurrencia \(http 409\)/i)).not.toBeInTheDocument();
    });
  });

  it('conserva la cubicación local si la recarga tras un conflicto falla', async () => {
    const error = new Error('HTTP 409: conflicto');
    (error as { status?: number }).status = 409;
    vi.mocked(api.addLine).mockRejectedValue(error);
    renderComponent();
    await openBudget10();
    fireEvent.click(screen.getByTitle('Modificar cubicación'));
    const input = screen.getAllByRole('spinbutton').at(-1);
    fireEvent.change(input, { target: { value: '12' } });
    fireEvent.click(screen.getByTitle('Guardar cubicación'));
    expect(await screen.findByText(/conflicto de concurrencia \(http 409\)/i)).toBeInTheDocument();
    vi.mocked(api.getBudget).mockRejectedValue(new Error('sin conexión'));
    fireEvent.click(screen.getByRole('button', { name: /recargar datos del servidor/i }));
    await waitFor(() => expect(api.getBudget).toHaveBeenCalledTimes(2));
    expect(screen.getAllByRole('spinbutton').at(-1)).toHaveValue(12);
    expect(screen.getByTitle('Guardar cubicación')).toBeDisabled();
  });

  it('conserva la cubicación y bloquea escrituras si falla la recarga del total', async () => {
    const error = new Error('HTTP 409: conflicto');
    (error as { status?: number }).status = 409;
    vi.mocked(api.addLine).mockRejectedValue(error);
    renderComponent();
    await openBudget10();
    fireEvent.click(screen.getByTitle('Modificar cubicación'));
    fireEvent.change(screen.getAllByRole('spinbutton').at(-1), { target: { value: '12' } });
    fireEvent.click(screen.getByTitle('Guardar cubicación'));
    expect(await screen.findByText(/conflicto de concurrencia \(http 409\)/i)).toBeInTheDocument();
    vi.mocked(api.getTotalSnapshot).mockRejectedValue(new Error('sin conexión'));
    fireEvent.click(screen.getByRole('button', { name: /recargar datos del servidor/i }));
    await waitFor(() => expect(api.getTotalSnapshot).toHaveBeenCalledTimes(2));
    expect(screen.getAllByRole('spinbutton').at(-1)).toHaveValue(12);
    expect(screen.getByTitle('Guardar cubicación')).toBeDisabled();
  });

  it('bloquea la edición inicial si el total tiene otra revisión', async () => {
    vi.mocked(api.getTotalSnapshot).mockResolvedValue({ total: new Decimal('500000.00'), revision: 'rev-otra' });
    renderComponent();
    await openBudget10();
    expect(await screen.findByText(/el total no corresponde a la revisión/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /editar borrador/i })).toBeDisabled();
  });

  it('deshabilita guardar cabecera si el total cambia durante la edición', async () => {
    vi.mocked(api.saveBudget).mockResolvedValue(10);
    renderComponent();
    await openBudget10();
    fireEvent.click(screen.getByRole('button', { name: /editar borrador/i }));
    fireEvent.change(screen.getByLabelText(/nombre del proyecto/i), { target: { value: 'Cambio local' } });
    queryClient.setQueryData(['budget_total', 10], { total: new Decimal('500000.00'), revision: 'rev-otra' });
    await waitFor(() => expect(screen.getByRole('button', { name: /guardar cambios/i })).toBeDisabled());
    expect(screen.getByLabelText(/nombre del proyecto/i)).toHaveValue('Cambio local');
    expect(api.saveBudget).not.toHaveBeenCalled();
  });

  it('no emite si el total cambia mientras está abierta la confirmación', async () => {
    vi.mocked(api.issueBudgetWithValidity).mockResolvedValue(undefined);
    renderComponent();
    await openBudget10();
    fireEvent.click(screen.getByRole('button', { name: /emitir presupuesto/i }));
    expect(await screen.findByText('Confirmar Emisión Oficial')).toBeInTheDocument();
    queryClient.setQueryData(['budget_total', 10], { total: new Decimal('500000.00'), revision: 'rev-otra' });
    await waitFor(() => expect(screen.getByText(/el total no corresponde a la revisión/i)).toBeInTheDocument());
    const buttons = screen.getAllByRole('button', { name: /emitir presupuesto/i });
    fireEvent.click(buttons[buttons.length - 1]);
    await waitFor(() => expect(screen.queryByText('Confirmar Emisión Oficial')).not.toBeInTheDocument());
    expect(api.issueBudgetWithValidity).not.toHaveBeenCalled();
  });

  it('mantiene la cubicación si el total pertenece a otra revisión', async () => {
    const error = new Error('HTTP 409: conflicto');
    (error as { status?: number }).status = 409;
    vi.mocked(api.addLine).mockRejectedValue(error);
    renderComponent();
    await openBudget10();
    fireEvent.click(screen.getByTitle('Modificar cubicación'));
    fireEvent.change(screen.getAllByRole('spinbutton').at(-1), { target: { value: '12' } });
    fireEvent.click(screen.getByTitle('Guardar cubicación'));
    expect(await screen.findByText(/conflicto de concurrencia \(http 409\)/i)).toBeInTheDocument();
    vi.mocked(api.getTotalSnapshot).mockResolvedValue({ total: new Decimal('500000.00'), revision: 'rev-otra' });
    fireEvent.click(screen.getByRole('button', { name: /recargar datos del servidor/i }));
    await waitFor(() => expect(api.getTotalSnapshot).toHaveBeenCalledTimes(2));
    expect(screen.getAllByRole('spinbutton').at(-1)).toHaveValue(12);
    expect(screen.getByTitle('Guardar cubicación')).toBeDisabled();
  });

  it('ignora el fallo de una recarga si el presupuesto ya fue cerrado', async () => {
    const error = new Error('HTTP 409: conflicto');
    (error as { status?: number }).status = 409;
    vi.mocked(api.addLine).mockRejectedValue(error);
    renderComponent();
    await openBudget10();
    fireEvent.click(screen.getByTitle('Modificar cubicación'));
    fireEvent.click(screen.getByTitle('Guardar cubicación'));
    expect(await screen.findByText(/conflicto de concurrencia \(http 409\)/i)).toBeInTheDocument();
    let rejectRequest: (error: Error) => void = () => {};
    vi.mocked(api.getBudget).mockImplementationOnce(() => new Promise((_resolve, reject) => { rejectRequest = reject; }));
    fireEvent.click(screen.getByRole('button', { name: /recargar datos del servidor/i }));
    await waitFor(() => expect(api.getBudget).toHaveBeenCalledTimes(2));
    fireEvent.click(screen.getByRole('button', { name: /cerrar detalle de presupuesto/i }));
    rejectRequest(new Error('sin conexión'));
    await waitFor(() => expect(screen.queryByText(/fallo de red al recargar/i)).not.toBeInTheDocument());
    expect(screen.getByText('PRE-2026-001')).toBeInTheDocument();
  });

  it('ignora una recarga tardía al cerrar y volver a abrir el mismo presupuesto', async () => {
    const error = new Error('HTTP 409: conflicto');
    (error as { status?: number }).status = 409;
    vi.mocked(api.addLine).mockRejectedValue(error);
    renderComponent();
    await openBudget10();
    fireEvent.click(screen.getByTitle('Modificar cubicación'));
    fireEvent.click(screen.getByTitle('Guardar cubicación'));
    expect(await screen.findByText(/conflicto de concurrencia \(http 409\)/i)).toBeInTheDocument();
    let rejectRequest: (error: Error) => void = () => {};
    vi.mocked(api.getBudget).mockImplementationOnce(() => new Promise((_resolve, reject) => { rejectRequest = reject; }));
    fireEvent.click(screen.getByRole('button', { name: /recargar datos del servidor/i }));
    await waitFor(() => expect(api.getBudget).toHaveBeenCalledTimes(2));
    fireEvent.click(screen.getByRole('button', { name: /cerrar detalle de presupuesto/i }));
    fireEvent.click(screen.getByRole('button', { name: /abrir/i }));
    rejectRequest(new Error('sin conexión'));
    await waitFor(() => expect(screen.queryByText(/fallo de red al recargar/i)).not.toBeInTheDocument());
  });

  it('descarta la cubicación local solo después de una recarga coherente', async () => {
    const error = new Error('HTTP 409: conflicto');
    (error as { status?: number }).status = 409;
    vi.mocked(api.addLine).mockRejectedValue(error);
    renderComponent();
    await openBudget10();
    fireEvent.click(screen.getByTitle('Modificar cubicación'));
    fireEvent.change(screen.getAllByRole('spinbutton').at(-1), { target: { value: '12' } });
    fireEvent.click(screen.getByTitle('Guardar cubicación'));
    expect(await screen.findByText(/conflicto de concurrencia \(http 409\)/i)).toBeInTheDocument();
    vi.mocked(api.getBudget).mockResolvedValue({ budget: mockBudget, revision: 'rev-budget-10-beta' });
    vi.mocked(api.getLines).mockResolvedValue({ budgetId: 10, lines: [{ ...mockLine, quantity: new Decimal('11') }], revision: 'rev-budget-10-beta' });
    vi.mocked(api.getTotalSnapshot).mockResolvedValue({ total: new Decimal('550000.00'), revision: 'rev-budget-10-beta' });
    fireEvent.click(screen.getByRole('button', { name: /recargar datos del servidor/i }));
    await waitFor(() => expect(screen.queryByTitle('Guardar cubicación')).not.toBeInTheDocument());
    expect(screen.getByTitle('Modificar cubicación')).toBeEnabled();
  });

  it('6. Emisión oficial valida revisión, activa bloqueo de escritura y envía la revisión correcta', async () => {
    vi.mocked(api.issueBudgetWithValidity).mockResolvedValue(undefined);
    renderComponent();
    await openBudget10();

    // Clic en Emitir Presupuesto en la barra de acciones
    const issueBtn = screen.getByRole('button', { name: /emitir presupuesto/i });
    fireEvent.click(issueBtn);

    // Diálogo modal de confirmación oficial
    expect(await screen.findByText('Confirmar Emisión Oficial')).toBeInTheDocument();
    const emitirBtns = screen.getAllByRole('button', { name: /emitir presupuesto/i });
    // El segundo botón es el de confirmación del diálogo
    fireEvent.click(emitirBtns[1]);

    await waitFor(() => {
      expect(api.issueBudgetWithValidity).toHaveBeenCalledTimes(1);
    });

    expect(api.issueBudgetWithValidity).toHaveBeenCalledWith(10, '2026-11-28', 7, 'rev-budget-10-alpha');
  });

  it('bloquea nuevas escrituras si el total falla después de guardar', async () => {
    vi.mocked(api.addLine).mockResolvedValue(101);
    renderComponent();
    await openBudget10();
    vi.mocked(api.getTotalSnapshot).mockRejectedValue(new Error('sin conexión'));
    fireEvent.click(screen.getByTitle('Modificar cubicación'));
    fireEvent.click(screen.getByTitle('Guardar cubicación'));
    await waitFor(() => expect(api.addLine).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(screen.getByRole('button', { name: /editar borrador/i })).toBeDisabled());
  });

  it('7. Bloquea escrituras consecutivas si falla la recarga de verificación posterior', async () => {
    vi.mocked(api.addLine).mockResolvedValue(101);
    renderComponent();
    await openBudget10();

    // Simular que la siguiente recarga falla
    vi.mocked(api.getBudget).mockResolvedValueOnce({
      budget: mockBudget,
      revision: null, // Causará fallo de verificación / missing revision
    });

    // Editar cubicación
    fireEvent.click(screen.getByTitle('Modificar cubicación'));
    fireEvent.click(screen.getByTitle('Guardar cubicación'));

    await waitFor(() => {
      expect(api.addLine).toHaveBeenCalledTimes(1);
    });

    // Comprobar que los botones quedan deshabilitados
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /editar borrador/i })).toBeDisabled();
    });
  });
  it('crea un presupuesto y lo vincula a un proyecto elegido sin cambiar su base', async () => {
    vi.mocked(api.getProjects).mockResolvedValue([{ id: 4, budget_id: 3, code: 'PRE-3', project: 'Obra existente', client: 'Cliente', state: 'Proyecto Aprobado', project_code: 'OBR-000004', updated_at: '' }]);
    vi.mocked(api.saveBudget).mockResolvedValue(11);
    vi.mocked(api.getRevision).mockResolvedValue(8);
    vi.mocked(api.linkProjectBudget).mockResolvedValue({ linked: true });
    renderComponent();
    fireEvent.click(await screen.findByRole('button', { name: /nuevo presupuesto/i }));
    const selector = await screen.findByLabelText(/proyecto existente/i);
    await screen.findByRole('option', { name: /obra existente/i });
    fireEvent.change(selector, { target: { value: '4' } });
    fireEvent.click(screen.getByRole('button', { name: /crear presupuesto/i }));
    await waitFor(() => expect(api.linkProjectBudget).toHaveBeenCalledWith(4, 11, 8));
  });
  it('asigna el primer presupuesto como base de un proyecto sin presupuesto', async () => {
    vi.mocked(api.getProjects).mockResolvedValue([{ id: 4, budget_id: null, code: '', project: 'Obra nueva', client: '', state: 'Sin presupuesto', project_code: 'OBR-000004', updated_at: '' }]);
    vi.mocked(api.saveBudget).mockResolvedValue(11);
    vi.mocked(api.getRevision).mockResolvedValue(8);
    vi.mocked(api.assignProjectBudget).mockResolvedValue({ assigned: true });
    renderComponent();
    fireEvent.click(await screen.findByRole('button', { name: /nuevo presupuesto/i }));
    const selector = await screen.findByLabelText(/proyecto existente/i);
    await screen.findByRole('option', { name: /OBR-000004/ });
    fireEvent.change(selector, { target: { value: '4' } });
    fireEvent.click(screen.getByRole('button', { name: /crear presupuesto/i }));
    await waitFor(() => expect(api.assignProjectBudget).toHaveBeenCalledWith(4, 11, 8));
    expect(api.linkProjectBudget).not.toHaveBeenCalled();
  });
  it('ofrece navegación al proyecto vinculado desde el presupuesto', async () => {
    vi.mocked(api.getBudgetProject).mockResolvedValue({ id: 4, project_code: 'OBR-000004' });
    renderComponent();
    await openBudget10();
    expect(await screen.findByRole('link', { name: 'Ver proyecto OBR-000004' })).toHaveAttribute('href', '/projects');
  });
  it('avisa que el borrador existe si falla la asociación y evita crearlo dos veces', async () => {
    vi.mocked(api.getProjects).mockResolvedValue([{ id: 4, budget_id: 3, code: 'PRE-3', project: 'Obra existente', client: 'Cliente', state: 'Proyecto Aprobado', project_code: 'OBR-000004', updated_at: '' }]);
    vi.mocked(api.saveBudget).mockResolvedValue(11);
    vi.mocked(api.getRevision).mockResolvedValue(8);
    vi.mocked(api.linkProjectBudget).mockRejectedValue(new Error('Conexión interrumpida'));
    renderComponent();
    fireEvent.click(await screen.findByRole('button', { name: /nuevo presupuesto/i }));
    const selector = await screen.findByLabelText(/proyecto existente/i);
    await screen.findByRole('option', { name: /obra existente/i });
    fireEvent.change(selector, { target: { value: '4' } });
    fireEvent.click(screen.getByRole('button', { name: /crear presupuesto/i }));
    await waitFor(() => expect(useToastStore.getState().toasts.some((item) => item.message.includes('no lo crees nuevamente'))).toBe(true));
    expect(api.saveBudget).toHaveBeenCalledTimes(1);
  });
  it('impide crear otro borrador mientras se asocia el primero', async () => {
    vi.mocked(api.getProjects).mockResolvedValue([{ id: 4, budget_id: 3, code: 'PRE-3', project: 'Obra existente', client: 'Cliente', state: 'Proyecto Aprobado', project_code: 'OBR-000004', updated_at: '' }]);
    vi.mocked(api.saveBudget).mockResolvedValue(11);
    vi.mocked(api.getRevision).mockResolvedValue(8);
    let resolveLink: (value: unknown) => void = () => {};
    vi.mocked(api.linkProjectBudget).mockImplementation(() => new Promise((resolve) => { resolveLink = resolve; }));
    renderComponent();
    fireEvent.click(await screen.findByRole('button', { name: /nuevo presupuesto/i }));
    const selector = await screen.findByLabelText(/proyecto existente/i);
    await screen.findByRole('option', { name: /obra existente/i });
    fireEvent.change(selector, { target: { value: '4' } });
    const create = screen.getByRole('button', { name: /crear presupuesto/i });
    const form = create.closest('form');
    expect(form).not.toBeNull();
    fireEvent.click(create);
    await waitFor(() => expect(api.linkProjectBudget).toHaveBeenCalledTimes(1));
    fireEvent.submit(form);
    expect(api.saveBudget).toHaveBeenCalledTimes(1);
    resolveLink({ linked: true });
    await waitFor(() => expect(useToastStore.getState().toasts.some((item) => item.message.includes('creado y asociado'))).toBe(true));
  });
  it('exige revisar presupuestos tras una respuesta incierta incluso al reabrir la pantalla', async () => {
    vi.mocked(api.saveBudget).mockRejectedValue(new Error('Conexión interrumpida'));
    const view = renderComponent();
    fireEvent.click(await screen.findByRole('button', { name: /nuevo presupuesto/i }));
    fireEvent.change(screen.getByLabelText(/nombre del proyecto/i), { target: { value: 'Obra nueva' } });
    fireEvent.click(screen.getByRole('button', { name: /crear presupuesto/i }));
    expect(await screen.findByText(/el presupuesto podría existir/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /crear presupuesto/i })).toBeDisabled();
    fireEvent.click(screen.getByRole('button', { name: /cancelar/i }));
    expect(screen.queryByRole('dialog', { name: /nuevo presupuesto/i })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /nuevo presupuesto/i }));
    expect(screen.getByRole('button', { name: /crear presupuesto/i })).toBeDisabled();
    view.unmount();
    renderComponent();
    fireEvent.click(await screen.findByRole('button', { name: /nuevo presupuesto/i }));
    expect(screen.getByRole('button', { name: /crear presupuesto/i })).toBeDisabled();
    vi.mocked(api.getBudgetSummaries).mockResolvedValue([mockSummary, { ...mockSummary, id: 11, code: 'PRE-2026-002', project: 'Obra nueva' }]);
    fireEvent.click(screen.getByRole('button', { name: /consultar presupuestos nuevos/i }));
    expect((await screen.findAllByText(/PRE-2026-002/)).length).toBeGreaterThan(0);
    fireEvent.click(screen.getByRole('button', { name: /ya revisé la lista/i }));
    fireEvent.click(screen.getByRole('button', { name: /nuevo presupuesto/i }));
    expect(screen.getByRole('button', { name: /crear presupuesto/i })).toBeEnabled();
    expect(api.saveBudget).toHaveBeenCalledTimes(1);
  });
  it('no envía la creación si no puede preparar la lista de conciliación', async () => {
    renderComponent();
    fireEvent.click(await screen.findByRole('button', { name: /nuevo presupuesto/i }));
    fireEvent.change(screen.getByLabelText(/nombre del proyecto/i), { target: { value: 'Obra nueva' } });
    vi.mocked(api.getBudgetSummaries).mockRejectedValue(new Error('Sin conexión'));
    fireEvent.click(screen.getByRole('button', { name: /crear presupuesto/i }));
    expect(await screen.findByText('Sin conexión')).toBeInTheDocument();
    expect(api.saveBudget).not.toHaveBeenCalled();
    expect(screen.getByRole('button', { name: /crear presupuesto/i })).toBeEnabled();
  });
  it('permite corregir y reintentar si el servidor rechaza la creación sin efectuarla', async () => {
    vi.mocked(api.saveBudget).mockRejectedValueOnce(new api.APIError(422, 'Datos inválidos')).mockResolvedValueOnce(10);
    renderComponent();
    fireEvent.click(await screen.findByRole('button', { name: /nuevo presupuesto/i }));
    fireEvent.change(screen.getByLabelText(/nombre del proyecto/i), { target: { value: 'Obra nueva' } });
    fireEvent.click(screen.getByRole('button', { name: /crear presupuesto/i }));
    expect(await screen.findByText('Datos inválidos')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /crear presupuesto/i })).toBeEnabled();
    expect(screen.getByRole('button', { name: /cancelar/i })).toBeEnabled();
    expect(screen.queryByRole('button', { name: /consultar presupuestos nuevos/i })).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/nombre del proyecto/i), { target: { value: 'Obra corregida' } });
    fireEvent.click(screen.getByRole('button', { name: /crear presupuesto/i }));
    await waitFor(() => expect(api.saveBudget).toHaveBeenCalledTimes(2));
    expect(vi.mocked(api.saveBudget).mock.calls[1][2]).toBe('Obra corregida');
  });
  it('permite corregir un nombre vacío o cancelar sin enviar', async () => {
    vi.mocked(api.saveBudget).mockResolvedValue(10);
    renderComponent();
    fireEvent.click(await screen.findByRole('button', { name: /nuevo presupuesto/i }));
    const submit = screen.getByRole('button', { name: /crear presupuesto/i });
    const form = submit.closest('form');
    if (!form) throw new Error('No se encontró el formulario.');
    fireEvent.submit(form);
    expect(await screen.findByText('El nombre del proyecto es obligatorio.')).toBeInTheDocument();
    expect(api.saveBudget).not.toHaveBeenCalled();
    expect(screen.getByRole('button', { name: /cancelar/i })).toBeEnabled();
    fireEvent.change(screen.getByLabelText(/nombre del proyecto/i), { target: { value: 'Obra válida' } });
    fireEvent.click(submit);
    await waitFor(() => expect(api.saveBudget).toHaveBeenCalledTimes(1));
  });
});
