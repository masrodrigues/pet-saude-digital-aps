"""Coorte de demonstração isolada. Nenhuma credencial ou arquivo de dados."""
from datetime import date
from uuid import uuid4

from dateutil.relativedelta import relativedelta
from sqlalchemy import create_engine, event

from src.generate_data import generate_data


def sql_nascimentos(con):
    if con.dialect.name == 'sqlite':
        return 'SELECT ibge_res ibge, competencia, total FROM Resumo WHERE competencia BETWEEN :inicio AND :fim'
    return """SELECT ibge_res ibge, competencia, COUNT(*) total FROM Real_Nascimento
              WHERE fonte='sinasc_rs_2024' AND competencia BETWEEN :inicio AND :fim
              GROUP BY ibge_res, competencia"""


def criar_banco():
    db = create_engine(f'sqlite:///file:demo{uuid4().hex}?mode=memory&cache=shared&uri=true',
                       connect_args={'check_same_thread': False})

    @event.listens_for(db, 'connect')
    def funcoes(conn, _):
        conn.create_function('DATEDIFF', 2, lambda a,b: (date.fromisoformat(a)-date.fromisoformat(b)).days)
        conn.create_function('CONCAT', -1, lambda *args: ''.join(map(str,args)))
        conn.create_function('SEIS_MESES', 1, lambda d: (date.fromisoformat(d)+relativedelta(months=6)).isoformat())

    @event.listens_for(db, 'before_cursor_execute', retval=True)
    def adaptar(conn, cursor, sql, params, ctx, many):
        return sql.replace('DATE_ADD(p.data_parto, INTERVAL 6 MONTH)', 'SEIS_MESES(p.data_parto)'), params

    frames = generate_data(reference_date=date(2026,9,27))
    with db.begin() as con:
        for nome, frame in frames.items():
            frame.to_sql(nome, con, index=False)
        for sql in [
            'ALTER TABLE Consulta_Puerperio ADD dias_pos_parto INTEGER',
            'UPDATE Consulta_Puerperio SET dias_pos_parto=DATEDIFF(data_consulta,data_parto)',
            'ALTER TABLE Triagem_Neonatal ADD idade_dias_coleta INTEGER',
            'ALTER TABLE Triagem_Neonatal ADD status_coleta TEXT',
            'UPDATE Triagem_Neonatal SET idade_dias_coleta=DATEDIFF(data_coleta,data_nascimento) WHERE data_coleta IS NOT NULL',
            """UPDATE Triagem_Neonatal SET status_coleta=CASE WHEN data_coleta IS NULL THEN 'Nao_Realizada'
            WHEN idade_dias_coleta<3 THEN 'Precoce' WHEN idade_dias_coleta<=5 THEN 'Oportuna' ELSE 'Atrasada' END""",
            'CREATE INDEX consultas ON Consulta_Puerperio(id_parto,data_consulta)',
            'CREATE INDEX rn ON Recem_Nascido(id_parto)',
            'CREATE INDEX triagens ON Triagem_Neonatal(id_rn)',
        ]:
            con.exec_driver_sql(sql)
    return db
