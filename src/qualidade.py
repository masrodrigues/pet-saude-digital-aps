"""Auditoria agregada das bases reais."""
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import bindparam, text

SQL = (Path(__file__).resolve().parents[1]/'database/qualidade.sql').read_text(encoding='utf8')
CAMPOS = dict(idade='Idade materna', escola='Escolaridade', sexo='Sexo', via='Tipo de parto',
              peso='Peso ao nascer', semanas='Semanas de gestação', apgar='Apgar no 5º minuto')


def baixar(df, nome):
    st.download_button('Baixar '+nome.replace('_',' '), df.to_csv(index=False,sep=';',decimal=',').encode('utf-8-sig'),
                       nome+'.csv','text/csv')


def matriz_mensal(ids, meses, nascimentos, producao, pessoas, tipos):
    # A grade completa mantém meses sem linha como nulos e preserva os zeros informados.
    idx = pd.MultiIndex.from_product([ids, meses],names=['ibge','competencia'])
    grade = pd.DataFrame(index=idx)
    grade['Nascimentos'] = nascimentos.set_index(['ibge','competencia']).total
    for codigo, nome in tipos.items():
        for base, coluna, chave, medida in [(pessoas,'territorio','pessoas','pessoas'),
                                            (producao,'ibge','quantidade','procedimentos')]:
            recorte = base[(base.sigtap==codigo)&base.competencia.isin(meses)&base[coluna].isin(ids)]
            grade[nome+' · '+medida] = recorte.groupby([coluna,'competencia'])[chave].sum(min_count=1).rename_axis(idx.names)
    return grade.astype('Int64')


def mostrar_qualidade(con, ids, locais, meses, nascimentos, producao, pessoas, ame, tipos, chaves=None):
    ano = meses[0][:4]
    online = con.dialect.name == 'sqlite'
    sql = SQL
    if online:
        campos = ['total','completos','divergentes','mes_div','peso_div','gest_div','apgar_div']
        if ano!='2024':
            campos = ['total','completos']
        campos += [k+s for k in CAMPOS for s in ('_a','_i')]
        sql = 'SELECT '+','.join(f'COALESCE(SUM({k}),0) AS {k}' for k in campos)
        sql += ' FROM Resumo WHERE ibge_res IN :ids AND competencia BETWEEN :inicio AND :fim'
    q = text(sql).bindparams(bindparam('ids',expanding=True))
    r = con.execute(q,dict(ids=chaves or ids,inicio=meses[0],fim=meses[-1])).mappings().one()
    n = r['total']
    grade = matriz_mensal(ids,meses,nascimentos,producao,pessoas,tipos)
    st.caption('Qualidade e consistência · Dados reais · A unidade de análise é o nascimento ou o município em cada mês.')
    a,b,c = st.columns(3)
    a.metric('Nascimentos avaliados',f'{n:,}'.replace(',','.'))
    b.metric('Com os 7 campos válidos',f"{100*r['completos']/n:.2f}%".replace('.',',') if n else 'Sem dados')
    if ano=='2024':
        c.metric('Com divergência interna',int(r['divergentes']) if n else 'Sem dados')
    else:
        c.metric('Com pelo menos uma lacuna',int(n-r['completos']) if n else 'Sem dados')
        grade = grade.drop(columns=[k for k in grade if k.endswith('· pessoas')])
        st.caption('SIAPS indisponível para este ano. A grade considera nascimentos e procedimentos.')
    campos, testes, territorio, fontes = st.tabs(['Preenchimento','Consistência','Lacunas municipais','Referências anuais'])
    with campos:
        if not n:
            st.info('Sem nascimentos registrados para avaliar o preenchimento.')
        else:
            linhas = []
            for k, label in CAMPOS.items():
                aus, inv = int(r[k+'_a']), int(r[k+'_i'])
                linhas.append([label, n-aus-inv, aus, inv, round(100*(aus+inv)/n,3)])
            df = pd.DataFrame(linhas,columns=['Campo','Válidos','Ausentes ou ignorados','Inválidos','Sem valor válido (%)'])
            df = df.sort_values('Sem valor válido (%)',ascending=False)
            st.write(f"**{n-int(r['completos'])} nascimentos** com pelo menos um campo ausente, ignorado ou inválido. Um mesmo nascimento pode aparecer em várias linhas.")
            longo = df.melt('Campo',['Ausentes ou ignorados','Inválidos'],'Situação','Registros')
            if longo.Registros.sum():
                fig = px.bar(longo,x='Registros',y='Campo',color='Situação',orientation='h',
                             color_discrete_sequence=['#d79531','#bb4250'])
                fig.update_yaxes(autorange='reversed')
                st.plotly_chart(fig,use_container_width=True)
            st.dataframe(df,hide_index=True,use_container_width=True)
            baixar(df,'qualidade_dos_campos')
    with testes:
        if ano!='2024':
            st.info('O arquivo original não contém as classificações derivadas da edição de 2024. Verificamos o preenchimento, os domínios e os totais mensais por município.')
            if int(n)==int(nascimentos.total.sum()):
                st.success(f'Os {n} nascimentos do recorte conferem com a série histórica.')
            else:
                st.error('Total divergente da série histórica.')
        else:
            st.write('Comparamos o valor de origem com a classificação gravada no banco. Cada nascimento divergente conta uma vez no cartão, mesmo quando falha em vários testes.')
            regras = {'mes_div':'Mês do nascimento × competência','peso_div':'Peso × faixa de peso',
                      'gest_div':'Semanas × classificação gestacional','apgar_div':'Apgar × faixa no 5º minuto'}
            if n:
                st.dataframe(pd.DataFrame([(v,int(r[k])) for k,v in regras.items()],
                             columns=['Verificação','Divergências']),hide_index=True,use_container_width=True)
            else:
                st.info('Sem registros para testar.')
        st.caption('O domínio verificado inclui números positivos para idade, peso e semanas, códigos de escolaridade de 1 a 5, sexo 1 ou 2, parto vaginal ou cesáreo e Apgar de 00 a 10. Valores extremos positivos não são automaticamente erros. Os testes não comprovam exatidão clínica.')
        with st.expander('Regras e consulta SQL'):
            st.code(sql,language='sql')
    with territorio:
        st.write(f'**{len(ids)} municípios × {len(meses)} meses** · Cada linha do resumo avalia {len(grade)} combinações de município e mês.')
        resumo = pd.DataFrame({'Com registro':grade.count(),'Zero informado':grade.eq(0).sum(),
                               'Sem registro':grade.isna().sum(),
                               'Municípios sem nenhum registro':grade.groupby(level=0).count().eq(0).sum()})
        st.dataframe(resumo.rename_axis('Indicador').reset_index(),hide_index=True,use_container_width=True)
        st.caption('Zeros estão incluídos em “Com registro”. Uma lacuna indica que não há linha na base consultada. Pode não ter ocorrido evento nesse mês. Pessoas e procedimentos têm abrangências diferentes.')
        sel = st.selectbox('Indicador para investigar',grade.columns.tolist())
        filtro = st.radio('Mostrar meses',['Sem registro','Zero informado','Todos'],horizontal=True)
        detalhe = grade.reset_index()
        detalhe.insert(1,'Município',detalhe.ibge.map(lambda k: locais[k]['nome']))
        if filtro=='Sem registro':
            detalhe = detalhe[detalhe[sel].isna()]
        elif filtro=='Zero informado':
            detalhe = detalhe[detalhe[sel].eq(0)]
        if detalhe.empty:
            st.info('Nenhum mês nesta situação para o indicador escolhido.')
        else:
            st.dataframe(detalhe,hide_index=True,use_container_width=True)
            baixar(detalhe,'registros_municipais')
    with fontes:
        if ano!='2024':
            from src.ano import pntn
            from src.serie import carregar
            df = carregar()
            total = int(df.loc[df.Ano==ano,'total'].sum())
            st.info(f'Referência estadual de {ano} · {total} nascimentos no SINASC, independentemente do recorte.')
            painel = pntn(ano)
            if painel:
                st.write(f'PNTN · {painel.nascimentos_pntn} nascimentos de referência. Diferença absoluta de {abs(total-painel.nascimentos_pntn)}.')
            else:
                st.caption('Sem referência anual do PNTN.')
            if not ame.empty:
                st.write(f'SISVAN · {ame.codigo_regiao.nunique()} regiões com {ame.ame.sum()} crianças em aleitamento exclusivo entre {ame.acompanhados.sum()} acompanhadas.')
            else:
                st.caption('Sem relatório anual do SISVAN.')
            return
        st.info('Verificações fixas do RS em 2024, independentes dos filtros municipais e mensais.')
        total = con.execute(text('SELECT SUM(total) FROM Resumo' if online else
                                 "SELECT COUNT(*) FROM Real_Nascimento WHERE fonte='sinasc_rs_2024'")).scalar_one()
        st.write(f'Triagem neonatal · O painel estadual informa 111.988 nascidos vivos. A base de nascimentos apresenta {total:,}. Diferença absoluta de {abs(total-111988)}.'.replace(',','.'))
        st.caption('O total de referência foi transcrito do painel PNTN. A igualdade de totais não demonstra vínculo individual.')
        if ame.empty:
            st.warning('Relatório anual de aleitamento indisponível.')
        else:
            ok = (len(ame)==ame.codigo_regiao.nunique()==30 and ame.ame.sum()==4233 and
                  ame.acompanhados.sum()==8097 and ame.ame.between(0,ame.acompanhados).all())
            if ok:
                st.success('Aleitamento · As 30 regiões conferem com o relatório anual. São 4.233 crianças em aleitamento exclusivo entre 8.097 acompanhadas.')
            else:
                st.warning('Aleitamento · Verifique os códigos regionais, os denominadores e os totais da importação.')
