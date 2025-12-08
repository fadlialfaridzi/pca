'use strict';

const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');
const { getActiveDatasetInfo, DEFAULT_PREVIEW_LIMIT, DATA_DIR } = require('../utils/datasetService');

const PYTHON_EXECUTABLE = process.env.PYTHON_PATH || 'python';
const DASHBOARD_DATA_SCRIPT = path.join(__dirname, '..', 'scripts', 'generate_dashboard_data.py');
const TREND_CHART_SCRIPT = path.join(__dirname, '..', 'scripts', 'generate_trend_chart.py');
const KATEGORI_CHART_SCRIPT = path.join(__dirname, '..', 'scripts', 'generate_kategori_chart.py');

function runPythonScript(scriptPath, args = []) {
  return new Promise((resolve, reject) => {
    const pythonProcess = spawn(PYTHON_EXECUTABLE, [scriptPath, ...args], { shell: false });

    let stdout = '';
    let stderr = '';

    pythonProcess.stdout.on('data', (data) => {
      stdout += data.toString();
    });

    pythonProcess.stderr.on('data', (data) => {
      stderr += data.toString();
    });

    pythonProcess.on('error', (error) => {
      reject(new Error(`Failed to run Python script: ${error.message}`));
    });

    pythonProcess.on('close', (code) => {
      if (code !== 0) {
        reject(new Error(`Python script exited with code ${code}: ${stderr}`));
        return;
      }

      try {
        const result = JSON.parse(stdout || '{}');
        resolve(result);
      } catch (error) {
        reject(new Error(`Failed to parse Python script output: ${error.message}`));
      }
    });
  });
}

async function loadDashboardData(inputPath, filterYear = null) {
  if (!inputPath || !fs.existsSync(inputPath)) {
    return null;
  }

  try {
    const args = ['--input', inputPath];
    if (filterYear && filterYear !== 'all') {
      args.push('--year', String(filterYear));
    }
    const dashboardData = await runPythonScript(DASHBOARD_DATA_SCRIPT, args);
    return dashboardData;
  } catch (error) {
    console.error('Error loading dashboard data:', error);
    return null;
  }
}

async function getDashboardMetrics(status) {
  // Default values
  let totalPerkara = '0';
  let perkaraSelesai = '0';
  let perkaraProses = '0';
  let totalCluster = '0';
  let clusteringData = null;
  let scatterData = null;

  // Cek apakah ada data clustering
  const clustering = status && status.clustering;
  const clusteredFilePath = clustering && clustering.output && clustering.output.path;
  const fallbackDatasetPath = clustering && clustering.datasetPath
    ? clustering.datasetPath
    : status && status.datasetPath;

  const metricsInputPath = (clusteredFilePath && fs.existsSync(clusteredFilePath))
    ? clusteredFilePath
    : (fallbackDatasetPath && fs.existsSync(fallbackDatasetPath))
      ? fallbackDatasetPath
      : null;

  let dashboardData = null;

  if (metricsInputPath) {
    dashboardData = await loadDashboardData(metricsInputPath);

    if (dashboardData) {
      totalPerkara = (dashboardData.totalPerkara || 0).toLocaleString('id-ID');
      perkaraSelesai = (dashboardData.perkaraSelesai || 0).toLocaleString('id-ID');
      perkaraProses = (dashboardData.perkaraProses || 0).toLocaleString('id-ID');
      totalCluster = String(dashboardData.totalCluster || 0);
    }

    // Ambil scatter data jika ada
    if (clustering && clustering.scatter) {
      scatterData = clustering.scatter;
    }

    clusteringData = {
      summary: clustering && clustering.summary ? clustering.summary : null,
      scatter: scatterData,
    };
  }

  return {
    totalPerkara,
    perkaraSelesai,
    perkaraProses,
    totalCluster,
    clusteringData,
    dashboardData,
  };
}

function buildEmptyChartState() {
  return {
    labels: [],
    datasets: [],
    availableYears: [],
    filterYear: null,
    clusterTotals: {},
    topCategories: [],
  };
}

function filterChartDataByYear(chartData, filterYear) {
  if (!chartData || !Array.isArray(chartData.labels)) {
    return buildEmptyChartState();
  }

  if (!filterYear || filterYear === 'all') {
    return {
      ...chartData,
      filterYear: null,
    };
  }

  const filterYearString = String(filterYear);
  const targetIndex = chartData.labels.findIndex((label) => String(label) === filterYearString);

  if (targetIndex === -1) {
    return {
      ...chartData,
      filterYear,
    };
  }

  const filteredDatasets = Array.isArray(chartData.datasets)
    ? chartData.datasets.map((dataset) => ({
        ...dataset,
        data: [dataset.data[targetIndex] ?? 0],
      }))
    : [];

  return {
    ...chartData,
    labels: [chartData.labels[targetIndex]],
    datasets: filteredDatasets,
    filterYear,
  };
}

async function renderDashboard(req, res) {
  const { status, datasetAvailable, datasetPath, preview } = getActiveDatasetInfo({ previewLimit: DEFAULT_PREVIEW_LIMIT });
  
  let metrics = {};
  let trendData = buildEmptyChartState();
  let kategoriData = buildEmptyChartState();
  let trendChartBase64 = null;
  let kategoriChartBase64 = null;
  let scatterChartBase64 = null;

  let chartInputPath = null;

  if (datasetAvailable) {
    metrics = await getDashboardMetrics(status);
    
    // Get chart data
    const clustering = status && status.clustering;
    const clusteredFilePath = clustering && clustering.output && clustering.output.path;
    const fallbackDatasetPath = clustering && clustering.datasetPath
      ? clustering.datasetPath
      : status && status.datasetPath;
    
    chartInputPath = (clusteredFilePath && fs.existsSync(clusteredFilePath))
      ? clusteredFilePath
      : (fallbackDatasetPath && fs.existsSync(fallbackDatasetPath))
        ? fallbackDatasetPath
        : null;

    const dashboardData = metrics.dashboardData || null;
    const baseTrend = dashboardData && dashboardData.trendData ? dashboardData.trendData : buildEmptyChartState();
    const baseKategori = dashboardData && dashboardData.kategoriData ? dashboardData.kategoriData : buildEmptyChartState();

    trendData = baseTrend;
    kategoriData = baseKategori;
    
    // Get base64 chart images
    if (dashboardData) {
      trendChartBase64 = dashboardData.trendChartBase64 || null;
      kategoriChartBase64 = dashboardData.kategoriChartBase64 || null;
      scatterChartBase64 = dashboardData.scatterChartBase64 || null;
    }
  }

  res.render('dashboard', {
    title: 'Dashboard',
    hasData: datasetAvailable,
    datasetStatus: status,
    datasetPath,
    datasetPreview: preview,
    ...metrics,
    clusteringData: metrics.clusteringData || null,
    trendData,
    kategoriData,
    trendChartBase64,
    kategoriChartBase64,
    scatterChartBase64,
    chartReady: Boolean(chartInputPath),
  });
}

// API endpoint for trend chart data
async function getTrendChart(req, res) {
  const { status } = getActiveDatasetInfo({ previewLimit: 0 });
  const clustering = status && status.clustering;
  const clusteredFilePath = clustering && clustering.output && clustering.output.path;
  const fallbackDatasetPath = clustering && clustering.datasetPath
    ? clustering.datasetPath
    : status && status.datasetPath;
  const filterYear = req.query.year || null;

  const chartInputPath = (clusteredFilePath && fs.existsSync(clusteredFilePath))
    ? clusteredFilePath
    : (fallbackDatasetPath && fs.existsSync(fallbackDatasetPath))
      ? fallbackDatasetPath
      : null;

  if (!chartInputPath) {
    return res.json({ chartBase64: null, trendData: buildEmptyChartState() });
  }

  try {
    const dashboardData = await loadDashboardData(chartInputPath, filterYear);
    const baseTrend = dashboardData && dashboardData.trendData ? dashboardData.trendData : buildEmptyChartState();
    const filteredTrend = filterChartDataByYear(baseTrend, filterYear);
    res.json({
      chartBase64: dashboardData && dashboardData.trendChartBase64 ? dashboardData.trendChartBase64 : null,
      trendData: filteredTrend,
    });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
}

// API endpoint for kategori chart data
async function getKategoriChart(req, res) {
  const { status } = getActiveDatasetInfo({ previewLimit: 0 });
  const clustering = status && status.clustering;
  const clusteredFilePath = clustering && clustering.output && clustering.output.path;
  const fallbackDatasetPath = clustering && clustering.datasetPath
    ? clustering.datasetPath
    : status && status.datasetPath;
  const filterYear = req.query.year || null;

  const chartInputPath = (clusteredFilePath && fs.existsSync(clusteredFilePath))
    ? clusteredFilePath
    : (fallbackDatasetPath && fs.existsSync(fallbackDatasetPath))
      ? fallbackDatasetPath
      : null;

  if (!chartInputPath) {
    return res.json({ chartBase64: null, kategoriData: buildEmptyChartState() });
  }

  try {
    const dashboardData = await loadDashboardData(chartInputPath, filterYear);
    const baseKategori = dashboardData && dashboardData.kategoriData ? dashboardData.kategoriData : buildEmptyChartState();
    const filteredKategori = filterChartDataByYear(baseKategori, filterYear);
    res.json({
      chartBase64: dashboardData && dashboardData.kategoriChartBase64 ? dashboardData.kategoriChartBase64 : null,
      kategoriData: filteredKategori,
    });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
}

module.exports = {
  renderDashboard,
  getTrendChart,
  getKategoriChart,
};
