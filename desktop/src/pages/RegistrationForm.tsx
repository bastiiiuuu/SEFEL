import { useRef, useState, type FormEvent } from 'react';
import { registerWorker } from '../services/api';
import { validateRut } from '../utils/rut';

export function RegistrationForm({
  capsLock,
  numLock,
  onBack,
}: {
  capsLock: boolean | null;
  numLock: boolean | null;
  onBack: () => void;
}) {
  const inFlight = useRef(false);
  const [busy, setBusy] = useState(false);
  const [visible, setVisible] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (inFlight.current) return;
    const form = event.currentTarget;
    const fields = new FormData(form);
    const read = (key: string) => String(fields.get(key) ?? '');
    setError('');
    const rut = read('rut');
    const password = read('password');
    if (!validateRut(rut)) {
      setError('Revisa el RUT y su dígito verificador.');
      return;
    }
    if (read('confirmation') !== password) {
      setError('Las contraseñas no coinciden.');
      return;
    }
    inFlight.current = true;
    setBusy(true);
    try {
      const result = await registerWorker({
        rut,
        password,
        invitation: read('invitation').trim(),
        first_name: read('first_name'),
        last_name: read('last_name'),
        email: read('email'),
      });
      form.reset();
      setMessage(result.message);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'No fue posible enviar la solicitud.');
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  }

  return (
    <form className="space-y-3 text-sm" onSubmit={(event) => void submit(event)}>
      <h2 className="text-lg font-semibold">Registro de trabajador</h2>
      <p>Usa la invitación que te entregó Administración.</p>
      {message ? (
        <p role="status">{message}</p>
      ) : (
        <fieldset disabled={busy} className="grid grid-cols-2 gap-3">
          <label>
            Nombres
            <input
              className="block w-full rounded p-2"
              name="first_name"
              required
              maxLength={100}
              autoComplete="given-name"
            />
          </label>
          <label>
            Apellidos
            <input
              className="block w-full rounded p-2"
              name="last_name"
              required
              maxLength={100}
              autoComplete="family-name"
            />
          </label>
          <label>
            RUT
            <input className="block w-full rounded p-2" name="rut" required maxLength={15} />
          </label>
          <label>
            Correo
            <input
              className="block w-full rounded p-2"
              name="email"
              type="email"
              required
              maxLength={180}
              autoComplete="email"
            />
          </label>
          <label className="col-span-2">
            Invitación
            <input
              className="block w-full rounded p-2"
              name="invitation"
              required
              minLength={32}
              maxLength={80}
              autoComplete="off"
            />
          </label>
          <label>
            Contraseña
            <input
              className="block w-full rounded p-2"
              name="password"
              type={visible ? 'text' : 'password'}
              required
              minLength={14}
              maxLength={128}
              autoComplete="new-password"
            />
          </label>
          <label>
            Confirmar contraseña
            <input
              className="block w-full rounded p-2"
              name="confirmation"
              type={visible ? 'text' : 'password'}
              required
              minLength={14}
              maxLength={128}
              autoComplete="new-password"
            />
          </label>
          <button
            type="button"
            className="text-left underline"
            onClick={() => setVisible(!visible)}
          >
            {visible ? 'Ocultar contraseñas' : 'Mostrar contraseñas'}
          </button>
          <div aria-live="polite">
            {capsLock && <p>Bloq Mayús activado</p>}
            {numLock !== null && <p>Bloq Num {numLock ? 'activado' : 'desactivado'}</p>}
          </div>
          {error && (
            <p role="alert" className="col-span-2 text-red-600 dark:text-red-300">
              {error}
            </p>
          )}
          <button className="col-span-2 rounded-lg bg-[#a6252d] p-2 text-white" type="submit">
            {busy ? 'Enviando…' : 'Enviar solicitud'}
          </button>
        </fieldset>
      )}
      <button type="button" disabled={busy} className="underline" onClick={onBack}>
        Volver al inicio de sesión
      </button>
    </form>
  );
}
