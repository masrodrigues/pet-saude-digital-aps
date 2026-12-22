# PET-Saúde Digital — APS

## Versão online

No Streamlit Community Cloud, selecione a branch `main`, a entrada
`streamlit_app.py` e Python 3.12. Mantenha o repositório privado.
Para reproduzir essa versão, instale `requirements.txt` e execute
`streamlit run streamlit_app.py` na raiz. Ela usa o arquivo somente leitura
`database/rs2024.sqlite` e gera a simulação separadamente em memória.
Os agregados têm recortes pequenos, inclusive municípios com um único
nascimento no mês. O painel público restringe as análises detalhadas e a qualidade ao ano por região ou estado. O comparativo municipal de baixo peso permanece local.

O arquivo de 2024 não sincroniza com o banco local. Para atualizá-lo, rode
`python -m src.exportar_online` na raiz com as variáveis MySQL configuradas
e confira os totais antes de enviar o arquivo. O Docker local continua
usando `app/app.py` e MySQL.

## Dados reais do RS em 2024

Com o MySQL local do Compose ativo e PyMySQL instalado, execute
`python -m src.import_reais` para validar em memória e
`python -m src.import_reais --mysql` para importar. Os caminhos dos três
arquivos em Downloads ficam em src/import_reais.py. A edição é fixa e os
hashes ficam em Real_Fonte. Repetir a carga com os mesmos arquivos verifica
os totais sem duplicar registros. Outra versão requer revisão.

Real_Nascimento contém campos selecionados do SINASC classificado.
O contador vale dentro da fonte. O município é de residência da mãe.
Real_Municipio mantém o nome nulo onde nenhum relatório traz o nome.
Real_SIAPS preserva as competências AAAA-MM e os totais AAAA publicados
separadamente, com território RS ou código municipal de seis dígitos.
Não some meses ou municípios para estimar pessoas distintas no ano ou no RS.

```sql
SELECT * FROM Real_RS_2024_Mensal WHERE ibge='431490' ORDER BY competencia;
SELECT fonte, pessoas FROM Real_SIAPS WHERE territorio='RS' AND competencia='2024';
```

A visão compara volumes. NULL significa município ausente do relatório.
Competência de atendimento e mês do nascimento não identificam a mesma
coorte. O painel sintético usa apenas suas tabelas originais.

Primeira entrega da INF01006: esquema MySQL e geração de dados sintéticos.
Recorte geografico de demonstracao: **Porto Alegre, Rio Grande do Sul**.
As 12 UBS Escola sao ficticias, agrupadas em Centro, Partenon, Lomba do
Pinheiro e Restinga, com nomes de bairros locais. A correspondencia territorial
e simplificada e nao constitui cadastro oficial de unidades ou de cobertura.
Referencias: [Conselhos Distritais de Saude](https://prefeitura.poa.br/cms/conselhos-distritais-de-saude)
e [Subprefeituras](https://prefeitura.poa.br/carta-de-servicos/subprefeituras).
O recorte nao representa todo o RS e os indicadores nao sao estatisticas reais
de Porto Alegre. Para atualizar uma carga antiga sem recriar os atendimentos:
`docker compose exec app python -m src.update_geography`.
As consultas basicas, a busca ativa e o dashboard interativo estao implementados.

## Dashboard

### Analises avancadas

As abas avancadas seguem os mesmos filtros e a mesma referencia do painel:

- **Atraso por UBS:** media de `idade_dias_coleta - 5` somente em coletas com
  mais de 5 dias. Sem coleta nao entra na media; unidade e a UBS de referencia.
  A tabela exibe tambem os denominadores e as pendencias. Ausencia de atrasos
  gera media nula, nao zero.
- **AME:** parte dos episodios com AME na primeira consulta antes dos seis
  meses-calendario. Seguimento exige consulta em data posterior, antes de
  completar seis meses e ate a referencia. Qualquer tipo nao exclusivo nesse
  intervalo conta como interrupcao observada, uma vez por parto. A taxa divide
  por episodios com seguimento; a tabela mostra os sem seguimento e quantos
  ja completaram a janela. Nao mede duracao exata, causalidade ou manutencao
  continua entre consultas. Agrupamento por tipo de parto e escolaridade;
  gemeos nao duplicam episodios e tipos diferentes no mesmo parto viram Misto.
- **Prioridade de contato:** apenas partos com mais de 7 dias e nenhuma
  consulta ate a referencia. 8-14 dias = 1 ponto; acima de 14 = 2 pontos;
  algum RN com mais de 5 dias sem coleta = +1. Pontuacao 1/2/3 corresponde a
  inicial/intermediaria/alta. Regra didatica sem validacao clinica ou preditiva.
  Nao usa escolaridade nem tipo de parto para ordenar pessoas. O banco nao
  possui agenda/faltas; portanto nao permite estimar probabilidade de evasao.

SQL completo: `database/advanced.sql`, executavel no MySQL com os SET iniciais.
Python: `src.queries.avancados(connection, data_referencia=..., ...)`.
Regras de pontuacao e grupos de escolaridade sao convencoes do projeto.

Abra http://localhost:8501 depois de `docker compose up -d --build`.
O painel oferece filtros por distrito, UBS, periodo de nascimentos e data de
referencia; tres KPIs percentuais; contagem e tabela de busca ativa; graficos
de prazos da triagem e aleitamento na primeira consulta; exportacao CSV da
lista filtrada. Os filtros afetam todos os resultados. A data inicial de
referencia e 27/09/2026, correspondente ao corte da coorte sintetica.
Use Atualizar dados para repetir as consultas apos novas cargas.
Uma coorte vazia apresenta percentuais como travessao e explicacoes, nao zeros
que poderiam ser interpretados como resultados reais.

Teste funcional do painel (requer a carga sintetica padrao):

```powershell
docker compose exec -e PET_TEST_DASHBOARD=1 app python -m unittest discover -s tests -p test_dashboard.py -v
```

## Indicadores e busca ativa

```powershell
docker compose up -d --build
docker compose exec app python -m src.queries --data-referencia 2026-09-27
docker compose exec app python -m src.queries --data-referencia 2026-09-27 --id-ubs 1
```

Filtros opcionais: `--data-inicio`, `--data-fim` (YYYY-MM-DD), `--id-ubs`
e `--distrito`. O periodo seleciona partos/nascimentos, com limites inclusivos;
a unidade e o distrito sao os de referencia do parto, nao os do atendimento.
`database/queries.sql` e a fonte unica, executavel no MySQL e pelo modulo Python.
No cliente SQL, ajuste os valores SET no inicio do arquivo.

- Triagem: RN com coleta entre dias 3 e 5 / todos os RN da coorte.
- Consulta precoce: partos com primeira consulta entre dias 0 e 7 / todos os
  partos da coorte, inclusive sem consulta. Gemeos nao duplicam o denominador.
- AME inicial: partos com AME na primeira consulta / partos com consulta.
  Empates na data sao resolvidos pelo menor ID da consulta.
- Busca ativa: RN com idade maior que 5 dias sem coleta ate a referencia,
  incluindo linha de triagem ausente, data nula ou coleta posterior ao corte.
- Eventos posteriores a referencia sao ignorados. Essa e uma reconstrucao por
  data do evento, nao uma auditoria de quando o registro entrou no sistema.
- Percentuais sem denominador retornam NULL/None, nao zero. Coortes recentes
  incluem janelas ainda em andamento; essas contagens aparecem no resultado
  para evitar interpretar cobertura provisoria como falha definitiva.
- A data 2026-09-27 corresponde ao corte dos dados sinteticos. Usar a data atual
  aumenta as idades sem adicionar observacoes posteriores a esse corte.

Testes de integracao usam tabelas isoladas com prefixo aleatorio `test_`,
removidas ao final, sem alterar as tabelas do projeto:

```powershell
docker compose exec -e PET_TEST_MYSQL=1 app python -m unittest discover -s tests -v
```

## Execução

Python 3.12. Na raiz do projeto:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m src.generate_data --data-referencia 2026-09-27
```

O padrão gera 5.000 mães, 5.000 partos, 5.000 RN e seus atendimentos em
`data/synthetic/*.csv`; `manifest.json` registra parâmetros e indicadores.
Mesma semente, data de referência e versões de dependências produzem os mesmos dados.
Datas e categorias derivadas pelo MySQL não são exportadas nos CSVs.

Com Docker Compose instalado:

```powershell
Copy-Item .env.example .env
# Edite as duas senhas no .env antes de iniciar.
docker compose up -d --build
docker compose exec app python -m src.generate_data --data-referencia 2026-09-27 --load
```

O Compose lê `.env`; execução Python local lê variáveis do processo (não carrega
`.env` automaticamente). Para MySQL externo, execute `database/schema.sql` com
um cliente MySQL e configure as variáveis indicadas em `.env.example` antes de
usar `--load`. Mantenha o nome `pet_saude_puerperio`, fixado no script SQL.
A carga exige as seis tabelas vazias, usa transação e não apaga dados existentes.
O SQL de inicialização do Docker só executa no primeiro uso do volume.
A interface inicial fica em http://localhost:8501.

## Primeira consulta no VS Code

Depois de instalar o Docker Desktop e reiniciar o Windows se solicitado, abra
o Docker Desktop e aguarde o mecanismo iniciar. No VS Code, abra a pasta do
projeto e selecione **Terminal > Novo Terminal** (PowerShell). Execute cada
comando e aguarde terminar antes de continuar:

```powershell
docker version
docker compose up -d --build
docker compose exec app python -m src.generate_data --data-referencia 2026-09-27 --load
Get-Content -Raw database/queries.sql | docker compose exec -T mysql sh -c 'MYSQL_PWD="$MYSQL_PASSWORD" mysql -u "$MYSQL_USER" -D "$MYSQL_DATABASE" --table'
```

O terceiro comando deve ser executado apenas para a primeira carga, com tabelas
vazias. A última linha pode ser repetida para consultar sem modificar dados.
Ela lê `database/queries.sql`. Com a carga padrão, o resultado esperado é
5.000 recém-nascidos, 3.500 triagens oportunas e 70,00%.
Também é possível executar `./scripts/primeira_consulta.ps1` caso a política
de execução do PowerShell permita scripts locais.

Se `docker` não for reconhecido após a instalação, feche e reabra o VS Code
para atualizar o PATH. Se `docker version` mostrar apenas Client ou erro de
conexão, aguarde o Docker Desktop iniciar antes de prosseguir.

## Decisões de modelagem e limites

- `Parto` identifica o episódio e a UBS responsável, inclusive para pacientes
  sem consulta. Chaves compostas garantem mãe e datas consistentes entre tabelas.
- Dias pós-parto, idade na coleta e status são calculados pelo banco. Dias 3 e 5
  são incluídos na janela oportuna; dias 0–2 são `Precoce`, e acima de 5, `Atrasada`.
- Coleta não realizada tem data e resultado nulos. Ausência completa de linha
  de triagem também deve entrar na busca ativa (usar LEFT JOIN no módulo 3).
- Uma triagem por RN resume a primeira coleta; recoletas ficam fora desta etapa.
- Consultas posteriores à fase puerperal representam seguimento do aleitamento
  até 180 dias para exercícios; não equivalem exatamente a seis meses-calendário.
  O aleitamento está no nível do parto/mãe; alimentação distinta entre gêmeos
  exigirá observação própria por RN. O gerador usa um RN e um parto por mãe.
- Primeira consulta: menor data por parto, com desempate por `id_consulta`.
  O denominador da consulta precoce inclui todos os partos. AME inicial usa
  apenas partos com consulta; falta de observação não significa abandono.
- A coorte tem pelo menos 30 dias de observação. São 70% de triagens oportunas,
  20% atrasadas, 2% precoces e 8% ausentes; 65% dos partos têm consulta até
  7 dias, 25% têm primeira consulta tardia e 10% não têm consulta.
- Demais distribuições e associações são premissas didáticas, não estimativas
  validadas do SINASC. Calibração real exige definir fonte, ano e população.
  Não use os dados para inferir risco clínico ou causalidade.
- `cpf_hash` é SHA-256 de um identificador marcado SINTETICO, nunca de CPF real.
  Nenhum dado pessoal real é utilizado. As UBS sao ficticias; bairros e distritos
  usam referencias de Porto Alegre/RS com associacoes didaticas simplificadas.

Requer MySQL 8.0.16+ para aplicação de CHECK constraints, conforme
[documentação MySQL](https://dev.mysql.com/doc/refman/8.0/en/create-table-check-constraints.html).

## Verificação

```powershell
python -m unittest discover -s tests -v
```

Sem PET_TEST_MYSQL=1, os tres testes de integracao sao ignorados. Os cinco
testes do gerador verificam reprodutibilidade, relacoes, datas e cotas.
Os testes MySQL verificam limites de prazo, gemeos, desempate da primeira
consulta, datas futuras, filtros, coorte vazia e coleta ausente/nula.

Validacao em 20/11/2026: oito testes aprovados no conteiner. Na coorte sintetica
com referencia 27/09/2026, o MySQL retornou 3.500/5.000 triagens oportunas
(70%), 3.250/5.000 partos com consulta precoce (65%), 3.208/4.500 primeiras
consultas com AME (71,29%) e 400 RN para busca ativa.

## Série histórica do RS

Em Dados reais, abra Série histórica e selecione o grupo de indicadores. Os CSVs em database são agregados e funcionam tanto com MySQL local quanto com a demonstração SQLite. Essa extensão não altera as tabelas de 2024.

- **Nascimentos e pré-natal** usa município de residência da mãe e mês de nascimento.
- **Triagem e puerpério** soma quantidades do SIA/SUS por município do estabelecimento e competência. Os códigos são 0201020050 e 0301010129. Se a fonte não cobre todos os meses pedidos, o ano fica vazio. Ausência de linha municipal não comprova que não houve atendimento.
- **Prazo do Teste do Pezinho** traz totais anuais do RS transcritos das páginas Cobertura e Dados Sobre Coleta do [PNTN](https://www.gov.br/saude/pt-br/composicao/saes/triagem-neonatal/painel). A taxa de coleta de 3 a 5 dias usa os triados. A cobertura usa o total SINASC exibido no próprio PNTN. Para 2025 esse denominador difere em 13 do arquivo de nascimentos.
- **Aleitamento exclusivo** usa o [SISVAN](https://sisaps.saude.gov.br/sisvan/relatoriopublico), consumo alimentar, todos os meses, estado RS, todas as regiões de saúde, menores de seis meses. A taxa estadual divide a soma dos casos pela soma dos acompanhados.
- O SIAPS mede pessoas. A comparação mensal de procedimentos do SIA/SUS não substitui essa série. Evite somar pessoas entre competências.

### Reprodução

Os endereços de origem dos ZIPs estão nos scripts. Guarde os arquivos nacionais em data, fora do Git. Para o SIA, nomeie os ZIPs sia2023.zip, sia2025.zip e sia2026.zip. A edição 2024 aproveita data/sia_rs_2024/procedimentos.csv. O importador SISVAN lê RelatorioConsumoAlimentar*.xlsx da pasta Downloads e requer openpyxl.

    python scripts/serie_sinasc.py
    python scripts/serie_sia.py 2023 2024 2025 2026
    python scripts/serie_sisvan.py
    python -m unittest discover -s tests -p test_series.py
    docker compose up -d --build app

Depois de atualizar uma edição, revise a cobertura mensal, os totais de referência dos testes e as legendas antes de publicar.

O importador do SIAPS recebe os caminhos dos CSVs como argumentos de python scripts/serie_siaps.py. Use um arquivo por ano e procedimento, com competências contínuas desde janeiro, pessoas com procedimentos realizados, estado Rio Grande do Sul, sem outras restrições territoriais. Para triagem, selecione menores de um ano. Para consulta puerperal, mantenha todas as idades. O painel usa apenas a linha Total do relatório estadual.

O relatório do SISVAN de 2026 foi transcrito da consulta em tela e conferido pelo total estadual. O script usa a transcrição quando a planilha do ano não está disponível.

### Cruzamentos do SINASC de 2023, 2025 e 2026

Com os quatro ZIPs originais em data/ e a série histórica já gerada, execute `python scripts/cruzamentos.py` antes de reconstruir a imagem da aplicação. A rotina usa os critérios das consultas SQL do projeto, processa os nascimentos em memória e confere os totais por município e competência com a série. A edição de 2024 continua no MySQL local e em rs2024.sqlite na demonstração.

- database/cruzamentos_rs.sqlite contém contagens por região e ano. O mês 01 é a chave técnica da competência anual. Para 2026, o acumulado inclui os meses disponíveis até agosto.
- database/cruzamentos_local.sqlite contém contagens municipais mensais e fica fora do Git. Sem esse arquivo, as edições adicionais usam a visão regional.
- O painel de qualidade mostra os sete campos do SINASC. A comparação com faixas classificadas separadamente só existe na edição de 2024. Nas demais, a conferência usa os totais de nascimentos da série histórica.
