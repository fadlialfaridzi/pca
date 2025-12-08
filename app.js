require('dotenv').config();
var createError = require('http-errors');
var express = require('express');
var path = require('path');
var fs = require('fs');
var cookieParser = require('cookie-parser');
var logger = require('morgan');
var expressLayouts = require('express-ejs-layouts');
var cron = require('node-cron');
var { spawn } = require('child_process');

var indexRouter = require('./routes/index');
var usersRouter = require('./routes/users');

var app = express();

const PYTHON_EXECUTABLE = process.env.PYTHON_PATH || 'python';
const RAW_DATA_DIR = process.env.RAW_DATA_DIR || path.join(__dirname, 'scripts', 'data');
const SIPP_CASES_PATH = process.env.SIPP_CASES_PATH || path.join(RAW_DATA_DIR, 'sipp_cases.csv');
const CLUSTERED_RESULTS_PATH = process.env.CLUSTERED_RESULTS_PATH || path.join(RAW_DATA_DIR, 'clustered_results.json');
const CLUSTER_ANALYSIS_SCRIPT = process.env.CLUSTER_ANALYSIS_SCRIPT_PATH
  || path.join(__dirname, 'scripts', 'cluster_analysis.py');
const DEFAULT_CLUSTER_COUNT = Number.parseInt(process.env.KMEANS_CLUSTER_COUNT || '4', 10);
const autoRunClusterAnalysis = (process.env.AUTO_RUN_CLUSTER_ANALYSIS || 'true').toLowerCase() === 'true';

// view engine setup
app.set('views', path.join(__dirname, 'views'));
app.set('view engine', 'ejs');

// setup express-ejs-layouts
app.use(expressLayouts);
app.set('layout', 'layout');

app.use(logger('dev'));
app.use(express.json());
app.use(express.urlencoded({ extended: false }));
app.use(cookieParser());
app.use(express.static(path.join(__dirname, 'public')));

app.use('/', indexRouter);
app.use('/users', usersRouter);

function runClusterAnalysis(trigger = 'manual') {
  if (!fs.existsSync(SIPP_CASES_PATH)) {
    console.warn(`[Cluster Analysis] (${trigger}) dilewati: ${SIPP_CASES_PATH} belum tersedia.`);
    return;
  }

  if (!fs.existsSync(CLUSTER_ANALYSIS_SCRIPT)) {
    console.error(`[Cluster Analysis] (${trigger}) gagal: skrip ${CLUSTER_ANALYSIS_SCRIPT} tidak ditemukan.`);
    return;
  }

  const clusterArgs = [
    CLUSTER_ANALYSIS_SCRIPT,
    '--input',
    SIPP_CASES_PATH,
    '--output',
    CLUSTERED_RESULTS_PATH,
    '--n-clusters',
    String(DEFAULT_CLUSTER_COUNT > 1 ? DEFAULT_CLUSTER_COUNT : 4),
  ];

  console.log(`[Cluster Analysis] (${trigger}) dijalankan...`);
  const clusterProcess = spawn(PYTHON_EXECUTABLE, clusterArgs, {
    cwd: __dirname,
    shell: false,
  });

  clusterProcess.stdout.on('data', (data) => {
    console.log(`[Cluster Analysis] ${data}`.trim());
  });

  clusterProcess.stderr.on('data', (data) => {
    console.error(`[Cluster Analysis][stderr] ${data}`.trim());
  });

  clusterProcess.on('error', (error) => {
    console.error(`[Cluster Analysis] Gagal dijalankan: ${error.message}`);
  });

  clusterProcess.on('close', (code) => {
    if (code === 0) {
      console.log(`[Cluster Analysis] (${trigger}) selesai sukses. Output: ${CLUSTERED_RESULTS_PATH}`);
    } else {
      console.error(`[Cluster Analysis] (${trigger}) gagal dengan kode ${code}.`);
    }
  });
}

if (autoRunClusterAnalysis) {
  runClusterAnalysis('startup');
} else {
  console.log('[Cluster Analysis] Auto run dinonaktifkan. Jalankan scripts/cluster_analysis.py secara manual.');
}

// --- SIPP Scraper Scheduler (optional) ---
const enableScraperScheduler = (process.env.ENABLE_SIPP_SCHEDULER || 'false').toLowerCase() === 'true';
if (enableScraperScheduler) {
  const pythonExecutable = PYTHON_EXECUTABLE;
  const scraperScriptPath = path.join(__dirname, 'scripts', 'sipp_scraper.py');
  const scraperCronExpr = process.env.SIPP_SCRAPER_CRON || '0 * * * *'; // default hourly
  let scraperRunning = false;

  function runSippScraper(trigger = 'manual') {
    if (scraperRunning) {
      console.warn(`[SIPP Scraper] (${trigger}) dilewati karena proses sebelumnya masih berjalan.`);
      return;
    }

    console.log(`[SIPP Scraper] (${trigger}) mulai dijalankan (${new Date().toISOString()}).`);
    scraperRunning = true;

    const scraper = spawn(pythonExecutable, [scraperScriptPath], {
      stdio: 'inherit',
      shell: false,
    });

    scraper.on('error', (error) => {
      scraperRunning = false;
      console.error('[SIPP Scraper] Gagal dijalankan:', error.message);
    });

    scraper.on('close', (code) => {
      scraperRunning = false;
      const status = code === 0 ? 'berhasil' : `gagal (exit code: ${code})`;
      console.log(`[SIPP Scraper] Selesai ${status} pada ${new Date().toISOString()}.`);
    });
  }

  // Jalankan saat server start
  runSippScraper('startup');

  // Jadwalkan otomatis tiap jam (atau sesuai CRON env)
  cron.schedule(scraperCronExpr, () => runSippScraper('schedule'));
} else {
  console.log('[SIPP Scraper] Scheduler nonaktif. Jalankan scripts/sipp_scraper.py secara manual.');
}

// catch 404 and forward to error handler
app.use(function(req, res, next) {
  next(createError(404));
});

// error handler
app.use(function(err, req, res, next) {
  // set locals, only providing error in development
  res.locals.message = err.message;
  res.locals.error = req.app.get('env') === 'development' ? err : {};

  // render the error page
  res.status(err.status || 500);
  res.render('error');
});

module.exports = app;
