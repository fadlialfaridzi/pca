'use strict';

const path = require('path');
const { spawn } = require('child_process');

const {
  getActiveDatasetInfo,
  CLUSTERING_PREVIEW_LIMIT,
  DEFAULT_PREVIEW_LIMIT,
  mergeDatasetStatus,
  buildPreview,
  DATA_DIR,
} = require('../utils/datasetService');

const PYTHON_EXECUTABLE = process.env.PYTHON_PATH || 'python';
const PREPROCESS_SCRIPT = process.env.PREPROCESS_SCRIPT_PATH
  || path.join(__dirname, '..', 'scripts', 'preprocess_dataset.py');
const CLUSTER_SCRIPT = process.env.CLUSTER_SCRIPT_PATH
  || path.join(__dirname, '..', 'scripts', 'run_kmeans.py');

function resolveClusteringMetrics(status) {
  const fallback = {
    totalCluster: '0',
    nClusters: '0',
  };

  if (!status || typeof status !== 'object' || !status.clustering) {
    return fallback;
  }

  const { clustering } = status;
  return {
    totalCluster: clustering.totalCluster ? String(clustering.totalCluster) : fallback.totalCluster,
    nClusters: clustering.nClusters ? String(clustering.nClusters) : fallback.nClusters,
  };
}

function renderClustering(req, res) {
  const { status, datasetAvailable, preview } = getActiveDatasetInfo({ previewLimit: CLUSTERING_PREVIEW_LIMIT });

  const datasetName = status && (status.processedName || status.originalName || status.storedName)
    ? (status.processedName || status.originalName || status.storedName)
    : null;
  const rawSummary = status && status.preprocessingSummary ? status.preprocessingSummary : null;
  const preprocessingSummary = rawSummary
    ? {
        ...rawSummary,
        lastUpdated: formatToLocale(rawSummary.lastUpdated),
      }
    : null;

  const metrics = resolveClusteringMetrics(status);
  const clusteringData = status && status.clustering ? status.clustering : null;
  const clusteringScatter = clusteringData && clusteringData.scatter ? clusteringData.scatter : { axes: { x: 'Komponen Utama 1', y: 'Komponen Utama 2' }, points: [] };
  const clusteringTable = clusteringData && clusteringData.table ? clusteringData.table : { headers: [], rows: [], totalRows: 0 };
  const clusteringSummary = clusteringData && clusteringData.summary ? clusteringData.summary : {
    totalClusters: Number(metrics.totalCluster) || 0,
    nClusters: Number(metrics.nClusters) || 0,
    clusterCounts: [],
  };

  res.render('clustering', {
    title: 'Clustering K-Means',
    datasetAvailable,
    datasetName,
    previewHeaders: preview.headers || [],
    previewRows: preview.rows || [],
    preprocessingSummary,
    datasetStatus: status,
    totalCluster: metrics.totalCluster,
    nClusters: metrics.nClusters,
    previewLimit: CLUSTERING_PREVIEW_LIMIT,
    defaultPreviewLimit: DEFAULT_PREVIEW_LIMIT,
    clusteringScatter,
    clusteringTable,
    clusteringSummary,
  });
}

function runClustering(req, res) {
  const { status, datasetAvailable } = getActiveDatasetInfo({ previewLimit: DEFAULT_PREVIEW_LIMIT });

  if (!datasetAvailable) {
    return res.status(400).json({
      success: false,
      error: 'Dataset hasil pra-pemrosesan belum tersedia. Jalankan pra-pemrosesan terlebih dahulu.',
    });
  }

  const datasetPath = status && status.datasetPath;
  if (!datasetPath) {
    return res.status(400).json({
      success: false,
      error: 'Tidak ditemukan dataset pra-pemrosesan yang valid.',
    });
  }

  const nClusters = parseInt(req.body && req.body.nClusters, 10);

  if (!Number.isFinite(nClusters) || nClusters < 2) {
    return res.status(400).json({
      success: false,
      error: 'Jumlah cluster tidak valid. Masukkan bilangan bulat minimal 2.',
    });
  }

  const timestamp = Date.now();
  const outputName = `clustered_${timestamp}.csv`;
  const outputPath = path.join(DATA_DIR, outputName);

  const args = [
    CLUSTER_SCRIPT,
    '--input', datasetPath,
    '--output', outputPath,
    '--n-clusters', String(nClusters),
  ];

  const pythonProcess = spawn(PYTHON_EXECUTABLE, args, { shell: false });

  let stdout = '';
  let stderr = '';

  pythonProcess.stdout.on('data', (data) => {
    stdout += data.toString();
  });

  pythonProcess.stderr.on('data', (data) => {
    stderr += data.toString();
  });

  pythonProcess.on('error', (error) => res.status(500).json({
    success: false,
    error: `Gagal menjalankan skrip clustering: ${error.message}`,
  }));

  pythonProcess.on('close', (code) => {
    if (code !== 0) {
      let errorMessage = 'Clustering gagal dijalankan.';
      if (stderr) {
        try {
          const parsedError = JSON.parse(stderr);
          if (parsedError && parsedError.error) {
            errorMessage = parsedError.error;
          }
        } catch (err) {
          errorMessage = stderr.trim() || errorMessage;
        }
      }

      return res.status(500).json({
        success: false,
        error: errorMessage,
      });
    }

    let result;
    try {
      result = JSON.parse(stdout || '{}');
    } catch (error) {
      return res.status(500).json({
        success: false,
        error: 'Clustering selesai tetapi respons tidak valid.',
      });
    }

    const summary = result.summary || {};
    const scatter = result.scatter || { axes: {}, points: [] };
    const table = result.table || { headers: [], rows: [], totalRows: 0 };

    const updatedStatus = mergeDatasetStatus((current) => ({
      ...current,
      clustering: {
        ...(current.clustering || {}),
        lastRunAt: new Date().toISOString(),
        nClusters: summary.nClusters != null ? String(summary.nClusters) : String(nClusters),
        totalCluster: summary.totalClusters != null ? String(summary.totalClusters) : undefined,
        summary: {
          totalClusters: summary.totalClusters || 0,
          nClusters: summary.nClusters != null ? Number(summary.nClusters) : nClusters,
          clusterCounts: summary.clusterCounts || [],
          inertia: summary.inertia || null,
        },
        scatter,
        table,
        output: result.output || { path: outputPath, filename: outputName },
      },
    }));

    const responseSummary = updatedStatus.clustering && updatedStatus.clustering.summary
      ? updatedStatus.clustering.summary
      : summary;

    const metrics = resolveClusteringMetrics(updatedStatus);

    return res.json({
      success: true,
      message: 'Clustering K-Means berhasil dijalankan.',
      summary: responseSummary,
      metrics,
      scatter,
      table,
      output: result.output || { path: outputPath, filename: outputName },
    });
  });
}

function runPreprocessing(req, res) {
  const optionKeys = {
    removeDuplicates: 'removeDuplicates',
    handleMissing: 'handleMissing',
    scaleMinmax: 'scaleMinmax',
    scaleZscore: 'scaleZscore',
    encodeCategorical: 'encodeCategorical',
  };

  const options = Object.keys(optionKeys).reduce((acc, key) => {
    acc[key] = Boolean(req.body && req.body[key]);
    return acc;
  }, {});

  const selectedCount = Object.values(options).filter(Boolean).length;
  if (selectedCount === 0) {
    return res.status(400).json({
      success: false,
      error: 'Harap pilih minimal satu fitur pra-pemrosesan sebelum menjalankan.',
    });
  }

  const { status, datasetAvailable } = getActiveDatasetInfo({ previewLimit: CLUSTERING_PREVIEW_LIMIT });

  const inputPath = status && (status.rawDatasetPath || status.datasetPath);
  if (!datasetAvailable || !inputPath) {
    return res.status(400).json({
      success: false,
      error: 'Dataset belum tersedia. Harap import data terlebih dahulu.',
    });
  }

  const timestamp = Date.now();
  const outputName = `preprocessed_${timestamp}.csv`;
  const outputPath = path.join(DATA_DIR, outputName);

  const args = [
    PREPROCESS_SCRIPT,
    '--input',
    inputPath,
    '--output',
    outputPath,
    '--preview-limit',
    String(CLUSTERING_PREVIEW_LIMIT),
  ];

  if (options.removeDuplicates) args.push('--remove-duplicates');
  if (options.handleMissing) args.push('--handle-missing');
  if (options.scaleMinmax) args.push('--scale-minmax');
  if (options.scaleZscore) args.push('--scale-zscore');
  if (options.encodeCategorical) args.push('--encode-categorical');

  const pythonProcess = spawn(PYTHON_EXECUTABLE, args, { shell: false });

  let stdout = '';
  let stderr = '';

  pythonProcess.stdout.on('data', (data) => {
    stdout += data.toString();
  });

  pythonProcess.stderr.on('data', (data) => {
    stderr += data.toString();
  });

  pythonProcess.on('error', (error) => {
    return res.status(500).json({
      success: false,
      error: `Gagal menjalankan skrip Python: ${error.message}`,
    });
  });

  pythonProcess.on('close', (code) => {
    if (code !== 0) {
      let errorMessage = 'Pra-pemrosesan gagal dijalankan.';
      if (stderr) {
        try {
          const parsedError = JSON.parse(stderr);
          if (parsedError && parsedError.error) {
            errorMessage = parsedError.error;
          }
        } catch (err) {
          errorMessage = stderr.trim() || errorMessage;
        }
      }

      return res.status(500).json({
        success: false,
        error: errorMessage,
      });
    }

    let result;
    try {
      result = JSON.parse(stdout || '{}');
    } catch (error) {
      return res.status(500).json({
        success: false,
        error: 'Pra-pemrosesan selesai tetapi respons tidak valid.',
      });
    }

    const previewData = buildPreview(outputPath, CLUSTERING_PREVIEW_LIMIT);

    const clusteringHints = result.clusteringHints || null;

    const updatedStatus = mergeDatasetStatus((current) => ({
      ...current,
      processed: true,
      datasetPath: outputPath,
      processedName: outputName,
      lastPreprocessedAt: new Date().toISOString(),
      preprocessingSummary: result.summary || null,
      preprocessing: {
        options,
        stats: result.stats || {},
        hints: clusteringHints,
      },
      preview: {
        ...previewData,
        limit: CLUSTERING_PREVIEW_LIMIT,
      },
      clustering: {
        ...(current.clustering || {}),
        nClusters: clusteringHints && clusteringHints.recommendedNClusters != null
          ? String(clusteringHints.recommendedNClusters)
          : (current.clustering && current.clustering.nClusters) || undefined,
        hints: clusteringHints || (current.clustering && current.clustering.hints) || null,
      },
    }));

    const summaryForResponse = updatedStatus.preprocessingSummary
      ? {
          ...updatedStatus.preprocessingSummary,
          lastUpdatedFormatted: formatToLocale(updatedStatus.preprocessingSummary.lastUpdated),
        }
      : null;

    const datasetNameForResponse = updatedStatus.processedName
      || updatedStatus.originalName
      || updatedStatus.storedName
      || null;

    return res.json({
      success: true,
      message: 'Pra-pemrosesan berhasil dijalankan.',
      summary: summaryForResponse,
      datasetName: datasetNameForResponse,
      datasetPath: updatedStatus.datasetPath,
      preview: previewData,
      clusteringHints,
    });
  });
}

function formatToLocale(value) {
  if (!value) {
    return '-';
  }

  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return date.toLocaleString('id-ID', {
    day: '2-digit',
    month: 'long',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

module.exports = {
  renderClustering,
  runPreprocessing,
  runClustering,
};
