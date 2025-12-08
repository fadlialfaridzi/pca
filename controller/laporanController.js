'use strict';

const fs = require('fs');
const path = require('path');
const { getActiveDatasetInfo } = require('../utils/datasetService');

function renderLaporan(req, res) {
  const { status, datasetAvailable } = getActiveDatasetInfo({ previewLimit: 5 });

  // Cek apakah clustering sudah dilakukan
  const clusteringData = status && status.clustering ? status.clustering : null;
  const hasClustering = clusteringData && clusteringData.summary && clusteringData.table;
  
  // Cek apakah dataset tersedia
  const hasDataset = datasetAvailable && status && status.datasetPath;

  // Jika clustering belum dilakukan atau dataset kosong
  if (!hasClustering || !hasDataset) {
    return res.render('laporan', {
      title: 'Laporan',
      hasClustering: false,
      hasDataset: hasDataset,
      message: 'Clustering Belum Dieksekusi / Dataset masih kosong',
      clusteringData: null,
      clusteringSummary: null,
      clusteringTable: null,
    });
  }

  // Jika clustering sudah dilakukan, ambil data
  const clusteringSummary = clusteringData.summary || null;
  const clusteringTable = clusteringData.table || { headers: [], rows: [], totalRows: 0 };
  const clusteringOutput = clusteringData.output || null;

  // Hitung statistik
  const totalClusters = clusteringSummary ? (clusteringSummary.totalClusters || 0) : 0;
  const nClusters = clusteringSummary ? (clusteringSummary.nClusters || 0) : 0;
  const totalRows = clusteringTable ? (clusteringTable.totalRows || 0) : 0;

  res.render('laporan', {
    title: 'Laporan',
    hasClustering: true,
    hasDataset: true,
    message: null,
    clusteringData: clusteringData,
    clusteringSummary: clusteringSummary,
    clusteringTable: clusteringTable,
    clusteringOutput: clusteringOutput,
    totalClusters: totalClusters,
    nClusters: nClusters,
    totalRows: totalRows,
  });
}

async function generatePDF(req, res) {
  try {
    const { status, datasetAvailable } = getActiveDatasetInfo({ previewLimit: 5 });

    // Cek apakah clustering sudah dilakukan
    const clusteringData = status && status.clustering ? status.clustering : null;
    const hasClustering = clusteringData && clusteringData.summary && clusteringData.table;
    const hasDataset = datasetAvailable && status && status.datasetPath;

    if (!hasClustering || !hasDataset) {
      return res.status(400).json({
        success: false,
        error: 'Clustering belum dilakukan atau dataset kosong',
      });
    }

    const clusteringSummary = clusteringData.summary || null;
    const clusteringTable = clusteringData.table || { headers: [], rows: [], totalRows: 0 };

    // Prepare data untuk PDF
    const totalClusters = clusteringSummary ? (clusteringSummary.totalClusters || 0) : 0;
    const nClusters = clusteringSummary ? (clusteringSummary.nClusters || 0) : 0;
    const totalRows = clusteringTable ? (clusteringTable.totalRows || 0) : 0;
    let clusterCounts = clusteringSummary && clusteringSummary.clusterCounts ? clusteringSummary.clusterCounts : [];
    
    // Sort clusterCounts berdasarkan cluster number dan pastikan semua cluster ditampilkan
    clusterCounts = clusterCounts
      .map(cc => ({
        cluster: cc.cluster !== undefined && cc.cluster !== null ? cc.cluster : 0,
        count: cc.count || 0,
        percentage: cc.percentage || 0,
      }))
      .sort((a, b) => a.cluster - b.cluster);
    
    const generatedAt = new Date().toLocaleString('id-ID', {
      day: '2-digit',
      month: 'long',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });

    // Generate PDF menggunakan PDFKit (lebih reliable untuk laporan sederhana)
    const PDFDocument = require('pdfkit');
    const doc = new PDFDocument({
      size: 'A4',
      margins: {
        top: 60,
        bottom: 60,
        left: 60,
        right: 60,
      },
    });

    // Buffer untuk menyimpan PDF
    const chunks = [];
    doc.on('data', (chunk) => chunks.push(chunk));
    
    // Helper function untuk draw box
    const drawBox = (x, y, width, height, fillColor = null, strokeColor = '#E5E7EB') => {
      if (fillColor) {
        doc.rect(x, y, width, height)
           .fillColor(fillColor)
           .fill()
           .fillColor('#000000'); // Reset to black
      }
      doc.rect(x, y, width, height)
         .strokeColor(strokeColor)
         .lineWidth(0.5)
         .stroke();
    };
    
    // Header dengan background
    const headerY = 30;
    doc.rect(50, headerY, doc.page.width - 100, 80)
       .fillColor('#8B5CF6')
       .fill()
       .fillColor('#FFFFFF');
    
    doc.fontSize(26)
       .fillColor('#FFFFFF')
       .font('Helvetica-Bold')
       .text('Laporan Hasil Clustering K-Means', 50, headerY + 20, { 
         width: doc.page.width - 100, 
         align: 'center' 
       });
    
    doc.fontSize(11)
       .fillColor('#F3F4F6')
       .font('Helvetica')
       .text(`Dibuat pada: ${generatedAt}`, 50, headerY + 55, { 
         width: doc.page.width - 100, 
         align: 'center' 
       });
    
    doc.fillColor('#000000'); // Reset color
    doc.y = headerY + 100;

    // Statistik Ringkas dengan box
    doc.moveDown(1);
    doc.fontSize(18)
       .fillColor('#8B5CF6')
       .font('Helvetica-Bold')
       .text('Statistik Ringkas', { underline: false });
    
    doc.moveDown(1);
    
    const statY = doc.y;
    const statWidth = (doc.page.width - 120) / 3;
    const statHeight = 80;
    const statGap = 10;
    
    // Box untuk Total Cluster
    drawBox(50, statY, statWidth, statHeight, '#F9FAFB');
    doc.fontSize(10)
       .fillColor('#6B7280')
       .font('Helvetica')
       .text('Total Cluster', 50, statY + 10, { width: statWidth, align: 'center' });
    doc.fontSize(28)
       .fillColor('#111827')
       .font('Helvetica-Bold')
       .text(totalClusters.toString(), 50, statY + 25, { width: statWidth, align: 'center' });
    
    // Box untuk Jumlah Cluster (k)
    const statX2 = 50 + statWidth + statGap;
    drawBox(statX2, statY, statWidth, statHeight, '#F9FAFB');
    doc.fontSize(10)
       .fillColor('#6B7280')
       .font('Helvetica')
       .text('Jumlah Cluster (k)', statX2, statY + 10, { width: statWidth, align: 'center' });
    doc.fontSize(28)
       .fillColor('#111827')
       .font('Helvetica-Bold')
       .text(nClusters.toString(), statX2, statY + 25, { width: statWidth, align: 'center' });
    
    // Box untuk Total Data
    const statX3 = statX2 + statWidth + statGap;
    drawBox(statX3, statY, statWidth, statHeight, '#F9FAFB');
    doc.fontSize(10)
       .fillColor('#6B7280')
       .font('Helvetica')
       .text('Total Data', statX3, statY + 10, { width: statWidth, align: 'center' });
    doc.fontSize(28)
       .fillColor('#111827')
       .font('Helvetica-Bold')
       .text(totalRows.toLocaleString('id-ID'), statX3, statY + 25, { width: statWidth, align: 'center' });
    
    doc.y = statY + statHeight + 30;

    // Ringkasan Cluster dengan tabel
    if (clusterCounts.length > 0) {
      doc.fontSize(18)
         .fillColor('#8B5CF6')
         .font('Helvetica-Bold')
         .text('Ringkasan Distribusi Cluster', { underline: false });
      
      doc.moveDown(1);
      
      const tableY = doc.y;
      const tableWidth = doc.page.width - 120;
      const rowHeight = 35;
      const colWidth = tableWidth / 4;
      
      // Header tabel
      drawBox(50, tableY, tableWidth, rowHeight, '#8B5CF6');
      doc.fontSize(11)
         .fillColor('#FFFFFF')
         .font('Helvetica-Bold')
         .text('Cluster', 50, tableY + 10, { width: colWidth, align: 'center' });
      doc.text('Jumlah Data', 50 + colWidth, tableY + 10, { width: colWidth, align: 'center' });
      doc.text('Persentase', 50 + colWidth * 2, tableY + 10, { width: colWidth, align: 'center' });
      doc.text('Keterangan', 50 + colWidth * 3, tableY + 10, { width: colWidth, align: 'center' });
      
      doc.fillColor('#000000');
      
      // Data rows
      clusterCounts.forEach((clusterCount, index) => {
        const rowY = tableY + rowHeight + (index * rowHeight);
        const bgColor = index % 2 === 0 ? '#FFFFFF' : '#F9FAFB';
        
        drawBox(50, rowY, tableWidth, rowHeight, bgColor);
        
        // Cluster number - pastikan cluster 0 ditampilkan dengan benar
        const clusterNum = clusterCount.cluster !== undefined && clusterCount.cluster !== null ? clusterCount.cluster : index;
        doc.fontSize(11)
           .fillColor('#111827')
           .font('Helvetica-Bold')
           .text(`Cluster ${clusterNum}`, 
                 50, rowY + 10, { width: colWidth, align: 'center' });
        
        // Count
        doc.fontSize(11)
           .fillColor('#111827')
           .font('Helvetica')
           .text(clusterCount.count ? clusterCount.count.toLocaleString('id-ID') : '0', 
                 50 + colWidth, rowY + 10, { width: colWidth, align: 'center' });
        
        // Percentage
        doc.fontSize(11)
           .fillColor('#8B5CF6')
           .font('Helvetica-Bold')
           .text(`${clusterCount.percentage ? clusterCount.percentage.toFixed(2) : '0.00'}%`, 
                 50 + colWidth * 2, rowY + 10, { width: colWidth, align: 'center' });
        
        // Keterangan
        const percentage = clusterCount.percentage || 0;
        let keterangan = '';
        if (percentage >= 30) {
          keterangan = 'Dominan';
        } else if (percentage >= 15) {
          keterangan = 'Sedang';
        } else {
          keterangan = 'Minor';
        }
        
        doc.fontSize(10)
           .fillColor('#6B7280')
           .font('Helvetica')
           .text(keterangan, 50 + colWidth * 3, rowY + 10, { width: colWidth, align: 'center' });
      });
      
      doc.y = tableY + rowHeight + (clusterCounts.length * rowHeight) + 20;
    }

    // Informasi Clustering dengan box
    if (clusteringSummary) {
      doc.moveDown(1);
      doc.fontSize(18)
         .fillColor('#8B5CF6')
         .font('Helvetica-Bold')
         .text('Informasi Clustering', { underline: false });
      
      doc.moveDown(1);
      
      const infoBoxY = doc.y;
      const infoBoxHeight = 100;
      const infoBoxWidth = doc.page.width - 120;
      
      drawBox(50, infoBoxY, infoBoxWidth, infoBoxHeight, '#F9FAFB');
      
      const infoColWidth = infoBoxWidth / 2;
      const infoRowHeight = 30;
      
      // Row 1
      doc.fontSize(10)
         .fillColor('#6B7280')
         .font('Helvetica')
         .text('Jumlah Cluster:', 60, infoBoxY + 15);
      doc.fontSize(12)
         .fillColor('#111827')
         .font('Helvetica-Bold')
         .text(nClusters.toString(), 200, infoBoxY + 15);
      
      doc.fontSize(10)
         .fillColor('#6B7280')
         .font('Helvetica')
         .text('Total Cluster:', 60 + infoColWidth, infoBoxY + 15);
      doc.fontSize(12)
         .fillColor('#111827')
         .font('Helvetica-Bold')
         .text(totalClusters.toString(), 200 + infoColWidth, infoBoxY + 15);
      
      // Row 2
      if (clusteringSummary.inertia !== null && clusteringSummary.inertia !== undefined) {
        doc.fontSize(10)
           .fillColor('#6B7280')
           .font('Helvetica')
           .text('Inertia:', 60, infoBoxY + 45);
        doc.fontSize(12)
           .fillColor('#111827')
           .font('Helvetica-Bold')
           .text(typeof clusteringSummary.inertia === 'number' ? clusteringSummary.inertia.toFixed(2) : clusteringSummary.inertia.toString(), 
                 200, infoBoxY + 45);
      }
      
      doc.fontSize(10)
         .fillColor('#6B7280')
         .font('Helvetica')
         .text('Total Sampel:', 60 + infoColWidth, infoBoxY + 45);
      doc.fontSize(12)
         .fillColor('#111827')
         .font('Helvetica-Bold')
         .text(clusteringSummary.totalSamples ? clusteringSummary.totalSamples.toLocaleString('id-ID') : totalRows.toLocaleString('id-ID'), 
               200 + infoColWidth, infoBoxY + 45);
      
      doc.y = infoBoxY + infoBoxHeight + 20;
    }

    // Footer
    doc.moveDown(2);
    doc.fontSize(9)
       .fillColor('#9CA3AF')
       .font('Helvetica')

    // Finalize PDF
    doc.end();

    // Wait for PDF to be generated
    await new Promise((resolve, reject) => {
      doc.on('end', () => {
        const pdfBuffer = Buffer.concat(chunks);
        console.log(`[Laporan] PDF generated successfully using PDFKit, size: ${pdfBuffer.length} bytes`);
        
        // Send PDF as response
        const dateStr = new Date().toISOString().split('T')[0];
        const filename = `Laporan_Clustering_${dateStr}.pdf`;
        
        res.setHeader('Content-Type', 'application/pdf');
        res.setHeader('Content-Disposition', `attachment; filename="${filename}"`);
        res.setHeader('Content-Length', pdfBuffer.length);
        res.setHeader('Cache-Control', 'no-cache');
        
        res.send(pdfBuffer);
        resolve();
      });
      
      doc.on('error', (error) => {
        console.error('[Laporan] PDFKit error:', error);
        reject(error);
      });
    });

  } catch (error) {
    console.error('[Laporan] Error generating PDF:', error);
    console.error('[Laporan] Error stack:', error.stack);
    
    // Jika response belum dikirim, kirim error
    if (!res.headersSent) {
      res.status(500).json({
        success: false,
        error: `Gagal generate PDF: ${error.message}`,
        details: process.env.NODE_ENV === 'development' ? error.stack : undefined,
      });
    } else {
      // Jika response sudah dikirim sebagian, log saja
      console.error('[Laporan] Response sudah dikirim, tidak bisa mengirim error response');
    }
  }
}

module.exports = {
  renderLaporan,
  generatePDF,
};

