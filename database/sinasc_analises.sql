-- Uma linha por nascimento. O parâmetro analise escolhe o par de variáveis.
WITH base AS (
    SELECT CASE :analise
        WHEN 'escola' THEN CASE escolaridade_codigo
            WHEN '1' THEN 'Sem escolaridade' WHEN '2' THEN '1 a 3 anos'
            WHEN '3' THEN '4 a 7 anos' WHEN '4' THEN '8 a 11 anos'
            WHEN '5' THEN '12 anos ou mais' END
        WHEN 'parto' THEN CASE WHEN parto IN ('Cesáreo','Vaginal') THEN parto END
        WHEN 'idade' THEN CASE WHEN idade_mae < 20 THEN 'Até 19 anos'
            WHEN idade_mae < 25 THEN '20 a 24 anos' WHEN idade_mae < 30 THEN '25 a 29 anos'
            WHEN idade_mae < 35 THEN '30 a 34 anos' WHEN idade_mae < 40 THEN '35 a 39 anos'
            WHEN idade_mae >= 40 THEN '40 anos ou mais' END
        WHEN 'gestacao' THEN CASE WHEN semanas < 37 THEN 'Menos de 37 semanas'
            WHEN semanas >= 37 THEN '37 semanas ou mais' END
        WHEN 'municipio' THEN ibge_res
    END AS grupo,
    CASE :analise
        WHEN 'parto' THEN semanas < 37
        WHEN 'idade' THEN CASE WHEN apgar5_original BETWEEN '00' AND '10'
            THEN apgar5_original < '07' END
        ELSE peso_g < 2500
    END AS evento
    FROM Real_Nascimento
    WHERE fonte='sinasc_rs_2024' AND competencia BETWEEN :inicio AND :fim
      AND ibge_res IN :municipios
), resumo AS (
    SELECT grupo, COUNT(*) AS nascimentos, COUNT(evento) AS validos,
           SUM(evento) AS casos
    FROM base GROUP BY grupo
)
SELECT grupo, nascimentos, validos, casos,
       ROUND(100 * casos / NULLIF(validos,0),2) AS taxa,
       ROUND(100 * SUM(CASE WHEN grupo IS NOT NULL THEN casos END) OVER ()
         / NULLIF(SUM(CASE WHEN grupo IS NOT NULL THEN validos END) OVER (),0),2) AS referencia
FROM resumo ORDER BY taxa DESC, grupo
