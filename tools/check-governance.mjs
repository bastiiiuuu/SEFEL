import { existsSync, readFileSync } from 'node:fs';
import assert from 'node:assert/strict';

const read = (file) => readFileSync(new URL(file, import.meta.url), 'utf8');
const instructions = read('../AGENTS.md');
assert.match(instructions, /único responsable/i, 'La organización vigente debe reflejar un responsable único.');
assert.doesNotMatch(instructions, /el otro desarrollador revisa/i, 'No establecer una revisión externa ficticia.');
const matrix = read('../REQUIREMENTS-MATRIX.md');
const specification = read('../ESPECIFICACION-MAESTRA.md').split(/\r?\n/);
const rows = [...matrix.matchAll(/^\| (\d{2,3}) \| ([^|]+) \| ([^|]+) \| (\d+) \| ([^|]+) \|\s*$/gm)];
assert.deepEqual(rows.map((row) => Number(row[1])), Array.from({ length: 100 }, (_, i) => i + 1));
const statuses = new Set([
  'No implementado', 'Implementado parcialmente', 'Implementado',
  'Verificado mediante pruebas', 'Pendiente de homologación', 'Completamente aceptado', 'Bloqueado',
]);
for (const [, id, , status, line, evidence] of rows) {
  assert(statuses.has(status.trim()), `Estado inválido del requisito ${id}`);
  assert.match(specification[Number(line) - 1], new RegExp(`Requisito 0?${Number(id)}\\.`, 'i'));
  assert(evidence.trim(), `Sin referencia del requisito ${id}`);
}
const taskStates = new Set([
  'Pendiente', 'En ejecución', 'En validación', 'Bloqueada', 'Completada', 'Descartada con justificación',
]);
const ids = new Set();
for (const line of read('../TASKS.md').split(/\r?\n/).filter((row) => /^\| [AB]-\d+ /.test(row))) {
  const columns = line.split('|').slice(1, -1).map((field) => field.trim());
  assert.equal(columns.length, 13, line);
  assert(columns.every(Boolean), line);
  const [id, , , owner, priority, state, , , , , , updated] = columns;
  assert(!ids.has(id), `Tarea duplicada ${id}`);
  ids.add(id);
  assert.match(owner, /^[AB]$/, `Responsable inválido de ${id}`);
  assert.match(priority, /^P[0-3]$/);
  assert(taskStates.has(state), `Estado inválido de ${id}`);
  assert.match(updated, /^\d{4}-\d{2}-\d{2}$/);
}
assert([...ids].some((id) => id.startsWith('A-')));
assert([...ids].some((id) => id.startsWith('B-')));
for (const link of read('../AGENTS.md').matchAll(/\]\(([^)]+)\)/g)) {
  assert(existsSync(new URL('../' + link[1], import.meta.url)), `Destino inexistente ${link[1]}`);
}
console.log(`${rows.length} requisitos y ${ids.size} tareas. Referencias de inicio válidas.`);
