const colors: Record<string, string> = {
  Material: '#a74e64',
  'Mano de obra': '#457792',
  Equipo: '#9b6b37',
  Herramienta: '#567d68',
};

export function catalogCategoryColor(category: string): string {
  return colors[category] ?? '#77668b';
}
