"""Executar na raiz, com ambiente MySQL configurado. Exporta somente agregados."""
from pathlib import Path
import sqlite3
import pandas as pd
from sqlalchemy import text
from src.db_connector import get_engine

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT/'database'/'rs2024.sqlite'
TABELAS = {
    'Real_SIA_Producao': "SELECT fonte,competencia,cnes,sigtap,quantidade FROM Real_SIA_Producao WHERE fonte='sia_rs_2024'",
    'Real_SIA_Estabelecimento': "SELECT competencia,cnes,nome,tipo,ibge FROM Real_SIA_Estabelecimento WHERE competencia LIKE '2024-%'",
    'Real_SIAPS': "SELECT fonte,territorio,competencia,sigtap,pessoas FROM Real_SIAPS WHERE fonte IN ('triagem_rs_2024','puerperio_rs_2024')",
    'Real_SISVAN_AME': "SELECT fonte,ano,codigo_regiao,regiao,ame,acompanhados FROM Real_SISVAN_AME WHERE fonte='sisvan_rs_2024'",
}


def exportar():
    arquivo = DEST.with_suffix('.tmp')
    if arquivo.exists():
        raise FileExistsError(arquivo)
    db = sqlite3.connect(arquivo)
    try:
        with get_engine().connect() as con:
            def copiar(nome, sql, **params):
                df = pd.read_sql(text(sql),con,params=params)
                if not set(df.columns).isdisjoint({'contador','nascimento','idade_mae','peso_g','apgar5_original'}):
                    raise ValueError('Campo individual inesperado')
                df.to_sql(nome,db,index=False,if_exists='append')
                print(nome,len(df))
            for nome,sql in TABELAS.items():
                copiar(nome,sql)
            # Reutiliza as mesmas regras de classificação do painel local.
            flags = (ROOT/'database/qualidade.sql').read_text(encoding='utf8')
            flags = flags.replace('SELECT\n CASE WHEN idade_mae','SELECT ibge_res, competencia,\n CASE WHEN idade_mae')
            flags = flags.replace(' AND ibge_res IN :ids','').replace('SELECT COUNT(*) AS total','SELECT ibge_res, competencia, COUNT(*) AS total')
            copiar('Resumo',flags+' GROUP BY ibge_res, competencia',inicio='2024-01',fim='2024-12')
            base = (ROOT/'database/sinasc_analises.sql').read_text(encoding='utf8').split('), resumo AS')[0]
            base = base.replace('SELECT CASE :analise','SELECT ibge_res, competencia, CASE :analise').replace('AND ibge_res IN :municipios','')
            for chave in ('escola','parto','idade','gestacao','municipio'):
                copiar('Cruzamento',base+""")
                    SELECT ibge_res,competencia,:analise AS analise,grupo,COUNT(*) AS nascimentos,
                           COUNT(evento) AS validos,SUM(evento) AS casos
                    FROM base GROUP BY ibge_res,competencia,grupo""",
                    analise=chave,inicio='2024-01',fim='2024-12')
        db.execute('CREATE INDEX grupos ON Cruzamento(analise,ibge_res,competencia)')
        totais = db.execute('SELECT SUM(total),COUNT(DISTINCT ibge_res) FROM Resumo').fetchone()
        if totais!=(111988,497) or db.execute('SELECT COUNT(*) FROM (SELECT analise FROM Cruzamento GROUP BY analise HAVING SUM(nascimentos)=111988)').fetchone()[0]!=5:
            raise ValueError(totais)
        db.commit()
    finally:
        db.close()
    arquivo.replace(DEST)


if __name__=='__main__':
    exportar()
