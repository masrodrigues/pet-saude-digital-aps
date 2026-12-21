"""Painéis independentes de produção real e acompanhamento sintético."""
from datetime import date
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import plotly.express as px
import streamlit as st
from sqlalchemy.exc import SQLAlchemyError
from src.db_connector import get_engine
from src.queries import indicadores, busca_ativa, distribuicoes, unidades, avancados

st.set_page_config(page_title='PET-Saúde Digital | APS', page_icon='🩺', layout='wide')


@st.cache_resource
def engine(demo=False, real=False):
    if demo and real:
        from sqlalchemy import create_engine
        db = Path(__file__).resolve().parents[1]/'database/rs2024.sqlite'
        return create_engine(f'sqlite:///file:{db.as_posix()}?mode=ro&immutable=1&uri=true')
    if demo:
        from src.demo import criar_banco
        return criar_banco()
    return get_engine()


def percentage(value):
    return '—' if value is None else f'{float(value):.2f}%'.replace('.', ',')


from src.interface import iniciar, titulo, acoes, resumo
demo = globals().get('DEMO', False)
mode = iniciar(demo)
if mode == 'Dados reais':
    from src.painel_real import mostrar
    try:
        mostrar(engine(demo, real=True))
    except (SQLAlchemyError, KeyError):
        st.error('Verifique a conexão e as cargas reais de SINASC, SIAPS e SIA/SUS no MySQL.')
    st.stop()

titulo('Acompanhamento pós-parto','Porto Alegre','Simulação de atendimentos',sim=True)
st.info('Porto Alegre · Rio Grande do Sul — UBS e atendimentos fictícios, com referências territoriais locais. Corte de observação: 27/09/2026.')

try:
    with engine(demo).connect() as connection:
        units = unidades(connection)
except (SQLAlchemyError, KeyError):
    st.error('Não foi possível conectar ao banco. Verifique se o serviço MySQL está disponível e configurado.')
    st.stop()

with st.sidebar:
    st.markdown('<div class="secao">Filtros da simulação</div>',unsafe_allow_html=True)
    district = st.selectbox('Distrito sanitário', ['Todos'] + sorted(units.distrito_sanitario.unique().tolist()),key='sim_distrito')
    available = units if district == 'Todos' else units[units.distrito_sanitario == district]
    names = dict(zip(available.id_ubs, available.nome))
    unit = st.selectbox('UBS de referência', [None] + list(names), format_func=lambda value: 'Todas' if value is None else names[value],key='sim_ubs')
    period = st.date_input('Período dos nascimentos', value=(date(2025, 9, 27), date(2026, 9, 27)),
                           min_value=date(2000, 1, 1), max_value=date(2100, 12, 31), format='DD/MM/YYYY',key='sim_periodo')
    reference = st.date_input('Data de referência', value=date(2026, 9, 27),
                             min_value=date(2000, 1, 1), max_value=date(2100, 12, 31), format='DD/MM/YYYY',key='sim_ref')
    st.caption('O período seleciona os nascimentos. A referência limita as consultas e coletas consideradas.')
    acoes()

if len(period) != 2:
    st.warning('Selecione a data inicial e a data final do período.')
    st.stop()
if reference > date(2026, 9, 27):
    st.warning('A referência está após o corte dos dados sintéticos. As idades aumentam, mas não há novos atendimentos nessa base.')

filters = dict(data_referencia=reference, data_inicio=period[0], data_fim=period[1],
               id_ubs=unit, distrito=None if district == 'Todos' else district)
try:
    with engine(demo).connect() as connection:
        metrics = indicadores(connection, **filters)
        pending = busca_ativa(connection, **filters)
        screening, feeding = distribuicoes(connection, **filters)
        advanced = avancados(connection, **filters)
        from src.experimental import consultar, mostrar_experimentos
        experimentos = consultar(connection, filters)
except SQLAlchemyError:
    st.error('Não foi possível consultar os indicadores. Verifique a disponibilidade e o esquema do banco.')
    st.stop()

st.caption(f"{metrics['total_recem_nascidos']:,} recém-nascidos · {metrics['total_partos']:,} partos · "
           f"Referência: {reference:%d/%m/%Y}".replace(',', '.'))
cards = st.columns(4)
valores_pdf = []
for column, label, key, detail in [
    (cards[0], 'Triagem oportuna', 'percentual_triagens_oportunas',
     f"{metrics['triagens_oportunas']} de {metrics['total_recem_nascidos']} RN · coleta entre 3 e 5 dias"),
    (cards[1], 'Consulta até 7 dias', 'percentual_consultas_precoces',
     f"{metrics['consultas_precoces']} de {metrics['total_partos']} partos"),
    (cards[2], 'AME na primeira consulta', 'percentual_ame_primeira_consulta',
     f"{metrics['ame_primeira_consulta']} de {metrics['partos_com_consulta']} partos com consulta"),
]:
    valores_pdf.append((label, percentage(metrics[key])))
    column.metric(label, percentage(metrics[key]))
    column.caption(detail)
cards[3].metric('RN para busca ativa', len(pending))
cards[3].caption('Mais de 5 dias sem coleta até a referência')

with st.sidebar:
    resumo('Simulação de atendimentos',f'Porto Alegre | {period[0]:%d/%m/%Y} a {period[1]:%d/%m/%Y}',
           valores_pdf+[('RN para busca ativa',len(pending))],
           ['Dados sintéticos. Referência de '+reference.strftime('%d/%m/%Y'),
            f'Distrito: {district}. UBS: {names.get(unit,"Todas")}.',
            'Coleta oportuna entre 3 e 5 dias. Busca ativa após o 5º dia sem coleta registrada.'])

if metrics['total_partos'] == 0:
    st.info('Nenhum parto encontrado para os filtros selecionados.')
if metrics['rn_com_janela_em_andamento'] or metrics['partos_com_janela_em_andamento']:
    st.warning(f"Janelas ainda em andamento: {metrics['rn_com_janela_em_andamento']} RN com até 5 dias e "
               f"{metrics['partos_com_janela_em_andamento']} partos com até 7 dias. A cobertura é provisória.")

left, right = st.columns(2)
with left:
    st.subheader('Prazos da triagem')
    if screening.empty:
        st.info('Sem recém-nascidos neste recorte.')
    else:
        screening['categoria'] = screening.categoria.replace({'Nao_Realizada': 'Sem coleta registrada'})
        chart = px.bar(screening, x='categoria', y='quantidade', color='categoria',
                       labels={'categoria': 'Situação', 'quantidade': 'Recém-nascidos'},
                       category_orders={'categoria': ['Precoce', 'Oportuna', 'Atrasada', 'Sem coleta registrada']},
                       color_discrete_map={'Precoce': '#8b5cf6', 'Oportuna': '#0f766e', 'Atrasada': '#d97706', 'Sem coleta registrada': '#dc2626'})
        chart.update_layout(showlegend=False, margin=dict(t=15, b=15))
        st.plotly_chart(chart, use_container_width=True)
    st.caption('Precoce: 0–2 dias · Oportuna: 3–5 dias · Atrasada: acima de 5 dias.')
with right:
    st.subheader('Aleitamento na primeira consulta')
    if feeding.empty:
        st.info('Sem consultas registradas até a referência.')
    else:
        chart = px.bar(feeding, x='categoria', y='quantidade', color='categoria',
                       labels={'categoria': 'Aleitamento', 'quantidade': 'Primeiras consultas'},
                       category_orders={'categoria': ['Exclusivo', 'Predominante', 'Complementado', 'Artificial']},
                       color_discrete_sequence=['#0f766e', '#0891b2', '#d97706', '#64748b'])
        chart.update_layout(showlegend=False, margin=dict(t=15, b=15))
        st.plotly_chart(chart, use_container_width=True)
    st.caption('Uma observação por parto. Ausência de consulta não significa abandono do AME.')

st.subheader('Busca ativa')
st.write('Recém-nascidos sem coleta registrada até a referência, ordenados pelo maior tempo após o prazo.')
if pending.empty:
    st.success('Nenhum RN com mais de 5 dias sem coleta neste recorte.')
else:
    display = pending.rename(columns={'id_rn': 'ID do RN', 'id_mae': 'ID da mãe', 'id_parto': 'ID do parto',
        'data_nascimento': 'Nascimento', 'idade_dias': 'Idade (dias)', 'dias_apos_prazo': 'Dias após o prazo',
        'id_ubs': 'ID da UBS', 'ubs': 'UBS', 'distrito_sanitario': 'Distrito', 'motivo': 'Motivo'})
    st.dataframe(display, hide_index=True, use_container_width=True)
    st.download_button('Baixar lista filtrada (CSV)', display.to_csv(index=False).encode('utf-8-sig'),
                       file_name=f'busca_ativa_{reference.isoformat()}.csv', mime='text/csv')

st.subheader('Análises avançadas')
delays_tab, ame_tab, priority_tab = st.tabs(['Atraso por UBS', 'Acompanhamento do AME', 'Prioridade de contato'])
with delays_tab:
    st.caption('Média dos dias além do 5º dia, somente entre coletas atrasadas. Agrupamento pela UBS de referência, não pela unidade coletora. Sem coleta não entra na média.')
    delays = advanced['atrasos_ubs']
    valid = delays.dropna(subset=['media_dias_atraso'])
    if not valid.empty:
        fig = px.bar(valid, x='media_dias_atraso', y='ubs', orientation='h',
                     labels={'media_dias_atraso': 'Média de atraso (dias)', 'ubs': 'UBS'},
                     color_discrete_sequence=['#d97706'])
        fig.update_layout(yaxis={'categoryorder': 'total ascending'})
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info('Nenhuma coleta atrasada neste recorte.')
    if not delays.empty:
        st.dataframe(delays.rename(columns={'ubs': 'UBS', 'media_dias_atraso': 'Média de atraso (dias)',
            'coletas_atrasadas': 'Coletas atrasadas', 'sem_coleta': 'Sem coleta', 'coletados': 'Coletados',
            'total_rn': 'Total de RN', 'distrito_sanitario': 'Distrito', 'id_ubs': 'ID da UBS'}), hide_index=True)
with ame_tab:
    st.caption('Partos com AME inicial e consulta posterior em outra data, antes de completar seis meses-calendário. '
               'A taxa usa apenas os partos com seguimento. Falta de seguimento não é interrupção.')
    st.info('Associações descritivas em dados sintéticos: não demonstram causalidade. Janelas incompletas e diferenças de seguimento limitam a comparação.')
    ame_follow = advanced['acompanhamento_ame']
    if ame_follow.empty:
        st.info('Sem AME inicial elegível neste recorte.')
    else:
        st.dataframe(ame_follow.rename(columns={'tipo_parto': 'Tipo de parto', 'escolaridade_grupo': 'Escolaridade',
            'ame_inicial': 'AME inicial', 'com_seguimento': 'Com seguimento', 'sem_seguimento': 'Sem seguimento',
            'interrupcoes_observadas': 'Interrupções observadas', 'com_janela_completa': 'Janela de 6 meses completa',
            'percentual_interrupcao_observada': 'Interrupção observada (%)'}), hide_index=True)
with priority_tab:
    st.warning('Pontuação didática de pendências, não probabilidade de evasão nem classificação clínica. Não há agenda ou histórico de faltas neste banco.')
    st.caption('Elegíveis: partos com mais de 7 dias sem consulta até a referência. 8–14 dias: 1 ponto; '
               'mais de 14 dias: 2 pontos; pelo menos um RN sem coleta: +1. Alta: 3; intermediária: 2; inicial: 1. '
               'Escolaridade e tipo de parto não alteram a prioridade.')
    priority = advanced['prioridade_consulta']
    if priority.empty:
        st.success('Nenhum parto com consulta inicial pendente neste recorte.')
    else:
        st.write(f'{len(priority)} partos com consulta inicial pendente.')
        priority_display = priority.rename(columns={'id_parto': 'ID do parto', 'id_mae': 'ID da mãe',
            'data_parto': 'Data do parto', 'ubs': 'UBS', 'distrito_sanitario': 'Distrito',
            'dias_pos_parto': 'Dias pós-parto', 'rn_sem_coleta': 'RN sem coleta', 'pontos': 'Pontos',
            'prioridade': 'Prioridade', 'motivo': 'Motivo'})
        st.dataframe(priority_display, hide_index=True)
        st.download_button('Baixar prioridades (CSV)', priority_display.to_csv(index=False).encode('utf-8-sig'),
                           file_name=f'prioridades_{reference.isoformat()}.csv', mime='text/csv')

with st.expander('Como interpretar os indicadores'):
    st.write('Triagem considera todos os RN do recorte. Consulta precoce considera todos os partos, inclusive os sem consulta. '
             'AME inicial considera somente partos com consulta. Gêmeos não duplicam o denominador dos indicadores maternos. '
             'A UBS é a de referência do parto. Percentuais sem denominador aparecem como travessão. '
             'A busca ativa representa ausência de coleta registrada, não comprova que o exame não ocorreu.')

mostrar_experimentos(*experimentos)
