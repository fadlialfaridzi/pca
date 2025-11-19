var express = require('express');
var router = express.Router();

/* GET dashboard page (home). */
router.get('/', function(req, res, next) {
  // Sample data for dashboard
  const dashboardData = {
    title: 'Dashboard',
    totalPerkara: '1,234',
    perkaraSelesai: '987',
    perkaraProses: '247',
    totalCluster: '5'
  };
  res.render('dashboard', dashboardData);
});

/* GET dashboard page (alternative route). */
router.get('/dashboard', function(req, res, next) {
  const dashboardData = {
    title: 'Dashboard',
    totalPerkara: '1,234',
    perkaraSelesai: '987',
    perkaraProses: '247',
    totalCluster: '5'
  };
  res.render('dashboard', dashboardData);
});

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
router.get('/import-data', function(req, res, next) {
  res.render('import-data', { 
    title: 'Import Data',
    supportedFormats: ['CSV', 'Excel', 'JSON']
  });
});

/* GET clustering page. */
router.get('/clustering', function(req, res, next) {
  const clusteringData = {
    title: 'Clustering DBSCAN',
    totalCluster: '5',
    eps: '0.5',
    minSamples: '5',
    noisePoints: '23'
  };
  res.render('clustering', clusteringData);
});

/* GET visualisasi page. */
router.get('/visualisasi', function(req, res, next) {
  const visualData = {
    title: 'Visualisasi',
    availableCharts: ['Line Chart', 'Bar Chart', 'Scatter Plot', 'Pie Chart'],
    totalVisualisasi: '12'
  };
  res.render('visualisasi', visualData);
});

/* GET laporan page. */
router.get('/laporan', function(req, res, next) {
  const laporanData = {
    title: 'Laporan',
    totalLaporan: '45',
    laporanBulanIni: '8',
    formatTersedia: ['PDF', 'Excel', 'Word']
  };
  res.render('laporan', laporanData);
});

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
    method: 'Clustering DBSCAN'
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
