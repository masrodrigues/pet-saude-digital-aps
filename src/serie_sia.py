from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

NOMES = {'0201020050':'Coletas de triagem neonatal','0301010129':'Consultas puerperais'}


@st.cache_data
def carregar_sia():
    arquivos = sorted((Path(__file__).resolve().parents[1]/'database').glob('sia_serie_*.csv'))
    df = pd.concat([pd.read_csv(p, dtype={'ibge':str,'codigo':str}) for p in arquivos])
    df['Ano'] = df.mes.str[:4]
    df['numero'] = df.mes.str[-2:].astype(int)
    df['Procedimento'] = df.codigo.map(NOMES)
    return df


def recorte_sia(df, anos, ids, inicio, fim):
    periodo = df[df.Ano.isin(anos) & df.numero.between(inicio, fim)]
    completos = periodo.groupby('Ano').numero.nunique()
    completos = completos[completos == fim-inicio+1].index
    dados = periodo[periodo.ibge.isin(ids) & periodo.Ano.isin(completos)]
    mensal = dados.groupby(['Ano','numero','Procedimento']).total.sum()
    anual = mensal.groupby(level=['Ano','Procedimento']).sum().unstack().reindex(
        index=sorted(anos), columns=list(NOMES.values()))
    return anual, mensal.reset_index()


def mostrar_sia(anos, ids, inicio, fim, meses, local):
    st.caption('SIA/SUS · Quantidade de procedimentos por competência e município do estabelecimento. Uma pessoa pode ter mais de um procedimento.')
    if '2026' in anos:
        st.info('O arquivo de 2026 cobre janeiro a junho. Se o período ultrapassar junho, o painel omite o total de 2026 para evitar uma comparação parcial.')
    anual, mensal = recorte_sia(carregar_sia(), anos, ids, inicio, fim)
    st.dataframe(anual.reset_index(),hide_index=True)
    st.caption('Células vazias indicam período indisponível ou ausência de registro. Os totais somam apenas os registros publicados. Os dados não informam quantos dias se passaram desde o parto.')
    if mensal.empty:
        st.info('Sem registros comparáveis neste recorte.')
        return
    indicador = st.radio('Procedimento',list(NOMES.values()),horizontal=True,key='sia_indicador')
    serie = mensal[mensal.Procedimento==indicador].pivot(index='numero',columns='Ano',values='total')
    if not serie.empty:
        serie = serie.reindex(range(inicio,fim+1))
        serie.index = meses[inicio-1:fim]
        longo = serie.rename_axis('Mês').reset_index().melt('Mês',var_name='Ano',value_name='Quantidade')
        st.plotly_chart(px.line(longo,x='Mês',y='Quantidade',color='Ano',markers=True),use_container_width=True)
    st.download_button('Baixar procedimentos mensais',mensal.assign(territorio=local).to_csv(
        sep=';',index=False).encode('utf-8-sig'),f'sia_{inicio}_{fim}.csv','text/csv')
    st.caption('[Fonte · Produção ambulatorial do SUS](https://dadosabertos.saude.gov.br/dataset/sia_producao_ambulatorial) · SIGTAP 0201020050 e 0301010129')
