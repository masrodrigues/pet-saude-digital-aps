"""Importa as linhas estaduais publicadas, sem somar pessoas entre municípios ou meses."""
import csv
import re
from pathlib import Path

CODIGOS = {'02.01.02.005-0':'Triagem neonatal', '03.01.01.012-9':'Consulta puerperal'}


def ler(path):
    with path.open(encoding='utf-8-sig') as f:
        rows = list(csv.reader(f,delimiter=';'))
    header = next(i for i,r in enumerate(rows) if r and r[0]=='UF')
    meta = ' '.join(r[0] for r in rows[:header] if r)
    codigos = [c for c in CODIGOS if c in meta]
    if len(codigos)!=1 or 'Quantidade de Pessoas com Procedimentos realizados' not in meta:
        raise ValueError(path)
    codigo = codigos[0]
    if ('Faixa Etária: Menor de 1 ano' in meta) != (codigo=='02.01.02.005-0'):
        raise ValueError('Confira a faixa etária')
    if 'Estado: Rio Grande do Sul' not in meta or rows[header+1][0]!='Total':
        raise ValueError('Esperado total estadual do RS')
    campos = rows[header]
    periodos = [i for i,x in enumerate(campos) if re.fullmatch(r'\d{2}/202\d',x)]
    if not periodos or campos[-1]!='Total':
        raise ValueError(campos)
    ano = campos[periodos[0]][3:]
    esperado = [f'{i:02}/{ano}' for i in range(1,len(periodos)+1)]
    if [campos[i] for i in periodos]!=esperado:
        raise ValueError('Exporte um ano por vez desde janeiro')
    for i in periodos+[len(campos)-1]:
        yield (ano,CODIGOS[codigo],campos[i],len(periodos)),int(rows[header+1][i])


if __name__=='__main__':
    import sys
    arquivos = [Path(p) for p in sys.argv[1:]]
    if not arquivos:
        raise SystemExit('Informe os caminhos dos relatórios SIAPS do RS.')
    dest = Path(__file__).resolve().parents[1]/'database/siaps_serie.csv'
    dados = {}
    if dest.exists():
        with dest.open(encoding='utf8') as f:
            for r in csv.DictReader(f):
                dados[r['ano'],r['indicador'],r['periodo'],int(r['meses'])]=int(r['pessoas'])
    for path in arquivos:
        novos = dict(ler(path))
        ano,indicador,_,_ = next(iter(novos))
        dados = {k:v for k,v in dados.items() if k[:2]!=(ano,indicador)}
        dados.update(novos)
    with dest.open('w', encoding='utf8',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['ano','indicador','periodo','meses','pessoas'])
        for k,v in sorted(dados.items()):
            w.writerow([*k,v])
