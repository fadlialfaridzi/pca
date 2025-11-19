// Sample Express.js route implementation for the dashboard
// This file shows how to use the EJS templates created

const express = require('express');
const router = express.Router();

// Dashboard route
router.get('/', function(req, res, next) {
  // Sample data that can be passed to the dashboard
  const dashboardData = {
    title: 'Dashboard',
    totalPerkara: '1,234',
    perkaraSelesai: '987',
    perkaraProses: '247',
    totalCluster: '5',
    // Add more data as needed
  };
  
  res.render('dashboard', dashboardData);
});

// Data Perkara route
router.get('/data-perkara', function(req, res, next) {
  res.render('data-perkara', { 
    title: 'Data Perkara',
    // Add specific data for this page
  });
});

// Clustering route
router.get('/clustering', function(req, res, next) {
  res.render('clustering', { 
    title: 'Clustering DBSCAN',
    // Add clustering-specific data
  });
});

// Visualisasi route
router.get('/visualisasi', function(req, res, next) {
  res.render('visualisasi', { 
    title: 'Visualisasi',
    // Add visualization data
  });
});

// Tentang Sistem route
router.get('/tentang', function(req, res, next) {
  res.render('tentang', { 
    title: 'Tentang Sistem',
    // Add system information
  });
});

module.exports = router;

/*
USAGE INSTRUCTIONS:

1. Make sure your Express app is configured to use EJS:
   app.set('view engine', 'ejs');
   app.set('views', path.join(__dirname, 'views'));

2. Use the layout template by setting up express-ejs-layouts:
   npm install express-ejs-layouts
   
   const expressLayouts = require('express-ejs-layouts');
   app.use(expressLayouts);
   app.set('layout', 'layout');

3. Include this router in your main app.js:
   const dashboardRouter = require('./routes/dashboard');
   app.use('/', dashboardRouter);

4. The templates are now ready to use with the following structure:
   - layout.ejs (main template)
   - dashboard.ejs (dashboard content)
   - partials/header.ejs (navigation header)
   - partials/sidebar.ejs (sidebar navigation)

5. To customize the dashboard data, pass variables in your route handlers
   as shown in the examples above.
*/
