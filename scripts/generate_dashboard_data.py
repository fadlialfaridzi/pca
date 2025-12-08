import argparse
import base64
import io
import json
import os
from datetime import datetime

import matplotlib
matplotlib.use('Agg')  # Non-interactive backend
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.decomposition import PCA

STATUS_COLUMN_HINTS = [
    "status",
    "keterangan",
    "hasil",
    "putusan",
    "progress",
]

FINISHED_KEYWORDS = [
    "selesai",
    "putusan",
    "diputus",
    "complete",
    "finished",
    "dikabul",
    "ditolak",
    "inkracht",
]

CLUSTER_COLUMN_HINTS = [
    "cluster",
    "label",
]

YEAR_HINTS = ["tahun", "year"]
DATE_HINTS = ["tanggal", "tgl", "date"]
CLASSIFICATION_HINTS = ["klasifikasi", "kategori", "jenis", "perkara"]

PALETTE = [
    "#6366F1",
    "#0EA5E9",
    "#10B981",
    "#F97316",
    "#F43F5E",
    "#8B5CF6",
    "#14B8A6",
    "#F59E0B",
]

# Set style untuk matplotlib
plt.style.use('seaborn-v0_8-darkgrid')
sns.set_palette("husl")


def load_dataset(path: str) -> pd.DataFrame:
    if not os.path.exists(path):
        raise FileNotFoundError(f"Dataset tidak ditemukan: {path}")

    df = pd.read_csv(path)
    if df.empty:
        raise ValueError("Dataset kosong.")
    return df


def find_column(columns, hints):
    for column in columns:
        lower = column.lower()
        if any(hint in lower for hint in hints):
            return column
    return None


def coerce_year(value):
    if pd.isna(value):
        return None
    value_str = str(value).strip()
    if not value_str:
        return None

    digits = "".join(ch for ch in value_str if ch.isdigit())
    if len(digits) >= 4:
        return int(digits[:4])

    if value_str.isdigit():
        num = int(value_str)
        if 0 < num < 100:
            num += 2000 if num < 70 else 1900
        return num

    return None


def resolve_year_series(df: pd.DataFrame):
    year_col = find_column(df.columns, YEAR_HINTS)
    if year_col:
        series = df[year_col].apply(coerce_year)
        if series.notna().any():
            return series

    date_col = find_column(df.columns, DATE_HINTS)
    if date_col:
        parsed = pd.to_datetime(
            df[date_col],
            errors="coerce",
            infer_datetime_format=True,
            dayfirst=True,
        )
        if parsed.notna().any():
            return parsed.dt.year

    return pd.Series([None] * len(df))


def normalize_cluster_label(value):
    if pd.isna(value):
        return "-1"
    value_str = str(value).strip()
    if not value_str:
        return "-1"

    if value_str.lower().startswith("cluster"):
        parts = value_str.split()
        if parts:
            suffix = parts[-1]
            if suffix.isdigit():
                return suffix
    if value_str.isdigit():
        return value_str

    return value_str


def normalize_classification(value):
    if pd.isna(value):
        return "Tidak Diketahui"
    value_str = str(value).strip()
    if not value_str:
        return "Tidak Diketahui"
    return value_str.title()


def count_finished_cases(df: pd.DataFrame, status_column: str | None) -> int:
    if not status_column or status_column not in df.columns:
        return 0

    status_series = df[status_column].astype(str).str.lower()
    pattern = "|".join(FINISHED_KEYWORDS)
    mask = status_series.str.contains(pattern, na=False, regex=True)
    return int(mask.sum())


def count_clusters(df: pd.DataFrame, cluster_column: str | None) -> int:
    if not cluster_column or cluster_column not in df.columns:
        return 0
    unique_clusters = df[cluster_column].dropna().unique()
    return int(len(unique_clusters))


def plot_to_base64(fig):
    """Convert matplotlib figure to base64 encoded PNG string."""
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=100, bbox_inches='tight', facecolor='white')
    buf.seek(0)
    img_base64 = base64.b64encode(buf.read()).decode('utf-8')
    buf.close()
    plt.close(fig)
    return img_base64


def build_cluster_trend_chart(df: pd.DataFrame, cluster_column: str | None, year_series: pd.Series, filter_year: int | None = None):
    """Generate line chart for cluster trends over years."""
    if not cluster_column or cluster_column not in df.columns:
        return None

    working_df = df.copy()
    working_df["cluster_label"] = df[cluster_column].apply(normalize_cluster_label)
    working_df["year"] = year_series
    working_df = working_df.dropna(subset=["year"])

    if working_df.empty:
        return None

    # Filter by year if specified
    if filter_year:
        working_df = working_df[working_df["year"] == filter_year]

    labels = sorted(working_df["year"].unique())
    unique_clusters = sorted(working_df["cluster_label"].unique(), key=lambda val: str(val))

    if not labels or not unique_clusters:
        return None

    # Create figure
    fig, ax = plt.subplots(figsize=(10, 6))
    
    # Plot each cluster
    for idx, cluster_value in enumerate(unique_clusters):
        data = []
        for label in labels:
            count = int(
                working_df[
                    (working_df["cluster_label"] == cluster_value)
                    & (working_df["year"] == label)
                ].shape[0]
            )
            data.append(count)
        
        color = PALETTE[idx % len(PALETTE)]
        ax.plot(labels, data, marker='o', label=f'Cluster {cluster_value}', 
                color=color, linewidth=2, markersize=6)

    ax.set_xlabel('Tahun', fontsize=12, fontweight='bold')
    ax.set_ylabel('Jumlah Perkara', fontsize=12, fontweight='bold')
    ax.set_title('Tren Kasus per Cluster', fontsize=14, fontweight='bold', pad=15)
    ax.legend(loc='best', frameon=True, shadow=True)
    ax.grid(True, alpha=0.3, linestyle='--')
    ax.set_facecolor('#fafafa')

    plt.tight_layout()
    return plot_to_base64(fig)


def build_cluster_trend(df: pd.DataFrame, cluster_column: str | None, year_series: pd.Series):
    """Build cluster trend data structure (for metadata)."""
    if not cluster_column or cluster_column not in df.columns:
        return None

    working_df = df.copy()
    working_df["cluster_label"] = df[cluster_column].apply(normalize_cluster_label)
    working_df["year"] = year_series
    working_df = working_df.dropna(subset=["year"])

    if working_df.empty:
        return None

    labels = sorted(working_df["year"].unique())
    cluster_totals = (
        working_df.groupby("cluster_label")
        .size()
        .to_dict()
    )

    datasets = []
    unique_clusters = sorted(working_df["cluster_label"].unique(), key=lambda val: str(val))
    for idx, cluster_value in enumerate(unique_clusters):
        data = []
        for label in labels:
            count = int(
                working_df[
                    (working_df["cluster_label"] == cluster_value)
                    & (working_df["year"] == label)
                ].shape[0]
            )
            data.append(count)

        datasets.append({
            "label": f"Cluster {cluster_value}",
            "cluster": cluster_value,
            "data": data,
            "color": PALETTE[idx % len(PALETTE)],
        })

    return {
        "labels": [str(label) for label in labels],
        "datasets": datasets,
        "availableYears": [str(label) for label in labels],
        "clusterTotals": {f"Cluster {key}": int(value) for key, value in cluster_totals.items()},
        "filterYear": None,
    }


def build_classification_chart(df: pd.DataFrame, classification_column: str | None, year_series: pd.Series, top_n=6, filter_year: int | None = None):
    """Generate bar/line chart for classification trends."""
    if not classification_column or classification_column not in df.columns:
        return None

    working_df = df.copy()
    working_df["classification"] = df[classification_column].apply(normalize_classification)
    working_df["year"] = year_series
    working_df = working_df.dropna(subset=["year"])

    if working_df.empty:
        return None

    # Filter by year if specified
    if filter_year:
        working_df = working_df[working_df["year"] == filter_year]

    totals = (
        working_df.groupby("classification")
        .size()
        .sort_values(ascending=False)
    )

    top_categories = totals.head(top_n).index.tolist()
    filtered = working_df[working_df["classification"].isin(top_categories)]

    labels = sorted(filtered["year"].unique()) if not filtered.empty else []

    if not labels or not top_categories:
        return None

    # Create figure
    fig, ax = plt.subplots(figsize=(10, 6))
    
    # If filtered by year, show bar chart for that year only
    if filter_year:
        data = [int(totals.get(cat, 0)) for cat in top_categories]
        colors = [PALETTE[idx % len(PALETTE)] for idx in range(len(top_categories))]
        ax.barh(range(len(top_categories)), data, color=colors, alpha=0.8)
        ax.set_yticks(range(len(top_categories)))
        ax.set_yticklabels(top_categories)
        ax.set_xlabel('Jumlah Perkara', fontsize=12, fontweight='bold')
        ax.set_ylabel('Klasifikasi', fontsize=12, fontweight='bold')
        ax.set_title(f'Perbandingan Tren Klasifikasi - Tahun {filter_year}', fontsize=14, fontweight='bold', pad=15)
        ax.grid(True, alpha=0.3, linestyle='--', axis='x')
    else:
        # Multi-year bar chart
        x = np.arange(len(labels))
        width = 0.8 / len(top_categories) if len(top_categories) > 0 else 0.8
        
        for idx, classification in enumerate(top_categories):
            classification_df = filtered[filtered["classification"] == classification]
            data = []
            for label in labels:
                count = int(classification_df[classification_df["year"] == label].shape[0])
                data.append(count)
            
            color = PALETTE[idx % len(PALETTE)]
            offset = (idx - len(top_categories) / 2 + 0.5) * width
            ax.bar(x + offset, data, width, label=classification, color=color, alpha=0.8)

        ax.set_xlabel('Tahun', fontsize=12, fontweight='bold')
        ax.set_ylabel('Jumlah Perkara', fontsize=12, fontweight='bold')
        ax.set_title('Perbandingan Tren Klasifikasi', fontsize=14, fontweight='bold', pad=15)
        ax.set_xticks(x)
        ax.set_xticklabels([str(label) for label in labels])
        ax.legend(loc='best', frameon=True, shadow=True)
        ax.grid(True, alpha=0.3, linestyle='--', axis='y')

    ax.set_facecolor('#fafafa')
    plt.tight_layout()
    return plot_to_base64(fig)


def build_classification_trend(df: pd.DataFrame, classification_column: str | None, year_series: pd.Series, top_n=6):
    """Build classification trend data structure (for metadata)."""
    if not classification_column or classification_column not in df.columns:
        return None

    working_df = df.copy()
    working_df["classification"] = df[classification_column].apply(normalize_classification)
    working_df["year"] = year_series
    working_df = working_df.dropna(subset=["year"])

    if working_df.empty:
        return None

    totals = (
        working_df.groupby("classification")
        .size()
        .sort_values(ascending=False)
    )

    top_categories = totals.head(top_n).index.tolist()
    filtered = working_df[working_df["classification"].isin(top_categories)]

    labels = sorted(filtered["year"].unique()) if not filtered.empty else []

    datasets = []
    for idx, classification in enumerate(top_categories):
        classification_df = filtered[filtered["classification"] == classification]
        data = []
        for label in labels:
            count = int(classification_df[classification_df["year"] == label].shape[0])
            data.append(count)

        datasets.append({
            "label": classification,
            "data": data,
            "backgroundColor": PALETTE[idx % len(PALETTE)],
        })

    top_categories_payload = [
        {
            "label": label,
            "total": int(total),
            "percentage": round(float(total) / totals.sum() * 100, 2) if totals.sum() > 0 else 0,
        }
        for label, total in totals.head(top_n).to_dict().items()
    ]

    return {
        "labels": [str(label) for label in labels],
        "datasets": datasets,
        "availableYears": [str(year) for year in labels],
        "filterYear": None,
        "topCategories": top_categories_payload,
    }


def build_clustering_scatter_chart(df: pd.DataFrame, cluster_column: str | None):
    """Generate scatter plot for clustering visualization."""
    if not cluster_column or cluster_column not in df.columns:
        return None

    working_df = df.copy()
    working_df["cluster_label"] = df[cluster_column].apply(normalize_cluster_label)
    
    # Get numeric columns for PCA
    numeric_cols = working_df.select_dtypes(include=[np.number]).columns.tolist()
    if cluster_column in numeric_cols:
        numeric_cols.remove(cluster_column)
    
    if not numeric_cols or len(numeric_cols) < 2:
        return None

    # Prepare features for PCA
    features = working_df[numeric_cols].fillna(0).values
    labels = working_df["cluster_label"].values

    # Apply PCA if needed
    if features.shape[1] > 2:
        pca = PCA(n_components=2, random_state=42)
        reduced_features = pca.fit_transform(features)
        x_label = f'Komponen Utama 1 ({pca.explained_variance_ratio_[0]:.1%})'
        y_label = f'Komponen Utama 2 ({pca.explained_variance_ratio_[1]:.1%})'
    else:
        reduced_features = features[:, :2]
        x_label = numeric_cols[0] if len(numeric_cols) > 0 else 'Feature 1'
        y_label = numeric_cols[1] if len(numeric_cols) > 1 else 'Feature 2'

    # Create figure
    fig, ax = plt.subplots(figsize=(10, 7))
    
    # Plot each cluster
    unique_clusters = sorted(set(labels), key=lambda x: str(x))
    for idx, cluster in enumerate(unique_clusters):
        mask = labels == cluster
        cluster_points = reduced_features[mask]
        
        if len(cluster_points) > 0:
            color = PALETTE[idx % len(PALETTE)]
            label_name = 'Noise' if str(cluster) == '-1' else f'Cluster {cluster}'
            ax.scatter(cluster_points[:, 0], cluster_points[:, 1], 
                      c=color, label=label_name, alpha=0.6, s=30, edgecolors='white', linewidth=0.5)

    ax.set_xlabel(x_label, fontsize=12, fontweight='bold')
    ax.set_ylabel(y_label, fontsize=12, fontweight='bold')
    ax.set_title('Hasil Clustering K-Means', fontsize=14, fontweight='bold', pad=15)
    ax.legend(loc='best', frameon=True, shadow=True)
    ax.grid(True, alpha=0.3, linestyle='--')
    ax.set_facecolor('#fafafa')

    plt.tight_layout()
    return plot_to_base64(fig)


def main():
    parser = argparse.ArgumentParser(
        description="Generate ringkasan data untuk dashboard utama."
    )
    parser.add_argument(
        "--input",
        required=True,
        help="Path ke file CSV hasil clustering atau dataset pra-pemrosesan.",
    )
    parser.add_argument(
        "--year",
        type=int,
        default=None,
        help="Filter tahun untuk chart (optional).",
    )
    args = parser.parse_args()

    df = load_dataset(args.input)

    status_column = find_column(df.columns, STATUS_COLUMN_HINTS)
    cluster_column = find_column(df.columns, CLUSTER_COLUMN_HINTS)
    classification_column = find_column(df.columns, CLASSIFICATION_HINTS)
    year_series = resolve_year_series(df)

    total_cases = int(len(df))
    finished_cases = count_finished_cases(df, status_column)
    in_progress_cases = max(total_cases - finished_cases, 0)
    total_clusters = count_clusters(df, cluster_column)

    # Build metadata structures
    cluster_trend = build_cluster_trend(df, cluster_column, year_series) or {
        "labels": [],
        "datasets": [],
        "availableYears": [],
        "clusterTotals": {},
        "filterYear": None,
    }

    classification_trend = build_classification_trend(df, classification_column, year_series) or {
        "labels": [],
        "datasets": [],
        "availableYears": [],
        "filterYear": None,
        "topCategories": [],
    }

    # Generate chart images as base64
    trend_chart_base64 = build_cluster_trend_chart(df, cluster_column, year_series, args.year)
    kategori_chart_base64 = build_classification_chart(df, classification_column, year_series, filter_year=args.year)
    scatter_chart_base64 = build_clustering_scatter_chart(df, cluster_column)

    result = {
        "generatedAt": datetime.utcnow().isoformat() + "Z",
        "inputPath": os.path.abspath(args.input),
        "totalPerkara": total_cases,
        "perkaraSelesai": finished_cases,
        "perkaraProses": in_progress_cases,
        "totalCluster": total_clusters,
        "statusColumn": status_column,
        "clusterColumn": cluster_column,
        "classificationColumn": classification_column,
        "trendData": cluster_trend,
        "kategoriData": classification_trend,
        "trendChartBase64": trend_chart_base64,
        "kategoriChartBase64": kategori_chart_base64,
        "scatterChartBase64": scatter_chart_base64,
    }

    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
