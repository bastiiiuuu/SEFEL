import { expect, it } from 'vitest';
import { activeNewestFirst, onlyActive } from './catalogOrder';

it('separa activos e inactivos y ordena cada grupo por identificador descendente sin mutar la respuesta', () => {
  const source: { id: number; active: 0 | 1 }[] = [
    { id: 4, active: 0 }, { id: 2, active: 1 }, { id: 3, active: 1 }, { id: 1, active: 0 },
  ];
  expect(activeNewestFirst(source).map((row) => row.id)).toEqual([3, 2, 4, 1]);
  expect(source.map((row) => row.id)).toEqual([4, 2, 3, 1]);
});

it('excluye registros inactivos de las nuevas asociaciones', () => {
  expect(onlyActive([{ id: 1, active: 1 }, { id: 2, active: 0 }]).map((row) => row.id)).toEqual([1]);
});
