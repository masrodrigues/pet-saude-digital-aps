"""Entrada da demonstração gratuita, sem acesso ao banco local."""
from pathlib import Path
import runpy

runpy.run_path(str(Path(__file__).parent / 'app' / 'app.py'), init_globals={'DEMO': True})
