-- Periodo = datas dos partos; unidade = UBS de referencia do parto.
-- Altere a referencia para analisar outra data. NULL significa sem filtro.
SET @data_referencia = '2026-09-27';
SET @data_inicio = NULL;
SET @data_fim = NULL;
SET @id_ubs = NULL;
SET @distrito = NULL;

-- query: indicadores
WITH coorte AS (
    SELECT p.id_parto, p.data_parto
    FROM Parto p JOIN UBS u ON u.id_ubs = p.id_ubs
    WHERE p.data_parto <= @data_referencia
      AND (@data_inicio IS NULL OR p.data_parto >= @data_inicio)
      AND (@data_fim IS NULL OR p.data_parto <= @data_fim)
      AND (@id_ubs IS NULL OR p.id_ubs = @id_ubs)
      AND (@distrito IS NULL OR u.distrito_sanitario = @distrito)
), consultas_ordenadas AS (
    SELECT c.id_parto, c.dias_pos_parto, c.aleitamento_tipo,
           ROW_NUMBER() OVER (
               PARTITION BY c.id_parto ORDER BY c.data_consulta, c.id_consulta
           ) AS ordem
    FROM Consulta_Puerperio c JOIN coorte p ON p.id_parto = c.id_parto
    WHERE c.data_consulta <= @data_referencia
), puerperio AS (
    SELECT COUNT(*) AS total_partos,
           COUNT(c.id_parto) AS partos_com_consulta,
           COALESCE(SUM(c.dias_pos_parto BETWEEN 0 AND 7), 0) AS consultas_precoces,
           COALESCE(SUM(c.aleitamento_tipo = 'Exclusivo'), 0) AS ame_primeira_consulta,
           COALESCE(SUM(DATEDIFF(@data_referencia, p.data_parto) <= 7), 0)
               AS partos_com_janela_em_andamento
    FROM coorte p
    LEFT JOIN consultas_ordenadas c ON c.id_parto = p.id_parto AND c.ordem = 1
), triagem AS (
    SELECT COUNT(*) AS total_recem_nascidos,
           COALESCE(SUM(t.idade_dias_coleta BETWEEN 3 AND 5), 0) AS triagens_oportunas,
           COALESCE(SUM(DATEDIFF(@data_referencia, rn.data_nascimento) <= 5), 0)
               AS rn_com_janela_em_andamento
    FROM Recem_Nascido rn JOIN coorte p ON p.id_parto = rn.id_parto
    LEFT JOIN Triagem_Neonatal t ON t.id_rn = rn.id_rn
        AND t.data_coleta <= @data_referencia
)
SELECT t.*, p.*,
       ROUND(100.0 * triagens_oportunas / NULLIF(total_recem_nascidos, 0), 2)
           AS percentual_triagens_oportunas,
       ROUND(100.0 * consultas_precoces / NULLIF(total_partos, 0), 2)
           AS percentual_consultas_precoces,
       ROUND(100.0 * ame_primeira_consulta / NULLIF(partos_com_consulta, 0), 2)
           AS percentual_ame_primeira_consulta
FROM triagem t CROSS JOIN puerperio p;

-- query: busca_ativa
SELECT rn.id_rn, p.id_mae, p.id_parto, rn.data_nascimento,
       DATEDIFF(@data_referencia, rn.data_nascimento) AS idade_dias,
       DATEDIFF(@data_referencia, rn.data_nascimento) - 5 AS dias_apos_prazo,
       u.id_ubs, u.nome AS ubs, u.distrito_sanitario,
       'Sem coleta registrada ate a referencia' AS motivo
FROM Recem_Nascido rn
JOIN Parto p ON p.id_parto = rn.id_parto
JOIN UBS u ON u.id_ubs = p.id_ubs
WHERE DATEDIFF(@data_referencia, rn.data_nascimento) > 5
  AND (@data_inicio IS NULL OR p.data_parto >= @data_inicio)
  AND (@data_fim IS NULL OR p.data_parto <= @data_fim)
  AND (@id_ubs IS NULL OR p.id_ubs = @id_ubs)
  AND (@distrito IS NULL OR u.distrito_sanitario = @distrito)
  AND NOT EXISTS (
      SELECT 1 FROM Triagem_Neonatal t
      WHERE t.id_rn = rn.id_rn AND t.data_coleta <= @data_referencia
  )
ORDER BY dias_apos_prazo DESC, rn.id_rn;
