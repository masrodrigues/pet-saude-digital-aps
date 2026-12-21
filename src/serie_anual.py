from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from src.interface import titulo, acoes

BASE = Path(__file__).resolve().parents[1]/'database'
PNTN = 'Prazo do Teste do Pezinho'
AME = 'Aleitamento exclusivo'


def anual(tema, regioes):
    triagem = tema == PNTN
    df = pd.read_csv(BASE/('pntn_serie.csv' if triagem else 'sisvan_serie.csv'),dtype={'ano':str,'regiao':str})
    anos = sorted(df.ano.unique())
    reg = 'RS'
    with st.sidebar:
        escolha = st.multiselect('Anos disponíveis',anos,default=anos,key='anos_'+tema)
        if not triagem:
            reg = st.selectbox('Região de saúde',['RS',*regioes],
                               format_func=lambda k:regioes.get(k,'Todas as regiões'),key='reg_ame_serie')
        acoes()
    local = regioes.get(reg,'Rio Grande do Sul')
    titulo(tema,local,'Dados anuais')
    if not escolha:
        st.info('Selecione pelo menos um ano.')
        return
    df = df[df.ano.isin(escolha)]
    if triagem:
        st.caption('PNTN · Totais estaduais até 2025. A cobertura usa os nascimentos informados pelo programa. O prazo considera apenas os triados.')
        df['Cobertura (%)'] = (100*df.triados/df.nascimentos_pntn).round(2)
        metrica = '3 a 5 dias entre triados (%)'
        df[metrica] = (100*df.dias_3_5/df.triados).round(2)
        df = df.rename(columns={'ano':'Ano','nascimentos_pntn':'Nascimentos PNTN','triados':'Triados',
                                'dias_0_2':'0 a 2 dias','dias_3_5':'3 a 5 dias','pontos':'Pontos de coleta'})
        if '2025' in escolha:
            st.caption('Em 2025, o PNTN considera 115.739 nascimentos. A extração do SINASC contém 115.752. Preservamos os respectivos totais.')
        fonte = '[Painel do Ministério da Saúde](https://www.gov.br/saude/pt-br/composicao/saes/triagem-neonatal/painel) · Transcrição estadual dos painéis de cobertura e coleta.'
    else:
        if reg!='RS':
            df = df[df.regiao==reg]
        if df.empty:
            st.info('Sem registro para esta região.')
            return
        df = df.groupby('ano',as_index=False)[['ame','acompanhados']].sum()
        metrica = 'AME (%)'
        df[metrica] = (100*df.ame/df.acompanhados).round(2)
        df = df.rename(columns={'ano':'Ano','ame':'Em AME','acompanhados':'Acompanhados'})
        st.caption('SISVAN · Crianças menores de seis meses acompanhadas com registro de consumo alimentar. O percentual descreve esse grupo e não mede a duração individual do aleitamento.')
        if '2026' in escolha:
            st.warning('2026 parcial. O relatório reúne os registros disponíveis e não especifica o último mês consolidado.')
        fonte = '[SISVAN · Relatórios públicos de consumo alimentar](https://sisaps.saude.gov.br/sisvan/relatoriopublico)'
    fig = px.bar(df,x='Ano',y=metrica,text=metrica,range_y=[0,100])
    fig.update_xaxes(type='category')
    st.plotly_chart(fig,use_container_width=True)
    st.dataframe(df,hide_index=True)
    st.download_button('Baixar indicadores anuais',df.assign(territorio=local).to_csv(
        index=False,sep=';',decimal=',').encode('utf-8-sig'),f'{"pntn" if triagem else "sisvan"}_{reg}.csv','text/csv')
    st.caption(fonte)


def mostrar_siaps():
    df = pd.read_csv(BASE/'siaps_serie.csv',dtype={'ano':str})
    with st.sidebar:
        indicador = st.selectbox('Atendimento',sorted(df.indicador.unique()),key='siaps_atendimento')
        df = df[df.indicador==indicador]
        anos = sorted(df.ano.unique())
        escolha = st.multiselect('Anos disponíveis',anos,default=anos,key='siaps_anos')
        acoes()
    titulo('Pessoas atendidas','Rio Grande do Sul',indicador)
    st.caption('SIAPS · Totais estaduais publicados. Uma mesma pessoa pode aparecer em meses diferentes. O total do período vem diretamente do relatório.')
    if indicador=='Triagem neonatal':
        st.caption('Filtro de idade aplicado pelo SIAPS · menores de 1 ano.')
    if not escolha:
        st.info('Selecione pelo menos um ano.')
        return
    df = df[df.ano.isin(escolha)]
    anuais = df[df.periodo=='Total'][['ano','meses','pessoas']].copy()
    anuais.columns = ['Ano','Meses desde janeiro','Pessoas no período']
    st.dataframe(anuais,hide_index=True)
    mensal = df[df.periodo!='Total'].copy()
    mensal['Mês'] = mensal.periodo.str[:2]
    st.plotly_chart(px.line(mensal,x='Mês',y='pessoas',color='ano',markers=True,
                            labels={'ano':'Ano','pessoas':'Pessoas'}),use_container_width=True)
    st.download_button('Baixar pessoas atendidas', df.to_csv(index=False,sep=';').encode('utf-8-sig'),
                       'siaps_rs.csv','text/csv')
    st.caption('[SIAPS · Práticas assistenciais](https://siaps.saude.gov.br/publico/praticas-assistenciais/procedimentos). Anos sem relatório validado ficam fora da seleção.')
