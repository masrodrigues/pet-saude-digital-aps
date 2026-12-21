"""Dados inteiramente ficticios. Execute: python -m src.generate_data --help."""
import argparse
import hashlib
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from faker import Faker
from src.geography import synthetic_units

TABLES = ('UBS', 'Mae', 'Parto', 'Recem_Nascido', 'Consulta_Puerperio', 'Triagem_Neonatal')


def generate_data(n=5000, seed=42, reference_date=None):
    """Um parto/RN por mae nesta coorte; esquema admite multiplos e gemelares.

    Nascimentos entre 30 e 365 dias antes da referencia evitam censura dos
    indicadores iniciais. Seguimentos sao limitados a data de referencia.
    """
    if n < 1:
        raise ValueError('A quantidade de maes deve ser positiva.')
    reference_date = reference_date or date.today()
    rng = np.random.default_rng(seed)
    fake = Faker('pt_BR')
    fake.seed_instance(seed)
    rows = {table: [] for table in TABLES}
    rows['UBS'] = synthetic_units()

    # Cotas embaralhadas: percentuais aproximados mesmo em amostras pequenas.
    def categories(proportions):
        cuts = np.rint(np.cumsum(proportions) * n).astype(int)
        result = np.repeat(np.arange(len(proportions)), np.diff(np.r_[0, cuts]))
        rng.shuffle(result)
        return result

    screening = categories([.70, .20, .02, .08])  # oportuna, atrasada, precoce, ausente
    visits = categories([.65, .25, .10])  # precoce, tardia, ausente
    feeding_types = ['Exclusivo', 'Predominante', 'Complementado', 'Artificial']
    for i in range(1, n + 1):
        birth = reference_date - timedelta(days=int(rng.integers(30, 366)))
        ubs = int(rng.integers(1, 13))
        education = str(rng.choice(['Sem_Instrucao', 'Fundamental', 'Medio', 'Superior'],
                                   p=[.03, .27, .50, .20]))
        delivery = str(rng.choice(['Vaginal', 'Cesarea'], p=[.43, .57]))
        rows['Mae'].append(dict(
            id_mae=i, cpf_hash=hashlib.sha256(f'SINTETICO:{seed}:{i}'.encode()).hexdigest(),
            idade=int(np.clip(np.rint(rng.normal(28, 6)), 14, 47)),
            escolaridade=education, qtd_gestacoes=int(min(rng.poisson(1.1)+1, 10))))
        rows['Parto'].append(dict(id_parto=i, id_mae=i, id_ubs=ubs, data_parto=birth))
        low_weight = rng.random() < .09
        weight = rng.normal(2100, 260) if low_weight else rng.normal(3300, 420)
        rows['Recem_Nascido'].append(dict(
            id_rn=i, id_parto=i, id_mae=i, data_nascimento=birth,
            peso_nascer=int(np.clip(round(weight), 500, 5500)), tipo_parto=delivery,
            apgar_5min=int(rng.choice([5, 6, 7, 8, 9, 10], p=[.005, .01, .025, .12, .55, .29])),
            sexo=str(rng.choice(['Feminino', 'Masculino', 'Ignorado'], p=[.489, .509, .002]))))
        kind = screening[i-1]
        days = (int(rng.integers(3, 6)) if kind == 0 else
                int(rng.integers(6, 22)) if kind == 1 else
                int(rng.integers(0, 3)) if kind == 2 else None)
        rows['Triagem_Neonatal'].append(dict(
            id_triagem=i, id_rn=i, id_ubs=ubs, data_nascimento=birth,
            data_coleta=birth + timedelta(days=days) if days is not None else None,
            resultado_preliminar=str(rng.choice(['Pendente', 'Sem_Alteracao', 'Alterado'],
                                               p=[.05, .93, .02])) if days is not None else None))
        if visits[i-1] == 2:
            continue
        first_day = int(rng.integers(1, 8) if visits[i-1] == 0 else rng.integers(8, 29))
        feeding = str(rng.choice(feeding_types, p=[.72, .10, .12, .06]))
        # Associacao artificial para exercicios SQL, sem significado causal/clinico.
        dropout = .12 + .06 * (delivery == 'Cesarea') + .08 * (education in ['Sem_Instrucao', 'Fundamental'])
        for day in [first_day, 30, 60, 90, 120, 180]:
            visit_date = birth + timedelta(days=day)
            if visit_date > reference_date:
                break
            if day != first_day:
                if rng.random() < .18:
                    continue
                if feeding == 'Exclusivo' and rng.random() < dropout:
                    feeding = str(rng.choice(feeding_types[1:]))
            rows['Consulta_Puerperio'].append(dict(
                id_consulta=len(rows['Consulta_Puerperio'])+1,
                id_parto=i, id_mae=i, id_ubs=ubs, data_parto=birth,
                data_consulta=visit_date, aleitamento_tipo=feeding,
                pressao_arterial=f'{int(rng.integers(100, 141))}/{int(rng.integers(60, 91))}',
                sinal_alerta=int(rng.random() < .07)))
    # Colunas explicitas preservam o contrato quando uma tabela fica vazia.
    consultation_columns = ['id_consulta', 'id_parto', 'id_mae', 'id_ubs', 'data_parto',
                            'data_consulta', 'aleitamento_tipo', 'pressao_arterial', 'sinal_alerta']
    frames = {name: pd.DataFrame(records) for name, records in rows.items()}
    frames['Consulta_Puerperio'] = pd.DataFrame(rows['Consulta_Puerperio'], columns=consultation_columns)
    return frames


def summarize(frames):
    triage = frames['Triagem_Neonatal']
    days = (pd.to_datetime(triage.data_coleta) - pd.to_datetime(triage.data_nascimento)).dt.days
    visits = frames['Consulta_Puerperio'].sort_values(['data_consulta', 'id_consulta'])
    first = visits.drop_duplicates('id_parto')
    visit_days = (pd.to_datetime(first.data_consulta) - pd.to_datetime(first.data_parto)).dt.days
    return {
        'registros_por_tabela': {name: len(df) for name, df in frames.items()},
        'triagem_oportuna_pct': round(100 * days.between(3, 5).sum() / len(triage), 2),
        'consulta_ate_7_dias_pct': round(100 * visit_days.between(0, 7).sum() / len(frames['Parto']), 2),
        'ame_primeira_consulta_pct': round(100 * first.aleitamento_tipo.eq('Exclusivo').mean(), 2) if len(first) else None,
    }


def load_database(frames):
    """Insere numa unica transacao, apenas em esquema inicializado e vazio."""
    from sqlalchemy import MetaData, insert, select, func
    from src.db_connector import get_engine

    engine = get_engine()
    try:
        with engine.begin() as connection:
            metadata = MetaData()
            metadata.reflect(bind=connection, only=list(TABLES))
            for name in TABLES:
                if connection.scalar(select(func.count()).select_from(metadata.tables[name])):
                    raise ValueError(f'Tabela {name} ja possui dados; carga cancelada sem apagar registros.')
            for name in TABLES:
                records = frames[name].to_dict(orient='records')
                for offset in range(0, len(records), 1000):
                    connection.execute(insert(metadata.tables[name]), records[offset:offset+1000])
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--maes', type=int, default=5000)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--data-referencia', type=date.fromisoformat, default=date.today())
    parser.add_argument('--output-dir', type=Path, default=Path('data/synthetic'))
    parser.add_argument('--load', action='store_true', help='Carregar MySQL inicializado e vazio')
    args = parser.parse_args()
    if args.maes < 1:
        parser.error('--maes deve ser positivo')
    frames = generate_data(args.maes, args.seed, args.data_referencia)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, frame in frames.items():
        frame.to_csv(args.output_dir / f'{name}.csv', index=False, encoding='utf-8')
    report = dict(seed=args.seed, data_referencia=args.data_referencia.isoformat(),
                  natureza='Sintetico; premissas didaticas, nao calibradas ao SINASC',
                  **summarize(frames))
    (args.output_dir / 'manifest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    if args.load:
        load_database(frames)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
