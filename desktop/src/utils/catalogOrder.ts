/** Los catálogos no exponen fecha de creación; sus identificadores crecientes son el mejor orden disponible. */
export function activeNewestFirst<T extends { id: number; active: 0 | 1 }>(rows: T[]): T[] {
  return [...rows].sort((left, right) => right.active - left.active || right.id - left.id);
}
