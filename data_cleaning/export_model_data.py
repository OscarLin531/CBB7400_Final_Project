"""Export the shared modeling sample from master_v0.1.csv.

Input: the unchanged v0.1 master and its metadata.
Output: an eight-column CSV, checksums, sample flow table, and Figure 1 (SVG).
Run from the repository root: python3 data_cleaning/export_model_data.py
"""
import argparse
import hashlib
import json
from pathlib import Path
from xml.sax.saxutils import escape

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MASTER_SHA = '7ab87b7f62a3ee56f059429943dc26bce6ee298bb792ae9e3c88688c56a833aa'
FEATURES = ['LBXGH', 'RIDAGEYR', 'BMXBMI', 'RIAGENDR']
COLUMNS = ['cycle', 'SEQN', *FEATURES, 'fpg_harmonized', 'fpg_ge126']


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def select_sample(master):
    """Keep the agreed population and preserve missing BMI values."""
    if (not pd.api.types.is_bool_dtype(master['cohort_b'])
            or master['cohort_b'].isna().any()):
        raise ValueError('cohort_b must contain nonmissing Boolean values')
    sample = master.loc[master.cohort_b.eq(True) & master.LBXGH.lt(6.5),
                        ['cycle', 'SEQN', *FEATURES, 'fpg_harmonized']].copy()
    if sample.fpg_harmonized.isna().any():
        raise ValueError('Outcome source is missing')
    sample['fpg_ge126'] = sample.fpg_harmonized.ge(126).astype('int64')
    if sample.duplicated(['cycle', 'SEQN']).any():
        raise ValueError('Duplicate participant key')
    if not sample.RIAGENDR.isin([1, 2]).all():
        raise ValueError('Invalid sex code')
    if sample[['LBXGH', 'RIDAGEYR', 'RIAGENDR']].isna().any().any():
        raise ValueError('An input other than BMI is missing')
    # Do not drop or impute BMI: C must fit preprocessing within each fold.
    expected = (29400, 5658, 5490, 170, 56)
    actual = (len(master), int(master.cohort_b.sum()), len(sample),
              int(sample.fpg_ge126.sum()), int(sample.BMXBMI.isna().sum()))
    if actual != expected:
        raise ValueError(f'Sample counts differ: {actual}; expected {expected}')
    return sample[COLUMNS].reset_index(drop=True)


def write_figure(flow, path):
    """Draw the selection steps using counts from the existing QC table."""
    labels = [
        'All participants', 'Age 20 or older', 'Explicitly no prior diabetes',
        'Exclude known pregnancy', 'MEC and survey-design eligibility',
        'Valid HbA1c (cohort A)', 'Valid harmonized FPG',
        'Positive fasting weight (cohort B)', 'HbA1c below 6.5% (modeling sample)',
    ]
    height = 150 + len(flow) * 104
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{height}" viewBox="0 0 1000 {height}">',
           '<rect width="100%" height="100%" fill="white"/>',
           '<g font-family="Arial, sans-serif" fill="#172b3a">',
           '<text x="500" y="34" text-anchor="middle" font-size="23">Figure 1. Selection of the modeling sample</text>']
    for i, (row, label) in enumerate(zip(flow.itertuples(), labels)):
        y = 65 + i * 104
        if i:
            svg += [f'<path d="M500 {y-32} V{y-8} m-5 -6 l5 6 l5 -6" fill="none" stroke="#40596b" stroke-width="2"/>',
                    f'<text x="520" y="{y-15}" font-size="14">Excluded: {row.excluded_n:,}</text>']
        svg += [f'<rect x="190" y="{y}" width="620" height="65" rx="8" fill="#edf5f6" stroke="#64868c"/>',
                f'<text x="500" y="{y+25}" text-anchor="middle" font-size="18">{escape(label)}</text>',
                f'<text x="500" y="{y+50}" text-anchor="middle" font-size="19">n = {row.retained_n:,}</text>']
    bottom = 65 + (len(flow)-1)*104 + 91
    svg += [f'<text x="500" y="{bottom}" text-anchor="middle" font-size="16">FPG ≥126 mg/dL: 170 | FPG &lt;126 mg/dL: 5,320 | Missing BMI: 56</text>',
            f'<text x="500" y="{bottom+25}" text-anchor="middle" font-size="14">Unweighted counts. BMI missingness does not exclude participants.</text>', '</g></svg>']
    path.write_text('\n'.join(svg) + '\n', encoding='utf-8')


def export(master_dir, output):
    master_path = master_dir / 'master_v0.1.csv'
    source_metadata = json.loads((master_dir / 'release_metadata.json').read_text())
    digest = sha256(master_path)
    if digest != MASTER_SHA or digest != source_metadata['master_sha256']:
        raise ValueError('Master checksum differs from the agreed v0.1 source')
    master = pd.read_csv(master_path, na_values=['NA'])
    sample = select_sample(master)
    flow = pd.read_csv(master_dir / 'qc' / 'sample_flow_long.csv')
    flow = flow.loc[flow.cycle.eq('total')].reset_index(drop=True)
    if flow.retained_n.tolist() != [29400, 17057, 14128, 13942, 13323, 12724, 6069, 5658]:
        raise ValueError('Source flow differs from the reviewed sample flow')
    flow.loc[len(flow)] = ['total', '09_modeling_sample', 'HbA1c >=6.5%',
                           5658, 168, len(sample)]
    output.mkdir(parents=True, exist_ok=True)
    csv_path = output / 'modeling_v0.1.csv'
    sample.to_csv(csv_path, index=False, na_rep='NA', float_format='%.17g')
    flow.to_csv(output / 'sample_flow.csv', index=False)
    write_figure(flow, output / 'figure1_sample_flow.svg')
    metadata = {
        'modeling_data_version': '0.1', 'source_master_version': '0.1',
        'source_master_file': master_path.name, 'source_master_sha256': digest,
        'modeling_file': csv_path.name, 'modeling_sha256': sha256(csv_path),
        'export_script_sha256': sha256(Path(__file__)),
        'rows': len(sample), 'columns': COLUMNS, 'features': FEATURES,
        'outcome': 'fpg_ge126', 'outcome_rule': 'fpg_harmonized >=126 mg/dL',
        'selection': 'cohort_b == True and LBXGH <6.5',
        'positive': int(sample.fpg_ge126.sum()), 'negative': int(sample.fpg_ge126.eq(0).sum()),
        'missing_bmi': int(sample.BMXBMI.isna().sum()),
        'bmi_imputed': False, 'survey_weighted': False, 'pandas_version': pd.__version__,
    }
    (output / 'modeling_metadata.json').write_text(json.dumps(metadata, indent=2)+'\n')
    print(f'Wrote {csv_path}: 5,490 rows; 170 positive; 56 missing BMI')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--master-dir', type=Path, default=ROOT/'data/processed/v0.1')
    parser.add_argument('--output-dir', type=Path, default=ROOT/'data/modeling/v0.1')
    args = parser.parse_args()
    export(args.master_dir, args.output_dir)
