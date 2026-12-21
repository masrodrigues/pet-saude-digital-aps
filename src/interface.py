"""Componentes visuais compartilhados pelo painel real e pela simulação."""
from html import escape
from io import BytesIO
from pathlib import Path
import streamlit as st


def iniciar(demo=False):
    css = Path(__file__).with_name('painel.css').read_text(encoding='utf8')
    st.markdown(f'<style>{css}</style>',unsafe_allow_html=True)
    st.sidebar.markdown("""
    <div class="marca"><svg width="42" height="42" viewBox="0 0 44 44">
    <rect width="44" height="44" rx="13" fill="#61DFCA"/>
    <path fill="#10364B" d="M17 8h10v9h9v10h-9v9H17v-9H8V17h9z"/>
    <circle cx="22" cy="22" r="3.5" fill="#61DFCA"/></svg>
    <div>PET-Saúde Digital<small>UFRGS &nbsp; / &nbsp; GAT05</small></div></div>
    """,unsafe_allow_html=True)
    if demo:
        st.sidebar.caption('Versão online · RS 2024 agregado e simulação independente')
    return st.sidebar.radio('Origem dos dados',['Dados reais','Dados sintéticos'],
                            horizontal=True,key='origem',label_visibility='collapsed')


def titulo(nome, local, periodo, sim=False):
    categoria = 'Simulação · Dados fictícios' if sim else 'Dados reais · Rio Grande do Sul'
    st.markdown(f"""<div class="cab {'sim' if sim else ''}">
      <div><div class="selo">{categoria}</div><h1>{escape(nome)}</h1>
      <div class="local">{escape(local)} &nbsp; / &nbsp; {escape(periodo)}</div></div>
      <div class="assinatura">Saúde materno-infantil<br><b>Atenção Primária à Saúde</b></div>
    </div>""",unsafe_allow_html=True)


def limpar():
    for k in list(st.session_state):
        if k not in ('origem','pagina'):
            del st.session_state[k]


def acoes():
    a,b = st.columns(2)
    a.button('Atualizar',icon=':material/refresh:',width='stretch')
    b.button('Limpar',icon=':material/restart_alt:',on_click=limpar,width='stretch',
             help='Restaurar filtros desta página')


def sobre():
    titulo('Sobre o projeto','UFRGS · INF01006','PET-Saúde Digital')
    with st.container(border=True):
        st.subheader('Cuidado após o nascimento')
        st.write('O projeto acompanha o Teste do Pezinho, a consulta puerperal e o aleitamento materno exclusivo na Atenção Primária. A análise territorial ajuda a identificar diferenças de atendimento e lacunas nos registros.')
        st.markdown('**Equipe** · GAT05 — Indicadores  \n**Disciplina** · Projeto de Banco de Dados, UFRGS  \n**Professora** · Renata Galante')
    with st.container(border=True):
        st.subheader('Como ler os indicadores')
        st.write('A triagem oportuna considera o 3º ao 5º dia de vida. O prazo da consulta é de até sete dias após o parto. O aleitamento é observado entre menores de seis meses acompanhados.')
        st.markdown('**SINASC** · Nascidos vivos por residência materna.  \n**SIAPS** · Pessoas por território e período.  \n**SIA/SUS** · Procedimentos por estabelecimento.  \n**SISVAN** · Aleitamento anual por região de saúde.  \n**PNTN** · Cobertura e prazos anuais do estado, transcritos do painel.')
        st.info('Não há vínculo individual entre as bases reais. Busca ativa e seguimento longitudinal estão disponíveis na simulação. Os dois ambientes são independentes.')
    st.caption('Python · Streamlit · Plotly · MySQL · Docker')


def resumo(titulo_pagina, recorte, cards, notas):
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.utils import simpleSplit
    buf = BytesIO()
    c = Canvas(buf,pagesize=(595,842))
    c.setTitle(titulo_pagina)
    c.setFillColorRGB(.06,.21,.29)
    c.rect(0,712,595,130,fill=1,stroke=0)
    c.setFillColorRGB(.45,.93,.84)
    c.setFont('Helvetica-Bold',11)
    c.drawString(36,803,'PET-SAÚDE DIGITAL     /     UFRGS     /     GAT05')
    c.setFillColorRGB(1,1,1)
    c.setFont('Helvetica-Bold',21)
    c.drawString(36,765,titulo_pagina)
    c.setFont('Helvetica',11)
    c.drawString(36,733,recorte)
    y=662
    for rotulo,valor in cards:
        c.setFillColorRGB(.08,.21,.29)
        c.setFont('Helvetica',12)
        c.drawString(36,y,rotulo)
        c.setFillColorRGB(0,.43,.4)
        c.setFont('Helvetica-Bold',14)
        c.drawRightString(559,y,str(valor))
        c.setStrokeColorRGB(.84,.9,.92)
        c.line(36,y-13,559,y-13)
        y-=48
    c.setFillColorRGB(.18,.31,.39)
    c.setFont('Helvetica',11)
    for nota in notas:
        for linha in simpleSplit(nota,'Helvetica',11,518):
            c.drawString(36,y,linha)
            y-=16
        y-=10
    c.save()
    st.download_button('Resumo em PDF',buf.getvalue(),'pet_saude_resumo.pdf',
                       'application/pdf',icon=':material/picture_as_pdf:',width='stretch')
