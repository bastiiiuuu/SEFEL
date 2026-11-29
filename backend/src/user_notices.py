import ctypes
import sys


class ConnectionUnavailable(ValueError):
    pass


def keyboard_locks():
    if sys.platform != 'win32':
        return {name: None for name in ('Mayús', 'Num', 'Despl')}
    try:
        return {name: bool(ctypes.windll.user32.GetKeyState(key) & 1)
                for name, key in (('Mayús', 0x14), ('Num', 0x90), ('Despl', 0x91))}
    except (AttributeError, OSError):
        return {name: None for name in ('Mayús', 'Num', 'Despl')}


def keyboard_message(states):
    return '  |  '.join('Bloq '+name+': '+('no disponible' if value is None else 'ACTIVO' if value else 'inactivo')
                        for name, value in states.items())


def uncertain_connection_message():
    return ('No se pudo confirmar la respuesta del servidor. Revisa la conexión. '
            'Si estabas guardando, actualiza la vista antes de repetir: el servidor pudo '
            'recibir la operación aunque se perdiera la respuesta. No se activó el modo local.')
