CREATE TABLE IF NOT EXISTS Real_Fonte (
 fonte VARCHAR(32) PRIMARY KEY, arquivo VARCHAR(150) NOT NULL,
 sha256 CHAR(64) UNIQUE NOT NULL, importado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS Real_Municipio (
 ibge CHAR(6) PRIMARY KEY, nome VARCHAR(100)
);
CREATE TABLE IF NOT EXISTS Real_Nascimento (
 fonte VARCHAR(32) NOT NULL, contador VARCHAR(32) NOT NULL,
 ibge_res CHAR(6) NOT NULL, nascimento DATE NOT NULL, competencia CHAR(7) NOT NULL,
 idade_mae INT, escolaridade_codigo VARCHAR(10), sexo VARCHAR(5),
 semanas INT, peso_g INT, apgar5_original VARCHAR(8),
 gestacao VARCHAR(60), parto VARCHAR(60), faixa_peso VARCHAR(60), faixa_apgar VARCHAR(60),
 PRIMARY KEY(fonte,contador), FOREIGN KEY(fonte) REFERENCES Real_Fonte(fonte),
 FOREIGN KEY(ibge_res) REFERENCES Real_Municipio(ibge)
);
CREATE TABLE IF NOT EXISTS Real_SIAPS (
 fonte VARCHAR(32) NOT NULL, sigtap CHAR(10) NOT NULL,
 territorio VARCHAR(6) NOT NULL, competencia VARCHAR(7) NOT NULL,
 pessoas INT NOT NULL CHECK(pessoas>=0),
 PRIMARY KEY(fonte,territorio,competencia), FOREIGN KEY(fonte) REFERENCES Real_Fonte(fonte)
);
CREATE VIEW IF NOT EXISTS Real_RS_2024_Mensal AS
WITH meses AS (SELECT DISTINCT competencia FROM Real_SIAPS WHERE LENGTH(competencia)=7),
n AS (SELECT ibge_res, competencia, COUNT(*) AS nascidos_residentes FROM Real_Nascimento
 WHERE fonte='sinasc_rs_2024' GROUP BY ibge_res,competencia)
SELECT m.ibge,m.nome,c.competencia,COALESCE(n.nascidos_residentes,0) AS nascidos_residentes,
 t.pessoas AS pessoas_triagem,p.pessoas AS pessoas_consulta
FROM Real_Municipio m CROSS JOIN meses c
LEFT JOIN n ON n.ibge_res=m.ibge AND n.competencia=c.competencia
LEFT JOIN Real_SIAPS t ON t.territorio=m.ibge AND t.competencia=c.competencia AND t.fonte='triagem_rs_2024'
LEFT JOIN Real_SIAPS p ON p.territorio=m.ibge AND p.competencia=c.competencia AND p.fonte='puerperio_rs_2024'
WHERE c.competencia LIKE '2024-%';
