"""Importação da edição RS 2024. Sem argumentos, valida em SQLite na memória."""
import csv
import hashlib
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[1]
downloads = Path.home() / 'Downloads'
paths = {
    'sinasc_rs_2024': downloads / 'Canal_Biblico/projeto_saude_materno_infantil/SINASC_RS_2024_CLASSIFICADO.csv',
    'triagem_rs_2024': downloads / 'praticas-assistenciais_procedimento_1797120809592.csv',
    'puerperio_rs_2024': downloads / 'praticas-assistenciais_procedimento_1797121233041.csv',
}


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def read_data():
    births, procedures, cities = [], [], {}
    with paths['sinasc_rs_2024'].open(encoding='utf-8-sig') as stream:
        for r in csv.DictReader(stream):
            day = datetime.strptime(r['DTNASC'], '%d%m%Y').date().isoformat()
            city = r['CODMUNRES']
            check(day.startswith('2024-') and city.startswith('43') and len(city)==6, 'Recorte SINASC')
            cities[city] = None
            births.append(('sinasc_rs_2024', r['CONTADOR'], city, day, day[:7],
                r['IDADEMAE'] or None, r['ESCMAE'] or None, r['SEXO'] or None,
                *[int(float(r[k])) if r[k] else None for k in ('SEMAGESTAC','PESO')],
                r['APGAR5'] or None, *[r['CLASSIFICACAO_'+k] for k in ('GESTACIONAL','PARTO','PESO','APGAR5')]))
    check(len(births)==111988 and len(cities)==497, 'Volume SINASC inesperado')
    for source, code, count, total in [('triagem_rs_2024','02.01.02.005-0',357,32626),
                                       ('puerperio_rs_2024','03.01.01.012-9',425,42274)]:
        with paths[source].open(encoding='utf-8-sig') as stream:
            rows = list(csv.reader(stream, delimiter=';'))
        check(code in rows[13][0] and rows[15][3:]==[f'{i:02}/2024' for i in range(1,13)]+['Total'], source)
        data = rows[16:-4]
        check(len(data)==count+1 and data[0][0]=='Total' and int(data[0][-1])==total, source)
        for row in data:
            city = row[1] or 'RS'
            if city!='RS':
                check(city in cities and cities[city] in (None,row[2]), 'Município divergente')
                cities[city] = row[2]
            check(len(row)==16, 'Colunas SIAPS')
            for i, value in enumerate(row[3:],1):
                period = '2024' if i==13 else f'2024-{i:02}'
                procedures.append((source, ''.join(c for c in code if c.isdigit()), city, period, int(value)))
    return [('Real_Municipio',list(cities.items())),('Real_Nascimento',births),('Real_SIAPS',procedures)]


def main():
    sources = [(key,p.name,hashlib.sha256(p.read_bytes()).hexdigest()) for key,p in paths.items()]
    tables = read_data()
    mysql = '--mysql' in sys.argv
    if mysql:
        import pymysql
        env = dict(line.split('=',1) for line in (root/'.env').read_text().splitlines() if '=' in line and not line.startswith('#'))
        db = pymysql.connect(host='127.0.0.1',user=env['MYSQL_USER'],password=env['MYSQL_PASSWORD'],
                             database='pet_saude_puerperio',charset='utf8mb4')
    else:
        db = sqlite3.connect(':memory:')
        db.execute('PRAGMA foreign_keys=ON')
    try:
        cur = db.cursor()
        for sql in (root/'database/reais.sql').read_text(encoding='utf8').split(';'):
            if sql.strip():
                cur.execute(sql.replace('CREATE VIEW IF NOT EXISTS','CREATE OR REPLACE VIEW') if mysql else sql)
        cur.execute('SELECT fonte,arquivo,sha256 FROM Real_Fonte')
        existing = cur.fetchall()
        if existing:
            check(set(existing)==set(sources),'Versão diferente. Carga cancelada.')
        else:
            for table, rows in [('Real_Fonte (fonte,arquivo,sha256)',sources)]+tables:
                marks = ','.join(['%s' if mysql else '?']*len(rows[0]))
                cur.executemany(f'INSERT INTO {table} VALUES ({marks})',rows)
        for table, rows in tables:
            cur.execute(f'SELECT COUNT(*) FROM {table}')
            check(cur.fetchone()[0]==len(rows),table)
            print(table,len(rows))
        cur.execute('SELECT COUNT(*),SUM(nascidos_residentes),COUNT(pessoas_triagem),COUNT(pessoas_consulta) FROM Real_RS_2024_Mensal')
        check(tuple(cur.fetchone())==(5964,111988,4284,5100),'Visão mensal inconsistente')
        cur.execute("SELECT fonte,territorio,pessoas FROM Real_SIAPS WHERE competencia='2024' AND territorio IN ('RS','431490')")
        print(cur.fetchall())
        db.commit()
        if mysql:
            cur.execute('SELECT COUNT(*) FROM Recem_Nascido')
            print('RN sintéticos:',cur.fetchone()[0])
        print('MySQL confirmado' if mysql else 'Validação em memória concluída')
    finally:
        db.close()


if __name__=='__main__':
    main()
