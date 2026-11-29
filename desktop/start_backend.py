"""Compatibilidad con el lanzador local de desarrollo de SEFEL."""
from pathlib import Path
from runpy import run_path
import sys


if __name__ == '__main__':
    runner = Path(__file__).resolve().parents[1] / 'backend' / 'tools' / 'local_backend.py'
    if len(sys.argv) == 1:
        sys.argv.append('serve')
    run_path(str(runner), run_name='__main__')
