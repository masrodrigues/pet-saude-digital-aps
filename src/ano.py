"""Recortes anuais dos arquivos públicos agregados."""
import pandas as pd
import streamlit as st
from src.serie_anual import BASE
from src.serie import carregar
from src.serie_sia import carregar_sia


def selecionar_ano():
    anos = sorted(carregar().Ano.unique(), reverse=True)
    if 'ano_filtro' not in st.session_state:
        st.session_state['ano_filtro'] = st.session_state.get('ano_global','2024')
    ano = st.selectbox('Ano', anos, key='ano_filtro')
    st.session_state['ano_global'] = ano
    return ano


@st.cache_data
def unidades(ano):
    return pd.read_csv(BASE/f'unidades_{ano}.csv',dtype={'ibge':str,'cnes':str,'sigtap':str})


def recorte(ano, meses, regioes):
    dados = carregar()
    nascimentos = dados[dados.mes.isin(meses)].rename(columns={'mes':'competencia'})
    prod = unidades(ano)
    prod = prod[prod.competencia.isin(meses)]
    ame = aleitamento(ano)
    ame['codigo_regiao'] = ame.regiao
    ame['regiao'] = ame.regiao.map(regioes)
    return nascimentos, prod, ame


def aleitamento(ano):
    dados = pd.read_csv(BASE/'sisvan_serie.csv',dtype={'ano':str,'regiao':str})
    return dados.loc[dados.ano==ano,['regiao','ame','acompanhados']].copy()


def pntn(ano):
    dados = pd.read_csv(BASE/'pntn_serie.csv',dtype={'ano':str})
    return next(dados[dados.ano==ano].itertuples(),None)


def mapa_ano(ano, meses, i, codigo):
    if i==5:
        df = aleitamento(ano)
        if df.empty:
            st.info(f'Sem relatório de aleitamento para {ano}.')
            return None
        df['regiao'] = 'Região '+df.regiao
        return df
    if i==0:
        df = carregar()
    elif i in (1,2):
        df = carregar_sia()
        df = df[df.codigo==codigo]
        if not set(meses).issubset(set(df.mes)):
            st.info('O SIA/SUS não cobre todo o intervalo. Selecione meses até junho de 2026.')
            return None
    else:
        st.info(f'Sem dados municipais de pessoas atendidas para {ano}.')
        return None
    return (df[df.mes.isin(meses)].groupby('ibge',as_index=False).total.sum()
            .rename(columns={'ibge':'id','total':'valor'}))


def analises(tema, df):
    if df.empty:
        st.info('Sem nascimentos registrados no recorte.')
        return
    total = df.total.sum()
    qualidade = tema=='Qualidade e consistência'
    if qualidade:
        st.subheader('Completude dos registros de nascimento')
        campos = {'Peso ao nascer':df.pesos_validos.sum(),'Tipo de parto':df.partos_validos.sum(),
                  'Consultas de pré-natal':total-df.pn9.sum()}
        tabela = pd.DataFrame([{'Campo':k,'Válidos':n,'Ausentes ou ignorados':total-n,
                                'Completude (%)':round(100*n/total,2)} for k,n in campos.items()])
        st.metric('Nascidos vivos',f'{total:,}'.replace(',','.'))
        st.dataframe(tabela,hide_index=True)
        st.caption('A auditoria detalhada entre bases requer a carga completa de 2024.')
    else:
        st.subheader('Perfil dos nascimentos')
        for col,label,num,den in zip(st.columns(3),['Cesáreas','Baixo peso','Sem pré-natal'],
            [df.cesareas.sum(),df.baixo_peso.sum(),df.pn1.sum()],
            [df.partos_validos.sum(),df.pesos_validos.sum(),total-df.pn9.sum()]):
            col.metric(label,f'{100*num/den:.2f}%'.replace('.',',') if den else 'Sem dados')
        st.caption('Percentuais entre registros válidos de cada indicador. Os cruzamentos individuais estão disponíveis em 2024.')
        grupos = df[['pn1','pn2','pn3','pn4','pn9']].sum()
        st.dataframe(pd.DataFrame({'Consultas de pré-natal':['Nenhuma','1 a 3','4 a 6','7 ou mais','Ignorado'],
                                   'Nascidos vivos':grupos.values}),hide_index=True)
