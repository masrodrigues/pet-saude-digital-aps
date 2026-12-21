"""Comparação territorial com filtros próprios e geometrias locais."""
from pathlib import Path
import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from sqlalchemy import text


@st.cache_data
def limites(regional):
    arquivo = 'regioes.geojson' if regional else 'municipios.geojson'
    return json.loads((Path(__file__).resolve().parents[1]/'mapas'/arquivo).read_bytes())


def mostrar_mapa(engine, meses, indices, intervalo):
    ano = intervalo[0][:4]
    st.subheader(f'Comparação territorial · RS {ano}')
    st.caption('O mapa compara todo o estado para o tema escolhido. Passe o cursor sobre o território para consultar o valor.')
    opcoes = ['Nascidos vivos por residência materna', 'Coletas realizadas', 'Consultas puerperais',
              'Pessoas com coleta', 'Pessoas com consulta puerperal', 'Aleitamento exclusivo em menores de 6 meses']
    escolha = st.selectbox('Indicador do mapa', [opcoes[j] for j in indices])
    i = opcoes.index(escolha)
    regional = i == 5
    inicio, fim = intervalo[0], intervalo[-1]
    comp = ano if len(intervalo)==12 else inicio
    if ano=='2024' and i in (3,4) and 1 < len(intervalo) < 12:
        comp = st.selectbox('Mês para comparar pessoas', intervalo)
    if regional:
        st.caption(f'Regiões de saúde · relatório de {ano}, independente dos meses selecionados.')
    params = dict(inicio=inicio, fim=fim, comp=comp, codigo='0201020050' if i in (1,3) else '0301010129')
    if regional:
        sql = """SELECT regiao, ame, acompanhados FROM Real_SISVAN_AME
                 WHERE ano=2024 AND fonte='sisvan_rs_2024'"""
    elif i == 0:
        sql = """SELECT ibge_res id, COUNT(*) valor FROM Real_Nascimento
                 WHERE fonte='sinasc_rs_2024' AND competencia BETWEEN :inicio AND :fim
                 GROUP BY ibge_res"""
    elif i <= 2:
        sql = """SELECT e.ibge id, SUM(p.quantidade) valor FROM Real_SIA_Producao p
                 JOIN Real_SIA_Estabelecimento e USING(competencia,cnes)
                 WHERE p.fonte='sia_rs_2024' AND p.sigtap=:codigo
                 AND p.competencia BETWEEN :inicio AND :fim GROUP BY e.ibge"""
    else:
        sql = """SELECT territorio id, pessoas valor FROM Real_SIAPS
                 WHERE territorio<>'RS' AND competencia=:comp AND sigtap=:codigo
                 AND fonte IN ('triagem_rs_2024','puerperio_rs_2024')"""
    if ano!='2024':
        from src.ano import mapa_ano
        df = mapa_ano(ano, intervalo, i, params['codigo'])
        if df is None:
            return
    else:
        with engine.connect() as con:
            if i == 0 and con.dialect.name == 'sqlite':
                sql = """SELECT ibge_res id, SUM(total) valor FROM Resumo
                         WHERE competencia BETWEEN :inicio AND :fim GROUP BY ibge_res"""
            if regional and not con.dialect.has_table(con, 'Real_SISVAN_AME'):
                st.info('SISVAN indisponível.')
                return
            df = pd.read_sql(text(sql), con, params=params)
    geo = limites(regional)
    if regional:
        df['id'] = df.regiao.str.extract(r'Região (\d{2})')[0]
        df['valor'] = 100 * df.ame / df.acompanhados
        df['nome'] = df.regiao
        df['texto'] = [f'{v:.2f}% · {n} de {t}'.replace('.',',') for v,n,t in zip(df.valor,df.ame,df.acompanhados)]
    else:
        df['texto'] = df.valor.map(lambda v: f'{int(v):,}'.replace(',','.'))
    ids = {f['id']: f['properties'].get('nome',f['id']) for f in geo['features']}
    if df.id.duplicated().any() or not set(df.id).issubset(ids):
        st.error('Códigos territoriais inconsistentes.')
        return
    if not regional:
        df['nome'] = df.id.map(ids)
    faltam = sorted(set(ids)-set(df.id))
    unidade = ['Nascimentos','Procedimentos','Procedimentos','Pessoas','Pessoas','AME (%)'][i]
    st.caption(f'{len(df)} de {len(ids)} territórios com registro · Cinza indica ausência de registro. '
               + ('Percentual das crianças acompanhadas por região de saúde.' if regional else
                  'Contagens municipais, sem ajuste pela população.'))
    fig = go.Figure()
    if faltam:
        fig.add_choroplethmapbox(geojson=geo, locations=faltam, z=[0]*len(faltam),
            colorscale=['#dce3eb','#dce3eb'],showscale=False,marker_line_width=.5,
            text=[ids[k] for k in faltam],hovertemplate='%{text}<br>Sem registro<extra></extra>')
    teto = 100 if regional else max(1,df.valor.max()) if len(df) else 1
    escala = ['#c6f3e7','#53c6b4','#169595','#12607b','#142c55']
    fig.add_choroplethmapbox(geojson=geo,locations=df.id.tolist(),z=df.valor.tolist(),
        zmin=0,zmax=teto,colorscale=escala if regional else list(zip([0,.01,.05,.2,1],escala)),
        marker_line_color='white',marker_line_width=1 if regional else .45,
        colorbar=dict(title=unidade,thickness=14,len=.7),
        text=(df.nome+'<br>'+df.texto).tolist(),hovertemplate='%{text}<extra></extra>')
    fig.update_layout(mapbox=dict(style='white-bg',center=dict(lat=-30.05,lon=-53.3),zoom=5.25),
                      height=620,margin=dict(l=0,r=0,t=0,b=0))
    st.plotly_chart(fig,use_container_width=True,config={'scrollZoom':True})
    st.caption('Limites e nomes municipais · [IBGE](https://servicodados.ibge.gov.br/api/docs/malhas?versao=3) · '
               'Regiões de saúde · [geobr 2024](https://github.com/ipea/geobr_prep_data/releases/tag/v2.0.0)')
    with st.expander('Consultar valores do mapa'):
        tabela = df[['nome','texto']].rename(columns={'nome':'Território','texto':unidade})
        st.dataframe(tabela.sort_values('Território'),hide_index=True,use_container_width=True)
