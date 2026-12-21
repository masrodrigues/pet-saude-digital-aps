"""Recria a série do RS a partir dos ZIPs oficiais do SINASC em data/."""
from collections import Counter, defaultdict
import csv
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
# https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/SINASC/csv/SINASC_{ano}_csv.zip
def agregar(ano):
    grupos = defaultdict(Counter)
    with ZipFile(ROOT/f'data/SINASC_{ano}_csv.zip') as z, z.open(f'SINASC_{ano}.csv') as f:
        campos = next(f).decode('utf-8-sig').replace('"','').strip().split(';')
        i,j,k,l,m = map(campos.index, ['CODMUNRES','DTNASC','CONSULTAS','PARTO','PESO'])
        # Ler apenas os campos iniciais, anteriores a qualquer texto livre.
        for linha in f:
            row = linha.split(b';', max(i,j,k,l,m)+1)
            ibge = row[i].strip(b'"')
            if not ibge.startswith(b'43'):
                continue
            data = datetime.strptime(row[j].strip(b'"').decode().zfill(8), '%d%m%Y')
            if data.year != ano or len(ibge)!=6:
                raise ValueError('Verifique ano e município')
            g = grupos[ibge.decode(), data.strftime('%Y-%m')]
            g['total'] += 1
            c = row[k].strip(b'"').decode()
            g['pn'+(c if c in ('1','2','3','4') else '9')] += 1
            parto = row[l].strip(b'"')
            g['partos_validos'] += parto in (b'1',b'2')
            g['cesareas'] += parto == b'2'
            peso = row[m].strip(b'"')
            if peso.isdigit() and 0 < int(peso) < 9999:
                g['pesos_validos'] += 1
                g['baixo_peso'] += int(peso)<2500
    print(ano,len({i for i,j in grupos}),sorted(Counter({d:sum(g['total'] for (i,j),g in grupos.items() if j==d) for d in {j for i,j in grupos}}).items()),sum(g['total'] for g in grupos.values()),flush=True)
    return grupos

if __name__ == '__main__':
    dados = {}
    for ano in range(2023,2027):
        dados.update(agregar(ano))
    with (ROOT/'database/sinasc_serie.csv').open('w', newline='') as out:
        w = csv.writer(out,lineterminator='\n')
        cols = 'total pn1 pn2 pn3 pn4 pn9 partos_validos cesareas pesos_validos baixo_peso'.split()
        w.writerow(['ibge','mes',*cols])
        for key,g in sorted(dados.items()):
            assert sum(g[c] for c in cols[1:6]) == g['total']
            w.writerow([*key,*(g[c] for c in cols)])
