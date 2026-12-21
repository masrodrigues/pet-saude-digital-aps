"""Relatórios do SISVAN. Estado RS, todas as regiões, todos os meses."""
import csv
from pathlib import Path
from openpyxl import load_workbook

def carregar(pasta):
    dados = {}
    for path in sorted(pasta.glob('RelatorioConsumoAlimentar*.xlsx')):
        sheet = load_workbook(path, data_only=True)['Relatorio']
        ano = int(sheet['A4'].value.split()[1])
        if (sheet['A4'].value.strip() != f'Ano: {ano} - Mês: TODOS'
                or sheet['F7'].value != 'Aleitamento materno exclusivo em menores de 6 meses'
                or sheet['A39'].value != 'TOTAL ESTADO RIO GRANDE DO SUL'):
            continue
        linhas = {}
        for _,uf,sigla,cod,nome,ame,pct,total in list(sheet.values)[8:38]:
            total = int(str(total).replace('.',''))
            reg = nome.split()[1]
            if (uf!=43 or sigla!='RS' or reg in linhas or not 0<=ame<=total
                    or abs(100*ame/total-float(pct.rstrip('%')))>.00501):
                raise ValueError((ano,nome,ame,pct,total))
            linhas[reg] = (ame,total)
        soma = tuple(map(sum,zip(*linhas.values())))
        if len(linhas)!=30 or soma!=(sheet['F39'].value,int(str(sheet['H39'].value).replace('.',''))):
            raise ValueError((ano,soma))
        print(ano,soma)
        dados[ano]=linhas
    # Transcrição da tela estadual do SISVAN de 2026, regiões 01 a 30.
    # Usar somente quando não houver uma exportação XLSX dessa edição.
    if 2026 not in dados:
        casos = [183,55,137,79,424,11,261,356,113,1547,144,150,160,216,98,
                 125,184,49,43,213,420,93,204,6,274,43,30,113,107,26]
        totais = [328,83,346,116,732,26,536,690,208,2774,258,287,298,345,172,
                  224,346,112,96,411,739,138,409,16,487,74,52,251,192,53]
        assert (sum(casos),sum(totais)) == (5864,10799)
        dados[2026] = {f'{i:02}':v for i,v in enumerate(zip(casos,totais),1)}
    return dados


if __name__=='__main__':
    dados = carregar(Path.home()/'Downloads')
    destino = Path(__file__).resolve().parents[1]/'database/sisvan_serie.csv'
    if destino.exists():
        with destino.open() as f:
            for row in csv.DictReader(f):
                if int(row['ano']) not in dados:
                    raise ValueError('Faltam relatórios de anos já importados')
    with destino.open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['ano','regiao','ame','acompanhados'])
        for ano,linhas in sorted(dados.items()):
            for reg,valores in sorted(linhas.items()):
                w.writerow([ano,reg,*valores])
