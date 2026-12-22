"""Análises descritivas de nascidos vivos por residência materna."""
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import bindparam, text

SQL = (Path(__file__).resolve().parents[1]/'database/sinasc_analises.sql').read_text(encoding='utf8')
CRUZAMENTOS = {
    'Escolaridade materna × baixo peso': ('escola', 'Anos de estudo', 'Peso abaixo de 2.500 g'),
    'Tipo de parto × prematuridade': ('parto', 'Tipo de parto', 'Menos de 37 semanas'),
    'Idade materna × Apgar no 5º minuto': ('idade', 'Idade materna', 'Apgar abaixo de 7'),
    'Prematuridade × baixo peso': ('gestacao', 'Duração da gestação', 'Peso abaixo de 2.500 g'),
    'Município × baixo peso': ('municipio', 'Município', 'Peso abaixo de 2.500 g'),
}


def mostrar_analises(con, params, ids, locais, regional=None):
    if regional is None:
        regional = con.dialect.name == 'sqlite'
    st.caption('Nascidos vivos por residência materna · SINASC '+params['inicio'][:4])
    opcoes = [k for k,v in CRUZAMENTOS.items() if not regional or v[0] != 'municipio']
    escolha = st.selectbox('Cruzamento', opcoes)
    chave, eixo, medida = CRUZAMENTOS[escolha]
    sql = SQL
    if con.dialect.name == 'sqlite':
        sql = """WITH resumo AS (
            SELECT grupo,SUM(nascimentos) nascimentos,SUM(validos) validos,SUM(casos) casos
            FROM Cruzamento WHERE analise=:analise AND ibge_res IN :municipios
            AND competencia BETWEEN :inicio AND :fim GROUP BY grupo
        )
        SELECT grupo,nascimentos,validos,casos,
               ROUND(100.0*casos/NULLIF(validos,0),2) taxa,
               ROUND(100.0*SUM(CASE WHEN grupo IS NOT NULL THEN casos END) OVER ()
                     /NULLIF(SUM(CASE WHEN grupo IS NOT NULL THEN validos END) OVER (),0),2) referencia
        FROM resumo ORDER BY taxa DESC,grupo"""
    query = text(sql).bindparams(bindparam('municipios', expanding=True))
    dados = pd.read_sql(query, con, params=dict(params, municipios=ids, analise=chave))
    if dados.empty:
        st.info('Sem nascimentos registrados neste território e período.')
        return
    grupos = dados.dropna(subset=['grupo']).copy()
    total = int(dados.nascimentos.sum())
    validos = int(grupos.validos.sum())
    casos = int(grupos.casos.sum())
    ref = dados.referencia.iloc[0]
    st.subheader(medida)
    taxatxt = f'{ref:.2f}%'.replace('.', ',') if validos else 'Sem dados'
    for col, label, valor in zip(st.columns(4),
            ['Nascimentos', 'Pares válidos', 'Casos', 'Proporção no recorte'],
            [total, validos, casos if validos else 'Sem dados', taxatxt]):
        col.metric(label, f'{valor:,}'.replace(',', '.') if isinstance(valor,int) else valor)
    sem_grupo = total - int(grupos.nascimentos.sum())
    st.caption(f'{total-validos} registros fora do cálculo. {sem_grupo} sem classificação de grupo e '
               f'{total-validos-sem_grupo} com grupo conhecido e desfecho ausente ou ignorado. '
               'Cada nascimento conta uma vez, inclusive em partos múltiplos.')
    if not validos:
        st.info('Não há pares válidos para este cruzamento. Amplie o período ou o território.')
        return
    if chave == 'municipio':
        grupos['grupo'] = grupos.grupo.map(lambda k: locais[k]['nome'])
    grupos['casos'] = grupos.casos.astype('Int64')
    tabela = grupos.drop(columns='referencia').rename(columns={
        'grupo':eixo,'nascimentos':'Nascimentos','validos':'Pares válidos','casos':'Casos','taxa':'Proporção (%)'})
    grafico = tabela.dropna(subset=['Proporção (%)'])
    if chave == 'municipio' and len(grafico)>1:
        minimo = st.number_input('Mínimo de pares válidos por município no gráfico', 1, int(grafico['Pares válidos'].max()),
                                 min(100,int(grafico['Pares válidos'].max())))
        grafico = grafico[grafico['Pares válidos']>=minimo].head(15)
        st.caption('Até 15 maiores proporções entre os municípios com a base mínima. A tabela e a referência incluem todo o recorte.')
    fig = px.bar(grafico.iloc[::-1], y=eixo, x='Proporção (%)', orientation='h',
                 hover_data=['Casos','Pares válidos'], text='Proporção (%)',
                 color_discrete_sequence=['#16877e'],height=max(260,45*len(grafico)+100))
    fig.update_traces(texttemplate='%{x:.2f}%',textposition='outside',cliponaxis=False)
    fig.update_xaxes(range=[0,max(1,ref,grafico['Proporção (%)'].max())*1.25],ticksuffix='%')
    fig.add_vline(x=ref,line_dash='dot')
    st.plotly_chart(fig,use_container_width=True)
    st.caption(f'A linha pontilhada indica a proporção no recorte ({taxatxt}). '
               'Grupos pequenos podem apresentar grandes oscilações. A associação observada não demonstra causalidade.')
    st.dataframe(tabela,hide_index=True,use_container_width=True)
    st.download_button('Baixar tabela agregada',tabela.to_csv(index=False,sep=';',decimal=',').encode('utf-8-sig'),
                       f'sinasc_{chave}_{params["inicio"]}_{params["fim"]}.csv','text/csv')
    with st.expander('Método e consulta SQL'):
        st.write('Proporção = casos divididos pelos nascimentos com as duas variáveis conhecidas. '
                 'Escolaridade em anos concluídos. O código 9 de escolaridade e o 99 de Apgar são ignorados.')
        st.code(sql,language='sql')
