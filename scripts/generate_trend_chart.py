import argparse
import json
import os

import pandas as pd

YEAR_HINTS = ['tahun', 'year']
DATE_HINTS = ['tanggal', 'tgl', 'date']
CLUSTER_HINTS = ['cluster']


def ensure_file_exists(path):
    if not os.path.exists(path):
        raise FileNotFoundError(f'Dataset tidak ditemukan: {path}')


def find_column(columns, hints):
    lower_map = {col: col.lower() for col in columns}
    for col, lower in lower_map.items():
        if any(hint in lower for hint in hints):
            return col
    return None


def coerce_year(value):
    if pd.isna(value):
        return None
    value_str = str(value).strip()
    if not value_str:
        return None

    digits = ''.join(ch for ch in value_str if ch.isdigit())
    if len(digits) >= 4:
        return int(digits[:4])

    if value_str.isdigit():
        num = int(value_str)
        if 0 < num < 100:
            num += 2000 if num < 70 else 1900
        return num

    return None


def resolve_year_series(df):
    year_col = find_column(df.columns, YEAR_HINTS)
    if year_col:
        series = df[year_col].apply(coerce_year)
        if series.notna().any():
            return series

    date_col = find_column(df.columns, DATE_HINTS)
    if date_col:
        parsed = pd.to_datetime(df[date_col], errors='coerce', dayfirst=True, infer_datetime_format=True)
        if parsed.notna().any():
            return parsed.dt.year

    raise ValueError(
        'Tidak dapat menemukan kolom tahun atau tanggal yang valid pada dataset hasil clustering.'
    )


def resolve_cluster_series(df):
    cluster_col = find_column(df.columns, CLUSTER_HINTS)
    if not cluster_col:
        raise ValueError('Kolom cluster tidak ditemukan pada dataset hasil clustering.')

    return df[cluster_col]


PALETTE = [
    '#6366F1', '#0EA5E9', '#10B981', '#F59E0B',
    '#EF4444', '#EC4899', '#14B8A6', '#8B5CF6',
]


def normalize_cluster_label(value):
    if pd.isna(value):
        return '-1'

    value_str = str(value).strip()
    if not value_str:
        return '-1'

    if value_str.lower().startswith('cluster'):
        parts = value_str.split()
        if parts:
            suffix = parts[-1]
            if suffix.isdigit():
                return suffix
    if value_str.isdigit():
        return value_str

    return value_str


def build_cluster_trend(df, filter_year=None):
    all_years = sorted(df['year'].dropna().unique())
    filtered_df = df
    if filter_year and filter_year != 'all':
        try:
            filter_year_int = int(filter_year)
            filtered_df = df[df['year'] == filter_year_int]
        except ValueError:
            filtered_df = df
    else:
        filter_year = None

    if filtered_df.empty:
        return {
            'labels': [],
            'datasets': [],
            'availableYears': [str(year) for year in all_years],
            'clusterTotals': {},
            'filterYear': filter_year,
        }

    labels = sorted(filtered_df['year'].unique())
    cluster_totals = (
        df.groupby('cluster_label')
        .size()
        .to_dict()
    )

    datasets = []

    unique_clusters = sorted(filtered_df['cluster_label'].unique(), key=lambda val: str(val))
    for idx, cluster_value in enumerate(unique_clusters):
        data = []
        for label in labels:
            count = int(
                filtered_df[(filtered_df['cluster_label'] == cluster_value) & (filtered_df['year'] == label)].shape[0]
            )
            data.append(count)

        datasets.append({
            'label': f'Cluster {cluster_value}',
            'cluster': cluster_value,
            'data': data,
            'color': PALETTE[idx % len(PALETTE)],
        })

    return {
        'labels': [str(label) for label in labels],
        'datasets': datasets,
        'availableYears': [str(year) for year in all_years],
        'clusterTotals': {f'Cluster {key}': int(value) for key, value in cluster_totals.items()},
        'filterYear': filter_year,
    }


def main():
    parser = argparse.ArgumentParser(description='Generate cluster trend data for dashboard visualization.')
    parser.add_argument('--input', required=True, help='Path ke file CSV hasil clustering (dengan kolom cluster).')
    parser.add_argument('--year', required=False, help='Filter data berdasarkan tahun tertentu.')
    args = parser.parse_args()

    ensure_file_exists(args.input)

    df = pd.read_csv(args.input)
    if df.empty:
        raise ValueError('Dataset hasil clustering kosong.')

    year_series = resolve_year_series(df)
    cluster_series = resolve_cluster_series(df)

    working_df = df.copy()
    working_df['year'] = year_series
    working_df = working_df.dropna(subset=['year'])

    cluster_values = cluster_series.fillna(-1)
    working_df['cluster_label'] = cluster_values.apply(normalize_cluster_label)

    result = build_cluster_trend(working_df, args.year)

    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
