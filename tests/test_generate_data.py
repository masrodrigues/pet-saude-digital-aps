import unittest
from datetime import date

import pandas as pd

from src.generate_data import generate_data, summarize


class SyntheticDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reference = date(2026, 9, 27)
        cls.frames = generate_data(5000, 42, cls.reference)

    def test_target_rates_and_volume(self):
        report = summarize(self.frames)
        self.assertEqual(report['triagem_oportuna_pct'], 70)
        self.assertEqual(report['consulta_ate_7_dias_pct'], 65)
        self.assertEqual(len(self.frames['Mae']), 5000)
        self.assertGreater(sum(report['registros_por_tabela'].values()), 5000)

    def test_keys_and_dates(self):
        frames = self.frames
        mothers = frames['Mae'].set_index('id_mae')
        births = frames['Parto'].set_index('id_parto')
        infants = frames['Recem_Nascido'].set_index('id_rn')
        self.assertTrue(mothers.cpf_hash.is_unique)
        self.assertTrue(mothers.cpf_hash.str.fullmatch('[0-9a-f]{64}').all())
        for name, frame in frames.items():
            self.assertTrue(frame.iloc[:, 0].is_unique, name)
            if 'id_ubs' in frame:
                self.assertTrue(frame.id_ubs.isin(frames['UBS'].id_ubs).all())
        for row in infants.itertuples():
            self.assertEqual(row.id_mae, births.loc[row.id_parto, 'id_mae'])
            self.assertEqual(row.data_nascimento, births.loc[row.id_parto, 'data_parto'])
        for row in frames['Consulta_Puerperio'].itertuples():
            self.assertEqual(row.id_mae, births.loc[row.id_parto, 'id_mae'])
            self.assertEqual(row.data_parto, births.loc[row.id_parto, 'data_parto'])
            self.assertLessEqual(row.data_parto, row.data_consulta)
            self.assertLessEqual(row.data_consulta, self.reference)
        for row in frames['Triagem_Neonatal'].itertuples():
            self.assertEqual(row.data_nascimento, infants.loc[row.id_rn, 'data_nascimento'])
            if row.data_coleta is None:
                self.assertIsNone(row.resultado_preliminar)
            else:
                self.assertLessEqual(row.data_nascimento, row.data_coleta)
                self.assertLessEqual(row.data_coleta, self.reference)
                self.assertIsNotNone(row.resultado_preliminar)

    def test_reproducibility(self):
        first = generate_data(20, 19, self.reference)
        second = generate_data(20, 19, self.reference)
        for name in first:
            pd.testing.assert_frame_equal(first[name], second[name])

    def test_small_and_invalid_samples(self):
        summarize(generate_data(1, 42, self.reference))
        with self.assertRaises(ValueError):
            generate_data(0)

    def test_missing_visits_are_not_fabricated(self):
        present = self.frames['Consulta_Puerperio'].id_parto.nunique()
        self.assertEqual(present, 4500)
        self.assertEqual(self.frames['Triagem_Neonatal'].data_coleta.isna().sum(), 400)


if __name__ == '__main__':
    unittest.main()
