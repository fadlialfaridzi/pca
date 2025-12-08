import argparse
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler


def load_dataset(path):
    if not os.path.exists(path):
        raise FileNotFoundError(f'Dataset not found: {path}')

    return pd.read_csv(path)


def prepare_features(df):
    # Ambil kolom numerik untuk clustering
    # Abaikan kolom yang bukan numerik atau kolom khusus
    ignored_columns = {'nomor', 'cluster'}
    feature_columns = []

    for col in df.columns:
        if col in ignored_columns:
            continue

        # Coba konversi ke numerik
        numeric_series = pd.to_numeric(df[col], errors='coerce')
        if numeric_series.notna().sum() > 0:
            feature_columns.append(col)

    if not feature_columns:
        raise ValueError('Tidak ada kolom numerik yang dapat digunakan untuk clustering.')

    # Buat DataFrame fitur
    feature_df = df[feature_columns].copy()

    # Handle missing values dengan median
    for col in feature_columns:
        median_val = feature_df[col].median()
        feature_df[col] = feature_df[col].fillna(median_val)

    # Standardisasi fitur
    scaler = StandardScaler()
    scaled_features = scaler.fit_transform(feature_df.values.astype(np.float64))

    return scaled_features, feature_columns, scaler


def run_kmeans(features, n_clusters, random_state=42, max_iter=300):
    if len(features) < n_clusters:
        raise ValueError(f'Jumlah data ({len(features)}) kurang dari jumlah cluster ({n_clusters}).')

    kmeans = KMeans(
        n_clusters=n_clusters,
        random_state=random_state,
        max_iter=max_iter,
        n_init=10,
    )
    labels = kmeans.fit_predict(features)

    return labels, kmeans


def build_scatter_data(features, labels, n_clusters):
    # Gunakan PCA untuk reduksi dimensi ke 2D untuk visualisasi
    if features.shape[1] > 2:
        pca = PCA(n_components=2, random_state=42)
        reduced_features = pca.fit_transform(features)
        explained_variance = pca.explained_variance_ratio_
    else:
        reduced_features = features
        explained_variance = [1.0, 1.0] if features.shape[1] == 2 else [1.0]

    # Buat dataset untuk scatter plot
    points = []
    unique_labels = sorted(set(labels))

    for label in unique_labels:
        mask = labels == label
        cluster_points = reduced_features[mask]

        for point in cluster_points:
            points.append({
                'x': float(point[0]),
                'y': float(point[1]),
                'cluster': int(label),
            })

    return {
        'axes': {
            'x': 'Komponen Utama 1',
            'y': 'Komponen Utama 2',
        },
        'points': points,
        'explainedVariance': [float(v) for v in explained_variance],
    }


def build_summary(labels, n_clusters, kmeans_model):
    unique_labels, counts = np.unique(labels, return_counts=True)
    total_samples = len(labels)

    cluster_counts = []
    for label, count in zip(unique_labels, counts):
        percentage = (count / total_samples) * 100 if total_samples > 0 else 0
        cluster_counts.append({
            'cluster': int(label),
            'count': int(count),
            'percentage': round(float(percentage), 2),
        })

    # Hitung inertia (within-cluster sum of squares)
    inertia = float(kmeans_model.inertia_) if hasattr(kmeans_model, 'inertia_') else None

    return {
        'totalClusters': int(n_clusters),
        'nClusters': int(n_clusters),
        'clusterCounts': cluster_counts,
        'inertia': inertia,
        'totalSamples': int(total_samples),
    }


def build_table(df, labels, feature_columns):
    # Tambahkan kolom cluster ke DataFrame
    result_df = df.copy()
    result_df['cluster'] = labels.astype(int)  # Pastikan cluster adalah integer

    # Urutkan berdasarkan cluster
    result_df = result_df.sort_values('cluster')

    # Siapkan kolom yang akan ditampilkan
    display_columns = ['cluster']
    
    # Tambahkan kolom klasifikasi jika ada (sebelum f_e_klasifikasi)
    if 'klasifikasi' in result_df.columns:
        display_columns.append('klasifikasi')
    
    # Tambahkan kolom f_e_klasifikasi jika ada (setelah klasifikasi)
    if 'f_e_klasifikasi' in result_df.columns and 'f_e_klasifikasi' in feature_columns:
        if 'klasifikasi' in display_columns:
            # Insert setelah klasifikasi
            klasifikasi_idx = display_columns.index('klasifikasi')
            display_columns.insert(klasifikasi_idx + 1, 'f_e_klasifikasi')
        else:
            display_columns.append('f_e_klasifikasi')
    
    # Tambahkan kolom feature lainnya (kecuali f_e_klasifikasi yang sudah ditambahkan)
    for col in feature_columns:
        if col in result_df.columns and col not in display_columns:
            display_columns.append(col)
    
    # Tambahkan kolom lain yang mungkin berguna (status, lama_proses, tahun_registrasi)
    additional_columns = ['tahun_registrasi', 'status', 'lama_proses']
    for col in additional_columns:
        if col in result_df.columns and col not in display_columns:
            display_columns.append(col)

    # Ambil 10 sampel dari setiap cluster (maksimal 40 data total: 4 cluster x 10)
    samples_per_cluster = 10
    max_total_samples = 40
    
    # Pastikan cluster adalah integer
    result_df['cluster'] = result_df['cluster'].astype(int)
    
    # Dapatkan unique clusters dan urutkan
    unique_clusters = sorted(result_df['cluster'].unique().tolist())
    
    # Kumpulkan sampel dari setiap cluster menggunakan list of DataFrames
    sampled_dataframes = []
    
    for cluster_id in unique_clusters:
        # Filter data untuk cluster ini
        cluster_data = result_df[result_df['cluster'] == cluster_id].copy()
        
        if len(cluster_data) == 0:
            continue
        
        # Ambil 10 data dari cluster ini (atau semua jika kurang dari 10)
        if len(cluster_data) <= samples_per_cluster:
            # Jika cluster kecil, ambil semua
            sample_df = cluster_data[display_columns].copy()
        else:
            # Ambil 10 sampel random yang mewakili cluster
            sample_df = cluster_data[display_columns].sample(n=samples_per_cluster, random_state=42).copy()
        
        # Pastikan cluster label ada dan integer
        sample_df['cluster'] = int(cluster_id)
        
        # Tambahkan ke list
        sampled_dataframes.append(sample_df)
    
    # Gabungkan semua sampel dari semua cluster
    if sampled_dataframes:
        preview_df = pd.concat(sampled_dataframes, ignore_index=True)
        
        # Pastikan semua kolom display_columns ada
        for col in display_columns:
            if col not in preview_df.columns:
                preview_df[col] = ''
        
        # Pastikan urutan kolom sesuai display_columns
        preview_df = preview_df[display_columns]
        
        # Pastikan cluster adalah integer
        preview_df['cluster'] = preview_df['cluster'].astype(int)
        
        # Urutkan berdasarkan cluster untuk memastikan semua cluster terwakili
        preview_df = preview_df.sort_values('cluster').reset_index(drop=True)
        
        # Verifikasi bahwa semua cluster terwakili
        clusters_in_preview = sorted(preview_df['cluster'].unique().tolist())
        if clusters_in_preview != unique_clusters:
            print(f"WARNING: Not all clusters represented. Expected: {unique_clusters}, Got: {clusters_in_preview}", file=sys.stderr)
        
        # Pastikan tidak melebihi max_total_samples
        if len(preview_df) > max_total_samples:
            # Jika melebihi, ambil proporsional dari setiap cluster
            final_dataframes = []
            samples_per_cluster_final = max_total_samples // len(unique_clusters)
            for cluster_id in unique_clusters:
                cluster_rows = preview_df[preview_df['cluster'] == cluster_id].copy()
                if len(cluster_rows) > samples_per_cluster_final:
                    final_dataframes.append(cluster_rows.head(samples_per_cluster_final))
                elif len(cluster_rows) > 0:
                    final_dataframes.append(cluster_rows)
            if final_dataframes:
                preview_df = pd.concat(final_dataframes, ignore_index=True)
                preview_df['cluster'] = preview_df['cluster'].astype(int)
                preview_df = preview_df.sort_values('cluster').reset_index(drop=True)
    else:
        preview_df = pd.DataFrame(columns=display_columns)

    headers = list(preview_df.columns)
    rows = preview_df.to_dict(orient='records')

    # Konversi nilai NaN dan infinity ke string kosong
    for row in rows:
        for key, value in row.items():
            if pd.isna(value) or (isinstance(value, float) and not np.isfinite(value)):
                row[key] = ''
            elif isinstance(value, (np.integer, np.floating)):
                row[key] = float(value) if isinstance(value, np.floating) else int(value)
    
    # Debug: verifikasi cluster distribution dalam rows
    if rows:
        cluster_counts = {}
        for row in rows:
            cluster_val = row.get('cluster', None)
            if cluster_val is not None:
                cluster_counts[cluster_val] = cluster_counts.get(cluster_val, 0) + 1
        # Print ke stderr untuk debugging (tidak akan muncul di JSON output)
        print(f"DEBUG: Cluster distribution in table rows: {cluster_counts}", file=sys.stderr)

    return {
        'headers': headers,
        'rows': rows,
        'totalRows': int(len(result_df)),
    }


def main():
    parser = argparse.ArgumentParser(description='K-Means Clustering Utility')
    parser.add_argument('--input', required=True, help='Path to input preprocessed dataset (CSV)')
    parser.add_argument('--output', required=True, help='Path to output clustered dataset (CSV)')
    parser.add_argument('--n-clusters', type=int, required=True, help='Number of clusters (k)')
    parser.add_argument('--random-state', type=int, default=42, help='Random state for reproducibility')
    parser.add_argument('--max-iter', type=int, default=300, help='Maximum iterations')

    args = parser.parse_args()

    if not os.path.exists(args.input):
        raise FileNotFoundError(f'Input dataset not found: {args.input}')

    if args.n_clusters < 2:
        raise ValueError('Jumlah cluster harus minimal 2.')

    # Load dataset
    df = load_dataset(args.input)

    if df.empty:
        raise ValueError('Dataset kosong.')

    # Prepare features
    features, feature_columns, scaler = prepare_features(df)

    if len(features) < args.n_clusters:
        raise ValueError(f'Jumlah data ({len(features)}) kurang dari jumlah cluster ({args.n_clusters}).')

    # Run K-Means
    labels, kmeans_model = run_kmeans(
        features,
        args.n_clusters,
        random_state=args.random_state,
        max_iter=args.max_iter,
    )

    # Build results
    scatter = build_scatter_data(features, labels, args.n_clusters)
    summary = build_summary(labels, args.n_clusters, kmeans_model)
    table = build_table(df, labels, feature_columns)

    # Save clustered dataset
    # Pertahankan semua kolom dari input, termasuk status dan lama_proses jika ada
    result_df = df.copy()
    result_df['cluster'] = labels
    result_df.to_csv(args.output, index=False)

    output_info = {
        'path': args.output,
        'filename': os.path.basename(args.output),
    }

    result = {
        'summary': summary,
        'scatter': scatter,
        'table': table,
        'output': output_info,
    }

    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(json.dumps({'error': str(exc)}), file=sys.stderr)
        sys.exit(1)

