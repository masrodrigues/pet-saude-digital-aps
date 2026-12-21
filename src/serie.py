from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from src.interface import titulo, acoes
from src.serie_anual import AME, PNTN, anual

MESES = 'Jan Fev Mar Abr Mai Jun Jul Ago Set Out Nov Dez'.split()
PN = {'pn1':'Nenhuma','pn2':'1 a 3','pn3':'4 a 6','pn4':'7 ou mais','pn9':'Ignorado'}


@st.cache_data
def carregar():
    df = pd.read_csv(Path(__file__).resolve().parents[1]/'database/sinasc_serie.csv',
                     dtype={'ibge':str})
    df['Ano'] = df.mes.str[:4]
    df['Mês'] = df.mes.str[-2:].astype(int)
    return df


def mostrar_serie(locais, regioes):
    df = carregar()
    anos = sorted(df.Ano.unique())
    with st.sidebar:
        tema = st.selectbox('Indicadores', ['Nascimentos e pré-natal','Triagem e puerpério', PNTN, AME, 'Pessoas atendidas'], key='serie_tema')
    if tema == 'Pessoas atendidas':
        from src.serie_anual import mostrar_siaps
        mostrar_siaps()
        return
    if tema in (PNTN, AME):
        anual(tema, regioes)
        return
    with st.sidebar:
        selecionados = st.multiselect('Anos', anos, default=anos, key='serie_anos')
        reg = st.selectbox('Região de saúde', ['RS', *regioes],
                           format_func=lambda x: regioes.get(x,'Todas as regiões'), key='serie_reg')
        ids = sorted((k for k,v in locais.items() if reg=='RS' or v['regiao']==reg),
                     key=lambda k: locais[k]['nome'])
        cidade = st.selectbox('Município', ['RS',*ids], key='serie_cidade',
                              format_func=lambda x: 'Todos' if x=='RS' else locais[x]['nome'])
        if not selecionados:
            st.info('Selecione pelo menos um ano.')
            return
        parcial = '2026' in selecionados
        meses = MESES[:8] if parcial else MESES
        a,b = st.select_slider('Meses em cada ano', meses, value=(meses[0], 'Jun' if parcial else 'Dez'),
                               key='serie_periodo_'+str(parcial))
        acoes()
    local = locais[cidade]['nome'] if cidade!='RS' else regioes.get(reg,'Rio Grande do Sul')
    titulo(tema, local, f'{a} a {b} · '+', '.join(sorted(selecionados)))
    if tema == 'Triagem e puerpério':
        from src.serie_sia import mostrar_sia
        mostrar_sia(selecionados, ids if cidade=='RS' else [cidade], MESES.index(a)+1, MESES.index(b)+1, MESES, local)
        return
    st.caption('SINASC · Nascidos vivos por residência materna. Os filtros usam os mesmos meses em cada ano.')
    if parcial:
        st.warning('2026 tem registros até agosto e pode receber novas notificações. Agosto está incompleto. A comparação começa com janeiro a junho. Retire 2026 para consultar anos inteiros.')
    if '2025' in selecionados:
        st.caption('Os dados de 2025 são preliminares.')
    dados = df[df.Ano.isin(selecionados) & df.ibge.isin(ids if cidade=='RS' else [cidade])
               & df['Mês'].between(MESES.index(a)+1, MESES.index(b)+1)]
    if dados.empty:
        st.info('Sem registros para este recorte.')
        return
    totais = dados.groupby('Ano').sum(numeric_only=True).reindex(sorted(selecionados))
    resumo = totais[['total','pn1','pn9']].copy()
    for label,casos,validos in [('Cesáreas (%)','cesareas','partos_validos'),
                                ('Baixo peso (%)','baixo_peso','pesos_validos')]:
        resumo[label] = (100*totais[casos]/totais[validos].where(totais[validos]>0)).round(2)
    resumo.columns = ['Nascidos vivos','Sem pré-natal','Pré-natal ignorado','Cesáreas (%)','Baixo peso (%)']
    st.dataframe(resumo.reset_index(), hide_index=True)
    st.caption('Percentuais entre nascidos vivos com informação válida para cada indicador. Baixo peso corresponde a menos de 2.500 g. Valores ausentes indicam falta de registros ou de denominador.')
    serie = dados.groupby(['Ano','Mês']).total.sum().unstack().reindex(
        columns=range(MESES.index(a)+1,MESES.index(b)+2))
    serie.columns = meses[MESES.index(a):MESES.index(b)+1]
    longo = serie.T.rename_axis('Mês').reset_index().melt('Mês',var_name='Ano',value_name='Nascidos vivos')
    st.subheader('Nascimentos por mês')
    st.plotly_chart(px.line(longo,x='Mês',y='Nascidos vivos',color='Ano',markers=True),use_container_width=True)
    st.subheader('Consultas de pré-natal por nascido vivo')
    pn = totais[list(PN)].rename(columns=PN)
    st.dataframe(pn.reset_index(),hide_index=True)
    st.download_button('Baixar comparação em CSV', resumo.join(pn.add_prefix('Consultas · ')).to_csv(
        sep=';',decimal=',').encode('utf-8-sig'),f'sinasc_{cidade if cidade!="RS" else reg}_{a}_{b}.csv','text/csv')
    st.caption('Fonte · [Ministério da Saúde – SINASC](https://dadosabertos.saude.gov.br/dataset/sistema-de-informacao-sobre-nascidos-vivos-sinasc). Para ver coletas e consultas, selecione Triagem e puerpério.')
