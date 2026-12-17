import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { NewProjectForm } from './NewProjectForm';

it('envía nombre y cliente opcional sin inventar un presupuesto', async () => {
  const create = vi.fn().mockResolvedValue(undefined);
  render(<NewProjectForm clients={[]} onCreate={create} onCancel={() => undefined} />);
  fireEvent.change(screen.getByLabelText('Nombre del proyecto'), { target: { value: 'Obra nueva' } });
  fireEvent.click(screen.getByRole('button', { name: 'Crear proyecto' }));
  await waitFor(() => expect(create).toHaveBeenCalledWith('Obra nueva', null));
});

it('no envía dos veces mientras se crea el proyecto', async () => {
  let finish: () => void = () => {};
  const create = vi.fn(() => new Promise<void>((resolve) => { finish = resolve; }));
  render(<NewProjectForm clients={[]} onCreate={create} onCancel={() => undefined} />);
  fireEvent.change(screen.getByLabelText('Nombre del proyecto'), { target: { value: 'Obra nueva' } });
  const form = screen.getByRole('button', { name: 'Crear proyecto' }).closest('form');
  expect(form).not.toBeNull();
  fireEvent.submit(form);
  fireEvent.submit(form);
  expect(create).toHaveBeenCalledTimes(1);
  finish();
  await waitFor(() => expect(screen.getByRole('button', { name: 'Crear proyecto' })).not.toHaveProperty('disabled', true));
});
