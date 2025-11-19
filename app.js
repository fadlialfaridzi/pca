require('dotenv').config();
var createError = require('http-errors');
var express = require('express');
var path = require('path');
var cookieParser = require('cookie-parser');
var logger = require('morgan');
var expressLayouts = require('express-ejs-layouts');
var cron = require('node-cron');
var { spawn } = require('child_process');

var indexRouter = require('./routes/index');
var usersRouter = require('./routes/users');

var app = express();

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

// --- SIPP Scraper Scheduler (optional) ---
const enableScraperScheduler = (process.env.ENABLE_SIPP_SCHEDULER || 'false').toLowerCase() === 'true';
if (enableScraperScheduler) {
  const pythonExecutable = process.env.PYTHON_PATH || 'python';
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
