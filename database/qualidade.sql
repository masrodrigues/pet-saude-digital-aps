-- 0 = informado, 1 = ausente ou ignorado, 2 = fora do domínio testado.
WITH flags AS (
 SELECT
 CASE WHEN idade_mae IS NULL THEN 1 WHEN idade_mae <= 0 THEN 2 ELSE 0 END idade,
 CASE WHEN COALESCE(escolaridade_codigo,'') IN ('','9') THEN 1
      WHEN escolaridade_codigo NOT IN ('1','2','3','4','5') THEN 2 ELSE 0 END escola,
 CASE WHEN COALESCE(sexo,'') IN ('','0') THEN 1 WHEN sexo NOT IN ('1','2') THEN 2 ELSE 0 END sexo_flag,
 CASE WHEN COALESCE(parto,'') IN ('','Não informado') THEN 1
      WHEN parto NOT IN ('Cesáreo','Vaginal') THEN 2 ELSE 0 END via,
 CASE WHEN peso_g IS NULL THEN 1 WHEN peso_g<=0 THEN 2 ELSE 0 END peso,
 CASE WHEN semanas IS NULL THEN 1 WHEN semanas<=0 THEN 2 ELSE 0 END semanas_flag,
 CASE WHEN COALESCE(apgar5_original,'') IN ('','99') THEN 1
      WHEN apgar5_original NOT IN ('00','01','02','03','04','05','06','07','08','09','10') THEN 2 ELSE 0 END apgar,
 NOT (competencia <=> DATE_FORMAT(nascimento,'%Y-%m')) AS mes_div,
 NOT (faixa_peso <=> CASE WHEN peso_g IS NULL THEN 'Não informado'
      WHEN peso_g<1500 THEN 'Muito baixo peso' WHEN peso_g<2500 THEN 'Baixo peso'
      WHEN peso_g<4000 THEN 'Peso adequado' ELSE 'Peso elevado' END) AS peso_div,
 NOT (gestacao <=> CASE WHEN semanas IS NULL THEN 'Não informado' WHEN semanas<37 THEN 'Prematuro'
      WHEN semanas<42 THEN 'A termo' ELSE 'Pós-termo' END) AS gest_div,
 NOT (faixa_apgar <=> CASE WHEN apgar5_original BETWEEN '00' AND '03' THEN 'Baixo (0 a 3)'
      WHEN apgar5_original BETWEEN '04' AND '06' THEN 'Moderadamente alterado (4 a 6)'
      WHEN apgar5_original BETWEEN '07' AND '10' THEN 'Reassurador (7 a 10)'
      ELSE 'Não informado/ignorado' END) AS apgar_div
 FROM Real_Nascimento WHERE fonte='sinasc_rs_2024' AND ibge_res IN :ids
 AND competencia BETWEEN :inicio AND :fim
)
SELECT COUNT(*) AS total,
 SUM(idade=1) idade_a,SUM(idade=2) idade_i,
 SUM(escola=1) escola_a,SUM(escola=2) escola_i,
 SUM(sexo_flag=1) sexo_a,SUM(sexo_flag=2) sexo_i,
 SUM(via=1) via_a,SUM(via=2) via_i,
 SUM(peso=1) peso_a,SUM(peso=2) peso_i,
 SUM(semanas_flag=1) semanas_a,SUM(semanas_flag=2) semanas_i,
 SUM(apgar=1) apgar_a,SUM(apgar=2) apgar_i,
 SUM(GREATEST(idade,escola,sexo_flag,via,peso,semanas_flag,apgar)=0) completos,
 SUM(mes_div) mes_div,SUM(peso_div) peso_div,SUM(gest_div) gest_div,SUM(apgar_div) apgar_div,
 SUM(GREATEST(mes_div,peso_div,gest_div,apgar_div)) divergentes
FROM flags
