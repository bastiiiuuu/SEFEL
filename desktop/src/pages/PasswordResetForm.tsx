import { useRef, useState, type FormEvent } from 'react';
import { redeemPasswordReset } from '../services/api';

export function PasswordResetForm({ onBack }: { onBack: () => void }) {
  const inFlight = useRef(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (inFlight.current) return;
    const form = event.currentTarget;
    const data = new FormData(form);
    const code = String(data.get('code') ?? '').trim();
    const password = String(data.get('password') ?? '');
    if (password.length < 14 || password.length > 128 || password !== data.get('confirm')) { setMessage('La contraseña debe tener entre 14 y 128 caracteres y coincidir con la confirmación.'); return; }
    inFlight.current = true; setBusy(true); setMessage('');
    try { await redeemPasswordReset(code, password); form.reset(); setMessage('Contraseña actualizada. Ya puede iniciar sesión.'); }
    catch (error) { setMessage(error instanceof Error ? `${error.message} Si la respuesta se perdió, intente iniciar sesión con la nueva contraseña antes de solicitar otro código.` : 'No se pudo confirmar el cambio. Intente iniciar sesión con la nueva contraseña.'); }
    finally { inFlight.current = false; setBusy(false); }
  }
  return <form onSubmit={event => { void submit(event); }} className="space-y-3">
    <p>Ingrese el código entregado por Administración.</p>
    <label htmlFor="reset-code">Código de restablecimiento</label>
    <input id="reset-code" name="code" type="password" autoComplete="one-time-code" required maxLength={128} className="block w-full rounded border border-[var(--cx-line)] bg-[var(--cx-panel)] p-2 text-[var(--cx-ink)]" />
    <label htmlFor="reset-password">Nueva contraseña</label>
    <input id="reset-password" name="password" type="password" autoComplete="new-password" required minLength={14} maxLength={128} className="block w-full rounded border border-[var(--cx-line)] bg-[var(--cx-panel)] p-2 text-[var(--cx-ink)]" />
    <label htmlFor="reset-confirm">Confirmar contraseña</label>
    <input id="reset-confirm" name="confirm" type="password" autoComplete="new-password" required minLength={14} maxLength={128} className="block w-full rounded border border-[var(--cx-line)] bg-[var(--cx-panel)] p-2 text-[var(--cx-ink)]" />
    {message && <p role="status">{message}</p>}
    <button type="submit" disabled={busy} className="rounded bg-red-700 px-3 py-2 text-white">Restablecer contraseña</button>
    <button type="button" disabled={busy} onClick={onBack} className="ml-3 underline">Volver</button>
  </form>;
}
