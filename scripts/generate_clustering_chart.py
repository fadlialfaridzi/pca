"""
Script untuk generate scatter plot clustering sebagai base64 image untuk PDF.
"""
import sys
import json
import argparse
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend
import matplotlib.pyplot as plt
from sklearn.decomposition import PCA
import io
import base64


def plot_to_base64(fig):
    """Convert matplotlib figure to base64 encoded PNG string."""
    buf = io.BytesIO()
    try:
        fig.savefig(buf, format='png', dpi=120, bbox_inches='tight', 
                   facecolor='white', edgecolor='none', pad_inches=0.2)
        buf.seek(0)
        img_data = buf.read()
        
        if len(img_data) == 0:
            raise ValueError("Image buffer kosong")
        
        img_base64 = base64.b64encode(img_data).decode('utf-8')
        
        if not img_base64 or len(img_base64) == 0:
            raise ValueError("Base64 encoding gagal")
        
        return img_base64
    finally:
        buf.close()
        plt.close(fig)


def generate_scatter_chart(csv_path, cluster_column='cluster'):
    """Generate scatter plot dari clustered CSV file."""
    try:
        df = pd.read_csv(csv_path)
        
        if cluster_column not in df.columns:
            return None
        
        # Get numeric columns for PCA (exclude cluster column)
        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        if cluster_column in numeric_cols:
            numeric_cols.remove(cluster_column)
        
        if len(numeric_cols) < 2:
            return None
        
        # Prepare features
        features = df[numeric_cols].fillna(0).values
        labels = df[cluster_column].astype(int).values
        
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
        
        # Color palette
        colors = [
            '#8B5CF6',  # Purple
            '#3B82F6',  # Blue
            '#10B981',  # Green
            '#F59E0B',  # Amber
            '#EF4444',  # Red
            '#EC4899',  # Pink
            '#06B6D4',  # Cyan
            '#84CC16',  # Lime
        ]
        
        # Plot each cluster
        unique_clusters = sorted(set(labels))
        for idx, cluster in enumerate(unique_clusters):
            mask = labels == cluster
            cluster_points = reduced_features[mask]
            
            if len(cluster_points) > 0:
                color = colors[idx % len(colors)]
                label_name = f'Cluster {cluster}'
                ax.scatter(cluster_points[:, 0], cluster_points[:, 1], 
                          c=color, label=label_name, alpha=0.6, s=30, 
                          edgecolors='white', linewidth=0.5)
        
        ax.set_xlabel(x_label, fontsize=12, fontweight='bold')
        ax.set_ylabel(y_label, fontsize=12, fontweight='bold')
        ax.set_title('Hasil Clustering K-Means', fontsize=14, fontweight='bold', pad=15)
        ax.legend(loc='best', frameon=True, shadow=True)
        ax.grid(True, alpha=0.3, linestyle='--')
        
        plt.tight_layout()
        return plot_to_base64(fig)
        
    except Exception as e:
        print(f"Error generating scatter chart: {str(e)}", file=sys.stderr)
        return None


def main():
    parser = argparse.ArgumentParser(description='Generate scatter plot clustering sebagai base64 image')
    parser.add_argument('--input', required=True, help='Path ke file CSV hasil clustering')
    parser.add_argument('--cluster-column', default='cluster', help='Nama kolom cluster (default: cluster)')
    
    args = parser.parse_args()
    
    try:
        chart_base64 = generate_scatter_chart(args.input, args.cluster_column)
        
        if chart_base64:
            result = {
                'success': True,
                'chartBase64': chart_base64
            }
        else:
            result = {
                'success': False,
                'error': 'Gagal generate scatter chart'
            }
        
        print(json.dumps(result, ensure_ascii=False))
        
    except Exception as e:
        print(json.dumps({
            'success': False,
            'error': str(e)
        }), file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()


