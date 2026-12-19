import { RefreshCatalogButton } from '../components/ui/RefreshCatalogButton';
import { useLocation } from 'react-router-dom';
import { useState, useMemo } from 'react';
import { Plus, Building2, Truck, Mail, Phone, MapPin, Edit2, ShieldAlert, X } from 'lucide-react';
import { useContacts, useSaveContact } from '../hooks/useQueries';
import type { Contact } from '../types/api';
import { SearchInput } from '../components/ui/SearchInput';
import { GlassCard } from '../components/ui/GlassCard';
import { useToast } from '../hooks/useToast';
import { formatRut, validateRut } from '../utils/rut';

export function ContactsPage() {
  const searchLocation = useLocation();
  const initial = searchLocation.state as { search?: string; contactKind?: 'Cliente' | 'Proveedor' } | null;
  const [filter, setFilter] = useState({ location: searchLocation.key, kind: initial?.contactKind ?? 'Cliente', term: initial?.search ?? '' });
  const currentFilter = filter.location === searchLocation.key ? filter : { location: searchLocation.key, kind: initial?.contactKind ?? 'Cliente', term: initial?.search ?? '' };
  const kind = currentFilter.kind;
  const searchTerm = currentFilter.term;
  const [showActive, setShowActive] = useState(true);
  const setKind = (value: 'Cliente' | 'Proveedor') => setFilter({ ...currentFilter, kind: value });
  const setSearchTerm = (value: string) => setFilter({ ...currentFilter, term: value });

  // Modal state
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingContact, setEditingContact] = useState<Contact | null>(null);
  const [formData, setFormData] = useState({
    code: '',
    name: '',
    taxId: '',
    email: '',
    phone: '',
    address: '',
    active: true,
  });
  const [formError, setFormError] = useState('');

  const { data: contacts = [], isLoading, error } = useContacts(kind, searchTerm);
  const saveMutation = useSaveContact();
  const toast = useToast();

  const handleOpenCreate = () => {
    setEditingContact(null);
    setFormData({
      code: '',
      name: '',
      taxId: '',
      email: '',
      phone: '',
      address: '',
      active: true,
    });
    setFormError('');
    setIsModalOpen(true);
  };

  const handleOpenEdit = (contact: Contact) => {
    setEditingContact(contact);
    setFormData({
      code: contact.code,
      name: contact.name,
      taxId: contact.tax_id ? formatRut(contact.tax_id) : '',
      email: contact.email || '',
      phone: contact.phone || '',
      address: contact.address || '',
      active: Boolean(contact.active),
    });
    setFormError('');
    setIsModalOpen(true);
  };

  const handleSaveContact = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError('');

    if (!formData.name.trim()) {
      setFormError('El nombre o razón social es obligatorio.');
      return;
    }

    if (formData.taxId.trim() && !validateRut(formData.taxId.trim())) {
      setFormError('El RUT ingresado no es válido (compruebe dígito verificador módulo 11).');
      return;
    }

    try {
      await saveMutation.mutateAsync({
        kind,
        code: editingContact ? formData.code.trim() : '',
        name: formData.name.trim(),
        taxId: formData.taxId.trim(),
        email: formData.email.trim(),
        phone: formData.phone.trim(),
        address: formData.address.trim(),
        active: formData.active,
        cid: editingContact ? editingContact.id : undefined,
      });
      setIsModalOpen(false);
      setShowActive(formData.active);
      toast.success(`Contacto ${editingContact ? 'actualizado' : 'creado'} correctamente.`, 'Directorio');
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Error al guardar el contacto.');
    }
  };

  const handleToggleActive = async (contact: Contact) => {
    try {
      await saveMutation.mutateAsync({
        kind,
        code: contact.code,
        name: contact.name,
        taxId: contact.tax_id,
        email: contact.email,
        phone: contact.phone,
        address: contact.address,
        active: !contact.active,
        cid: contact.id,
      });
      toast.success(`Estado de "${contact.name}" actualizado.`, 'Directorio');
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Error al cambiar estado.', 'Error');
    }
  };

  const filteredContacts = useMemo(() => {
    return contacts.filter((contact) => Boolean(contact.active) === showActive).sort((a, b) => b.id - a.id);
  }, [contacts, showActive]);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="flex items-center gap-2 text-xl font-bold tracking-wide text-[var(--cx-ink)]">
            Directorio de Clientes y Proveedores
          </h2>
          <p className="mt-0.5 text-xs text-gray-400">
            Registro corporativo de contratantes y proveedores con validación de RUT chileno
          </p>
        </div>
        <RefreshCatalogButton queryKey="contacts" />
        <button
          onClick={handleOpenCreate}
          className="flex items-center gap-2 rounded-xl border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-4 py-2 text-xs font-semibold text-white shadow-lg shadow-red-950/40 transition-all hover:from-red-600 hover:to-red-500"
        >
          <Plus className="h-4 w-4" />
          <span>Nuevo {kind}</span>
        </button>
      </div>

      {error && (
        <div className="flex items-center gap-3 rounded-2xl border border-red-500/30 bg-red-500/10 p-4 text-red-300 backdrop-blur-md">
          <ShieldAlert className="h-5 w-5 flex-shrink-0 text-red-400" />
          <span className="text-xs font-medium">Error al cargar la lista de contactos.</span>
        </div>
      )}

      {/* Directory Category Selector & Filter */}
      <GlassCard className="p-4">
        <div className="flex flex-col items-center justify-between gap-4 md:flex-row">
          <div className="flex items-center gap-2">
            <button
              onClick={() => setKind('Cliente')}
              className={`flex items-center gap-2 rounded-xl border px-4 py-2 text-xs font-semibold transition-all ${
                kind === 'Cliente'
                  ? 'border-red-500/40 bg-gradient-to-r from-red-600/30 to-red-600/10 text-[var(--cx-ink)] shadow-sm'
                  : 'border-[var(--cx-line)] bg-[var(--cx-raised)] text-[var(--cx-muted)] hover:text-[var(--cx-ink)]'
              }`}
            >
              <Building2 className="h-4 w-4 text-red-400" />
              <span>Clientes{kind === 'Cliente' && !isLoading && !error ? ` (${contacts.length})` : ''}</span>
            </button>

            <button
              onClick={() => setKind('Proveedor')}
              className={`flex items-center gap-2 rounded-xl border px-4 py-2 text-xs font-semibold transition-all ${
                kind === 'Proveedor'
                  ? 'border-red-500/40 bg-gradient-to-r from-red-600/30 to-red-600/10 text-[var(--cx-ink)] shadow-sm'
                  : 'border-[var(--cx-line)] bg-[var(--cx-raised)] text-[var(--cx-muted)] hover:text-[var(--cx-ink)]'
              }`}
            >
              <Truck className="h-4 w-4 text-blue-400" />
              <span>Proveedores{kind === 'Proveedor' && !isLoading && !error ? ` (${contacts.length})` : ''}</span>
            </button>
          </div>

          <div className="w-full flex-1 md:max-w-md">
            <SearchInput
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              onClear={() => setSearchTerm('')}
              placeholder={`Buscar ${kind.toLowerCase()} por RUT, razón social o código...`}
            />
          </div>
        </div>
      </GlassCard>

      <div className="flex gap-2" role="group" aria-label="Estado de contactos">
        {[true, false].map((active) => (
          <button
            key={String(active)}
            type="button"
            aria-pressed={showActive === active}
            onClick={() => setShowActive(active)}
            className={`rounded-lg border px-4 py-2 text-sm ${showActive === active ? 'border-red-500 text-[var(--cx-ink)]' : 'border-[var(--cx-line)] text-[var(--cx-muted)]'}`}
          >
            {active ? 'Activos' : 'Inactivos'} ({contacts.filter((contact) => Boolean(contact.active) === active).length})
          </button>
        ))}
      </div>

      {/* Contacts Cards Grid */}
      <div className="atelier-directory">
        {isLoading ? (
          <div className="col-span-full py-16 text-center text-sm text-gray-400">
            Cargando {kind.toLowerCase()}s...
          </div>
        ) : error ? null : filteredContacts.length === 0 ? (
          <div className="col-span-full py-16 text-center text-sm text-gray-400">
            No se encontraron {kind.toLowerCase()}s {showActive ? 'activos' : 'inactivos'}.
          </div>
        ) : (
          filteredContacts.map((c) => (
            <GlassCard key={c.id} className="atelier-contact">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <span className="rounded border border-red-500/20 bg-red-600/15 px-2 py-0.5 font-mono text-xs font-bold text-red-400">
                      {c.code}
                    </span>
                    <h3 className="mt-2 truncate text-base font-bold text-[var(--cx-ink)]" title={c.name}>
                      {c.name}
                    </h3>
                  </div>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${
                      c.active
                        ? 'border border-emerald-500/30 bg-emerald-500/20 text-emerald-400'
                        : 'border border-white/10 bg-gray-500/20 text-gray-400'
                    }`}
                  >
                    {c.active ? 'Activo' : 'Inactivo'}
                  </span>
                </div>

                <div className="mt-3 space-y-1.5 text-xs text-gray-600 dark:text-gray-300">
                  <p className="flex items-center gap-2">
                    <span className="font-semibold text-gray-500 dark:text-gray-400">RUT:</span>
                    <span className="font-mono font-medium text-gray-900 dark:text-white">
                      {c.tax_id ? formatRut(c.tax_id) : 'No informado'}
                    </span>
                  </p>
                  {c.email && (
                    <p className="flex items-center gap-2 truncate">
                      <Mail className="h-3.5 w-3.5 flex-shrink-0 text-gray-500 dark:text-gray-400" />
                      <span className="truncate">{c.email}</span>
                    </p>
                  )}
                  {c.phone && (
                    <p className="flex items-center gap-2">
                      <Phone className="h-3.5 w-3.5 flex-shrink-0 text-gray-500 dark:text-gray-400" />
                      <span>{c.phone}</span>
                    </p>
                  )}
                  {c.address && (
                    <p className="flex items-center gap-2 truncate">
                      <MapPin className="h-3.5 w-3.5 flex-shrink-0 text-gray-500 dark:text-gray-400" />
                      <span className="truncate">{c.address}</span>
                    </p>
                  )}
                </div>
              </div>

              <div className="border-gray-200 dark:border-white/8 mt-5 flex items-center justify-between border-t pt-3">
                <button
                  onClick={() => {
                    void handleToggleActive(c);
                  }}
                  className="text-xs text-gray-500 hover:text-gray-900 dark:text-gray-400 dark:hover:text-white transition-colors"
                >
                  {c.active ? 'Desactivar' : 'Activar'}
                </button>
                <button
                  onClick={() => handleOpenEdit(c)}
                  className="inline-flex items-center gap-1 rounded-lg border border-gray-200 bg-gray-100 px-3 py-1 text-xs font-medium text-gray-700 transition-colors hover:bg-gray-200 hover:text-gray-900 dark:border-white/10 dark:bg-white/5 dark:text-gray-300 dark:hover:bg-white/10 dark:hover:text-white"
                >
                  <Edit2 className="h-3 w-3" />
                  <span>Editar</span>
                </button>
              </div>
            </GlassCard>
          ))
        )}
      </div>

      {/* Modal Crear / Editar Contacto */}
      {isModalOpen && (
        <div className="animate-in fade-in fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-md duration-200">
          <div className="glass-card w-full max-w-md rounded-2xl border border-[var(--cx-line)] bg-[var(--cx-panel)] p-6 shadow-2xl">
            <div className="mb-4 flex items-center justify-between border-b border-white/10 pb-4">
              <h3 className="text-base font-bold text-white">
                {editingContact ? `Editar ${kind}: ${editingContact.code}` : `Nuevo ${kind}`}
              </h3>
              <button
                onClick={() => setIsModalOpen(false)}
                aria-label="Cerrar formulario de contacto"
                className="rounded-lg p-1 text-gray-400 hover:bg-white/10 hover:text-white"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {formError && (
              <div className="mb-4 flex items-center gap-2 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-300">
                <ShieldAlert className="h-4 w-4 flex-shrink-0" />
                <span>{formError}</span>
              </div>
            )}

            <form
              onSubmit={(e) => {
                void handleSaveContact(e);
              }}
              className="space-y-4"
            >
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <div className="mb-1 flex items-center justify-between">
                    <label
                      htmlFor="cnt-code"
                      className="block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]"
                    >
                      Código
                    </label>
                    <span className="rounded border border-emerald-500/20 bg-emerald-500/10 px-1.5 py-0.5 text-[10px] font-medium text-emerald-400">
                      {editingContact ? 'Asignado' : 'Automático'}
                    </span>
                  </div>
                  <input
                    id="cnt-code"
                    type="text"
                    value={
                      editingContact
                        ? formData.code
                        : 'El código se generará automáticamente al guardar'
                    }
                    readOnly
                    disabled
                    className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-raised)] px-3 py-2 font-mono text-sm text-gray-300 focus:outline-none cursor-not-allowed opacity-80"
                  />
                </div>
                <div>
                  <label
                    htmlFor="cnt-taxid"
                    className="mb-1 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]"
                  >
                    RUT Chileno *
                  </label>
                  <input
                    id="cnt-taxid"
                    type="text"
                    value={formData.taxId}
                    onChange={(e) => setFormData({ ...formData, taxId: formatRut(e.target.value) })}
                    placeholder="76.123.456-7"
                    className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-raised)] px-3 py-2 font-mono text-sm text-[var(--cx-ink)] focus:outline-none focus:ring-2 focus:ring-red-500/50"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="cnt-name"
                  className="mb-1 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]"
                >
                  Nombre o Razón Social *
                </label>
                <input
                  id="cnt-name"
                  type="text"
                  value={formData.name}
                  onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                  placeholder="ej. Constructora & Montajes del Sur SpA"
                  className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-raised)] px-3 py-2 text-sm text-[var(--cx-ink)] focus:outline-none focus:ring-2 focus:ring-red-500/50"
                  required
                />
              </div>

              <div>
                <label
                  htmlFor="cnt-email"
                  className="mb-1 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]"
                >
                  Correo Electrónico
                </label>
                <input
                  id="cnt-email"
                  type="email"
                  value={formData.email}
                  onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                  placeholder="contacto@empresa.cl"
                  className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-raised)] px-3 py-2 text-sm text-[var(--cx-ink)] focus:outline-none focus:ring-2 focus:ring-red-500/50"
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label
                    htmlFor="cnt-phone"
                    className="mb-1 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]"
                  >
                    Teléfono de Contacto
                  </label>
                  <input
                    id="cnt-phone"
                    type="text"
                    value={formData.phone}
                    onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                    placeholder="+56 9 8765 4321"
                    className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-raised)] px-3 py-2 text-sm text-[var(--cx-ink)] focus:outline-none focus:ring-2 focus:ring-red-500/50"
                  />
                </div>
                <div>
                  <label
                    htmlFor="cnt-address"
                    className="mb-1 block text-xs font-semibold uppercase tracking-wider text-[var(--cx-muted)]"
                  >
                    Dirección u Obra
                  </label>
                  <input
                    id="cnt-address"
                    type="text"
                    value={formData.address}
                    onChange={(e) => setFormData({ ...formData, address: e.target.value })}
                    placeholder="Av. Providencia 1234"
                    className="w-full rounded-lg border border-[var(--cx-line)] bg-[var(--cx-raised)] px-3 py-2 text-sm text-[var(--cx-ink)] focus:outline-none focus:ring-2 focus:ring-red-500/50"
                  />
                </div>
              </div>

              <div className="flex items-center gap-2 pt-1">
                <input
                  type="checkbox"
                  id="cnt-active"
                  checked={formData.active}
                  onChange={(e) => setFormData({ ...formData, active: e.target.checked })}
                  className="h-4 w-4 rounded border-white/20 bg-slate-900 text-red-600 focus:ring-red-500"
                />
                <label htmlFor="cnt-active" className="text-xs text-[var(--cx-muted)]">
                  Contacto activo para presupuestos
                </label>
              </div>

              <div className="flex justify-end gap-3 border-t border-white/10 pt-4">
                <button
                  type="button"
                  onClick={() => setIsModalOpen(false)}
                  className="rounded-lg border border-[var(--cx-line)] bg-[var(--cx-raised)] px-4 py-2 text-xs font-medium text-[var(--cx-ink)] hover:bg-[var(--cx-glow)]"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={saveMutation.isPending}
                  className="rounded-lg border border-red-500/40 bg-gradient-to-r from-red-700 to-red-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-red-950/40 hover:from-red-600 hover:to-red-500 disabled:opacity-50"
                >
                  {saveMutation.isPending
                    ? 'Guardando...'
                    : editingContact
                      ? 'Guardar Cambios'
                      : 'Crear Contacto'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
