"""SIA/SUS do RS por competência e município do estabelecimento.
https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/saes/drac/SIA_Procedimento_Amb/csv/sia_procedimentos_ambulatoriais_sus_{ano}_csv.zip
"""
import csv
from collections import Counter
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
CODES = ('0201020050','0301010129')


def ler(ano):
    if ano == 2024:
        with (ROOT/'data/sia_rs_2024/procedimentos.csv').open(encoding='utf-8-sig') as f:
            yield from csv.DictReader(f, delimiter=';')
        return
    with ZipFile(ROOT/f'data/sia{ano}.zip') as z:
        for name in z.namelist():
            if not name.lower().endswith('.csv'):
                continue
            with z.open(name) as f:
                header = next(f).decode('utf-8-sig')
                def linhas():
                    yield header
                    for line in f:
                        if b'0201020050' in line or b'0301010129' in line:
                            yield line.decode('utf8')
                for row in csv.DictReader(linhas(),delimiter=';'):
                    if row['IBGE'].startswith('43') and row['PROCEDIMENTO'][:10] in CODES:
                        yield row


def agregar(ano):
    counts = Counter()
    unidades = Counter()
    for row in ler(ano):
        mes, ibge, codigo = row['ANO_MES'], row['IBGE'], row['PROCEDIMENTO'][:10]
        qtd = Decimal(row['QUANTIDADE'].replace(',','.'))
        if (len(ibge)!=6 or not mes.startswith(str(ano)) or not 1<=int(mes[4:])<=12
                or qtd<0 or qtd!=int(qtd) or codigo not in CODES):
            raise ValueError((mes,ibge,codigo,qtd))
        if ano != 2024:
            unidades[mes[:4]+'-'+mes[4:],ibge,codigo,row['CNES'],row['NOME_FANTASIA']] += int(qtd)
        counts[mes[:4]+'-'+mes[4:], ibge, codigo] += int(qtd)
    totais = [sum(v for (_,_,c),v in counts.items() if c==cod) for cod in CODES]
    print(ano,sorted({m for m,i,c in counts}),totais,flush=True)
    if not all(totais) or (ano==2024 and totais!=[9384,9564]):
        raise ValueError(totais)
    if unidades:
        with (ROOT/f'database/unidades_{ano}.csv').open('w',encoding='utf8',newline='') as f:
            w = csv.writer(f,lineterminator='\n')
            w.writerow(['competencia','ibge','sigtap','cnes','nome','quantidade'])
            for key,v in sorted(unidades.items()):
                w.writerow([*key,v])
    return counts


if __name__=='__main__':
    import sys
    for ano in map(int,sys.argv[1:]):
        counts = agregar(ano)
        with (ROOT/f'database/sia_serie_{ano}.csv').open('w',newline='') as out:
            w = csv.writer(out,lineterminator='\n')
            w.writerow(['mes','ibge','codigo','total'])
            for key,v in sorted(counts.items()):
                w.writerow([*key,v])
