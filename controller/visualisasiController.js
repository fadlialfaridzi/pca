'use strict';

const fs = require('fs');
const path = require('path');
const { getActiveDatasetInfo, DATA_DIR } = require('../utils/datasetService');

const VISUALISASI_ROW_LIMIT = Number(process.env.VISUALISASI_ROW_LIMIT || 0);
const VISUALISASI_CHARTS = [
  {
    key: 'annualTrend',
    title: 'Perbandingan Perkara Tahunan',
    description: 'Line chart jumlah perkara per tahun',
    icon: 'fa-chart-line',
    type: 'line',
  },
  {
    key: 'classificationTrend',
    title: 'Perbandingan Tren Klasifikasi Kejahatan',
    description: 'Bar chart kategori teratas lintas tahun',
    icon: 'fa-chart-bar',
    type: 'bar',
  },
  {
    key: 'clusteringScatter',
    title: 'Visualisasi Hasil Clustering',
    description: 'Scatter plot distribusi cluster',
    icon: 'fa-project-diagram',
    type: 'scatter',
  },
  {
    key: 'clusterComparison',
    title: 'Perbandingan Setiap Cluster',
    description: 'Pie chart proporsi anggota cluster',
    icon: 'fa-chart-pie',
    type: 'pie',
  },
];

function parseCSV(filePath) {
  try {
    if (!fs.existsSync(filePath)) {
      return null;
    }

    const content = fs.readFileSync(filePath, 'utf-8');
    const lines = content.split('\n').filter(line => line.trim());
    if (lines.length === 0) {
      return null;
    }

    const headers = lines[0].split(',').map(h => h.trim().replace(/^"|"$/g, ''));
    const rows = [];

    for (let i = 1; i < lines.length; i++) {
      if (VISUALISASI_ROW_LIMIT > 0 && rows.length >= VISUALISASI_ROW_LIMIT) {
        break;
      }
      const values = lines[i].split(',').map(v => v.trim().replace(/^"|"$/g, ''));
      if (values.length === headers.length) {
        const row = {};
        headers.forEach((header, idx) => {
          row[header] = values[idx] || '';
        });
        rows.push(row);
      }
    }

    return { headers, rows };
  } catch (error) {
    console.error('Error parsing CSV:', error);
    return null;
  }
}

function analyzeClusteredData(csvData) {
  if (!csvData || !csvData.rows || csvData.rows.length === 0) {
    return null;
  }

  const { headers, rows } = csvData;
  
  // Cari kolom cluster
  const clusterCol = headers.find(h => h.toLowerCase() === 'cluster');
  if (!clusterCol) {
    return null;
  }

  // Cari kolom tahun_registrasi atau tahun
  const yearCol = headers.find(h => 
    h.toLowerCase().includes('tahun') || 
    h.toLowerCase().includes('year') ||
    h.toLowerCase().includes('registrasi')
  );

  // Cari kolom klasifikasi
  const klasifikasiCol = headers.find(h => 
    h.toLowerCase().includes('klasifikasi') || 
    h.toLowerCase().includes('kategori')
  );

  // Analisis cluster
  const clusterCounts = {};
  const yearDistribution = {};
  const klasifikasiDistribution = {};
  const clusterYearDistribution = {};
  const classificationYearDistribution = {};

  rows.forEach(row => {
    const cluster = row[clusterCol] !== undefined ? String(row[clusterCol]) : '-1';
    const year = yearCol && row[yearCol] ? String(row[yearCol]).substring(0, 4) : null;
    const klasifikasi = klasifikasiCol && row[klasifikasiCol] ? String(row[klasifikasiCol]).trim() || 'Lainnya' : 'Lainnya';

    // Count clusters
    clusterCounts[cluster] = (clusterCounts[cluster] || 0) + 1;

    // Count by year
    if (year && /^\d{4}$/.test(year)) {
      yearDistribution[year] = (yearDistribution[year] || 0) + 1;
      
      if (!clusterYearDistribution[cluster]) {
        clusterYearDistribution[cluster] = {};
      }
      clusterYearDistribution[cluster][year] = (clusterYearDistribution[cluster][year] || 0) + 1;

      if (!classificationYearDistribution[year]) {
        classificationYearDistribution[year] = {};
      }
      classificationYearDistribution[year][klasifikasi] = (classificationYearDistribution[year][klasifikasi] || 0) + 1;
    }

    // Count by klasifikasi
    klasifikasiDistribution[klasifikasi] = (klasifikasiDistribution[klasifikasi] || 0) + 1;
  });

  // Convert to arrays for charts
  const clusterData = Object.keys(clusterCounts)
    .sort((a, b) => Number(a) - Number(b))
    .map(cluster => ({
      cluster: cluster === '-1' ? 'Noise' : `Cluster ${cluster}`,
      count: clusterCounts[cluster],
      percentage: ((clusterCounts[cluster] / rows.length) * 100).toFixed(2),
    }));

  const yearData = Object.keys(yearDistribution)
    .sort()
    .map(year => ({
      year,
      count: yearDistribution[year],
    }));

  const klasifikasiData = Object.keys(klasifikasiDistribution)
    .map(klasifikasi => ({
      label: klasifikasi,
      count: klasifikasiDistribution[klasifikasi],
      percentage: ((klasifikasiDistribution[klasifikasi] / rows.length) * 100).toFixed(2),
    }))
    .sort((a, b) => b.count - a.count);

  // Prepare line chart data (trend by year)
  const lineChartData = {
    labels: yearData.map(d => d.year),
    datasets: [{
      label: 'Jumlah Perkara',
      data: yearData.map(d => d.count),
      borderColor: 'rgb(59, 130, 246)',
      backgroundColor: 'rgba(59, 130, 246, 0.1)',
      tension: 0.4,
    }],
  };

  // Prepare bar chart data (cluster distribution)
  const barChartData = {
    labels: clusterData.map(d => d.cluster),
    datasets: [{
      label: 'Jumlah Perkara',
      data: clusterData.map(d => d.count),
      backgroundColor: [
        'rgba(139, 92, 246, 0.8)',
        'rgba(59, 130, 246, 0.8)',
        'rgba(16, 185, 129, 0.8)',
        'rgba(245, 158, 11, 0.8)',
        'rgba(239, 68, 68, 0.8)',
        'rgba(236, 72, 153, 0.8)',
      ],
    }],
  };

  // Prepare pie chart data (klasifikasi distribution)
  const pieChartData = {
    labels: klasifikasiData.map(d => d.label),
    datasets: [{
      data: klasifikasiData.map(d => d.count),
      backgroundColor: [
        'rgba(59, 130, 246, 0.8)',
        'rgba(16, 185, 129, 0.8)',
        'rgba(245, 158, 11, 0.8)',
        'rgba(239, 68, 68, 0.8)',
        'rgba(139, 92, 246, 0.8)',
        'rgba(236, 72, 153, 0.8)',
      ],
    }],
  };

  // Prepare scatter plot data (from clustering scatter if available)
  const scatterData = {
    points: [],
    axes: { x: 'Komponen Utama 1', y: 'Komponen Utama 2' },
  };

  const classificationYears = Object.keys(classificationYearDistribution).sort();
  const classificationColors = [
    'rgba(59, 130, 246, 0.8)',
    'rgba(16, 185, 129, 0.8)',
    'rgba(249, 115, 22, 0.8)',
    'rgba(236, 72, 153, 0.8)',
    'rgba(139, 92, 246, 0.8)',
    'rgba(234, 179, 8, 0.8)',
  ];
  const topClassificationLabels = klasifikasiData.slice(0, 5).map(item => item.label);
  const classificationTrendData = {
    labels: classificationYears,
    datasets: topClassificationLabels.map((label, idx) => ({
      label,
      data: classificationYears.map(year => {
        const yearBucket = classificationYearDistribution[year] || {};
        return yearBucket[label] || 0;
      }),
      backgroundColor: classificationColors[idx % classificationColors.length],
    })),
  };

  const clusterComparisonData = {
    labels: clusterData.map(d => d.cluster),
    datasets: [{
      data: clusterData.map(d => d.count),
      backgroundColor: [
        'rgba(79, 70, 229, 0.85)',
        'rgba(8, 145, 178, 0.85)',
        'rgba(16, 185, 129, 0.85)',
        'rgba(245, 158, 11, 0.85)',
        'rgba(239, 68, 68, 0.85)',
        'rgba(236, 72, 153, 0.85)',
        'rgba(14, 165, 233, 0.85)',
        'rgba(34, 197, 94, 0.85)',
      ],
    }],
  };

  return {
    totalRows: rows.length,
    totalClusters: Object.keys(clusterCounts).length,
    clusterData,
    yearData,
    klasifikasiData,
    lineChartData,
    barChartData,
    pieChartData,
    classificationTrendData,
    clusterComparisonData,
    scatterData,
    clusterYearDistribution,
    rowLimitApplied: VISUALISASI_ROW_LIMIT > 0,
    rowLimit: VISUALISASI_ROW_LIMIT || null,
  };
}

function renderVisualisasi(req, res) {
  const { status, datasetAvailable } = getActiveDatasetInfo({ previewLimit: 0 });
  
  // Cek apakah ada data clustering
  const clusteringData = status && status.clustering;
  const clusteredFilePath = clusteringData && clusteringData.output && clusteringData.output.path;
  
  let hasClusteredData = false;
  let analysisData = null;
  let scatterData = null;

  if (clusteredFilePath && fs.existsSync(clusteredFilePath)) {
    const csvData = parseCSV(clusteredFilePath);
    if (csvData) {
      analysisData = analyzeClusteredData(csvData);
      hasClusteredData = analysisData !== null;
      
      // Ambil scatter data dari status jika ada
      if (clusteringData.scatter) {
        scatterData = clusteringData.scatter;
      }
    }
  }

  const chartOptions = VISUALISASI_CHARTS;

  res.render('visualisasi', {
    title: 'Visualisasi Data',
    hasClusteredData,
    analysisData,
    scatterData,
    chartOptions,
    clusteringSummary: clusteringData && clusteringData.summary ? clusteringData.summary : null,
    totalVisualisasi: hasClusteredData ? (analysisData ? analysisData.totalRows : 0) : 0,
    rowLimitInfo: analysisData && analysisData.rowLimitApplied
      ? `Data ditampilkan maksimal ${analysisData.rowLimit.toLocaleString('id-ID')} baris`
      : null,
  });
}

module.exports = {
  renderVisualisasi,
};


