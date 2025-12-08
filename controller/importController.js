'use strict';

const fs = require('fs');
const path = require('path');

const {
  SUPPORTED_FORMATS,
  SUPPORTED_EXTENSIONS,
  ensureDirExists,
  sanitizeFileName,
  buildPreview,
  writeDatasetStatus,
  readDatasetStatus,
  DATA_DIR,
  DEFAULT_PREVIEW_LIMIT,
} = require('../utils/datasetService');

const IMPORT_PREVIEW_LIMIT = DEFAULT_PREVIEW_LIMIT;

function removeFileQuietly(filePath) {
  if (!filePath) {
    return;
  }

  try {
    if (fs.existsSync(filePath)) {
      fs.unlinkSync(filePath);
    }
  } catch (error) {
    console.warn(`[ImportController] Gagal menghapus file sementara: ${error.message}`);
  }
}

function renderImportPage(res, options = {}) {
  const existingStatus = readDatasetStatus();

  let previewData = null;
  if (options.preview) {
    previewData = options.preview;
  } else if (existingStatus.processed && existingStatus.datasetPath) {
    try {
      previewData = buildPreview(existingStatus.datasetPath, IMPORT_PREVIEW_LIMIT);
    } catch (error) {
      console.warn(`[ImportController] Gagal membuat pratinjau dataset: ${error.message}`);
    }
  }

  const viewData = {
    title: 'Import Data',
    supportedFormats: SUPPORTED_FORMATS,
    success: false,
    successMessage: null,
    errorMessage: null,
    datasetName: existingStatus.originalName || existingStatus.storedName || null,
    datasetStatus: existingStatus,
    preview: previewData,
    ...options,
  };

  res.render('import-data', viewData);
}

function renderImportPageHandler(req, res) {
  renderImportPage(res);
}

function handleImport(req, res) {
  if (!req.file) {
    renderImportPage(res, {
      errorMessage: 'Harap pilih file dataset (CSV atau JSON) sebelum mengunggah.',
    });
    return;
  }

  const ext = path.extname(req.file.originalname || '').toLowerCase();
  if (!SUPPORTED_EXTENSIONS.includes(ext)) {
    removeFileQuietly(req.file.path);
    renderImportPage(res, {
      errorMessage: 'Format file tidak didukung. Gunakan file CSV atau JSON.',
    });
    return;
  }

  ensureDirExists(DATA_DIR);
  const sanitizedName = sanitizeFileName(req.file.originalname);
  const destinationPath = path.join(DATA_DIR, sanitizedName);

  try {
    fs.renameSync(req.file.path, destinationPath);
  } catch (error) {
    removeFileQuietly(req.file.path);
    renderImportPage(res, {
      errorMessage: `Gagal menyimpan file dataset: ${error.message}`,
    });
    return;
  }

  let preview;
  try {
    preview = buildPreview(destinationPath, IMPORT_PREVIEW_LIMIT);
  } catch (error) {
    removeFileQuietly(destinationPath);
    renderImportPage(res, {
      errorMessage: `Gagal membaca isi dataset: ${error.message}`,
    });
    return;
  }

  const datasetStatus = {
    processed: true,
    datasetPath: destinationPath,
    rawDatasetPath: destinationPath,
    storedName: sanitizedName,
    originalName: req.file.originalname,
    importedAt: new Date().toISOString(),
    preview: {
      headers: preview.headers,
      sampleRowCount: preview.rows.length,
      limit: IMPORT_PREVIEW_LIMIT,
    },
    preprocessingSummary: null,
    preprocessing: null,
  };

  try {
    writeDatasetStatus(datasetStatus);
  } catch (error) {
    renderImportPage(res, {
      errorMessage: `Gagal memperbarui status dataset: ${error.message}`,
    });
    return;
  }

  renderImportPage(res, {
    success: true,
    successMessage: 'Dataset berhasil diimport.',
    datasetName: datasetStatus.originalName,
    preview,
    datasetStatus,
  });
}

module.exports = {
  renderImportPage: renderImportPageHandler,
  handleImport,
};
