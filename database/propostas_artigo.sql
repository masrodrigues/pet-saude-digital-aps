-- MySQL 8. Apenas dados sinteticos. Sem alteracoes persistentes.
USE pet_saude_puerperio;
SET @data_referencia = '2026-09-27';
SET @data_inicio = NULL, @data_fim = NULL, @id_ubs = NULL, @distrito = NULL;

-- 1. Uma linha por parto antes da agregacao. Fundamental inclui todos os niveis.
-- A taxa considera apenas quem voltou antes de seis meses. Seguimento parcial
-- pode subestimar interrupcoes. Interromper exclusividade nao implica desmame total.

-- query: perfil
WITH coorte AS (
    SELECT p.id_parto, p.data_parto, m.escolaridade, m.idade < 18 AS menor_18
    FROM Parto p JOIN Mae m ON m.id_mae=p.id_mae JOIN UBS u ON u.id_ubs=p.id_ubs
    WHERE p.data_parto <= @data_referencia
      AND (@data_inicio IS NULL OR p.data_parto >= @data_inicio)
      AND (@data_fim IS NULL OR p.data_parto <= @data_fim)
      AND (@id_ubs IS NULL OR p.id_ubs=@id_ubs)
      AND (@distrito IS NULL OR u.distrito_sanitario=@distrito)
), ordenadas AS (
    SELECT c.*, ROW_NUMBER() OVER (PARTITION BY c.id_parto ORDER BY c.data_consulta,c.id_consulta) AS ordem
    FROM Consulta_Puerperio c JOIN coorte p ON p.id_parto=c.id_parto
    WHERE c.data_consulta <= @data_referencia
), tipos AS (
    SELECT rn.id_parto,
        CASE WHEN MIN(rn.tipo_parto)=MAX(rn.tipo_parto) THEN MIN(rn.tipo_parto) ELSE 'Misto' END AS tipo_parto
    FROM Recem_Nascido rn GROUP BY rn.id_parto
), seguimento AS (
    SELECT p.id_parto, p.escolaridade, p.menor_18, COALESCE(t.tipo_parto,'Sem_RN') AS tipo_parto,
        MAX(c.id_consulta IS NOT NULL) AS com_seguimento,
        MAX(CASE WHEN c.aleitamento_tipo <> 'Exclusivo' THEN 1 ELSE 0 END) AS interrupcao_observada,
        MAX(@data_referencia >= DATE_ADD(p.data_parto, INTERVAL 6 MONTH)) AS janela_completa
    FROM coorte p JOIN ordenadas f ON f.id_parto=p.id_parto AND f.ordem=1
    LEFT JOIN tipos t ON t.id_parto=p.id_parto
    LEFT JOIN Consulta_Puerperio c ON c.id_parto=p.id_parto
        AND c.data_consulta > f.data_consulta
        AND c.data_consulta <= @data_referencia
        AND c.data_consulta < DATE_ADD(p.data_parto, INTERVAL 6 MONTH)
    WHERE f.aleitamento_tipo='Exclusivo'
      AND f.data_consulta < DATE_ADD(p.data_parto, INTERVAL 6 MONTH)
    GROUP BY p.id_parto, p.escolaridade, p.menor_18, t.tipo_parto
)
SELECT tipo_parto, menor_18,
    CASE WHEN escolaridade IN ('Sem_Instrucao','Fundamental') THEN 'Sem instrucao / Fundamental'
         ELSE 'Medio / Superior' END AS escolaridade_grupo,
    COUNT(*) AS ame_inicial,
    SUM(com_seguimento) AS com_seguimento,
    SUM(1-com_seguimento) AS sem_seguimento,
    SUM(interrupcao_observada) AS interrupcoes_observadas,
    SUM(janela_completa) AS com_janela_completa,
    ROUND(100.0 * SUM(interrupcao_observada) / NULLIF(SUM(com_seguimento),0),2)
        AS percentual_interrupcao_observada
FROM seguimento
GROUP BY tipo_parto, menor_18, escolaridade_grupo
ORDER BY tipo_parto, menor_18, escolaridade_grupo;


-- 2. UBS da coleta e mes da coleta. Media restrita aos atrasos.
-- O ranking inclui somente unidades com atrasos. Exibir o volume junto da media.
-- query: ranking
WITH atrasos AS (
 SELECT SUBSTR(t.data_coleta,1,7) AS mes, u.id_ubs, u.nome,
        COUNT(*) AS coletas, SUM(t.idade_dias_coleta > 5) AS atrasadas,
        AVG(CASE WHEN t.idade_dias_coleta > 5 THEN t.idade_dias_coleta - 5 END) AS media
 FROM Triagem_Neonatal t JOIN UBS u ON u.id_ubs=t.id_ubs
 JOIN Recem_Nascido r ON r.id_rn=t.id_rn
 JOIN Parto p ON p.id_parto=r.id_parto
 JOIN UBS ref_ubs ON ref_ubs.id_ubs=p.id_ubs
 WHERE t.data_coleta <= @data_referencia
   AND (@data_inicio IS NULL OR p.data_parto >= @data_inicio)
   AND (@data_fim IS NULL OR p.data_parto <= @data_fim)
   AND (@id_ubs IS NULL OR p.id_ubs=@id_ubs)
   AND (@distrito IS NULL OR ref_ubs.distrito_sanitario=@distrito)
 GROUP BY mes, u.id_ubs, u.nome
 HAVING atrasadas > 0
)
SELECT mes, nome, id_ubs, coletas, atrasadas, ROUND(media,2) AS dias_excedentes,
       DENSE_RANK() OVER (PARTITION BY mes ORDER BY media DESC) AS posicao
FROM atrasos ORDER BY mes, posicao, id_ubs;

-- 3. Prototipo inteiramente ficticio. Substituir exemplos por uma linha por
-- parto com classificacao de pre-natal definida e validada pela equipe.
-- No 3o dia, antes do prazo de 7 dias, considerar apenas casos sem consulta.
-- Peso arbitrario para demonstrar SQL. Nao estima probabilidade ou falta.
-- query: exemplo
WITH exemplos AS (
 SELECT 'A' AS caso, 1 AS prenatal_incompleto, NULL AS dia_primeira_consulta
 UNION ALL SELECT 'B', 0, NULL
 UNION ALL SELECT 'C', NULL, NULL
 UNION ALL SELECT 'D', 1, 2
)
SELECT caso, prenatal_incompleto,
       CASE prenatal_incompleto WHEN 1 THEN 1 WHEN 0 THEN 0 END AS pontos
FROM exemplos
WHERE dia_primeira_consulta IS NULL OR dia_primeira_consulta > 3
ORDER BY pontos DESC, caso;
