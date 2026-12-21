"""Testes dos arquivos agregados, sem conexão com os portais."""
import csv
from pathlib import Path
import unittest

BASE = Path(__file__).resolve().parents[1]/'database'


def dados(nome):
    with (BASE/nome).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


class TestSeries(unittest.TestCase):
    def test_sia(self):
        for ano, metas in [(2023,[13849,15193]),(2024,[9384,9564]),
                           (2025,[9315,10701]),(2026,[4174,5675])]:
            rows = dados(f'sia_serie_{ano}.csv')
            self.assertEqual(len({(r['ibge'],r['mes'],r['codigo']) for r in rows}),len(rows))
            for codigo,meta in zip(['0201020050','0301010129'],metas):
                recorte = [r for r in rows if r['codigo']==codigo]
                self.assertEqual(sum(int(r['total']) for r in recorte),meta)
                self.assertEqual({r['mes'] for r in recorte},
                                 {f'{ano}-{m:02}' for m in range(1,7 if ano==2026 else 13)})

    def test_pntn(self):
        rows = dados('pntn_serie.csv')
        self.assertEqual([r['ano'] for r in rows],['2023','2024','2025'])
        for r,cobertura,prazo in zip(rows,[75.21,74.42,76.44],[74.25,71.68,76.54]):
            n = int(r['triados'])
            self.assertEqual(round(100*n/int(r['nascimentos_pntn']),2),cobertura)
            self.assertEqual(round(100*int(r['dias_3_5'])/n,2),prazo)

    def test_sisvan(self):
        rows = dados('sisvan_serie.csv')
        for ano in {r['ano'] for r in rows}:
            recorte = [r for r in rows if r['ano']==ano]
            self.assertEqual(len(recorte),30)
            self.assertEqual(len({r['regiao'] for r in recorte}),30)
            self.assertTrue(all(0<=int(r['ame'])<=int(r['acompanhados']) for r in recorte))

    def test_siaps(self):
        rows = dados('siaps_serie.csv')
        totais = {r['indicador']:int(r['pessoas']) for r in rows
                  if r['ano']=='2024' and r['periodo']=='Total'}
        self.assertEqual(totais,{'Consulta puerperal':42274,'Triagem neonatal':32626})
        for r in rows:
            if r['periodo']=='Total':
                meses = [m for m in rows if m['indicador']==r['indicador']
                         and m['ano']==r['ano'] and m['periodo']!='Total']
                self.assertEqual(len(meses),int(r['meses']))
                self.assertLessEqual(max(int(m['pessoas']) for m in meses),int(r['pessoas']))
