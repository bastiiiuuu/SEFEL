from contextlib import closing, contextmanager
from socket import AF_INET, SOCK_STREAM, socket
from threading import Thread
from time import monotonic, sleep

import httpx
import uvicorn


@contextmanager
def loopback_client(app):
    with closing(socket(AF_INET, SOCK_STREAM)) as listener:
        listener.bind(('127.0.0.1', 0))
        listener.listen()
        host, port = listener.getsockname()
        service = uvicorn.Server(uvicorn.Config(app, lifespan='off', access_log=False, log_level='warning'))
        thread = Thread(target=service.run, kwargs={'sockets': [listener]}, daemon=True)
        thread.start()
        try:
            deadline = monotonic() + 10
            while not service.started:
                if not thread.is_alive() or monotonic() >= deadline:
                    raise RuntimeError('La API de ensayo no inició')
                sleep(0.02)
            with httpx.Client(base_url=f'http://{host}:{port}', timeout=60, trust_env=False) as client:
                yield client
        finally:
            service.should_exit = True
            thread.join(timeout=10)
            if thread.is_alive():
                raise RuntimeError('La API de ensayo no terminó')


def streamed(data):
    for offset in range(0, len(data), 65536):
        yield data[offset:offset + 65536]
