'use strict';

const fs = require('fs');
const path = require('path');

const DATA_DIR = process.env.RAW_DATA_DIR || path.join(__dirname, '..', 'scripts', 'data');
const RAW_CSV_PATH = process.env.SIPP_CASES_PATH || path.join(DATA_DIR, 'sipp_cases.csv');
const CLUSTER_JSON_PATH = process.env.CLUSTERED_RESULTS_PATH || path.join(DATA_DIR, 'clustered_results.json');
const TOP_LIMIT = Number(process.env.TOP_KLASIFIKASI_LIMIT || 5);

function parseCsvLine(line) {
  const cells = [];
  let current = '';
  let inQuotes = false;

  for (let i = 0; i < line.length; i += 1) {
    const char = line[i];
    if (char === '"') {
      if (inQuotes && line[i + 1] === '"') {
        current += '"';
        i += 1;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (char === ',' && !inQuotes) {
      cells.push(current.trim());
      current = '';
    } else {
      current += char;
    }
  }
  cells.push(current.trim());
  return cells;
}

async function readJsonFile(filePath) {
  const jsonRaw = await fs.promises.readFile(filePath, 'utf-8');
  return JSON.parse(jsonRaw);
}

async function getClusteredData(req, res) {
  try {
    if (!fs.existsSync(CLUSTER_JSON_PATH)) {
      return res.status(404).json({
        error: 'Hasil clustering belum tersedia. Jalankan pipeline Python terlebih dahulu.',
      });
    }

    const payload = await readJsonFile(CLUSTER_JSON_PATH);
    return res.json(payload);
  } catch (error) {
    console.error('[API] Gagal membaca clustered_results.json:', error);
    return res.status(500).json({
      error: 'Gagal memuat data clustering.',
    });
  }
}

async function getTopKlasifikasi(req, res) {
  try {
    if (!fs.existsSync(RAW_CSV_PATH)) {
      return res.status(404).json({
        error: 'Dataset sipp_cases.csv belum tersedia.',
      });
    }

    const csvRaw = await fs.promises.readFile(RAW_CSV_PATH, 'utf-8');
    const lines = csvRaw.split(/\r?\n/).filter((line) => line.trim().length > 0);
    if (lines.length <= 1) {
      return res.json({ top: [], totalCases: 0, generated_at: new Date().toISOString() });
    }

    const headers = parseCsvLine(lines[0]).map((header) => header.toLowerCase());
    const klasifikasiIndex = headers.indexOf('klasifikasi');
    if (klasifikasiIndex === -1) {
      return res.status(400).json({
        error: 'Kolom "klasifikasi" tidak ditemukan pada dataset.',
      });
    }

    const aggregation = new Map();
    let totalCases = 0;
    for (let i = 1; i < lines.length; i += 1) {
      const cells = parseCsvLine(lines[i]);
      if (!cells.length) {
        continue;
      }

      const klasifikasi = (cells[klasifikasiIndex] || 'Tidak Diketahui').trim() || 'Tidak Diketahui';
      const current = aggregation.get(klasifikasi) || 0;
      aggregation.set(klasifikasi, current + 1);
      totalCases += 1;
    }

    const sorted = Array.from(aggregation.entries())
      .sort((a, b) => b[1] - a[1])
      .slice(0, TOP_LIMIT)
      .map(([name, count]) => ({ klasifikasi: name, total: count }));

    return res.json({
      top: sorted,
      totalCases,
      generated_at: new Date().toISOString(),
    });
  } catch (error) {
    console.error('[API] Gagal menghitung top klasifikasi:', error);
    return res.status(500).json({
      error: 'Gagal menghitung top klasifikasi.',
    });
  }
}

module.exports = {
  getClusteredData,
  getTopKlasifikasi,
};
