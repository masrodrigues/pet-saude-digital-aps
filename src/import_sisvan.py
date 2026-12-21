"""Importa o relatório anual do RS via Docker Compose. Requer openpyxl no host."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

from openpyxl import load_workbook
from src.import_sia import literal


def carregar(path):
    sheet = load_workbook(path, data_only=True)['Relatorio']
    if (sheet['A4'].value.strip() != 'Ano: 2024 - Mês: TODOS'
            or sheet['F7'].value != 'Aleitamento materno exclusivo em menores de 6 meses'
            or sheet['A39'].value != 'TOTAL ESTADO RIO GRANDE DO SUL'):
        raise ValueError('Relatório incompatível com a edição RS 2024')
    rows = {}
    for _, uf, sigla, codigo, nome, ame, pct, total in list(sheet.values)[8:38]:
        # O exportador gravou o separador de milhar como ponto decimal.
        total = int(str(total).replace('.', ''))
        if (uf != 43 or sigla != 'RS' or codigo in rows or not 0 <= ame <= total
                or abs(100 * ame / total - float(pct.rstrip('%'))) > .00501):
            raise ValueError(nome)
        rows[codigo] = (nome, ame, total)
    sums = (sum(r[1] for r in rows.values()), sum(r[2] for r in rows.values()))
    if len(rows) != 30 or sums != (sheet['F39'].value, int(str(sheet['H39'].value).replace('.', ''))) or sums != (4233, 8097):
        raise ValueError('Totais divergentes')
    return rows


if __name__ == '__main__':
    path = Path(sys.argv[1]) if len(sys.argv)>1 else Path.home()/'Downloads/RelatorioConsumoAlimentar.xlsx'
    rows = carregar(path)
    digest = sha256(path.read_bytes()).hexdigest()
    values = ','.join(f"('sisvan_rs_2024',2024,{int(k)},{literal(nome)},{int(ame)},{total})"
                      for k,(nome,ame,total) in rows.items())
    sql = f"""
    CREATE TABLE IF NOT EXISTS Real_SISVAN_AME (
        fonte VARCHAR(32) NOT NULL, ano SMALLINT NOT NULL, codigo_regiao INT NOT NULL,
        regiao VARCHAR(160) NOT NULL, ame INT NOT NULL, acompanhados INT NOT NULL,
        PRIMARY KEY(fonte,ano,codigo_regiao), FOREIGN KEY(fonte) REFERENCES Real_Fonte(fonte),
        CHECK(acompanhados>0 AND ame BETWEEN 0 AND acompanhados));
    START TRANSACTION;
    INSERT INTO Real_Fonte(fonte,arquivo,sha256)
    VALUES ('sisvan_rs_2024',{literal(path.name)},'{digest}')
    ON DUPLICATE KEY UPDATE sha256=IF(sha256='{digest}',sha256,NULL);
    INSERT INTO Real_SISVAN_AME VALUES {values}
    ON DUPLICATE KEY UPDATE fonte=fonte;
    COMMIT;
    SELECT COUNT(*),SUM(ame),SUM(acompanhados),ROUND(100*SUM(ame)/SUM(acompanhados),2)
    FROM Real_SISVAN_AME WHERE fonte='sisvan_rs_2024';
    """
    subprocess.run(['docker','compose','exec','-T','mysql','sh','-c',
                    'MYSQL_PWD="$MYSQL_PASSWORD" mysql -u "$MYSQL_USER" "$MYSQL_DATABASE"'],
                   input=sql.encode(),check=True)
