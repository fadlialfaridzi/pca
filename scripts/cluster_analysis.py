import argparse
import json
import os
from datetime import datetime

import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler


DATE_COLUMNS = [
    "tanggal_register",
    "tanggal_registrasi",
    "tgl_register",
    "tanggal",
    "tanggal_putusan",
]

YEAR_COLUMNS = [
    "tahun_registrasi",
    "tahun",
    "tahun_putusan",
]

MONTH_COLUMNS = [
    "bulan",
    "bulan_register",
    "bulan_putusan",
]


def read_dataset(csv_path: str) -> pd.DataFrame:
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"File dataset tidak ditemukan: {csv_path}")

    df = pd.read_csv(csv_path)

    if "klasifikasi" not in df.columns:
        raise ValueError("Kolom 'klasifikasi' wajib tersedia pada dataset.")

    if not any(col in df.columns for col in DATE_COLUMNS + YEAR_COLUMNS):
        raise ValueError(
            "Dataset tidak memiliki kolom tanggal atau tahun yang diperlukan "
            "(contoh: tanggal_register atau tahun_registrasi)."
        )

    return df


def _coerce_year(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None

    value_str = str(value).strip()
    if not value_str:
        return None

    # Ambil empat digit pertama yang terlihat seperti tahun
    for token in value_str.replace("/", "-").split("-"):
        if token.isdigit() and len(token) == 4:
            return int(token)

    if value_str.isdigit():
        year_int = int(value_str)
        if 0 < year_int < 100:
            year_int += 2000 if year_int < 70 else 1900
        return year_int

    return None


def _coerce_month(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None

    value_str = str(value).strip()
    if not value_str:
        return None

    if value_str.isdigit():
        month_int = int(value_str)
        if 1 <= month_int <= 12:
            return month_int
        return None

    MONTH_MAP = {
        "jan": 1,
        "feb": 2,
        "mar": 3,
        "apr": 4,
        "mei": 5,
        "may": 5,
        "jun": 6,
        "jul": 7,
        "aug": 8,
        "ags": 8,
        "sep": 9,
        "oct": 10,
        "okt": 10,
        "nov": 11,
        "dec": 12,
        "des": 12,
    }

    key = value_str[:3].lower()
    return MONTH_MAP.get(key)


def _resolve_period(row: pd.Series):
    # 1. Coba kolom tanggal lengkap
    for col in DATE_COLUMNS:
        if col in row and pd.notna(row[col]):
            parsed = pd.to_datetime(
                row[col],
                errors="coerce",
                infer_datetime_format=True,
                dayfirst=True,
            )
            if pd.notna(parsed):
                return parsed.to_period("M")

    # 2. Coba gabungan tahun + bulan
    year = None
    for col in YEAR_COLUMNS:
        if col in row:
            year = _coerce_year(row[col])
            if year:
                break

    if not year:
        return None

    month = None
    for col in MONTH_COLUMNS:
        if col in row:
            month = _coerce_month(row[col])
            if month:
                break

    if not month:
        month = 1  # fallback ke Januari

    try:
        return pd.Period(f"{int(year):04d}-{int(month):02d}", freq="M")
    except (ValueError, TypeError):
        return None


def prepare_time_series(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    df["klasifikasi"] = (
        df["klasifikasi"]
        .astype(str)
        .str.strip()
        .replace("", "Tidak Diketahui")
        .fillna("Tidak Diketahui")
    )

    df["periode"] = df.apply(_resolve_period, axis=1)
    df = df.dropna(subset=["periode"])
    df["periode"] = df["periode"].astype(str)

    pivot = (
        df.groupby(["periode", "klasifikasi"])
        .size()
        .unstack(fill_value=0)
        .sort_index()
    )

    if pivot.empty:
        raise ValueError("Tidak ada data setelah proses agregasi periode.")

    return pivot


def run_kmeans(pivot: pd.DataFrame, n_clusters: int):
    features = pivot.values
    if len(features) < n_clusters:
        raise ValueError(
            f"Jumlah periode ({len(features)}) kurang dari jumlah cluster ({n_clusters})."
        )

    scaler = StandardScaler()
    scaled = scaler.fit_transform(features)

    model = KMeans(
        n_clusters=n_clusters,
        random_state=42,
        n_init=20,
    )
    labels = model.fit_predict(scaled)
    return labels, scaler, model


def build_cluster_profiles(pivot: pd.DataFrame, labels):
    summary_df = pivot.copy()
    summary_df["cluster_label"] = labels

    profiles = []
    for cluster, group in summary_df.groupby("cluster_label"):
        feature_avgs = group.drop(columns=["cluster_label"]).mean()
        total_cases = group.drop(columns=["cluster_label"]).sum(axis=1)
        profiles.append(
            {
                "cluster_label": int(cluster),
                "size": int(len(group)),
                "avg_total_cases": float(total_cases.mean()),
                "avg_counts": {
                    feature: float(value) for feature, value in feature_avgs.items()
                },
            }
        )

    return sorted(profiles, key=lambda item: item["cluster_label"])


def build_period_rows(pivot: pd.DataFrame, labels):
    periods = []
    for (periode, row), label in zip(pivot.iterrows(), labels):
        counts = {column: int(row[column]) for column in pivot.columns}
        total_cases = int(row.sum())
        periods.append(
            {
                "periode": periode,
                "total_cases": total_cases,
                "cluster_label": int(label),
                "counts": counts,
            }
        )

    return periods


def write_output_json(data: dict, output_path: str):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as fp:
        json.dump(data, fp, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(
        description="K-Means clustering periode perkara pidana"
    )
    parser.add_argument(
        "--input",
        required=True,
        help="Path CSV data mentah sipp_cases.csv",
    )
    parser.add_argument(
        "--output",
        required=True,
        help="Path file JSON hasil clustering",
    )
    parser.add_argument(
        "--n-clusters",
        type=int,
        default=4,
        help="Jumlah cluster (default: 4)",
    )
    args = parser.parse_args()

    if args.n_clusters < 2:
        raise ValueError("Jumlah cluster minimal 2.")

    raw_df = read_dataset(args.input)
    pivot = prepare_time_series(raw_df)
    labels, scaler, model = run_kmeans(pivot, args.n_clusters)

    output_payload = {
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "input_file": os.path.abspath(args.input),
        "output_file": os.path.abspath(args.output),
        "k": int(args.n_clusters),
        "period_count": int(len(pivot)),
        "features": list(pivot.columns),
        "cluster_inertia": float(model.inertia_),
        "periods": build_period_rows(pivot, labels),
        "cluster_profiles": build_cluster_profiles(pivot, labels),
    }

    write_output_json(output_payload, args.output)
    print(json.dumps({"status": "ok", "output": args.output}))


if __name__ == "__main__":
    main()
