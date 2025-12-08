import argparse
import csv
import json
import math
import os
import re
import sys
from datetime import datetime

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler

SUPPORTED_EXTENSIONS = {'.csv', '.json'}
REQUIRED_COLUMNS = ['klasifikasi', 'tahun_registrasi']


def load_dataset(path):
    ext = os.path.splitext(path)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported dataset format: {ext}")

    if ext == '.csv':
        return pd.read_csv(path)

    records = _load_json(path)
    return pd.DataFrame(records)


def _load_csv(path):
    rows = []
    with open(path, encoding='utf-8') as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            rows.append(dict(row))
    return rows


def _load_json(path):
    with open(path, encoding='utf-8') as fh:
        data = json.load(fh)

    if isinstance(data, list):
        return [dict(item) for item in data]

    if isinstance(data, dict):
        for value in data.values():
            if isinstance(value, list):
                return [dict(item) for item in value]

    raise ValueError('JSON dataset must be an array or contain an array value')


def extract_year(value):
    if value is None:
        return ''

    value_str = str(value).strip()
    if not value_str:
        return ''

    if value_str.isdigit():
        # Normalize two-digit years to 2000+ assumption for modern data
        if len(value_str) == 2:
            year_int = int(value_str)
            year_int += 2000 if year_int < 70 else 1900
            return str(year_int)
        return value_str

    date_formats = (
        '%d-%b-%y',
        '%d-%b-%Y',
        '%d-%m-%Y',
        '%Y-%m-%d',
        '%d/%m/%Y',
        '%Y/%m/%d',
    )

    for fmt in date_formats:
        try:
            parsed = datetime.strptime(value_str, fmt)
            return str(parsed.year)
        except (ValueError, TypeError):
            continue

    match = re.search(r'(20\d{2}|19\d{2})', value_str)
    if match:
        return match.group(1)

    return ''


def prepare_dataframe(df):
    working_df = df.copy()

    if 'klasifikasi' not in working_df.columns:
        working_df['klasifikasi'] = ''

    if 'tahun_registrasi' not in working_df.columns:
        working_df['tahun_registrasi'] = ''

    if 'nomor' not in working_df.columns:
        working_df['nomor'] = ''

    def resolve_year(row):
        raw_year = row.get('tahun_registrasi') if isinstance(row, dict) else row['tahun_registrasi']
        if not _is_missing(raw_year):
            return extract_year(raw_year)

        for candidate_key in ('tanggal_register', 'tanggal_registrasi', 'tanggal', 'tgl_register'):
            if candidate_key in row and not _is_missing(row[candidate_key]):
                extracted = extract_year(row[candidate_key])
                if extracted:
                    return extracted
        return ''

    base_columns = [col for col in ('nomor', 'klasifikasi', 'tahun_registrasi') if col in working_df.columns]
    
    # Pertahankan kolom status dan lama_proses jika ada
    additional_columns = []
    for col in working_df.columns:
        col_lower = col.lower()
        if 'status' in col_lower or ('lama' in col_lower and 'proses' in col_lower):
            additional_columns.append(col)
    
    all_columns = base_columns + additional_columns

    if isinstance(working_df, pd.DataFrame):
        working_df['tahun_registrasi'] = working_df.apply(resolve_year, axis=1)
        working_df['klasifikasi'] = working_df['klasifikasi'].fillna('').astype(str).str.strip()
        working_df['nomor'] = working_df['nomor'].fillna('').astype(str).str.strip()
        # Ambil semua kolom yang diperlukan
        result_df = working_df[all_columns].copy()
    else:
        # Fallback if working_df is list of dicts
        prepared_rows = []
        for raw in working_df:
            year_val = resolve_year(raw)
            row_data = {
                'nomor': str(raw.get('nomor') or '').strip(),
                'klasifikasi': str(raw.get('klasifikasi') or '').strip(),
                'tahun_registrasi': year_val,
            }
            # Tambahkan status dan lama_proses jika ada
            for col in additional_columns:
                if col in raw:
                    row_data[col] = raw[col]
            prepared_rows.append(row_data)
        result_df = pd.DataFrame(prepared_rows)

    return result_df


def remove_duplicates(df):
    before = len(df)
    if 'nomor' in df.columns and df['nomor'].notna().any():
        deduped_df = df.drop_duplicates(subset=['nomor'], keep='first')
    else:
        deduped_df = df.drop_duplicates()
    after = len(deduped_df)
    return deduped_df, before - after


def handle_missing(df):
    mask_valid = df['klasifikasi'].astype(str).str.strip().ne('') & df['tahun_registrasi'].astype(str).str.strip().ne('')
    clean_df = df[mask_valid].copy()
    removed = len(df) - len(clean_df)
    return clean_df, removed


def _is_missing(value):
    if value is None:
        return True
    if isinstance(value, str) and value.strip() == '':
        return True
    return False


def min_max_scale(df, column):
    numeric_series = pd.to_numeric(df[column], errors='coerce')
    min_val = numeric_series.min()
    max_val = numeric_series.max()

    if pd.isna(min_val) or pd.isna(max_val) or math.isclose(float(min_val), float(max_val)):
        df[f'f_s_{column}_minmax'] = ''
        return df, None

    scaled = (numeric_series - min_val) / (max_val - min_val)
    df[f'f_s_{column}_minmax'] = scaled.fillna('').apply(lambda val: _format_float(float(val)) if val != '' else '')
    return df, {'min': float(min_val), 'max': float(max_val)}


def z_score_scale(df, column):
    numeric_series = pd.to_numeric(df[column], errors='coerce')
    mean_val = numeric_series.mean()
    std_val = numeric_series.std(ddof=0)

    if pd.isna(mean_val) or pd.isna(std_val) or math.isclose(float(std_val), 0.0):
        df[f'f_s_{column}_zscore'] = ''
        return df, None

    standardized = (numeric_series - mean_val) / std_val
    df[f'f_s_{column}_zscore'] = standardized.fillna('').apply(lambda val: _format_float(float(val)) if val != '' else '')
    return df, {'mean': float(mean_val), 'std': float(std_val)}


def encode_categorical(df, column):
    if column not in df.columns:
        return df, {}

    categorical = df[column].astype(str).fillna('')
    categories = {value: idx for idx, value in enumerate(pd.unique(categorical)) if value}
    df[f'f_e_{column}'] = categorical.map(categories).fillna('').astype(object)
    return df, categories


def _as_float(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value).strip())
    except (ValueError, TypeError):
        return None


def _format_float(value):
    return format(value, '.6f').rstrip('0').rstrip('.') if isinstance(value, float) else value


def write_dataset(df, output_path):
    if df.empty:
        headers = REQUIRED_COLUMNS
        pd.DataFrame(columns=headers).to_csv(output_path, index=False)
        return headers

    headers = list(df.columns)
    df.to_csv(output_path, index=False)
    return headers


def compute_summary(df, headers):
    missing_rows = df.isna().any(axis=1) | (df.astype(str).apply(lambda col: col.str.strip() == '')).any(axis=1)
    return {
        'totalRows': int(len(df)),
        'totalColumns': int(len(headers)),
        'missingValues': int(missing_rows.sum()),
        'lastUpdated': datetime.utcnow().isoformat() + 'Z',
    }


def build_preview(df, limit=20):
    if df.empty:
        return []
    preview_rows = df.head(limit)
    return preview_rows.to_dict(orient='records')


def build_numeric_features(df):
    ignored_columns = {'nomor'}
    numeric_frames = []

    for column in df.columns:
        if column in ignored_columns:
            continue

        series = pd.to_numeric(df[column], errors='coerce')
        if series.notna().sum() == 0:
            continue

        filled = series.fillna(series.median())
        numeric_frames.append(filled.rename(column))

    if not numeric_frames:
        return pd.DataFrame()

    numeric_df = pd.concat(numeric_frames, axis=1)
    numeric_df = numeric_df.dropna()
    return numeric_df


def apply_pca_features(df, numeric_df, n_components):
    if numeric_df.empty:
        return df, None

    feature_columns = list(numeric_df.columns)
    if not feature_columns:
        return df, None

    max_components = min(max(1, n_components), len(feature_columns), len(numeric_df))
    if max_components < 1:
        return df, None

    scaler = StandardScaler()
    scaled = scaler.fit_transform(numeric_df.values.astype(np.float64))

    pca = PCA(n_components=max_components)
    transformed = pca.fit_transform(scaled)

    component_cols = [f'f_pca_{idx + 1}' for idx in range(max_components)]
    pca_df = pd.DataFrame(transformed, index=numeric_df.index, columns=component_cols)

    for column in component_cols:
        df[column] = ''
        df.loc[pca_df.index, column] = pca_df[column].apply(lambda val: _format_float(float(val)))

    explained = pca.explained_variance_ratio_
    stats = {
        'components': int(max_components),
        'featureCount': int(len(feature_columns)),
        'explainedVariance': [round(float(val), 6) for val in explained.tolist()],
        'cumulativeExplainedVariance': round(float(explained.sum()), 6),
        'sourceColumns': feature_columns,
    }

    return df, stats

def compute_kmeans_hints(df, max_clusters=10):
    """
    Menghitung rekomendasi jumlah cluster untuk K-Means menggunakan elbow method.
    """
    # Validasi dan persiapan data
    if df.empty or len(df) < 2:
        return None

    sample_size = min(len(df), 500)
    sampled_df = df if len(df) <= sample_size else df.sample(n=sample_size, random_state=42)
    data = sampled_df.to_numpy(dtype=np.float32)

    n_samples, n_features = data.shape
    if n_samples < 2 or n_features == 0:
        return None

    # Standardisasi data
    from sklearn.preprocessing import StandardScaler
    scaler = StandardScaler()
    scaled_data = scaler.fit_transform(data.astype(np.float64))

    # Tentukan rentang k yang akan diuji
    max_k = min(max_clusters, n_samples - 1, max(2, n_samples // 10))
    if max_k < 2:
        # Jika terlalu sedikit data, rekomendasikan 2 cluster
        return {
            'recommendedNClusters': 2,
            'sampleSize': int(n_samples),
            'featureCount': int(n_features),
            'inertias': [],
            'kRange': [2],
        }

    k_range = list(range(2, max_k + 1))
    inertias = []

    try:
        from sklearn.cluster import KMeans

        for k in k_range:
            try:
                kmeans = KMeans(n_clusters=k, random_state=42, n_init=10, max_iter=100)
                kmeans.fit(scaled_data)
                inertias.append(float(kmeans.inertia_))
            except Exception:
                inertias.append(None)

        # Hapus None values
        valid_inertias = [(k, inertia) for k, inertia in zip(k_range, inertias) if inertia is not None]
        if not valid_inertias:
            # Fallback: rekomendasikan berdasarkan ukuran data
            recommended_k = max(2, min(5, n_samples // 20))
            return {
                'recommendedNClusters': recommended_k,
                'sampleSize': int(n_samples),
                'featureCount': int(n_features),
                'inertias': [],
                'kRange': k_range,
            }

        # Elbow method: cari titik di mana penurunan inertia mulai melambat
        k_values, inertia_values = zip(*valid_inertias)
        k_values = list(k_values)
        inertia_values = list(inertia_values)
        
        # Inisialisasi variabel untuk tracking metode
        elbow_k = None
        knee_locator_used = False
        
        if len(inertia_values) < 3:
            # Terlalu sedikit data untuk elbow method
            recommended_k = k_values[len(k_values) // 2]
        else:
            # Metode 1: Coba gunakan KneeLocator jika tersedia
            try:
                from kneed import KneeLocator
                x_coords = k_values
                y_coords = inertia_values
                # Gunakan KneeLocator untuk menemukan elbow point
                # curve='convex' karena inertia menurun (convex downward)
                # direction='decreasing' karena nilai inertia menurun saat k bertambah
                locator = KneeLocator(
                    x_coords, 
                    y_coords, 
                    curve='convex', 
                    direction='decreasing',
                    online=False,
                    interp_method='polynomial'
                )
                if locator.knee is not None and locator.knee in k_values:
                    elbow_k = int(locator.knee)
                    knee_locator_used = True
            except ImportError:
                pass
            except Exception:
                pass

            # Metode 2: Jika KneeLocator tidak tersedia atau tidak menemukan elbow,
            # gunakan perhitungan perubahan persentase (percentage change)
            if elbow_k is None:
                # Hitung perubahan persentase inertia untuk setiap k
                percentage_changes = []
                for i in range(1, len(inertia_values)):
                    if inertia_values[i-1] > 0:
                        # Persentase penurunan inertia
                        pct_change = ((inertia_values[i-1] - inertia_values[i]) / inertia_values[i-1]) * 100
                        percentage_changes.append(pct_change)
                    else:
                        percentage_changes.append(0)

                if percentage_changes:
                    # Hitung perubahan dari perubahan (second derivative approximation)
                    # Elbow point biasanya di mana penurunan perubahan mulai melambat
                    change_of_changes = []
                    for i in range(1, len(percentage_changes)):
                        change_of_changes.append(percentage_changes[i-1] - percentage_changes[i])

                    if change_of_changes:
                        # Cari titik di mana perubahan mulai menurun drastis
                        # (nilai change_of_changes yang besar menunjukkan penurunan yang signifikan)
                        # Elbow biasanya di sekitar titik dengan perubahan terbesar
                        max_change_idx = max(range(len(change_of_changes)), key=lambda i: change_of_changes[i])
                        # Ambil k yang sesuai dengan index tersebut
                        # +1 karena change_of_changes dimulai dari k=3 (perbandingan k=2 vs k=3)
                        elbow_k = k_values[max_change_idx + 1] if (max_change_idx + 1) < len(k_values) else k_values[-1]
                    else:
                        # Fallback: ambil k dengan percentage change tertinggi kedua
                        sorted_pct = sorted(enumerate(percentage_changes), key=lambda x: x[1], reverse=True)
                        if len(sorted_pct) >= 2:
                            idx = sorted_pct[1][0] + 1  # +1 karena percentage_changes dimulai dari k=2
                            elbow_k = k_values[idx] if idx < len(k_values) else k_values[-1]
                        else:
                            elbow_k = k_values[0]
                else:
                    elbow_k = k_values[len(k_values) // 2]

            recommended_k = elbow_k if elbow_k is not None else k_values[len(k_values) // 2]

        # Hitung distorsi (inertia) untuk setiap k
        inertia_list = [float(i) if i is not None else None for i in inertias]
        
        # Hitung perubahan persentase untuk visualisasi
        percentage_changes = []
        valid_inertia_list = [i for i in inertia_list if i is not None]
        if len(valid_inertia_list) > 1:
            for i in range(1, len(valid_inertia_list)):
                if valid_inertia_list[i-1] > 0:
                    pct = ((valid_inertia_list[i-1] - valid_inertia_list[i]) / valid_inertia_list[i-1]) * 100
                    percentage_changes.append(float(pct))
                else:
                    percentage_changes.append(0.0)

        # Tentukan metode yang digunakan
        method_used = 'kneed' if knee_locator_used else 'percentage_change'

        return {
            'recommendedNClusters': int(recommended_k),
            'sampleSize': int(n_samples),
            'featureCount': int(n_features),
            'inertias': inertia_list,
            'kRange': k_range,
            'percentageChanges': percentage_changes,
            'elbowMethod': method_used,
        }

    except ImportError:
        # Jika sklearn tidak tersedia, gunakan heuristik sederhana
        recommended_k = max(2, min(5, n_samples // 20))
        return {
            'recommendedNClusters': recommended_k,
            'sampleSize': int(n_samples),
            'featureCount': int(n_features),
            'inertias': [],
            'kRange': k_range,
        }
    except Exception:
        # Fallback jika terjadi error
        recommended_k = max(2, min(5, n_samples // 20))
        return {
            'recommendedNClusters': recommended_k,
            'sampleSize': int(n_samples),
            'featureCount': int(n_features),
            'inertias': [],
            'kRange': k_range,
        }



def main():
    parser = argparse.ArgumentParser(description='Dataset Preprocessing Utility')
    parser.add_argument('--input', required=True, help='Path to input dataset (CSV or JSON)')
    parser.add_argument('--output', required=True, help='Path to output preprocessed dataset (CSV)')
    parser.add_argument('--remove-duplicates', action='store_true')
    parser.add_argument('--handle-missing', action='store_true')
    parser.add_argument('--scale-minmax', action='store_true')
    parser.add_argument('--scale-zscore', action='store_true')
    parser.add_argument('--encode-categorical', action='store_true')
    parser.add_argument('--apply-pca', action='store_true')
    parser.add_argument('--pca-components', type=int, default=2)
    parser.add_argument('--preview-limit', type=int, default=20)

    args = parser.parse_args()

    if not os.path.exists(args.input):
        raise FileNotFoundError(f'Input dataset not found: {args.input}')

    df = load_dataset(args.input)
    df = prepare_dataframe(df)

    duplicates_removed = 0
    if args.remove_duplicates:
        df, duplicates_removed = remove_duplicates(df)

    missing_removed = 0
    if args.handle_missing:
        df, missing_removed = handle_missing(df)

    minmax_stats = None
    if args.scale_minmax and not df.empty:
        df, minmax_stats = min_max_scale(df, 'tahun_registrasi')

    zscore_stats = None
    if args.scale_zscore and not df.empty:
        df, zscore_stats = z_score_scale(df, 'tahun_registrasi')

    df, encoding_map = encode_categorical(df, 'klasifikasi') if not df.empty else (df, {})

    numeric_features = build_numeric_features(df)

    pca_stats = None
    if args.apply_pca and not numeric_features.empty:
        df, pca_stats = apply_pca_features(df, numeric_features, args.pca_components)
        numeric_features = build_numeric_features(df)

    clustering_hints = compute_kmeans_hints(numeric_features) if not numeric_features.empty else None

    # Jangan drop kolom status dan lama_proses jika ada
    columns_to_drop = ['nomor']
    # Hanya drop nomor, pertahankan status dan lama_proses
    output_df = df.drop(columns=columns_to_drop, errors='ignore')

    headers = write_dataset(output_df, args.output)
    summary = compute_summary(output_df, headers)
    preview_rows = build_preview(output_df, args.preview_limit)

    result = {
        'outputPath': args.output,
        'summary': summary,
        'preview': preview_rows,
        'stats': {
            'removeDuplicates': args.remove_duplicates,
            'handleMissing': args.handle_missing,
            'minMaxScaling': minmax_stats,
            'zScoreScaling': zscore_stats,
            'encoding': encoding_map,
            'pca': pca_stats,
            'missingRemoved': missing_removed,
            'duplicatesRemoved': duplicates_removed,
        },
        'clusteringHints': clustering_hints,
    }

    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(json.dumps({'error': str(exc)}), file=sys.stderr)
        sys.exit(1)
