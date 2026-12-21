-- MySQL >= 8.0.16. Inicializacao nao destrutiva; nao substitui migracoes.
CREATE DATABASE IF NOT EXISTS pet_saude_puerperio
  CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE pet_saude_puerperio;

CREATE TABLE UBS (
  id_ubs INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  nome VARCHAR(120) NOT NULL,
  distrito_sanitario VARCHAR(80) NOT NULL,
  bairro VARCHAR(80) NOT NULL,
  INDEX idx_ubs_distrito (distrito_sanitario)
) ENGINE=InnoDB;

CREATE TABLE Mae (
  id_mae INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  cpf_hash CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL UNIQUE,
  idade TINYINT UNSIGNED NOT NULL,
  escolaridade ENUM('Sem_Instrucao','Fundamental','Medio','Superior') NOT NULL,
  qtd_gestacoes SMALLINT UNSIGNED NOT NULL,
  CONSTRAINT ck_mae_idade CHECK (idade BETWEEN 10 AND 60),
  CONSTRAINT ck_mae_gestacoes CHECK (qtd_gestacoes >= 1)
) ENGINE=InnoDB;

-- Episodio obstetrico: permite varios partos por mae e varios RN por parto.
-- UBS de referencia permite busca ativa mesmo sem consulta/coleta.
CREATE TABLE Parto (
  id_parto INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  id_mae INT UNSIGNED NOT NULL,
  id_ubs INT UNSIGNED NOT NULL,
  data_parto DATE NOT NULL,
  UNIQUE KEY uq_parto_referencia (id_parto, id_mae, data_parto),
  FOREIGN KEY (id_mae) REFERENCES Mae(id_mae),
  FOREIGN KEY (id_ubs) REFERENCES UBS(id_ubs),
  INDEX idx_parto_ubs_data (id_ubs, data_parto)
) ENGINE=InnoDB;

CREATE TABLE Recem_Nascido (
  id_rn INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  id_parto INT UNSIGNED NOT NULL,
  id_mae INT UNSIGNED NOT NULL,
  data_nascimento DATE NOT NULL,
  peso_nascer SMALLINT UNSIGNED NOT NULL COMMENT 'Gramas',
  tipo_parto ENUM('Vaginal','Cesarea') NOT NULL,
  apgar_5min TINYINT UNSIGNED NOT NULL,
  sexo ENUM('Feminino','Masculino','Ignorado') NOT NULL,
  UNIQUE KEY uq_rn_data (id_rn, data_nascimento),
  FOREIGN KEY (id_parto, id_mae, data_nascimento)
    REFERENCES Parto(id_parto, id_mae, data_parto),
  CONSTRAINT ck_rn_peso CHECK (peso_nascer BETWEEN 300 AND 7000),
  CONSTRAINT ck_rn_apgar CHECK (apgar_5min <= 10),
  INDEX idx_rn_nascimento (data_nascimento)
) ENGINE=InnoDB;

CREATE TABLE Consulta_Puerperio (
  id_consulta INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  id_parto INT UNSIGNED NOT NULL,
  id_mae INT UNSIGNED NOT NULL,
  id_ubs INT UNSIGNED NOT NULL,
  data_parto DATE NOT NULL,
  data_consulta DATE NOT NULL,
  dias_pos_parto INT GENERATED ALWAYS AS (DATEDIFF(data_consulta, data_parto)) STORED,
  aleitamento_tipo ENUM('Exclusivo','Predominante','Complementado','Artificial') NOT NULL,
  pressao_arterial VARCHAR(7) NOT NULL COMMENT 'Sistolica/diastolica em mmHg',
  sinal_alerta BOOLEAN NOT NULL DEFAULT FALSE,
  FOREIGN KEY (id_parto, id_mae, data_parto)
    REFERENCES Parto(id_parto, id_mae, data_parto),
  FOREIGN KEY (id_ubs) REFERENCES UBS(id_ubs),
  CONSTRAINT ck_consulta_data CHECK (data_consulta >= data_parto),
  CONSTRAINT ck_consulta_alerta CHECK (sinal_alerta IN (0, 1)),
  INDEX idx_consulta_parto_data (id_parto, data_consulta, id_consulta),
  INDEX idx_consulta_ubs_data (id_ubs, data_consulta)
) ENGINE=InnoDB;

-- Uma linha resume a primeira coleta de cada RN; recoletas exigem tabela propria.
CREATE TABLE Triagem_Neonatal (
  id_triagem INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  id_rn INT UNSIGNED NOT NULL UNIQUE,
  id_ubs INT UNSIGNED NOT NULL,
  data_nascimento DATE NOT NULL,
  data_coleta DATE NULL,
  idade_dias_coleta INT GENERATED ALWAYS AS (DATEDIFF(data_coleta, data_nascimento)) STORED,
  status_coleta VARCHAR(13) GENERATED ALWAYS AS (
    CASE WHEN data_coleta IS NULL THEN 'Nao_Realizada'
         WHEN DATEDIFF(data_coleta, data_nascimento) < 3 THEN 'Precoce'
         WHEN DATEDIFF(data_coleta, data_nascimento) <= 5 THEN 'Oportuna'
         ELSE 'Atrasada' END
  ) STORED,
  resultado_preliminar ENUM('Pendente','Sem_Alteracao','Alterado') NULL,
  FOREIGN KEY (id_rn, data_nascimento) REFERENCES Recem_Nascido(id_rn, data_nascimento),
  FOREIGN KEY (id_ubs) REFERENCES UBS(id_ubs),
  CONSTRAINT ck_triagem_data CHECK (data_coleta IS NULL OR data_coleta >= data_nascimento),
  CONSTRAINT ck_triagem_resultado CHECK (
    (data_coleta IS NULL AND resultado_preliminar IS NULL) OR
    (data_coleta IS NOT NULL AND resultado_preliminar IS NOT NULL)
  ),
  INDEX idx_triagem_ubs_data (id_ubs, data_coleta),
  INDEX idx_triagem_status (status_coleta)
) ENGINE=InnoDB;
