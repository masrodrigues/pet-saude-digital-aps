"""Pré-natal observado e experimentos isolados com dados fictícios."""
from pathlib import Path
import pandas as pd
import streamlit as st
from src.queries import parameters, query_sql

BASE = Path(__file__).resolve().parents[1] / 'database'


def mostrar_prenatal(ids, meses):
    df = pd.read_csv(BASE / 'prenatal_rs.csv', dtype={'ibge': str})
    recorte = df[df.ibge.isin(ids) & df.mes.isin(meses)]
    st.subheader('Consultas de pré-natal')
    st.caption('SINASC 2024 · Nascidos vivos por residência materna e mês de nascimento. Uma gestação múltipla pode gerar mais de um registro.')
    if recorte.empty:
        st.info('Sem registros para o período e território selecionados.')
        return
    totais = recorte.groupby('codigo').total.sum().reindex([1, 2, 3, 4, 9], fill_value=0)
    totais.index = ['Nenhuma', '1 a 3', '4 a 6', '7 ou mais', 'Ignorado']
    tabela = totais.rename_axis('Consultas').reset_index(name='Nascidos vivos')
    tabela['% do total'] = (100 * totais / totais.sum()).round(2).to_numpy()
    st.dataframe(tabela, hide_index=True)
    st.caption('O número de consultas não determina a adequação do pré-natal nem indica falta no puerpério. Veja a simulação em Dados sintéticos.')
    st.divider()


def consultar(con, filters):
    return tuple(pd.read_sql_query(query_sql(k), con, params=parameters(**filters))
                 for k in ('perfil', 'ranking', 'exemplo'))


def mostrar_experimentos(perfil, ranking, exemplo):
    st.header('Análises avançadas e modelagem experimental')
    st.caption('Simulação · Os filtros selecionam partos por data e UBS de referência nas duas primeiras análises.')
    a, b, c = st.tabs(['Interrupção do AME', 'Atrasos por mês', 'Busca ativa experimental'])
    with a:
        st.caption('Entre partos com aleitamento exclusivo na primeira consulta e retorno antes dos seis meses, quantos tiveram registro posterior de alimentação não exclusiva? O seguimento parcial pode subestimar interrupções.')
        perfil['menor_18'] = perfil.menor_18.map({1: 'Menor de 18', 0: '18 ou mais'})
        perfil.columns = ['Parto', 'Idade materna', 'Escolaridade', 'AME inicial', 'Com retorno',
                          'Sem retorno', 'Interrupções', 'Janela completa', '% entre acompanhados']
        st.dataframe(perfil, hide_index=True)
    with b:
        st.caption('Ranking da UBS de coleta por mês do exame. Média dos dias além do 5º dia apenas nas coletas atrasadas. Unidades sem atrasos ficam fora.')
        if ranking.empty:
            st.info('Nenhum atraso registrado no recorte.')
        else:
            mes = st.selectbox('Mês da coleta', sorted(ranking.mes.unique(), reverse=True))
            quadro = ranking[ranking.mes == mes].copy()
            quadro.columns = ['Mês', 'UBS', 'Código', 'Coletas', 'Atrasadas', 'Dias médios de atraso', 'Posição']
            st.dataframe(quadro, hide_index=True)
    with c:
        st.info('Exemplo fixo com quatro casos fictícios, independente dos filtros. No terceiro dia após o parto, excluímos o caso D, que já teve consulta. Pré-natal classificado como incompleto recebe um ponto. Dados desconhecidos ficam sem pontuação.')
        st.dataframe(exemplo.rename(columns={'caso':'Caso', 'prenatal_incompleto':'Pré-natal incompleto (1 = sim)', 'pontos':'Pontos'}), hide_index=True)
        st.caption('Regra didática sem validação preditiva. Não usamos registros reais para classificar pessoas.')
    st.download_button('Baixar as três consultas MySQL', (BASE / 'propostas_artigo.sql').read_bytes(),
                       file_name='propostas_artigo.sql', mime='text/plain')
