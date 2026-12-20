"""Bounded public-category reader. No changes to SEFEL business prices."""
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.robotparser import RobotFileParser

from sodimac_catalog_parse import parse_catalog

USER_AGENT = 'SEFEL-Academico/1.0'
HOST = 'https://www.sodimac.cl'
CATEGORIES = {
    'construccion': HOST + '/sodimac-cl/lista/CATG10731/Materiales-de-Construccion',
    'ferreteria': HOST + '/sodimac-cl/lista/CATG36220/Ferreteria',
    'herramientas': HOST + '/sodimac-cl/lista/CATG36264/Herramientas-y-maquinas',
    'pinturas': HOST + '/sodimac-cl/lista/CATG36265/Pinturas',
    'gasfiteria': HOST + '/sodimac-cl/lista/CATG36263/Gasfiteria',
    'electricidad': HOST + '/sodimac-cl/lista/CATG36582/Electricidad',
}
MAX_PAGE_BYTES = 8_000_000
MAX_PAGES_PER_CATEGORY = 3


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch(url, limit):
    valid_page = any(re.fullmatch(re.escape(base) + r'\?page=(?:[2-9]|[1-9][0-9]{1,3})', url) for base in CATEGORIES.values())
    if url not in {HOST + '/robots.txt', *CATEGORIES.values()} and not valid_page:
        raise ValueError('Fuente no autorizada.')
    request = Request(url, headers={'User-Agent': USER_AGENT, 'Accept': 'text/html,text/plain'})
    try:
        with build_opener(_NoRedirect()).open(request, timeout=20) as response:
            if response.status != 200:
                raise ValueError('Fuente no disponible.')
            content = response.read(limit + 1)
    except HTTPError as exc:
        raise ValueError(f'La fuente respondió HTTP {exc.code}; no se actualizó el catálogo.') from None
    if len(content) > limit:
        raise ValueError('La respuesta excede el límite permitido.')
    return content.decode('utf-8')


def refresh(path, categories=tuple(CATEGORIES), fetcher=fetch):
    """Replace cache atomically after all requested pages are valid.

    Reads up to three pages per category; coverage remains explicitly partial.
    """
    if not categories or any(category not in CATEGORIES for category in categories):
        raise ValueError('Selecciona una categoría disponible.')
    robots = RobotFileParser()
    robots.parse(fetcher(HOST + '/robots.txt', 1_000_000).splitlines())
    products = {}
    for category in categories:
        url = CATEGORIES[category]
        if not robots.can_fetch(USER_AGENT, url):
            raise PermissionError('La fuente no autoriza la consulta automatizada de esta categoría.')
        for page in range(1, MAX_PAGES_PER_CATEGORY + 1):
            page_url = url if page == 1 else f'{url}?page={page}'
            if not robots.can_fetch(USER_AGENT, page_url):
                raise PermissionError('La fuente no autoriza la consulta automatizada de esta página.')
            rows = parse_catalog(fetcher(page_url, MAX_PAGE_BYTES))
            if not rows:
                raise ValueError('La fuente no devolvió productos utilizables; se conserva el catálogo anterior.')
            for item in rows:
                products[item['url']] = item
    result = {'observed_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
              'categories': list(categories), 'coverage': 'muestra_parcial', 'pages_per_category': MAX_PAGES_PER_CATEGORY, 'products': list(products.values())}
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=destination.parent, delete=False) as file:
        temporary = Path(file.name)
        try:
            json.dump(result, file, ensure_ascii=False)
            file.flush()
            os.fsync(file.fileno())
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.replace(temporary, destination)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    return result
