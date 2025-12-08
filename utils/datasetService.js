'use strict';

const fs = require('fs');
const path = require('path');

const DATA_DIR = process.env.DATASET_UPLOAD_DIR || path.join(__dirname, '..', 'scripts', 'data');
const STATUS_PATH = process.env.DASHBOARD_STATUS_PATH || path.join(DATA_DIR, 'data_status.json');
const DEFAULT_PREVIEW_LIMIT = 5;
const CLUSTERING_PREVIEW_LIMIT = 20;

const SUPPORTED_FORMATS = ['CSV', 'JSON'];
const SUPPORTED_EXTENSIONS = ['.csv', '.json'];

function ensureDirExists(dirPath) {
  if (!fs.existsSync(dirPath)) {
    fs.mkdirSync(dirPath, { recursive: true });
  }
}

function sanitizeFileName(originalName) {
  if (!originalName) {
    return `dataset_${Date.now()}`;
  }

  const baseName = originalName.toLowerCase().replace(/[^a-z0-9._-]/g, '_');
  const timestamp = Date.now();
  return `${timestamp}_${baseName}`;
}

function readDatasetStatus() {
  try {
    if (!STATUS_PATH || !fs.existsSync(STATUS_PATH)) {
      return { processed: false };
    }

    const raw = fs.readFileSync(STATUS_PATH, 'utf-8');
    if (!raw.trim()) {
      return { processed: false };
    }

    const parsed = JSON.parse(raw);
    if (parsed && typeof parsed === 'object') {
      return parsed;
    }

    return { processed: false };
  } catch (error) {
    console.warn(`[DatasetService] Gagal membaca status dataset: ${error.message}`);
    return { processed: false };
  }
}

function writeDatasetStatus(status) {
  ensureDirExists(path.dirname(STATUS_PATH));
  fs.writeFileSync(STATUS_PATH, JSON.stringify(status, null, 2), 'utf-8');
}

function mergeDatasetStatus(updaterOrPatch) {
  const currentStatus = readDatasetStatus() || {};
  const nextStatus = typeof updaterOrPatch === 'function'
    ? updaterOrPatch({ ...currentStatus })
    : { ...currentStatus, ...updaterOrPatch };

  writeDatasetStatus(nextStatus);
  return nextStatus;
}

function datasetFileExists(datasetPath) {
  if (!datasetPath) {
    return false;
  }

  try {
    if (!fs.existsSync(datasetPath)) {
      return false;
    }

    const stats = fs.statSync(datasetPath);
    return stats.isFile() && stats.size > 0;
  } catch (error) {
    console.warn(`[DatasetService] Gagal mengakses dataset: ${error.message}`);
    return false;
  }
}

function parseCsvPreview(filePath, limit = DEFAULT_PREVIEW_LIMIT) {
  const fileContent = fs.readFileSync(filePath, 'utf-8');
  const lines = fileContent.split(/\r?\n/).filter((line) => line.trim().length > 0);

  if (lines.length === 0) {
    return { headers: [], rows: [] };
  }

  const headers = lines[0].split(',').map((header) => header.trim());
  const rows = [];

  for (let i = 1; i < lines.length && rows.length < limit; i += 1) {
    const values = lines[i].split(',');
    const row = {};
    headers.forEach((header, idx) => {
      row[header] = (values[idx] || '').trim();
    });
    rows.push(row);
  }

  return { headers, rows };
}

function parseJsonPreview(filePath, limit = DEFAULT_PREVIEW_LIMIT) {
  const fileContent = fs.readFileSync(filePath, 'utf-8');
  const parsed = JSON.parse(fileContent);

  let dataRows = [];
  if (Array.isArray(parsed)) {
    dataRows = parsed;
  } else if (parsed && typeof parsed === 'object') {
    if (Array.isArray(parsed.data)) {
      dataRows = parsed.data;
    } else if (Array.isArray(parsed.rows)) {
      dataRows = parsed.rows;
    } else {
      const firstArray = Object.values(parsed).find((value) => Array.isArray(value));
      if (Array.isArray(firstArray)) {
        dataRows = firstArray;
      }
    }
  }

  if (!Array.isArray(dataRows) || dataRows.length === 0) {
    return { headers: [], rows: [] };
  }

  const sliced = dataRows.slice(0, limit).map((item) => ({ ...item }));
  const headers = Object.keys(sliced[0] || {});

  return { headers, rows: sliced };
}

function buildPreview(filePath, limit = DEFAULT_PREVIEW_LIMIT) {
  if (!filePath) {
    return { headers: [], rows: [] };
  }

  const ext = path.extname(filePath).toLowerCase();
  if (ext === '.csv') {
    return parseCsvPreview(filePath, limit);
  }

  if (ext === '.json') {
    return parseJsonPreview(filePath, limit);
  }

  return { headers: [], rows: [] };
}

function getActiveDatasetInfo({ previewLimit = DEFAULT_PREVIEW_LIMIT } = {}) {
  const status = readDatasetStatus();
  const datasetAvailable = status.processed && datasetFileExists(status.datasetPath);

  let preview = { headers: [], rows: [] };
  let datasetPath = null;

  if (datasetAvailable) {
    datasetPath = status.datasetPath;
    try {
      preview = buildPreview(datasetPath, previewLimit);
    } catch (error) {
      console.warn(`[DatasetService] Gagal membuat pratinjau dataset: ${error.message}`);
      preview = { headers: [], rows: [] };
    }
  }

  return {
    status,
    datasetAvailable,
    preview,
    datasetPath,
  };
}

module.exports = {
  DATA_DIR,
  STATUS_PATH,
  SUPPORTED_FORMATS,
  SUPPORTED_EXTENSIONS,
  DEFAULT_PREVIEW_LIMIT,
  CLUSTERING_PREVIEW_LIMIT,
  ensureDirExists,
  sanitizeFileName,
  readDatasetStatus,
  writeDatasetStatus,
  mergeDatasetStatus,
  datasetFileExists,
  buildPreview,
  getActiveDatasetInfo,
};
