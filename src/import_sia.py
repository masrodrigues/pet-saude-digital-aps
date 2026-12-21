"""Execute python -m src.import_sia na raiz com Docker Compose ativo."""
import csv
import hashlib
import subprocess
from collections import Counter
from decimal import Decimal
from pathlib import Path


def literal(value):
    return "CONVERT(0x" + value.encode().hex() + " USING utf8mb4)" if value else "''"


def main():
    path = Path("data/sia_rs_2024/procedimentos.csv")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    units, codes, facts = {}, {}, {}
    totals = Counter()
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, delimiter=";")
        next(reader)
        for ym, city, _, cnes, name, kind, proc, qty, amount in reader:
            month = ym[:4] + "-" + ym[4:]
            code, description = proc.split(" - ", 1)
            n = Decimal(qty.replace(",", "."))
            value = Decimal(amount.replace(",", "."))
            if not city.startswith("43") or not ym.startswith("2024") or not 1 <= int(ym[4:]) <= 12:
                raise ValueError((ym, city))
            if n != int(n) or n < 0 or not value.is_finite():
                raise ValueError((qty, amount))
            if units.setdefault((month, cnes), (city, name, kind)) != (city, name, kind):
                raise ValueError((month, cnes))
            if codes.setdefault(code, description) != description:
                raise ValueError(code)
            key = month, cnes, code
            if key in facts:
                raise ValueError(key)
            facts[key] = int(n), value
            totals[code] += int(n)
    if len(facts) != 4270 or totals != {"0301010129":9564,"0201020050":9384}:
        raise ValueError(totals)
    sql = ["""
    CREATE TABLE IF NOT EXISTS Real_SIA_Estabelecimento (
      competencia CHAR(7), cnes CHAR(7), ibge CHAR(6) NOT NULL,
      nome VARCHAR(255) NOT NULL, tipo VARCHAR(200) NOT NULL,
      PRIMARY KEY(competencia,cnes), FOREIGN KEY(ibge) REFERENCES Real_Municipio(ibge));
    CREATE TABLE IF NOT EXISTS Real_SIA_Procedimento (
      sigtap CHAR(10) PRIMARY KEY, descricao VARCHAR(255) NOT NULL);
    CREATE TABLE IF NOT EXISTS Real_SIA_Producao (
      fonte VARCHAR(32), competencia CHAR(7), cnes CHAR(7), sigtap CHAR(10),
      quantidade INT NOT NULL CHECK(quantidade>=0), valor DECIMAL(16,2) NOT NULL,
      PRIMARY KEY(fonte,competencia,cnes,sigtap),
      FOREIGN KEY(fonte) REFERENCES Real_Fonte(fonte),
      FOREIGN KEY(competencia,cnes) REFERENCES Real_SIA_Estabelecimento(competencia,cnes),
      FOREIGN KEY(sigtap) REFERENCES Real_SIA_Procedimento(sigtap));
    START TRANSACTION;
    """, f"""INSERT INTO Real_Fonte(fonte,arquivo,sha256)
    VALUES ('sia_rs_2024','procedimentos.csv','{digest}')
    ON DUPLICATE KEY UPDATE sha256=IF(sha256='{digest}',sha256,NULL);"""]
    for table, rows, pk in [
        ("Estabelecimento", [k+v for k,v in units.items()], "cnes"),
        ("Procedimento", list(codes.items()), "sigtap"),
        ("Producao", [("sia_rs_2024",)+k+v for k,v in facts.items()], "fonte")
    ]:
        for i in range(0,len(rows),400):
            values = ["("+",".join(literal(str(x)) for x in row)+")" for row in rows[i:i+400]]
            sql.append(f"INSERT INTO Real_SIA_{table} VALUES "+",".join(values)+
                       f" ON DUPLICATE KEY UPDATE {pk}={pk};")
    sql.append("""COMMIT;
    SELECT sigtap,COUNT(*),SUM(quantidade),COUNT(DISTINCT cnes),COUNT(DISTINCT ibge),
    COUNT(DISTINCT competencia),SUM(IF(tipo LIKE '02 - %',quantidade,0))
    FROM Real_SIA_Producao JOIN Real_SIA_Estabelecimento USING(competencia,cnes)
    WHERE fonte='sia_rs_2024' GROUP BY sigtap;""")
    subprocess.run(["docker","compose","exec","-T","mysql","sh","-c",
        'MYSQL_PWD="$MYSQL_PASSWORD" mysql -u "$MYSQL_USER" "$MYSQL_DATABASE"'],
        input="\n".join(sql).encode(),check=True)


if __name__ == "__main__":
    main()
