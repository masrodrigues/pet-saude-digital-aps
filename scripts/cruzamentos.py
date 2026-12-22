"""Exporta apenas contagens. Os registros de nascimento ficam em memória."""
from collections import Counter
import csv
import json
from pathlib import Path
import sqlite3
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT/'database'
REG = {f['id']: f['properties']['regiao'] for f in json.loads((ROOT/'mapas/municipios.geojson').read_bytes())['features']}
SQL = (BASE/'sinasc_analises.sql').read_text(encoding='utf8').split('FROM Real_Nascimento')[0]
SQL = SQL.replace('SELECT CASE','SELECT ibge_res, competencia, CASE') + """
FROM Real_Nascimento)
SELECT ibge_res, competencia, grupo, count(*), count(evento), sum(evento)
FROM base GROUP BY ibge_res, competencia, grupo"""
FLAGS = (BASE/'qualidade.sql').read_text(encoding='utf8')
FLAGS = FLAGS.split(' NOT (competencia')[0].rstrip().rstrip(',').replace(' SELECT',' SELECT ibge_res,competencia,') + """
 FROM Real_Nascimento)
SELECT ibge_res, competencia, COUNT(*) AS total,""" + FLAGS.split('COUNT(*) AS total,')[1].split(' SUM(mes_div)')[0].strip().rstrip(',').replace('GREATEST','MAX') + ' FROM flags GROUP BY ibge_res, competencia'


def registros(ano):
    with ZipFile(ROOT/f'data/SINASC_{ano}_csv.zip') as z, z.open(f'SINASC_{ano}.csv') as f:
        header = next(f).decode('utf-8-sig').replace('"','').strip().split(';')
        indices = [header.index(c) for c in 'CODMUNRES DTNASC IDADEMAE ESCMAE SEXO PARTO SEMAGESTAC PESO APGAR5'.split()]
        for line in f:
            if b';43' not in line and b';"43' not in line:
                continue
            row = next(csv.reader([line.decode('latin1')],delimiter=';'))
            city,d,age,edu,sex,via,weeks,weight,apgar = [row[i].strip() for i in indices]
            if not city.startswith('43'):
                continue
            if city not in REG or d[-4:]!=str(ano):
                raise ValueError((city,d))
            yield (city,f'{ano}-{d[-6:-4]}',int(age) if age else None,edu,sex,
                   {'1':'Vaginal','2':'Cesáreo','9':'Não informado','':'Não informado'}.get(via,via),
                   int(weeks) if weeks else None,int(weight) if weight else None,
                   apgar.zfill(2) if apgar else None)


def gerar():
    db = sqlite3.connect(':memory:')
    db.execute('CREATE TABLE Real_Nascimento(ibge_res,competencia,idade_mae,escolaridade_codigo,sexo,parto,semanas,peso_g,apgar5_original)')
    arquivos = [BASE/'cruzamentos_local.sqlite', BASE/'cruzamentos_rs.sqlite']
    local,publico = bancos = [sqlite3.connect(str(p)+'.tmp') for p in arquivos]
    for con in bancos:
        con.executescript('DROP TABLE IF EXISTS Cruzamento; DROP TABLE IF EXISTS Resumo; CREATE TABLE Cruzamento(analise,ibge_res,competencia,grupo,nascimentos,validos,casos);')
    with (BASE/'sinasc_serie.csv').open() as f:
        totais = {(r['ibge'],r['mes']):int(r['total']) for r in csv.DictReader(f)}
    for ano in [2024,2023,2025,2026]:
        db.execute('DELETE FROM Real_Nascimento')
        db.executemany('INSERT INTO Real_Nascimento VALUES(?,?,?,?,?,?,?,?,?)',registros(ano))
        resumo = db.execute(FLAGS)
        cols = [x[0] for x in resumo.description]
        rows = resumo.fetchall()
        assert {(r[0],r[1]):r[2] for r in rows} == {k:v for k,v in totais.items() if k[1][:4]==str(ano)}
        print(ano,len(rows),flush=True)
        for con in bancos:
            con.execute('CREATE TABLE IF NOT EXISTS Resumo('+','.join(cols)+')')
        def gravar(tabela,linhas,analise=None):
            grupos = {}
            for city,mes,*rest in linhas:
                key = (REG[city],str(ano)+'-01')
                if analise:
                    key = (analise,*key,rest.pop(0))
                acc = grupos.setdefault(key,[0]*len(rest))
                for i,n in enumerate(rest):
                    acc[i] += n or 0
            stmt = f'INSERT INTO {tabela} VALUES('+','.join('?'*(len(linhas[0])+int(bool(analise))))+')'
            local.executemany(stmt,[(analise,*r) for r in linhas] if analise else linhas)
            if analise!='municipio':
                publico.executemany(stmt,[(*k,*v) for k,v in grupos.items()])
        if ano!=2024:
            gravar('Resumo',rows)
        for chave in ['escola','parto','idade','gestacao','municipio']:
            linhas = db.execute(SQL,{'analise':chave}).fetchall()
            resultados = tuple(sum(r[i] or 0 for r in linhas if r[2] is not None) for i in (4,5))
            print(chave,resultados,flush=True)
            if ano!=2024:
                gravar('Cruzamento',linhas,chave)
    for con,p in zip(bancos,arquivos):
        con.execute('CREATE INDEX idx ON Cruzamento(analise,ibge_res,competencia)')
        con.commit()
        con.close()
        Path(str(p)+'.tmp').replace(p)


if __name__=='__main__':
    gerar()
