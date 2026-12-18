import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, expect, it } from 'vitest';
import { ContextHelp } from './ContextHelp';

afterEach(cleanup);

it('abre la ayuda contextual y permite consultar el manual sin salir del módulo', () => {
  render(<ContextHelp pathname="/budgets" />);
  fireEvent.click(screen.getByRole('button', { name: 'Ayuda de esta pantalla' }));
  expect(screen.getByRole('dialog', { name: 'Ayuda · Presupuestos' })).toBeInTheDocument();
  expect(screen.getByText('Manual de usuario')).toBeInTheDocument();
  expect(screen.getByText('Pasos de esta pantalla')).toBeVisible();
  expect(screen.getAllByText(/Selecciona Nuevo Presupuesto/)[0]).toBeVisible();
  for (const profile of [
    'Propietario',
    'Administrador técnico',
    'Cargo Mayor',
    'Jefe de Terreno',
  ]) {
    expect(screen.getByText(`Perfil: ${profile}`)).toBeInTheDocument();
  }
  fireEvent.click(screen.getByText('Recursos'));
  expect(screen.getByText(/Mantén materiales/)).toBeVisible();
  fireEvent.click(screen.getByRole('button', { name: 'Cerrar ayuda' }));
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
});

it('devuelve el foco al cerrar con Escape', async () => {
  render(<ContextHelp pathname="/projects" />);
  const trigger = screen.getByRole('button', { name: 'Ayuda de esta pantalla' });
  trigger.focus();
  fireEvent.click(trigger);
  expect(screen.getByRole('dialog', { name: 'Ayuda · Proyectos' })).toBeInTheDocument();
  fireEvent.keyDown(document.activeElement ?? document.body, { key: 'Escape', code: 'Escape' });
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  await waitFor(() => expect(trigger).toHaveFocus());
});

it('ofrece ayuda de acceso antes de iniciar sesión', () => {
  render(<ContextHelp pathname="/login" />);
  fireEvent.click(screen.getByRole('button', { name: 'Ayuda de esta pantalla' }));
  expect(screen.getByRole('dialog', { name: 'Ayuda · Ingreso' })).toBeInTheDocument();
});
