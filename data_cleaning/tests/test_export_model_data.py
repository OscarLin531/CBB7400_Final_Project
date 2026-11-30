"""Check the shared modeling export against its source and handoff contract."""
import hashlib
import importlib.util
import json
from pathlib import Path
import unittest

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('export_model_data', ROOT/'data_cleaning/export_model_data.py')
exporter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exporter)


class ModelingExportTests(unittest.TestCase):
    def test_export_matches_source_and_metadata(self):
        folder = ROOT/'data/modeling/v0.1'
        path = folder/'modeling_v0.1.csv'
        metadata = json.loads((folder/'modeling_metadata.json').read_text())
        master_path = ROOT/'data/processed/v0.1/master_v0.1.csv'
        master = pd.read_csv(master_path)
        expected = exporter.select_sample(master)
        actual = pd.read_csv(path)
        pd.testing.assert_frame_equal(actual, expected, check_exact=False, rtol=1e-14)
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), metadata['modeling_sha256'])
        self.assertEqual(hashlib.sha256(master_path.read_bytes()).hexdigest(), metadata['source_master_sha256'])
        self.assertEqual(hashlib.sha256((ROOT/'data_cleaning/export_model_data.py').read_bytes()).hexdigest(), metadata['export_script_sha256'])
        self.assertEqual(list(actual.columns), exporter.COLUMNS)
        self.assertEqual((len(actual), int(actual.fpg_ge126.sum()), int(actual.BMXBMI.isna().sum())), (5490, 170, 56))
        flow = pd.read_csv(folder/'sample_flow.csv')
        self.assertEqual(flow.iloc[-1].retained_n, len(actual))
        self.assertTrue((flow.previous_n-flow.excluded_n).eq(flow.retained_n).all())
        self.assertEqual(flow.excluded_n.sum()+len(actual), len(master))

    def test_missing_boolean_flags_are_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Boolean'):
            exporter.select_sample(pd.DataFrame({
                'cohort_b': pd.Series([True, pd.NA], dtype='boolean')
            }))

    def test_string_flags_are_rejected(self):
        # Nonempty 'False' strings must never be treated as True.
        with self.assertRaisesRegex(ValueError, 'Boolean'):
            exporter.select_sample(pd.DataFrame({'cohort_b': ['False']}))


if __name__ == '__main__':
    unittest.main()
