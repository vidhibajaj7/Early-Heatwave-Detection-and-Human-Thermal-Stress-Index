const express = require('express');
const cors = require('cors');
const fs = require('fs');
const path = require('path');

const app = express();
app.use(cors());
app.use(express.json());

const liveRiskPool = ['Low', 'Moderate', 'High', 'Extreme'];
const liveTempMap = {
  'Low': '28.4°C',
  'Moderate': '31.2°C',
  'High': '34.6°C',
  'Extreme': '37.8°C'
};

// Fallback Ahmedabad Ward Map Dataset
const fallbackGeoJSON = {
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "properties": { "ward_name": "Navrangpura Ward", "ward_number": 12, "risk_category": "High", "wbgt_temp": "35.2°C" },
      "geometry": { "type": "Polygon", "coordinates": [[[72.5400, 23.0250], [72.5700, 23.0250], [72.5700, 23.0550], [72.5400, 23.0550], [72.5400, 23.0250]]] }
    },
    {
      "type": "Feature",
      "properties": { "ward_name": "Kalupur / Central Ward", "ward_number": 5, "risk_category": "Extreme", "wbgt_temp": "37.8°C" },
      "geometry": { "type": "Polygon", "coordinates": [[[72.5800, 23.0150], [72.6100, 23.0150], [72.6100, 23.0400], [72.5800, 23.0400], [72.5800, 23.0150]]] }
    },
    {
      "type": "Feature",
      "properties": { "ward_name": "Maninagar Ward", "ward_number": 24, "risk_category": "Moderate", "wbgt_temp": "32.1°C" },
      "geometry": { "type": "Polygon", "coordinates": [[[72.5900, 22.9800], [72.6200, 22.9800], [72.6200, 23.0100], [72.5900, 23.0100], [72.5900, 22.9800]]] }
    },
    {
      "type": "Feature",
      "properties": { "ward_name": "Sabarmati Ward", "ward_number": 8, "risk_category": "High", "wbgt_temp": "36.4°C" },
      "geometry": { "type": "Polygon", "coordinates": [[[72.5600, 23.0600], [72.5950, 23.0600], [72.5950, 23.0950], [72.5600, 23.0950], [72.5600, 23.0600]]] }
    },
    {
      "type": "Feature",
      "properties": { "ward_name": "Paldi & Vasna Ward", "ward_number": 18, "risk_category": "Low", "wbgt_temp": "28.9°C" },
      "geometry": { "type": "Polygon", "coordinates": [[[72.5400, 22.9900], [72.5750, 22.9900], [72.5750, 23.0200], [72.5400, 23.0200], [72.5400, 22.9900]]] }
    }
  ]
};

// Emergency Hospitals API
app.get('/api/hospitals', (req, res) => {
  res.json([
    { id: "HOSP-01", name: "Civil Hospital Ahmedabad", lat: 23.0532, lng: 72.5908, beds: "45 ICU Beds Free", phone: "079-22683721", heatWard: "24/7 Dedicated Heat Ward" },
    { id: "HOSP-02", name: "SVP Institute of Medical Sciences", lat: 23.0205, lng: 72.5710, beds: "18 ICU Beds Free", phone: "079-26577621", heatWard: "Emergency Trauma Active" },
    { id: "HOSP-03", name: "LG General Hospital", lat: 22.9972, lng: 72.6025, beds: "12 ICU Beds Free", phone: "079-25461161", heatWard: "ORS & Heat Rehydration Unit" },
    { id: "HOSP-04", name: "Shardaben General Hospital", lat: 23.0305, lng: 72.6180, beds: "30 Emergency Beds", phone: "079-22921411", heatWard: "Heat Illness Triage On" }
  ]);
});

// IoT Sensors API
app.get('/api/sensors', (req, res) => {
  res.json({
    timestamp: new Date().toISOString(),
    sensors: [
      { id: "SENS-01", name: "Navrangpura Station", lat: 23.0365, lng: 72.5611, temp: "35.2°C", humidity: "48%" },
      { id: "SENS-02", name: "Kalupur Station", lat: 23.0250, lng: 72.5980, temp: "37.8°C", humidity: "42%" },
      { id: "SENS-03", name: "Maninagar Station", lat: 22.9980, lng: 72.6020, temp: "33.1°C", humidity: "55%" },
      { id: "SENS-04", name: "Sabarmati Station", lat: 23.0800, lng: 72.5800, temp: "36.4°C", humidity: "45%" }
    ]
  });
});

// Ward Map Data Endpoint
app.get('/api/ward-data', (req, res) => {
  const mode = req.query.mode || 'live';

  const possiblePaths = [
    path.join(__dirname, '../data/ahmedabad_wards.geojson'),
    path.join(__dirname, '../data/ahmedabad.geojson'),
    path.join(__dirname, './ahmedabad_wards.geojson')
  ];

  const filePathFound = possiblePaths.find(p => fs.existsSync(p));

  if (!filePathFound) {
    // Return fallback GeoJSON directly if local file isn't present
    let data = JSON.parse(JSON.stringify(fallbackGeoJSON));
    data.features.forEach((feature, index) => {
      if (mode === 'live') {
        const assignedRisk = liveRiskPool[index % liveRiskPool.length];
        feature.properties.risk_category = assignedRisk;
        feature.properties.wbgt_temp = liveTempMap[assignedRisk];
      } else {
        feature.properties.demo_risk = (index % 5 === 0) ? 'High' : 'Extreme';
        feature.properties.wbgt_temp = '36.9°C';
      }
    });
    return res.json(data);
  }

  fs.readFile(filePathFound, 'utf8', (err, data) => {
    if (err) return res.json(fallbackGeoJSON);

    try {
      const geojsonData = JSON.parse(data);
      geojsonData.features.forEach((feature, index) => {
        if (mode === 'live') {
          const assignedRisk = liveRiskPool[index % liveRiskPool.length];
          feature.properties.risk_category = assignedRisk;
          feature.properties.wbgt_temp = liveTempMap[assignedRisk];
        } else {
          feature.properties.demo_risk = (index % 5 === 0) ? 'High' : 'Extreme';
          feature.properties.wbgt_temp = '36.9°C';
        }
      });
      res.json(geojsonData);
    } catch (parseErr) {
      res.json(fallbackGeoJSON);
    }
  });
});

// Emergency Alert Dispatcher
app.post('/api/trigger-alert', (req, res) => {
  const { ward_name, risk_level, mode, message, dispatch_channels } = req.body;

  console.log('\n========================================');
  console.log('🚨 EMERGENCY HEATWAVE ALERT BROADCAST 🚨');
  console.log(`Target Ward: ${ward_name}`);
  console.log(`Risk Tier  : ${risk_level}`);
  console.log(`Mode       : ${mode}`);
  console.log(`Channels   : ${(dispatch_channels || ['SMS']).join(', ')}`);
  console.log(`Payload    : "${message}"`);
  console.log('========================================\n');

  res.json({ success: true, timestamp: new Date().toISOString() });
});

app.listen(8000, () => {
  console.log('✓ Emergency DSS Backend server active on http://localhost:8000');
});