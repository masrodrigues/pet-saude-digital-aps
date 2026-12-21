"""Agrega a base oficial sem exportar registros individuais."""
from collections import Counter
from pathlib import Path
from zipfile import ZipFile
import csv

# https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/SINASC/csv/SINASC_2024_csv.zip
root = Path(__file__).resolve().parents[1]
counts = Counter()
with ZipFile(root/'data/SINASC_2024_csv.zip') as z, z.open('SINASC_2024.csv') as f:
    fields = next(f).decode().strip().split(';')
    i,j,k = map(fields.index, ['CODMUNRES','DTNASC','CONSULTAS'])
    for line in f:
        row = line.decode('latin1').strip().split(';')
        if row[i].startswith('43'):
            d = row[j].zfill(8)
            assert d[4:] == '2024' and 1 <= int(d[2:4]) <= 12
            counts[row[i], '2024-'+d[2:4], row[k]] += 1
print(counts.total(), {c:sum(v for (_,_,t),v in counts.items() if t==c) for c in {x[2] for x in counts}})
assert counts.total() and {x[2] for x in counts} <= {'1','2','3','4','9',''}
with (root/'database/prenatal_rs.csv').open('w',newline='') as out:
    writer = csv.writer(out,lineterminator='\n')
    writer.writerow(['ibge','mes','codigo','total'])
    for key,n in sorted(counts.items()):
        writer.writerow([*key,n])
