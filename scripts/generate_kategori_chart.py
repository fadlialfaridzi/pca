import argparse
import json
import os

import pandas as pd

YEAR_HINTS = ['tahun', 'year']
DATE_HINTS = ['tanggal', 'tgl', 'date']
CLASSIFICATION_HINTS = ['klasifikasi', 'kategori', 'jenis', 'perkara']
PALETTE = [
    '#0EA5E9',
    '#10B981',
    '#F97316',
    '#F43F5E',
    '#8B5CF6',
    '#14B8A6',
    '#F59E0B',
    '#6366F1',
]


def ensure_file_exists(path):
    if not os.path.exists(path):
        raise FileNotFoundError(f'Dataset tidak ditemukan: {path}')


def find_column(columns, hints):
    lower_map = {col: col.lower() for col in columns}
    for col, lower in lower_map.items():
        for hint in hints:
            if hint in lower:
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
        parsed = pd.to_datetime(df[date_col], errors='coerce', infer_datetime_format=True, dayfirst=True)
        if parsed.notna().any():
            return parsed.dt.year

    raise ValueError('Kolom tahun atau tanggal tidak ditemukan pada dataset.')


def resolve_classification_series(df):
    class_col = find_column(df.columns, CLASSIFICATION_HINTS)
    if not class_col:
        raise ValueError('Kolom klasifikasi perkara tidak ditemukan pada dataset.')
    return df[class_col]


def normalize_label(value):
    if pd.isna(value):
        return 'Tidak Diketahui'
    value_str = str(value).strip()
    if not value_str:
        return 'Tidak Diketahui'
    return value_str.title()


def build_classification_trend(df, filter_year=None, top_n=6):
    all_years = sorted(df['year'].dropna().unique())
    if not all_years:
        return {
            'labels': [],
            'datasets': [],
            'availableYears': [],
            'filterYear': None,
            'topCategories': [],
        }

    working_df = df.copy()

    if filter_year and filter_year != 'all':
        try:
            filter_year_int = int(filter_year)
            working_df = working_df[working_df['year'] == filter_year_int]
        except ValueError:
            pass
    else:
        filter_year = None

    totals = (
        df.groupby('classification')
        .size()
        .sort_values(ascending=False)
    )

    top_categories = totals.head(top_n).index.tolist()
    filtered = working_df[working_df['classification'].isin(top_categories)]

    labels = sorted(filtered['year'].unique()) if not filtered.empty else []

    datasets = []
    for idx, classification in enumerate(top_categories):
        classification_df = filtered[filtered['classification'] == classification]
        data = []
        for label in labels:
            count = int(classification_df[classification_df['year'] == label].shape[0])
            data.append(count)

        datasets.append({
            'label': classification,
            'data': data,
            'color': PALETTE[idx % len(PALETTE)],
        })

    top_categories_payload = [
        {'label': label, 'total': int(total)}
        for label, total in totals.head(top_n).to_dict().items()
    ]

    return {
        'labels': [str(label) for label in labels],
        'datasets': datasets,
        'availableYears': [str(year) for year in all_years],
        'filterYear': filter_year,
        'topCategories': top_categories_payload,
    }


def main():
    parser = argparse.ArgumentParser(description='Generate classification trend data for dashboard visualization.')
    parser.add_argument('--input', required=True, help='Path ke file CSV hasil clustering.')
    parser.add_argument('--year', required=False, help='Filter tahun tertentu.')
    args = parser.parse_args()

    ensure_file_exists(args.input)
    df = pd.read_csv(args.input)
    if df.empty:
        raise ValueError('Dataset hasil clustering kosong.')

    year_series = resolve_year_series(df)
    classification_series = resolve_classification_series(df)

    working_df = df.copy()
    working_df['year'] = year_series
    working_df = working_df.dropna(subset=['year'])
    working_df['classification'] = classification_series.apply(normalize_label)

    result = build_classification_trend(working_df, args.year)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
