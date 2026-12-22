"""Teste do painel contra a carga sintetica padrao; opt-in."""
import os
from pathlib import Path
from datetime import date
import unittest


@unittest.skipUnless(os.environ.get('PET_TEST_REAL') == '1', 'Requer bases RS 2024')
class RealTests(unittest.TestCase):
    def test_ano_global(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / os.getenv('PET_ENTRYPOINT','app/app.py')), default_timeout=45).run()
        self.assertEqual(app.selectbox(key='ano_filtro').value,'2024')
        for ano, total in [('2023','120.974'),('2025','115.752'),('2026','59.176')]:
            app.selectbox(key='ano_filtro').set_value(ano).run()
            self.assertFalse(app.exception or app.error)
            self.assertEqual(app.metric[0].value,total)
        app.select_slider(key='periodo2026').set_range('Jan','Ago').run()
        self.assertEqual(app.metric[1].value,'Sem total')
        for tema in ('Série histórica','Mapa territorial','Triagem neonatal','Aleitamento materno exclusivo',
                     'Análises avançadas','Qualidade e consistência','Consulta puerperal','Nascimentos','Visão geral'):
            app.radio(key='pagina').set_value(tema).run()
            self.assertFalse(app.exception or app.error,tema)
            if tema!='Série histórica':
                self.assertEqual(app.selectbox(key='ano_filtro').value,'2026')
        app.selectbox(key='ano_filtro').set_value('2024').run()
        self.assertEqual(app.metric[0].value,'111.988')

    def test_cruzamentos_anuais(self):
        from streamlit.testing.v1 import AppTest
        entry = os.getenv('PET_ENTRYPOINT','app/app.py')
        publico = entry=='streamlit_app.py'
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/entry),default_timeout=45).run()
        for ano,n,casos in [('2023',120974,[12050,15361,1325,12038,12062]),
                            ('2025',115752,[11039,14964,1312,11014,11050]),
                            ('2026',72190,[6960,9473,893,6936,6972])]:
            app.radio(key='pagina').set_value('Análises avançadas').run()
            app.selectbox(key='ano_filtro').set_value(ano).run()
            if ano=='2026' and not publico:
                app.select_slider(key='periodo2026').set_range('Jan','Ago').run()
            self.assertFalse(app.exception or app.error)
            box = next(b for b in app.selectbox if b.label=='Cruzamento')
            self.assertEqual(len(box.options),4 if publico else 5)
            for i,op in enumerate(box.options):
                next(b for b in app.selectbox if b.label=='Cruzamento').select(op).run()
                self.assertFalse(app.exception or app.error)
                self.assertEqual(int(app.metric[0].value.replace('.','')),n)
                self.assertEqual(int(app.metric[2].value.replace('.','')),casos[i])
            app.radio(key='pagina').set_value('Qualidade e consistência').run()
            self.assertFalse(app.exception or app.error)
            self.assertEqual(len(app.dataframe[0].value),7)
            self.assertEqual(int(app.metric[0].value.replace('.','')),n)
            app.selectbox(key='regiao').set_value('01').run()
            self.assertFalse(app.exception or app.error)
            self.assertTrue(0<int(app.metric[0].value.replace('.',''))<n)
            app.selectbox(key='regiao').set_value('RS').run()

    def test_qualidade(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / os.getenv('PET_ENTRYPOINT','app/app.py')), default_timeout=40).run()
        app.sidebar.radio[1].set_value('Qualidade e consistência').run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        self.assertEqual(app.metric[0].value,'111.988')
        print([m.value for m in app.metric])
        campos = app.dataframe[0].value.set_index('Campo')
        self.assertEqual(campos.loc['Apgar no 5º minuto','Ausentes ou ignorados'],341)
        self.assertEqual(campos.loc['Escolaridade','Ausentes ou ignorados'],138)
        grade = app.dataframe[2].value.set_index('Indicador')
        self.assertEqual(grade.loc['Coletas · pessoas','Zero informado'],1467)
        self.assertEqual(grade.loc['Consultas · procedimentos','Municípios sem nenhum registro'],440)
        if os.getenv('PET_ENTRYPOINT') == 'streamlit_app.py':
            self.assertEqual(len(app.sidebar.selectbox),2)
            self.assertFalse(app.select_slider)
            return
        app.selectbox(key='cidade').select('430040').run()
        self.assertEqual(app.metric[0].value,'705')
        app.select_slider[0].set_range('Jan','Fev').run()
        grade = app.dataframe[2].value.set_index('Indicador')
        self.assertEqual(grade.loc['Coletas · procedimentos','Sem registro'],2)
        self.assertEqual(grade.loc['Coletas · pessoas','Com registro'],2)

    def test_sinasc(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / os.getenv('PET_ENTRYPOINT','app/app.py')), default_timeout=30).run()
        app.sidebar.radio[1].set_value('Análises avançadas').run()
        for i, (validos, casos) in enumerate([(None,None),(111730,14549),(111647,1259),
                                              (111762,11092),(111986,11122)]):
            box = next(b for b in app.selectbox if b.label=='Cruzamento')
            if i==4 and os.getenv('PET_ENTRYPOINT') == 'streamlit_app.py':
                self.assertEqual(len(box.options),4)
                self.assertEqual(len(app.sidebar.selectbox),2)
                self.assertFalse(app.select_slider)
                return
            box.select(box.options[i]).run()
            self.assertFalse(app.exception)
            self.assertFalse(app.error)
            self.assertEqual(app.metric[0].value,'111.988')
            tabela = next(d.value for d in app.dataframe if 'Pares válidos' in d.value.columns)
            if validos:
                self.assertEqual(tabela['Pares válidos'].sum(),validos)
                self.assertEqual(tabela['Casos'].sum(),casos)
        self.assertEqual(len(tabela),497)
        app.selectbox(key='cidade').select('430040').run()
        self.assertEqual(app.metric[0].value,'705')
        app.select_slider[0].set_range('Jan','Fev').run()
        self.assertTrue(0<int(app.metric[0].value)<705)

    def test_alegrete(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / os.getenv('PET_ENTRYPOINT','app/app.py')), default_timeout=30).run()
        app.sidebar.radio[1].set_value('Triagem neonatal').run()
        app.selectbox(key='cidade').select('430040').run()
        self.assertFalse(app.exception)
        self.assertEqual([m.value for m in app.metric][:3],['705','263','37,30%'])
        self.assertEqual(app.radio[0].value,'Pessoas atendidas')
        self.assertEqual(app.dataframe[0].value['Coletas · pessoas'].sum(),278)
        self.assertEqual(len(app.get('plotly_chart')),2)
        app.select_slider[0].set_range('Jan','Fev').run()
        self.assertEqual(app.metric[2].value,'Indisponível')
        self.assertFalse(app.exception)

    def test_real(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / os.getenv('PET_ENTRYPOINT','app/app.py')), default_timeout=30).run()
        self.assertEqual([m.value for m in app.metric][:6],
                         ['111.988','9.384','9.564','71,68%','Sem datas','52,28%'])
        self.assertFalse(app.date_input)
        for i, n in enumerate([497,52,57,357,425,30]):
            box = next(b for b in app.selectbox if b.label == 'Indicador do mapa')
            box.select(box.options[i]).run()
            self.assertFalse(app.exception)
            self.assertFalse(app.error)
            self.assertEqual(len(app.dataframe[-1].value), n)


        app.selectbox(key='cidade').select('430057').run()
        app.select_slider[0].set_range('Jan', 'Fev').run()
        self.assertEqual(app.metric[3].value,'Só RS anual')
        self.assertEqual(len(app.dataframe[0].value),2)
        self.assertFalse(app.exception)
        app.sidebar.radio[1].set_value('Aleitamento materno exclusivo').run()
        app.selectbox(key='regiao').select('01').run()
        self.assertEqual([m.value for m in app.metric][:3],['60,54%','89','147'])
        app.selectbox(key='regiao').select('RS').run()
        for tema, esperado in [('Triagem neonatal','32.626'),('Consulta puerperal','42.274'),('Nascimentos','111.988')]:
            app.sidebar.radio[1].set_value(tema).run()
            app.selectbox(key='cidade').select('RS').run()
            app.select_slider[0].set_range('Jan','Dez').run()
            self.assertFalse(app.exception)
            self.assertFalse(app.error)
            self.assertIn(esperado,[m.value for m in app.metric])


@unittest.skipUnless(os.environ.get('PET_TEST_DASHBOARD') == '1', 'Requer carga sintetica padrao')
class DashboardTests(unittest.TestCase):
    def test_metrics_filters_and_empty_period(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / os.getenv('PET_ENTRYPOINT','app/app.py')), default_timeout=30).run()
        app.sidebar.radio[0].set_value('Dados sintéticos').run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        self.assertEqual([m.value for m in app.metric], ['70,00%', '65,00%', '71,29%', '400'])
        self.assertEqual(len(app.dataframe[0].value), 400)
        self.assertEqual(len(app.get('plotly_chart')), 3)
        self.assertEqual(len(app.tabs), 3)
        app.selectbox[0].select('Centro').run()
        self.assertFalse(app.exception)
        self.assertEqual(set(app.dataframe[0].value['Distrito']), {'Centro'})
        app.selectbox[1].select(1).run()
        self.assertFalse(app.exception)
        self.assertEqual(set(app.dataframe[0].value['ID da UBS']), {1})
        app.selectbox[0].select('Partenon').run()
        self.assertFalse(app.exception)
        self.assertEqual(set(app.dataframe[0].value['Distrito']), {'Partenon'})
        app.date_input[0].set_value((date(2000, 1, 1), date(2000, 1, 2))).run()
        self.assertFalse(app.exception)
        self.assertEqual([m.value for m in app.metric], ['—', '—', '—', '0'])
        self.assertEqual(len(app.dataframe), 0)
