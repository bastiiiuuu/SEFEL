import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, expect, it } from 'vitest';
import { ContextHelp } from './ContextHelp';

afterEach(cleanup);

it('abre la ayuda contextual y permite consultar el manual sin salir del módulo', () => {
  render(<ContextHelp pathname="/budgets" />);
  fireEvent.click(screen.getByRole('button', { name: 'Ayuda de esta pantalla' }));
  expect(screen.getByRole('dialog', { name: 'Ayuda · Presupuestos' })).toBeInTheDocument();
  expect(screen.getByText('Manual de usuario')).toBeInTheDocument();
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
