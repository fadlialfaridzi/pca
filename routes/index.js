var express = require('express');
var path = require('path');
var fs = require('fs');
var multer = require('multer');

var router = express.Router();

var dashboardController = require('../controller/dashboardController');
var importController = require('../controller/importController');
var clusteringController = require('../controller/clusteringController');
var visualisasiController = require('../controller/visualisasiController');
var laporanController = require('../controller/laporanController');

var uploadDir = path.join(__dirname, '..', 'uploads');
if (!fs.existsSync(uploadDir)) {
  fs.mkdirSync(uploadDir, { recursive: true });
}

var upload = multer({ dest: uploadDir });

/* GET dashboard page (home). */
router.get('/', dashboardController.renderDashboard);

/* GET dashboard page (alternative route). */
router.get('/dashboard', dashboardController.renderDashboard);

/* GET trend chart data API. */
router.get('/api/dashboard/trend', dashboardController.getTrendChart);

/* GET kategori chart data API. */
router.get('/api/dashboard/kategori', dashboardController.getKategoriChart);

/* GET data perkara page. */
router.get('/data-perkara', function(req, res, next) {
  const data = {
    title: 'Data Perkara',
    totalData: '1,234',
    dataSelesai: '987',
    dataProses: '247'
  };
  res.render('data-perkara', data);
});

/* GET import data page. */
router.get('/import-data', importController.renderImportPage);

/* POST import data page. */
router.post('/import-data', upload.single('datasetFile'), importController.handleImport);

/* GET clustering page. */
router.get('/clustering', clusteringController.renderClustering);

/* POST preprocessing trigger. */
router.post('/clustering/preprocess', clusteringController.runPreprocessing);

/* POST clustering execution. */
router.post('/clustering/run', clusteringController.runClustering);

/* GET visualisasi page. */
router.get('/visualisasi', visualisasiController.renderVisualisasi);

/* GET laporan page. */
router.get('/laporan', laporanController.renderLaporan);

/* GET generate PDF laporan. */
router.get('/laporan/pdf', laporanController.generatePDF);

/* GET pengaturan page. */
router.get('/pengaturan', function(req, res, next) {
  const pengaturanData = {
    title: 'Pengaturan',
    userRole: 'Administrator',
    lastLogin: new Date().toLocaleDateString('id-ID')
  };
  res.render('pengaturan', pengaturanData);
});

/* GET tentang sistem page. */
router.get('/tentang', function(req, res, next) {
  const tentangData = {
    title: 'Tentang Sistem',
    appName: 'Dashboard Analisis Tren Perkara Pidana',
    version: '1.0.0',
    developer: 'Tim Pengembang Sistem',
    institution: 'Pengadilan Negeri Padang',
    method: 'K-Means Clustering'
  };
  res.render('tentang', tentangData);
});

/* GET profile page. */
router.get('/profile', function(req, res, next) {
  const profileData = {
    title: 'Profile',
    userName: 'Administrator',
    email: 'admin@pengadilan.go.id',
    role: 'System Administrator',
    lastLogin: new Date().toLocaleDateString('id-ID')
  };
  res.render('profile', profileData);
});

module.exports = router;
