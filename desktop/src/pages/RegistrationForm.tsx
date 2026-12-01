import { useRef, useState, type FormEvent } from 'react';
import { registerWorker } from '../services/api';
import { formatRut, validateRut } from '../utils/rut';

const registrationRut = /^(?:[0-9]{1,8}|[0-9]{1,2}(?:\.[0-9]{3}){2})-[0-9kK]$/;
const registrationEmail =
  /^[A-Za-z0-9_+%'-]+(?:\.[A-Za-z0-9_+%'-]+)*@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}$/;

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
    const rut = read('rut').trim();
    const firstName = read('first_name').trim();
    const lastName = read('last_name').trim();
    const email = read('email').trim();
    const password = read('password');
    if (!registrationRut.test(rut)) {
      setError('Escribe el RUT con guion y dígito verificador, por ejemplo 22217165-2.');
      return;
    }
    if (!validateRut(rut)) {
      setError('Revisa el RUT y su dígito verificador.');
      return;
    }
    for (const [label, name] of [['Nombres', firstName], ['Apellidos', lastName]]) {
      if ((name.match(/\p{L}/gu)?.length ?? 0) < 2 || Array.from(name).length > 100) {
        setError(`${label}: ingresa al menos dos letras y hasta 100 caracteres.`);
        return;
      }
    }
    if (email.length > 180 || !registrationEmail.test(email) || !/[A-Za-z]/.test(email.split('@')[0])) {
      setError('Ingresa un correo válido, por ejemplo nombre@empresa.cl.');
      return;
    }
    if (Array.from(password).length < 14 || Array.from(password).length > 128) {
      setError('La contraseña debe tener entre 14 y 128 caracteres.');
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
        rut: formatRut(rut),
        password,
        first_name: firstName,
        last_name: lastName,
        email,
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
    <form noValidate className="space-y-3 text-sm" onSubmit={(event) => void submit(event)}>
      <h2 className="text-lg font-semibold">Registro de trabajador</h2>
      <p>Envía tus datos para que Administración revise tu solicitud.</p>
      {error && (
        <p role="alert" className="rounded-lg border border-red-500/40 p-3 text-red-700 dark:text-red-300">
          {error}
        </p>
      )}
      {message ? (
        <section role="status" className="space-y-1 rounded-lg border p-4">
          <h3 className="font-semibold">Datos de registro recibidos</h3>
          <p>{message}</p>
        </section>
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
            <input
              className="block w-full rounded p-2"
              name="rut"
              placeholder="22217165-2"
              required
              maxLength={15}
            />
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
