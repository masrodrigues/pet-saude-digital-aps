"""Integracao opt-in: tabelas isoladas com prefixo aleatorio e limpeza final."""
from datetime import date
import os
import unittest
import re
from uuid import uuid4
from unittest.mock import patch
from sqlalchemy import text

from src.queries import indicadores, busca_ativa, query_sql, avancados


@unittest.skipUnless(os.environ.get('PET_TEST_MYSQL') == '1', 'Requer MySQL e PET_TEST_MYSQL=1')
class QueryIntegrationTests(unittest.TestCase):
    def setUp(self):
        from src.db_connector import get_engine
        self.engine = get_engine()
        self.conn = self.engine.connect()
        self.addCleanup(self.engine.dispose)
        self.addCleanup(self.conn.close)
        names = ['UBS', 'Mae', 'Parto', 'Recem_Nascido', 'Consulta_Puerperio', 'Triagem_Neonatal']
        prefix = 'test_' + uuid4().hex[:12] + '_'
        self.test_tables = [prefix + name for name in names]
        self.addCleanup(self.drop_test_tables)
        pattern = r'\b(' + '|'.join(names) + r')\b'
        def isolated(sql):
            return re.sub(pattern, lambda match: prefix + match.group(0), sql)
        self.isolated = isolated
        patcher = patch('src.queries.query_sql', side_effect=lambda name: text(isolated(str(query_sql(name)))))
        patcher.start()
        self.addCleanup(patcher.stop)
        # Tabelas normais isoladas evitam a limitacao 1137 das TEMPORARY.
        statements = [
            'CREATE TEMPORARY TABLE UBS (id_ubs INT, nome VARCHAR(30), distrito_sanitario VARCHAR(30))',
            'CREATE TEMPORARY TABLE Mae (id_mae INT, escolaridade VARCHAR(30))',
            'CREATE TEMPORARY TABLE Parto (id_parto INT, id_mae INT, id_ubs INT, data_parto DATE)',
            "CREATE TEMPORARY TABLE Recem_Nascido (id_rn INT, id_parto INT, data_nascimento DATE, tipo_parto VARCHAR(30) DEFAULT 'Vaginal')",
            'CREATE TEMPORARY TABLE Consulta_Puerperio (id_consulta INT, id_parto INT, data_consulta DATE, dias_pos_parto INT, aleitamento_tipo VARCHAR(30))',
            'CREATE TEMPORARY TABLE Triagem_Neonatal (id_rn INT, data_coleta DATE, idade_dias_coleta INT)',
            "INSERT INTO UBS VALUES (1,'UBS A','Norte'),(2,'UBS B','Sul')",
            "INSERT INTO Mae VALUES (1,'Fundamental'),(3,'Medio'),(4,'Medio'),(5,'Superior'),(6,'Superior'),(8,'Medio')",
            "INSERT INTO Parto VALUES (1,1,1,'2026-01-01'),(2,1,1,'2026-01-01'),(3,3,2,'2026-01-01'),(4,4,2,'2026-01-01'),(5,5,2,'2026-01-15'),(6,6,2,'2026-01-14'),(8,8,1,'2026-02-01')",
            "INSERT INTO Recem_Nascido (id_rn,id_parto,data_nascimento) VALUES (1,1,'2026-01-01'),(2,2,'2026-01-01'),(3,3,'2026-01-01'),(4,4,'2026-01-01'),(5,5,'2026-01-15'),(6,6,'2026-01-14'),(7,1,'2026-01-01'),(8,8,'2026-02-01')",
            "INSERT INTO Consulta_Puerperio VALUES (1,1,'2026-01-08',7,'Exclusivo'),(2,1,'2026-01-08',7,'Artificial'),(3,2,'2026-01-09',8,'Artificial'),(4,3,'2026-01-21',20,'Exclusivo'),(5,4,'2026-01-02',1,'Exclusivo')",
            "INSERT INTO Triagem_Neonatal VALUES (1,'2026-01-03',2),(2,'2026-01-04',3),(3,'2026-01-06',5),(4,'2026-01-07',6),(5,NULL,NULL),(7,'2026-01-21',20)",
        ]
        for statement in statements:
            self.conn.exec_driver_sql(isolated(statement.replace('CREATE TEMPORARY TABLE', 'CREATE TABLE')))
        self.ref = date(2026, 1, 20)

    def drop_test_tables(self):
        self.conn.rollback()
        for name in reversed(self.test_tables):
            self.conn.exec_driver_sql(f'DROP TABLE IF EXISTS `{name}`')
        self.conn.commit()

    def test_boundaries_first_visit_and_twins(self):
        result = indicadores(self.conn, data_referencia=self.ref)
        self.assertEqual(result['total_partos'], 6)
        self.assertEqual(result['total_recem_nascidos'], 7)
        self.assertEqual(result['triagens_oportunas'], 2)
        self.assertEqual(result['consultas_precoces'], 2)
        self.assertEqual(result['partos_com_consulta'], 3)
        self.assertEqual(result['ame_primeira_consulta'], 2)
        self.assertEqual(float(result['percentual_ame_primeira_consulta']), 66.67)
        self.assertEqual(result['rn_com_janela_em_andamento'], 1)

    def test_missing_null_and_future_collection(self):
        pending = busca_ativa(self.conn, data_referencia=self.ref)
        self.assertEqual(pending.id_rn.tolist(), [7, 6])
        later = busca_ativa(self.conn, data_referencia=date(2026, 1, 22))
        self.assertEqual(set(later.id_rn), {5, 6})

    def test_filters_and_empty_cohort(self):
        result = indicadores(self.conn, data_referencia=self.ref, id_ubs=1, distrito='Norte')
        self.assertEqual(result['total_partos'], 2)
        self.assertEqual(result['total_recem_nascidos'], 3)
        empty = indicadores(self.conn, data_referencia=self.ref, distrito="' OR 1=1 --")
        self.assertEqual(empty['total_partos'], 0)
        self.assertIsNone(empty['percentual_consultas_precoces'])
        self.assertIsNone(empty['percentual_ame_primeira_consulta'])
        interval = indicadores(self.conn, data_referencia=self.ref,
                               data_inicio=date(2026, 1, 14), data_fim=date(2026, 1, 15))
        self.assertEqual(interval['total_partos'], 2)
        self.assertEqual(interval['partos_com_consulta'], 0)
        self.assertIsNone(interval['percentual_ame_primeira_consulta'])

    def test_advanced_delay_and_priority(self):
        result = avancados(self.conn, data_referencia=self.ref)
        delays = result['atrasos_ubs'].set_index('id_ubs')
        self.assertEqual(delays.loc[2, 'media_dias_atraso'], 1)
        self.assertTrue(__import__('pandas').isna(delays.loc[1, 'media_dias_atraso']))
        self.assertEqual(delays.loc[1, 'sem_coleta'], 1)
        priority = result['prioridade_consulta']
        self.assertEqual(priority.id_parto.tolist(), [3])
        self.assertEqual(priority.pontos.tolist(), [2])
        later = avancados(self.conn, data_referencia=date(2026, 1, 22))['prioridade_consulta']
        self.assertEqual(later.id_parto.tolist(), [6])
        self.assertEqual(later.pontos.tolist(), [2])
        high = avancados(self.conn, data_referencia=date(2026, 1, 30))['prioridade_consulta']
        self.assertEqual(high.pontos.tolist(), [3, 3])
        self.assertTrue(all(frame.empty for frame in avancados(self.conn, data_referencia=self.ref, id_ubs=99).values()))

    def test_ame_followup_calendar_boundary_and_twins(self):
        initial = avancados(self.conn, data_referencia=self.ref)['acompanhamento_ame']
        self.assertEqual(initial.ame_inicial.sum(), 2)
        self.assertEqual(initial.com_seguimento.sum(), 0)
        self.assertEqual(initial.interrupcoes_observadas.sum(), 0)
        self.conn.exec_driver_sql(self.isolated("INSERT INTO Consulta_Puerperio VALUES (10,1,'2026-01-09',8,'Artificial'),(11,4,'2026-07-01',181,'Artificial')"))
        result = avancados(self.conn, data_referencia=date(2026, 7, 2))['acompanhamento_ame']
        fundamental = result[result.escolaridade_grupo.str.startswith('Sem')].iloc[0]
        self.assertEqual(fundamental.ame_inicial, 1)
        self.assertEqual(fundamental.com_seguimento, 1)
        self.assertEqual(fundamental.percentual_interrupcao_observada, 100)
        self.assertEqual(result.interrupcoes_observadas.sum(), 1)
        self.assertEqual(result.com_seguimento.sum(), 1)
