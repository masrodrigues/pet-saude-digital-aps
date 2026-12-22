"""Indicadores agregados do RS por ano."""
import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import text

MESES = 'Jan Fev Mar Abr Mai Jun Jul Ago Set Out Nov Dez'.split()
TIPOS = {'0201020050': 'Coletas', '0301010129': 'Consultas'}


def numero(n):
    return 'Sem registro' if pd.isna(n) else f'{int(n):,}'.replace(',', '.')


from src import ano as anual_rs
from src.mapa import limites, mostrar_mapa
from src.interface import titulo, acoes, sobre, resumo

TEMAS = {
    'Visão geral': [0,1,2,3,4,5],
    'Nascimentos': [0],
    'Série histórica': [0],
    'Triagem neonatal': [1,3],
    'Consulta puerperal': [2,4],
    'Aleitamento materno exclusivo': [5],
    'Mapa territorial': [0,1,2,3,4,5],
    'Análises avançadas': [0],
    'Qualidade e consistência': [0],
    'Sobre o projeto': [],
}


def razao(pessoas, nascidos):
    if pd.isna(pessoas) or pd.isna(nascidos) or nascidos <= 0:
        return 'Indisponível'
    return f'{100*pessoas/nascidos:.2f}%'.replace('.',',')


def mostrar(engine):
    locais = {f['id']: f['properties'] for f in limites(False)['features']}
    with engine.connect() as con:
        ame = pd.read_sql(text("""
            SELECT codigo_regiao, regiao, ame, acompanhados FROM Real_SISVAN_AME
            WHERE fonte='sisvan_rs_2024' AND ano=2024 ORDER BY codigo_regiao
        """), con) if con.dialect.has_table(con, 'Real_SISVAN_AME') else pd.DataFrame()
        regioes = {r.regiao.split()[1]:r.regiao for r in ame.itertuples()}
        with st.sidebar:
            icones = dict(zip(TEMAS, ['dashboard','child_care','timeline','footprint','clinical_notes','breastfeeding','map','query_stats','fact_check','info']))
            st.markdown('<div class="secao">Navegação</div>',unsafe_allow_html=True)
            tema = st.radio('Tema do projeto',list(TEMAS),key='pagina',label_visibility='collapsed',
                            format_func=lambda t: f':material/{icones[t]}:  {t}')
            indices = TEMAS[tema]
            periodo = '2023–2026' if tema=='Série histórica' else ''
            st.markdown(f'<div class="secao">Filtros · RS {periodo}</div>',unsafe_allow_html=True)
        if tema=='Série histórica':
            from src.serie import mostrar_serie
            mostrar_serie(locais, regioes)
            return
        if tema=='Sobre o projeto':
            sobre()
            return
        with st.sidebar:
            ano = anual_rs.selecionar_ano()
            if ano=='2026':
                st.caption('2026 parcial · Nascimentos até agosto, produção até junho e aleitamento parcial.')
            elif ano=='2025':
                st.caption('SINASC preliminar · Sem relatório de aleitamento.')
        fim_padrao = 'Jun' if ano=='2026' else 'Dez'
        meses_filtro = MESES[:8] if ano=='2026' else MESES
        if tema=='Mapa territorial':
            with st.sidebar:
                a,b = st.select_slider('Período', meses_filtro, value=('Jan',fim_padrao),key='mapa_periodo'+ano)
                acoes()
            titulo(tema,'Rio Grande do Sul',f'{a} a {b} de {ano}')
            mostrar_mapa(engine,MESES,indices,[f'{ano}-{m+1:02}' for m in range(MESES.index(a),MESES.index(b)+1)])
            return
        local_disponivel = (anual_rs.BASE/'cruzamentos_local.sqlite').is_file()
        regional = con.dialect.name == 'sqlite' or (ano!='2024' and not local_disponivel)
        agregado = regional and tema in ('Análises avançadas','Qualidade e consistência')
        with st.sidebar:
            reg = st.selectbox('Região de saúde', ['RS'] + list(regioes),
                               format_func=lambda k: regioes.get(k,'Todas as regiões'), key='regiao')
            ids = [k for k,v in locais.items() if reg=='RS' or v['regiao']==reg]
            ids.sort(key=lambda k: locais[k]['nome'])
            cidade = 'RS'
            a,b = 'Jan',meses_filtro[-1]
            if agregado:
                st.caption('Análises anuais por região ou estado para proteger grupos pequenos.')
            elif indices != [5]:
                cidade = st.selectbox('Município', ['RS']+ids,
                    format_func=lambda k: 'Todos' if k=='RS' else locais[k]['nome'],key='cidade')
                a,b = st.select_slider('Período', meses_filtro, value=('Jan',fim_padrao),key='periodo'+ano)
            else:
                st.caption('Relatório por região para o ano selecionado.')
            acoes()
        meses = [f'{ano}-{m+1:02}' for m in range(MESES.index(a),MESES.index(b)+1)]
        if cidade != 'RS':
            ids = [cidade]
        local = locais[cidade]['nome'] if cidade!='RS' else regioes.get(reg,'Rio Grande do Sul')
        titulo('Saúde materno-infantil' if tema=='Visão geral' else tema,local,f'{a} a {b} de {ano}')
        if ano=='2026':
            st.info('Dados parciais de 2026. Agosto está incompleto no SINASC. O SIA/SUS cobre janeiro a junho.')
        anual = len(meses)==12
        prazo = anual_rs.pntn(ano)
        incompleto = ano=='2026' and b in ('Jul','Ago')
        estadual = reg=='RS' and cidade=='RS'
        ano_rs = anual and estadual
        params = dict(inicio=meses[0], fim=meses[-1])
        if ano!='2024':
            nascimentos, producao, ame = anual_rs.recorte(ano, meses, regioes)
            total_rs = nascimentos.total.sum(min_count=1)
            nascimentos = nascimentos[nascimentos.ibge.isin(ids)]
            pessoas = pd.DataFrame(columns=['territorio','competencia','sigtap','pessoas']).astype({'pessoas':'float64'})
            if tema in ('Análises avançadas','Qualidade e consistência'):
                chaves = sorted({locais[k]['regiao'] for k in ids}) if regional else ids
                with anual_rs.banco_analitico(regional).connect() as analitico:
                    if tema=='Análises avançadas':
                        from src.experimental import mostrar_prenatal
                        from src.sinasc import mostrar_analises
                        mostrar_prenatal(ids, meses)
                        mostrar_analises(analitico, params, chaves, locais, regional=regional)
                    else:
                        from src.qualidade import mostrar_qualidade
                        mostrar_qualidade(analitico, ids, locais, meses, nascimentos,
                                          producao, pessoas, ame, TIPOS, chaves=chaves)
                return
            if any(i in indices for i in (1,2)):
                st.caption(f'Sem relatório de pessoas atendidas do SIAPS para {ano}. As quantidades são procedimentos.')
                if incompleto:
                    st.warning('Para comparar totais de procedimentos, selecione um intervalo até junho. A tabela mensal mostra os registros disponíveis.')
        else:
            if tema == 'Análises avançadas':
                from src.sinasc import mostrar_analises
                from src.experimental import mostrar_prenatal
                mostrar_prenatal(ids, meses)
                mostrar_analises(con, params, ids, locais)
                return
            from src.demo import sql_nascimentos
            nascimentos = pd.read_sql(text(sql_nascimentos(con)),con,params=params)
            total_rs = nascimentos.total.sum(min_count=1)
            nascimentos = nascimentos[nascimentos.ibge.isin(ids)]
            producao = pd.read_sql(text("""
                SELECT p.competencia,p.cnes,e.nome,e.tipo,e.ibge,p.sigtap,p.quantidade
                FROM Real_SIA_Producao p JOIN Real_SIA_Estabelecimento e USING(competencia,cnes)
                WHERE p.fonte='sia_rs_2024' AND p.competencia BETWEEN :inicio AND :fim ORDER BY p.competencia
            """),con,params=params)
            pessoas = pd.read_sql(text("""
                SELECT territorio,competencia,sigtap,pessoas FROM Real_SIAPS
                WHERE fonte IN ('triagem_rs_2024','puerperio_rs_2024')
                AND (competencia BETWEEN :inicio AND :fim OR competencia='2024')
            """),con,params=params)
            if tema == 'Qualidade e consistência':
                from src.qualidade import mostrar_qualidade
                mostrar_qualidade(con, ids, locais, meses, nascimentos, producao, pessoas, ame, TIPOS)
                return
    registros = pessoas
    pessoas = registros[registros.territorio==cidade]
    if cidade=='RS' and reg!='RS':
        pessoas = pessoas.iloc[:0]
    tipos = {k:v for i,(k,v) in enumerate(TIPOS.items(),1) if i in indices}
    producao = producao[producao.ibge.isin(ids) & producao.sigtap.isin(tipos)].copy()
    producao['Município'] = producao.ibge.map(lambda k: locais[k]['nome'])
    producao['Procedimento'] = producao.sigtap.map(tipos)
    recorte = ame if reg=='RS' else ame[ame.regiao==regioes[reg]]
    tem_ame = (anual or indices==[5]) and cidade=='RS' and len(ame)==30
    mensal = pd.DataFrame(index=pd.Index(meses,name='Mês'))
    if 0 in indices or tipos:
        mensal['Nascidos vivos'] = nascimentos.groupby('competencia').total.sum()
    for codigo,label in tipos.items():
        mensal[label] = producao[producao.sigtap==codigo].groupby('competencia').quantidade.sum()
        serie = pessoas[pessoas.sigtap==codigo].set_index('competencia').pessoas
        mensal[label+' · pessoas'] = serie.reindex(meses)
    if tipos:
        total = nascimentos.total.sum(min_count=1)
        cards = [('Nascidos vivos', numero(total))]
        periodo = ano if anual else meses[0] if len(meses)==1 else None
        for codigo,label in tipos.items():
            descricao = 'Coletas do Teste do Pezinho' if label=='Coletas' else 'Consultas puerperais'
            quantidade = mensal[label].sum(min_count=1)
            if len(tipos)==1 and ano=='2024':
                n = pessoas[(pessoas.sigtap==codigo)&(pessoas.competencia==periodo)].pessoas.sum(min_count=1)
                valor = numero(n)
                if periodo is None:
                    valor = 'Ver meses'
                if cidade=='RS' and reg!='RS':
                    valor = 'Sem total regional'
                cards.append(('Pessoas atendidas',valor))
                cards.append(('Pessoas / nascidos vivos',razao(n,total)))
            if len(tipos)>1 or pd.notna(quantidade) or incompleto:
                cards.append((descricao,'Sem total' if incompleto else numero(quantidade)))
        if 1 in indices:
            cards.append(('Coleta de 3 a 5 dias entre triados',('Sem dados' if prazo is None else razao(prazo.dias_3_5,prazo.triados) if ano_rs else 'Só RS anual')))
        if 2 in indices:
            cards.append(('Consulta em até 7 dias','Sem datas'))
        if 5 in indices:
            taxa = 100*recorte.ame.sum()/recorte.acompanhados.sum() if tem_ame else None
            cards.append(('Aleitamento exclusivo (< 6 meses)',f'{taxa:.2f}%'.replace('.',',') if tem_ame else 'Sem dados' if ame.empty else 'Só região/ano'))
        largura = 4 if len(cards)==4 else 3
        for start in range(0,len(cards),largura):
            bloco = cards[start:start+largura]
            for col,(label,value) in zip(st.columns(len(bloco)),bloco):
                col.metric(label,value)
        if len(tipos)==1 and ano=='2024':
            st.caption('Razão exploratória entre pessoas atendidas e nascidos vivos por residência materna. '
                       'As populações podem diferir e a razão pode ultrapassar 100%. Ela não mede cobertura.')
            if not estadual and periodo:
                base = registros[(registros.territorio=='RS') & (registros.competencia==periodo)
                                 & (registros.sigtap==codigo)].pessoas.sum(min_count=1)
                st.write(f'**Referência estadual · {periodo}** — {razao(base,total_rs)} '
                         f'({numero(base)} pessoas para {numero(total_rs)} nascidos vivos).')
        if 1 in indices:
            if prazo:
                st.caption(f'Referência estadual · RS {ano} · {numero(prazo.dias_3_5)} de {numero(prazo.triados)} triados tiveram coleta entre 3 e 5 dias ({razao(prazo.dias_3_5,prazo.triados)}). Cobertura de {razao(prazo.triados,prazo.nascimentos_pntn)} segundo o PNTN.')
            else:
                st.caption(f'Sem dados do PNTN para {ano}.')
        if 2 in indices:
            st.caption('Sem datas individuais de parto e consulta, não é possível avaliar o prazo de 7 dias.')
        for label in tipos.values():
            if mensal[label].isna().all():
                st.info(f'{label} · sem registros de procedimentos por estabelecimento neste recorte. '
                        'Isso não comprova ausência de atendimento.')
    elif indices == [0]:
        st.metric('Nascidos vivos por residência materna',numero(nascimentos.total.sum(min_count=1)))
    if indices==[0]:
        cards = [('Nascidos vivos',numero(nascimentos.total.sum(min_count=1)))]
    if indices==[5]:
        cards = [('Crianças acompanhadas',numero(recorte.acompanhados.sum())),
                 ('Crianças em aleitamento exclusivo',numero(recorte.ame.sum())),
                 ('Aleitamento exclusivo',razao(recorte.ame.sum(),recorte.acompanhados.sum()))] if tem_ame else []
    with st.sidebar:
        if cards:
            resumo(tema,f'{local} | {a} a {b} de {ano}',cards,
                ['Dados reais. SINASC, SIA/SUS, SIAPS, SISVAN e PNTN.',
                 'A razão entre pessoas e nascimentos não mede cobertura. Procedimentos e pessoas são medidas distintas.',
                 'Prazos de triagem disponíveis para o estado no ano completo. Aleitamento disponível por região e ano.'])
    abas = ['Indicadores'] + (['Estabelecimentos'] if tipos else []) + ['Mapa do RS','Como interpretar']
    tabs = st.tabs(abas)
    with tabs[0]:
        if len(mensal.columns):
            st.subheader('Evolução mensal')
            grupos = {
                'Pessoas atendidas': [c for c in mensal if 'pessoas' in c],
                'Procedimentos': list(tipos.values()),
                'Nascidos vivos': ['Nascidos vivos'],
            }
            if len(tipos)>1:
                grupos = dict(reversed(list(grupos.items())))
            disponiveis = {k:[c for c in cols if mensal[c].notna().any()] for k,cols in grupos.items()}
            opcoes = [k for k,v in disponiveis.items() if v]
            if opcoes:
                medida = st.radio('Medida do gráfico',opcoes,horizontal=True) if len(opcoes)>1 else opcoes[0]
                serie = mensal[disponiveis[medida]].rename(columns=lambda c:c.replace(' · pessoas',''))
                longo = serie.reset_index().melt('Mês',var_name='Indicador',value_name='Valor').dropna()
                fig = px.bar(longo,x='Mês',y='Valor',color='Indicador',text='Valor',
                             barmode='group',labels={'Valor':medida},category_orders={'Mês':meses})
                fig.update_xaxes(type='category')
                fig.update_layout(showlegend=len(serie.columns)>1,height=325,margin=dict(l=10,r=15,t=25,b=15),bargap=.32)
                fig.update_traces(marker_cornerradius=5)
                st.plotly_chart(fig,use_container_width=True)
            else:
                st.info('Nenhuma série mensal disponível para este recorte.')
            st.dataframe(mensal.astype('Int64'),use_container_width=True)
            if tipos:
                st.caption('Cada mês pode incluir pessoas já contadas em outro mês. O total anual vem do relatório consolidado. '
                           'Células vazias indicam falta de registro ou de detalhamento. Zero indica um valor informado.')
                if ano=='2024' and anual and estadual and len(tipos)>1:
                    for codigo,label in tipos.items():
                        n = pessoas[(pessoas.sigtap==codigo)&(pessoas.competencia=='2024')].pessoas.sum(min_count=1)
                        st.write(f'{label} · pessoas em 2024 — {numero(n)}')
                with st.expander('Disponibilidade dos dados por município'):
                    matriz = pd.DataFrame({'Município':[locais[k]['nome'] for k in ids]},index=ids)
                    for codigo,label in tipos.items():
                        for medida,base,chave in [('pessoas',registros,'territorio'),('procedimentos',producao,'ibge')]:
                            if medida=='pessoas' and ano!='2024':
                                continue
                            linhas = base[(base.sigtap==codigo)&base.competencia.isin(meses)]
                            contagem = linhas.groupby(chave).competencia.nunique()
                            matriz[label+' · '+medida] = contagem.reindex(ids,fill_value=0)
                    st.caption(f'Meses com registro entre os {len(meses)} selecionados. Zero indica ausência de registro mensal.')
                    st.dataframe(matriz,hide_index=True,use_container_width=True)
            st.download_button('Baixar indicadores mensais',mensal.to_csv(sep=';',decimal=',').encode('utf-8-sig'),'indicadores.csv')
        if 5 in indices:
            if tem_ame:
                st.subheader('Aleitamento materno exclusivo em menores de 6 meses')
                mostrar_ame(recorte,ano)
            else:
                st.info(f'Sem relatório de aleitamento para {ano}.' if ame.empty else 'Aleitamento disponível por região de saúde no ano completo. Selecione o tema Aleitamento para consultar esse recorte.')
    if tipos:
        with tabs[1]:
            if incompleto:
                st.info('Selecione um período até junho para consultar a produção por estabelecimento.')
            else:
                estabelecimentos(producao)
    with tabs[-2]:
        mostrar_mapa(engine,MESES,indices,meses)
    with tabs[-1]:
        if prazo:
            ate5 = prazo.dias_0_2 + prazo.dias_3_5
            st.write(f'RS {ano} · {numero(prazo.pontos)} pontos de coleta. Foram {numero(prazo.dias_0_2)} coletas até o 2º dia e {numero(ate5)} até o 5º dia ({razao(ate5,prazo.triados)} dos triados).')
        st.write('SINASC · Nascimentos por residência materna. SIA/SUS · Procedimentos por local de atendimento. SIAPS · Pessoas por território, sem somar meses ou municípios.')
        st.write('PNTN · Programa Nacional de Triagem Neonatal. Cobertura e prazos estaduais anuais. SISVAN · Crianças acompanhadas por região no ano.')
        st.write('As bases têm abrangências diferentes. Os totais de procedimentos não medem cobertura. Não há vínculo entre mãe, bebê e atendimento nessas bases.')


def estabelecimentos(dados):
    if dados.empty:
        st.info('Sem produção registrada neste recorte.')
        return
    cadastro = dados.drop_duplicates('cnes',keep='last').set_index('cnes')
    cod = st.selectbox('Estabelecimento · somente nesta aba', ['Todos']+list(cadastro.sort_values('nome').index),
        format_func=lambda k: k if k=='Todos' else f'{cadastro.loc[k,"nome"]} · {k}')
    if cod!='Todos':
        dados = dados[dados.cnes==cod]
    st.metric('Estabelecimentos com registros',dados.cnes.nunique())
    ranking = dados.pivot_table(index='cnes',columns='Procedimento',values='quantidade',aggfunc='sum')
    ranking['Total'] = ranking.sum(axis=1)
    tabela = ranking.join(cadastro[['nome','Município']]).sort_values('Total',ascending=False)
    st.dataframe(tabela.reset_index(),hide_index=True,use_container_width=True)
    st.caption('Nome mais recente de cada estabelecimento no período. O arquivo preserva o cadastro mensal.')
    st.download_button('Baixar produção filtrada',dados.to_csv(index=False,sep=';').encode('utf-8-sig'),'producao.csv')


def mostrar_ame(recorte,ano):
    n, total = recorte.ame.sum(), recorte.acompanhados.sum()
    a, b, c = st.columns(3)
    a.metric('Aleitamento exclusivo', f'{100*n/total:.2f}%'.replace('.', ','))
    b.metric('Crianças em AME', numero(n))
    c.metric('Crianças acompanhadas', numero(total))
    st.caption('A proporção considera as crianças acompanhadas. '
               'O relatório não permite verificar a manutenção do aleitamento até completar 6 meses.')
    tabela = recorte.assign(percentual=(100*recorte.ame/recorte.acompanhados).round(2)).rename(columns={
        'codigo_regiao':'Código', 'regiao':'Região de saúde', 'ame':'Em AME',
        'acompanhados':'Acompanhadas', 'percentual':'AME (%)'})
    if len(tabela)>1:
        fig = px.bar(tabela.sort_values('AME (%)'), y='Região de saúde', x='AME (%)',
                     hover_data=['Em AME','Acompanhadas'], orientation='h', height=860,
                     range_x=[0,100], color_discrete_sequence=['#008579'])
        fig.add_vline(x=100*n/total, line_dash='dot', annotation_text='RS')
        fig.update_yaxes(title=None, tickmode='linear')
        st.plotly_chart(fig, use_container_width=True)
    st.dataframe(tabela, hide_index=True, use_container_width=True)
    st.download_button('Baixar dados de aleitamento', tabela.to_csv(index=False,sep=';',decimal=',').encode('utf-8-sig'),
                       f'sisvan_ame_rs_{ano}.csv','text/csv')
