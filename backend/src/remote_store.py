"""Desktop proxy: database credentials and SQL never leave the server."""
import json
import os
import tempfile
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request,build_opener,HTTPSHandler,HTTPHandler,HTTPRedirectHandler
from wire import encode,decode
from user_notices import ConnectionUnavailable,uncertain_connection_message


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None


class RemoteStore:
    remote=True

    def __init__(self,url,cache_path):
        parsed=urlparse(url)
        if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError('El servidor debe ser una dirección HTTPS, sin credenciales ni parámetros.')
        self.url=url.rstrip('/');self.path=Path(cache_path);self.actor=None;self.token=None;self.revision=None
        self._request_runner=None
        self.opener=build_opener(HTTPSHandler(),HTTPHandler(),NoRedirect())

    def request(self,path,payload):
        headers={'Content-Type':'application/json','User-Agent':'SEFEL Desktop'}
        if self.token:headers['Authorization']='Bearer '+self.token
        if self.revision is not None:headers['If-Match']=self.revision
        request=Request(self.url+path,data=json.dumps(encode(payload)).encode(),headers=headers,method='POST')
        exchange=lambda:self._exchange(request)
        value,revision=self._request_runner(exchange) if self._request_runner else exchange()
        if revision is not None:self.revision=revision
        return value

    def set_request_runner(self,runner):
        self._request_runner=runner

    def _exchange(self,request):
        try:
            with self.opener.open(request,timeout=15) as response:
                try:value=decode(json.loads(response.read(30_000_001)))
                except (ValueError,TypeError):raise ValueError('El servidor devolvió una respuesta inválida. Actualiza la vista antes de repetir una operación de guardado.') from None
                return value,response.headers.get('X-SEFEL-Revision')
        except HTTPError as exc:
            try:message=json.loads(exc.read(2048)).get('detail','La operación fue rechazada.')
            except (ValueError,TypeError):message='La operación fue rechazada.'
            if exc.code>=500:raise ConnectionUnavailable('El servidor no pudo completar o confirmar la operación. Actualiza antes de repetir un guardado; si persiste, contacta al administrador.') from None
            if exc.code in (401,403):raise PermissionError(str(message)) from None
            raise ValueError(str(message)) from None
        except (URLError,TimeoutError,OSError):
            raise ConnectionUnavailable(uncertain_connection_message()) from None

    def probe_health(self):
        try:
            opener=build_opener(HTTPSHandler(),HTTPHandler(),NoRedirect())
            request=Request(self.url+'/health',headers={'User-Agent':'SEFEL Desktop'},method='GET')
            with opener.open(request,timeout=4) as response:
                data=json.loads(response.read(4096))
                return isinstance(data,dict) and data.get('service')=='SEFEL'
        except (OSError,ValueError,TypeError):
            return False

    def has_users(self):return True  # Provisioning is never exposed on the network.

    def login(self,name,password):
        result=self.request('/v1/login',{'name':name,'password':password})
        self.token=result['token'];self.actor=result['account']
        self.request('/v1/call',{'method':'role','args':[],'kwargs':{}})

    def logout(self):
        try:
            if self.token:self.request('/v1/logout',{})
        finally:self.token=None;self.actor=None

    def allowed(self,permission='business'):
        return self.request('/v1/call',{'method':'allowed','args':[permission],'kwargs':{}}) if self.token else False

    def guard(self,permission='business'):
        if not self.allowed(permission):raise PermissionError('Tu perfil no tiene permiso para esta operación.')

    def close(self):self.token=None;self.actor=None

    def backup(self,path):
        destination=Path(path)
        if destination.resolve()==self.path.resolve():raise ValueError('Selecciona un archivo de respaldo diferente de la base local.')
        content=self.request('/v1/call',{'method':'backup','args':[],'kwargs':{}})
        if not isinstance(content,bytes) or not content.startswith(b'SQLite format 3\x00'):raise ValueError('El servidor no devolvió un respaldo válido.')
        temporary=None
        try:
            with tempfile.NamedTemporaryFile(dir=destination.parent,prefix='.sefel-backup-',suffix='.tmp',delete=False) as file:
                temporary=Path(file.name);file.write(content);file.flush();os.fsync(file.fileno())
            os.replace(temporary,destination)
        finally:
            if temporary is not None:temporary.unlink(missing_ok=True)

    def __getattr__(self,name):
        if name.startswith('_') or name in ('db','rows','create_admin'):raise AttributeError(name)
        def operation(*args,**kwargs):
            return self.request('/v1/call',{'method':name,'args':list(args),'kwargs':kwargs})
        return operation
