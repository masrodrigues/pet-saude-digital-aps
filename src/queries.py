"""Consultas parametrizadas. Periodo e UBS referem-se ao parto."""
import argparse
from datetime import date
from pathlib import Path
import re

import pandas as pd
from sqlalchemy import text

SQL_FILE = Path(__file__).resolve().parents[1] / 'database' / 'queries.sql'


def query_sql(name):
    source = SQL_FILE.with_name('advanced.sql') if name in ('atrasos_ubs', 'acompanhamento_ame', 'prioridade_consulta') else SQL_FILE
    if name in ('perfil', 'ranking', 'exemplo'):
        source = SQL_FILE.with_name('propostas_artigo.sql')
    sections = re.split(r'^-- query: (\w+)\s*$', source.read_text(encoding='utf-8'), flags=re.M)
    queries = dict(zip(sections[1::2], sections[2::2]))
    if name not in queries:
        raise ValueError(f'Consulta desconhecida: {name}')
    return text(re.sub(r'@(\w+)', r':\1', queries[name].split(';', 1)[0].strip() if source.name == 'propostas_artigo.sql' else queries[name].strip().rstrip(';')))


def parameters(data_referencia, data_inicio=None, data_fim=None, id_ubs=None, distrito=None):
    if not isinstance(data_referencia, date):
        raise ValueError('Informe uma data de referencia explicita.')
    if data_inicio and data_fim and data_inicio > data_fim:
        raise ValueError('Data inicial posterior a data final.')
    if id_ubs is not None and id_ubs < 1:
        raise ValueError('ID da UBS deve ser positivo.')
    return dict(data_referencia=data_referencia, data_inicio=data_inicio,
                data_fim=data_fim, id_ubs=id_ubs, distrito=distrito)


def indicadores(connection, *, data_referencia, **filters):
    return dict(connection.execute(query_sql('indicadores'),
                parameters(data_referencia, **filters)).mappings().one())


def busca_ativa(connection, *, data_referencia, **filters):
    return pd.read_sql_query(query_sql('busca_ativa'), connection,
                             params=parameters(data_referencia, **filters))


def unidades(connection):
    return pd.read_sql_query(text('SELECT id_ubs, nome, distrito_sanitario FROM UBS ORDER BY nome'), connection)


def avancados(connection, *, data_referencia, **filters):
    params = parameters(data_referencia, **filters)
    return {name: pd.read_sql_query(query_sql(name), connection, params=params)
            for name in ('atrasos_ubs', 'acompanhamento_ame', 'prioridade_consulta')}


def distribuicoes(connection, *, data_referencia, **filters):
    params = parameters(data_referencia, **filters)
    coorte = '''WITH coorte AS (
        SELECT p.id_parto FROM Parto p JOIN UBS u ON u.id_ubs=p.id_ubs
        WHERE p.data_parto <= :data_referencia
        AND (:data_inicio IS NULL OR p.data_parto >= :data_inicio)
        AND (:data_fim IS NULL OR p.data_parto <= :data_fim)
        AND (:id_ubs IS NULL OR p.id_ubs=:id_ubs)
        AND (:distrito IS NULL OR u.distrito_sanitario=:distrito)
    ) '''
    triagem = pd.read_sql_query(text(coorte + '''
        SELECT COALESCE(t.status_coleta, 'Nao_Realizada') AS categoria, COUNT(*) AS quantidade
        FROM Recem_Nascido rn JOIN coorte p ON p.id_parto=rn.id_parto
        LEFT JOIN Triagem_Neonatal t ON t.id_rn=rn.id_rn AND t.data_coleta <= :data_referencia
        GROUP BY categoria'''), connection, params=params)
    ame = pd.read_sql_query(text(coorte + ''', primeiras AS (
        SELECT c.aleitamento_tipo, ROW_NUMBER() OVER (
            PARTITION BY c.id_parto ORDER BY c.data_consulta, c.id_consulta) AS ordem
        FROM Consulta_Puerperio c JOIN coorte p ON p.id_parto=c.id_parto
        WHERE c.data_consulta <= :data_referencia
    ) SELECT aleitamento_tipo AS categoria, COUNT(*) AS quantidade
      FROM primeiras WHERE ordem=1 GROUP BY aleitamento_tipo'''), connection, params=params)
    return triagem, ame


def main():
    from src.db_connector import get_engine
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-referencia', required=True, type=date.fromisoformat)
    parser.add_argument('--data-inicio', type=date.fromisoformat)
    parser.add_argument('--data-fim', type=date.fromisoformat)
    parser.add_argument('--id-ubs', type=int)
    parser.add_argument('--distrito')
    args = vars(parser.parse_args())
    engine = get_engine()
    try:
        with engine.connect() as connection:
            for key, value in indicadores(connection, **args).items():
                print(f'{key}: {value}')
            pending = busca_ativa(connection, **args)
            print(f'\nBusca ativa: {len(pending)} RN; mostrando ate 20 linhas.')
            print(pending.head(20).to_string(index=False))
    finally:
        engine.dispose()


if __name__ == '__main__':
    main()
