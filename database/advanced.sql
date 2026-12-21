-- Filtros identicos aos indicadores basicos; UBS de referencia do parto.
SET @data_referencia = '2026-09-27';
SET @data_inicio = NULL;
SET @data_fim = NULL;
SET @id_ubs = NULL;
SET @distrito = NULL;

-- query: atrasos_ubs
SELECT u.id_ubs, u.nome AS ubs, u.distrito_sanitario,
       COUNT(*) AS total_rn,
       COUNT(t.data_coleta) AS coletados,
       SUM(t.data_coleta IS NULL) AS sem_coleta,
       COALESCE(SUM(t.idade_dias_coleta > 5), 0) AS coletas_atrasadas,
       ROUND(AVG(CASE WHEN t.idade_dias_coleta > 5 THEN t.idade_dias_coleta - 5 END), 2)
           AS media_dias_atraso
FROM Parto p JOIN UBS u ON u.id_ubs=p.id_ubs
JOIN Recem_Nascido rn ON rn.id_parto=p.id_parto
LEFT JOIN Triagem_Neonatal t ON t.id_rn=rn.id_rn AND t.data_coleta <= @data_referencia
WHERE p.data_parto <= @data_referencia
  AND (@data_inicio IS NULL OR p.data_parto >= @data_inicio)
  AND (@data_fim IS NULL OR p.data_parto <= @data_fim)
  AND (@id_ubs IS NULL OR p.id_ubs=@id_ubs)
  AND (@distrito IS NULL OR u.distrito_sanitario=@distrito)
GROUP BY u.id_ubs, u.nome, u.distrito_sanitario
ORDER BY media_dias_atraso DESC, u.id_ubs;

-- query: acompanhamento_ame
WITH coorte AS (
    SELECT p.id_parto, p.data_parto, m.escolaridade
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
    SELECT p.id_parto, p.escolaridade, COALESCE(t.tipo_parto,'Sem_RN') AS tipo_parto,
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
    GROUP BY p.id_parto, p.escolaridade, t.tipo_parto
)
SELECT tipo_parto,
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
GROUP BY tipo_parto, escolaridade_grupo
ORDER BY tipo_parto, escolaridade_grupo;

-- query: prioridade_consulta
WITH pendentes AS (
    SELECT p.id_parto, p.id_mae, p.data_parto, u.nome AS ubs, u.distrito_sanitario,
        DATEDIFF(@data_referencia,p.data_parto) AS dias_pos_parto,
        EXISTS (
            SELECT 1 FROM Recem_Nascido rn WHERE rn.id_parto=p.id_parto
            AND DATEDIFF(@data_referencia,rn.data_nascimento)>5
            AND NOT EXISTS (SELECT 1 FROM Triagem_Neonatal t
                WHERE t.id_rn=rn.id_rn AND t.data_coleta<=@data_referencia)
        ) AS rn_sem_coleta
    FROM Parto p JOIN UBS u ON u.id_ubs=p.id_ubs
    WHERE DATEDIFF(@data_referencia,p.data_parto)>7
      AND (@data_inicio IS NULL OR p.data_parto>=@data_inicio)
      AND (@data_fim IS NULL OR p.data_parto<=@data_fim)
      AND (@id_ubs IS NULL OR p.id_ubs=@id_ubs)
      AND (@distrito IS NULL OR u.distrito_sanitario=@distrito)
      AND NOT EXISTS (SELECT 1 FROM Consulta_Puerperio c
          WHERE c.id_parto=p.id_parto AND c.data_consulta<=@data_referencia)
), pontuados AS (
    SELECT *, (CASE WHEN dias_pos_parto>14 THEN 2 ELSE 1 END) + rn_sem_coleta AS pontos
    FROM pendentes
)
SELECT *, CASE pontos WHEN 3 THEN 'Alta' WHEN 2 THEN 'Intermediaria' ELSE 'Inicial' END AS prioridade,
    CONCAT('Sem consulta; ',CASE WHEN dias_pos_parto>14 THEN 'mais de 14 dias' ELSE '8 a 14 dias' END,
           CASE WHEN rn_sem_coleta=1 THEN '; RN sem coleta' ELSE '' END) AS motivo
FROM pontuados
ORDER BY pontos DESC, dias_pos_parto DESC, id_parto;
