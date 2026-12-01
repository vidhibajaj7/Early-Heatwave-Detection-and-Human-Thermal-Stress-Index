// Map Initialization centered on Ahmedabad (Zoom 12)
const map = L.map('map').setView([23.0225, 72.5714], 12);

// Base Maps (Esri Dark Gray with maxNativeZoom: 16 prevents grey error tiles on deep zoom)
const darkBasemap = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}', {
  maxNativeZoom: 16,
  maxZoom: 18,
  attribution: 'Tiles © Esri'
}).addTo(map);

const topoBasemap = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}', {
  maxNativeZoom: 16,
  maxZoom: 18,
  attribution: 'Tiles © Esri'
});

const satelliteBasemap = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
  maxNativeZoom: 16,
  maxZoom: 18,
  attribution: 'Tiles © Esri'
});

L.control.layers({
  "Dark Command View": darkBasemap,
  "Geological Topo": topoBasemap,
  "Satellite Imagery": satelliteBasemap
}).addTo(map);

// Risk Tiers & Temps
const riskColors = { 'Low': '#facc15', 'Moderate': '#f97316', 'High': '#ef4444', 'Extreme': '#991b1b' };
const liveTemps = { 'Low': '28.4°C', 'Moderate': '31.2°C', 'High': '34.6°C', 'Extreme': '37.8°C' };

// FALLBACK WARD CENTERS (Rendered as Circles if GeoJSON files/backend are offline)
const fallbackWardCenters = [
  { ward_name: "Navrangpura Ward", ward_number: 12, lat: 23.0400, lng: 72.5550, radius: 1600, risk_category: "High", wbgt_temp: "35.2°C" },
  { ward_name: "Kalupur / Central Ward", ward_number: 5, lat: 23.0275, lng: 72.5950, radius: 1500, risk_category: "Extreme", wbgt_temp: "37.8°C" },
  { ward_name: "Maninagar Ward", ward_number: 24, lat: 22.9950, lng: 72.6050, radius: 1700, risk_category: "Moderate", wbgt_temp: "32.1°C" },
  { ward_name: "Sabarmati Ward", ward_number: 8, lat: 23.0775, lng: 72.5775, radius: 1800, risk_category: "High", wbgt_temp: "36.4°C" },
  { ward_name: "Paldi & Vasna Ward", ward_number: 18, lat: 23.0050, lng: 72.5575, radius: 1700, risk_category: "Low", wbgt_temp: "28.9°C" }
];

// IoT Stations
const iotSensorsData = [
  { id: "SENS-01", name: "Navrangpura Station", lat: 23.0365, lng: 72.5611, temp: "35.2°C", humidity: "48%" },
  { id: "SENS-02", name: "Kalupur Station", lat: 23.0250, lng: 72.5980, temp: "37.8°C", humidity: "42%" },
  { id: "SENS-03", name: "Maninagar Station", lat: 22.9980, lng: 72.6020, temp: "33.1°C", humidity: "55%" },
  { id: "SENS-04", name: "Sabarmati Station", lat: 23.0800, lng: 72.5800, temp: "36.4°C", humidity: "45%" }
];

// Hospitals Dataset
const hospitalsData = [
  { id: "HOSP-01", name: "Civil Hospital Ahmedabad", lat: 23.0532, lng: 72.5908, beds: "45 ICU Beds Free", phone: "079-22683721", heatWard: "24/7 Dedicated Heat Ward" },
  { id: "HOSP-02", name: "SVP Institute of Medical Sciences", lat: 23.0205, lng: 72.5710, beds: "18 ICU Beds Free", phone: "079-26577621", heatWard: "Emergency Trauma Active" },
  { id: "HOSP-03", name: "LG General Hospital", lat: 22.9972, lng: 72.6025, beds: "12 ICU Beds Free", phone: "079-25461161", heatWard: "ORS & Heat Rehydration Unit" },
  { id: "HOSP-04", name: "Shardaben General Hospital", lat: 23.0305, lng: 72.6180, beds: "30 Emergency Beds", phone: "079-22921411", heatWard: "Heat Illness Triage On" }
];

// Shelters
const sheltersCoords = [
  { name: "Sardar Patel Community Hall", lat: 23.0380, lng: 72.5580 },
  { name: "Maninagar Health Center", lat: 22.9950, lng: 72.6050 },
  { name: "Kankaria Lake Shade Pavilion", lat: 23.0060, lng: 72.6010 }
];

let geojsonLayer = null;
let fallbackCirclesGroup = L.layerGroup().addTo(map);
let selectedLayer = null;
let selectedWardData = null;
let currentMode = 'live';
let iotSensorLayerGroup = L.layerGroup().addTo(map);
let hospitalLayerGroup = L.layerGroup().addTo(map);
let routePolyline = null;
let showSensors = true;
let trendChartInstance = null;
let vulnerabilityChartInstance = null;

// Multi-Language Dictionary
const i18n = {
  en: {
    nav_gis: "GIS Command Center", nav_analytics: "Heat Trends & AI", nav_shelters: "Cooling Shelters", nav_citizen: "Citizen Incident Desk",
    system_live: "System Live: Telemetry Active", metric_wbgt: "Citywide Mean WBGT", metric_risk: "High/Extreme Wards",
    metric_shelters: "Cooling Shelters Active", label_language: "Language / Mode", gis_title: "Spatial Heat & IoT Sensor Monitoring",
    gis_subtitle: "Click wards, IoT stations, or hospitals to view micro-climates and generate emergency routes.",
    prompt_select: "Select a ward polygon on the map", prompt_sub: "Targeted heatwave dispatch controls and nearest shelter/hospital routing will unlock upon selecting an administrative zone."
  },
  hi: {
    nav_gis: "जीआईएस कमान केंद्र", nav_analytics: "गर्मी का रुझान और एआई", nav_shelters: "शीतलन आश्रय स्थल", nav_citizen: "नागरिक शिकायत डेस्क",
    system_live: "सिस्टम लाइव: टेलीमेट्री सक्रिय", metric_wbgt: "शहरव्यापी औसत डब्ल्यूबीजीटी", metric_risk: "उच्च/अत्यधिक जोखिम वाले वार्ड",
    metric_shelters: "सक्रिय शीतलन केंद्र", label_language: "भाषा / मोड", gis_title: "स्थानिक ताप और आईओटी सेंसर निगरानी",
    gis_subtitle: "सूक्ष्म जलवायु का निरीक्षण करने और मार्ग बनाने के लिए वार्डों या अस्पतालों पर क्लिक करें।",
    prompt_select: "मानचित्र पर किसी वार्ड को चुनें", prompt_sub: "प्रशासनिक क्षेत्र चुनने पर आपातकालीन अलर्ट और निकटतम आश्रय मार्ग अनलॉक होंगे।"
  },
  gu: {
    nav_gis: "GIS કમાન્ડ સેન્ટર", nav_analytics: "ગરમીના ટ્રેન્ડ્સ અને AI", nav_shelters: "કૂલિંગ શેલ્ટર્સ", nav_citizen: "નાગરિક ફરિયાદ ડેસ્ક",
    system_live: "સિસ્ટમ લાઈવ: ટેલિમેટ્રી સક્રિય", metric_wbgt: "શહેરનું સરેરાશ WBGT", metric_risk: "ઉચ્ચ/અતિશય જોખમ ધરાવતા વોર્ડ",
    metric_shelters: "સક્રિય કૂલિંગ કેન્દ્રો", label_language: "ભાષા / મોડ", gis_title: "સ્થાનિક ગરમી અને IoT સેન્સર મોનિટરિંગ",
    gis_subtitle: "માઇક્રો-ક્લાઇમેટ જોવા અને રૂટ બનાવવા માટે વોર્ડ અથવા હોસ્પિટલ પર ક્લિક કરો.",
    prompt_select: "નકશા પર કોઈપણ વોર્ડ પસંદ કરો", prompt_sub: "વોર્ડ પસંદ કરવાથી ઈમરજન્સી એલર્ટ અને નજીકના શેલ્ટરનો રૂટ લોક ખોલશે."
  }
};

function changeLanguage(lang) {
  const dict = i18n[lang] || i18n.en;
  document.querySelectorAll('[data-i18n]').forEach(el => {
    const key = el.getAttribute('data-i18n');
    if (dict[key]) el.textContent = dict[key];
  });
}

function switchTab(tabName) {
  document.querySelectorAll('.nav-btn').forEach(btn => btn.classList.remove('active'));
  document.querySelectorAll('.tab-panel').forEach(panel => panel.classList.remove('active'));
  event.currentTarget.classList.add('active');
  document.getElementById(`tab-${tabName}`).classList.add('active');
  if (tabName === 'dashboard') {
    setTimeout(() => map.invalidateSize(), 200);
  } else if (tabName === 'analytics') {
    setTimeout(() => initCharts(), 200);
  }
}

function switchMode(mode) {
  currentMode = mode;
  document.getElementById('btn-live').classList.toggle('active', mode === 'live');
  document.getElementById('btn-demo').classList.toggle('active', mode === 'demo');
  resetSelection();
  loadWardData();
}

function resetSelectedLayerStyle() {
  if (!selectedLayer) return;
  if (geojsonLayer && geojsonLayer.hasLayer(selectedLayer)) {
    geojsonLayer.resetStyle(selectedLayer);
  } else if (fallbackCirclesGroup && fallbackCirclesGroup.hasLayer(selectedLayer)) {
    selectedLayer.setStyle({ weight: 2, color: selectedLayer.options.fillColor, fillOpacity: 0.35 });
  }
  selectedLayer = null;
}

function resetSelection() {
  resetSelectedLayerStyle();
  if (routePolyline) {
    map.removeLayer(routePolyline);
    routePolyline = null;
  }
  selectedWardData = null;
  document.getElementById('ward-info-content').innerHTML = `
    <h3><i class="fa-solid fa-hand-pointer"></i> Select a ward polygon on the map</h3>
    <p>Targeted heatwave dispatch controls and nearest shelter/hospital routing will unlock upon selecting an administrative zone.</p>
  `;
  document.getElementById('alert-action-area').classList.add('hidden');
  document.getElementById('send-alert-btn').disabled = true;
}

function getWardRisk(feature, index) {
  const props = feature?.properties || {};
  let rawRisk = currentMode === 'demo' 
    ? (props.demo_risk || (index % 5 === 0 ? 'High' : 'Extreme'))
    : (props.risk_category || props.risk || props.Risk || '');
  rawRisk = String(rawRisk).trim().toLowerCase();
  if (rawRisk === 'low') return 'Low';
  if (rawRisk === 'moderate' || rawRisk === 'medium') return 'Moderate';
  if (rawRisk === 'high') return 'High';
  if (rawRisk === 'extreme') return 'Extreme';
  const cycle = ['Low', 'Moderate', 'High', 'Extreme'];
  return cycle[index % cycle.length];
}

// Helper to get starting coordinates (selected ward center or Ahmedabad center)
function getOriginCoordinates() {
  if (selectedLayer) {
    const center = selectedLayer.getBounds ? selectedLayer.getBounds().getCenter() : selectedLayer.getLatLng();
    return { lat: center.lat, lng: center.lng };
  }
  return { lat: 23.0225, lng: 72.5714 };
}

// Open real Google Maps directions in a new tab (100% reliable demo backup)
function openGoogleMapsRoute(destLat, destLng) {
  const origin = getOriginCoordinates();
  const url = `https://www.google.com/maps/dir/?api=1&origin=${origin.lat},${origin.lng}&destination=${destLat},${destLng}&travelmode=driving`;
  window.open(url, '_blank');
}

// Real Road Routing via OSRM API
async function plotRoadRoute(destLat, destLng, destinationName, lineColor = '#ef4444') {
  const origin = getOriginCoordinates();
  const url = `https://router.project-osrm.org/route/v1/driving/${origin.lng},${origin.lat};${destLng},${destLat}?overview=full&geometries=geojson`;

  try {
    const res = await fetch(url);
    const data = await res.json();

    if (data.code === 'Ok' && data.routes && data.routes.length > 0) {
      const route = data.routes[0];
      const coords = route.geometry.coordinates.map(([lng, lat]) => [lat, lng]); // Flip [lng, lat] to [lat, lng] for Leaflet
      const distanceKm = (route.distance / 1000).toFixed(2);
      const durationMin = Math.ceil(route.duration / 60);

      if (routePolyline) map.removeLayer(routePolyline);
      routePolyline = L.polyline(coords, { color: lineColor, weight: 5, opacity: 0.9 }).addTo(map);
      map.fitBounds(routePolyline.getBounds(), { padding: [40, 40], maxZoom: 15 });

      alert(`✓ Road route plotted to ${destinationName}\nDistance: ${distanceKm} km (~${durationMin} mins drive)`);
      return;
    }
    throw new Error('No road route returned');
  } catch (err) {
    console.warn('OSRM road routing unavailable, using direct fallback line:', err);
    if (routePolyline) map.removeLayer(routePolyline);
    routePolyline = L.polyline([[origin.lat, origin.lng], [destLat, destLng]], {
      color: lineColor, weight: 4, dashArray: '8, 8'
    }).addTo(map);
    map.fitBounds(routePolyline.getBounds(), { padding: [40, 40], maxZoom: 15 });
    alert(`✓ Direct route plotted to ${destinationName}`);
  }
}

// HOSPITALS LAYER & DRAWER
function populateHospitals() {
  hospitalLayerGroup.clearLayers();
  const container = document.getElementById('hospital-list');
  container.innerHTML = '';
  hospitalsData.forEach(hosp => {
    const card = document.createElement('div');
    card.className = 'hospital-card-item';
    card.innerHTML = `
      <h4><i class="fa-solid fa-hospital"></i> ${hosp.name}</h4>
      <p><i class="fa-solid fa-phone"></i> ${hosp.phone}</p>
      <span class="badge">${hosp.beds}</span>
      <p style="font-size:10px; color:#38bdf8;">${hosp.heatWard}</p>
      <div style="display:flex; gap:6px; margin-top:6px;">
        <button class="route-hosp-btn" style="flex:1;" onclick="routeToSpecificHospital(${hosp.lat}, ${hosp.lng}, '${hosp.name}')">
          <i class="fa-solid fa-diamond-turn-right"></i> Route Here
        </button>
        <button class="route-hosp-btn" style="background:#0f172a; border:1px solid #38bdf8; color:#38bdf8;" onclick="openGoogleMapsRoute(${hosp.lat}, ${hosp.lng})" title="Open in Google Maps">
          <i class="fa-solid fa-up-right-from-square"></i> Maps
        </button>
      </div>
    `;
    container.appendChild(card);

    const marker = L.circleMarker([hosp.lat, hosp.lng], {
      radius: 10,
      fillColor: '#2563eb',
      color: '#ffffff',
      weight: 2,
      fillOpacity: 1
    });
    marker.bindTooltip(`<b>[Hospital] ${hosp.name}</b><br>${hosp.beds}<br>Tel: ${hosp.phone}`);
    marker.on('click', () => routeToSpecificHospital(hosp.lat, hosp.lng, hosp.name));
    hospitalLayerGroup.addLayer(marker);
  });
}

function toggleHospitalDrawer() {
  const drawer = document.getElementById('hospital-drawer');
  drawer.classList.toggle('hidden');
}

function routeToSpecificHospital(hLat, hLng, hospName) {
  plotRoadRoute(hLat, hLng, hospName, '#ef4444');
}

function findNearestHospitalRoute() {
  if (!selectedLayer) return;
  const origin = getOriginCoordinates();
  let nearest = hospitalsData[0];
  let minDistance = Infinity;
  hospitalsData.forEach(hosp => {
    const dist = map.distance([origin.lat, origin.lng], [hosp.lat, hosp.lng]);
    if (dist < minDistance) {
      minDistance = dist;
      nearest = hosp;
    }
  });
  routeToSpecificHospital(nearest.lat, nearest.lng, nearest.name);
}

function findNearestShelterRoute() {
  if (!selectedLayer) return;
  const origin = getOriginCoordinates();
  let nearest = sheltersCoords[0];
  let minDistance = Infinity;
  sheltersCoords.forEach(shelter => {
    const dist = map.distance([origin.lat, origin.lng], [shelter.lat, shelter.lng]);
    if (dist < minDistance) {
      minDistance = dist;
      nearest = shelter;
    }
  });
  plotRoadRoute(nearest.lat, nearest.lng, nearest.name, '#38bdf8');
}

function renderIoTSensors() {
  iotSensorLayerGroup.clearLayers();
  if (!showSensors) return;
  iotSensorsData.forEach(sensor => {
    const marker = L.circleMarker([sensor.lat, sensor.lng], {
      radius: 8, fillColor: '#0284c7', color: '#ffffff', weight: 2, opacity: 1, fillOpacity: 0.9
    });
    marker.bindTooltip(`<b>[IoT Node] ${sensor.name}</b><br>Temp: ${sensor.temp}<br>Humidity: ${sensor.humidity}`);
    iotSensorLayerGroup.addLayer(marker);
  });
}

function toggleIoTSensors() {
  showSensors = !showSensors;
  document.getElementById('sensor-btn-text').textContent = showSensors ? 'Hide IoT Stations' : 'Show IoT Stations';
  renderIoTSensors();
}

// Render circular zones if real GeoJSON is unavailable (Replaces boxes)
function renderCircleFallback() {
  fallbackCirclesGroup.clearLayers();
  const bounds = L.latLngBounds();

  fallbackWardCenters.forEach((ward, idx) => {
    const riskLevel = currentMode === 'demo' 
      ? (idx % 5 === 0 ? 'High' : 'Extreme') 
      : ward.risk_category;
    const tempVal = liveTemps[riskLevel] || ward.wbgt_temp;
    const fillCol = riskColors[riskLevel];

    const circle = L.circle([ward.lat, ward.lng], {
      radius: ward.radius,
      color: fillCol,
      fillColor: fillCol,
      weight: 2,
      fillOpacity: 0.35
    });

    circle.bindTooltip(`<b>${ward.ward_name}</b><br>Risk: ${riskLevel} (${tempVal})`);
    circle.on('mouseover', () => { if (circle !== selectedLayer) circle.setStyle({ fillOpacity: 0.65, weight: 3 }); });
    circle.on('mouseout', () => { if (circle !== selectedLayer) circle.setStyle({ fillOpacity: 0.35, weight: 2 }); });
    circle.on('click', (e) => {
      L.DomEvent.stopPropagation(e);
      resetSelectedLayerStyle();
      selectedLayer = circle;
      selectedLayer.setStyle({ weight: 4, color: '#38bdf8', fillOpacity: 0.7 });
      selectedLayer.bringToFront();
      selectedWardData = { name: ward.ward_name, number: ward.ward_number, risk: riskLevel, temp: tempVal };
      displayWardForecast(selectedWardData);
    });

    fallbackCirclesGroup.addLayer(circle);
    bounds.extend(circle.getBounds());
  });

  if (bounds.isValid()) {
    map.fitBounds(bounds, { maxZoom: 13 });
  }
}

async function loadWardData() {
  let geojsonData = null;

  // 1. Try fetching from FastAPI backend
  try {
    const res = await fetch(`http://localhost:8000/api/ward-data?mode=${currentMode}`);
    if (res.ok) {
      geojsonData = await res.json();
    }
  } catch (err) {
    console.warn('Backend ward fetch failed, attempting local GeoJSON file...');
  }

  // 2. Try fetching local real ward boundaries GeoJSON file (Requires Live Server)
  if (!geojsonData || !geojsonData.features || geojsonData.features.length === 0) {
    try {
      const localRes = await fetch('../data/ahmedabad_wards.geojson');
      if (localRes.ok) {
        geojsonData = await localRes.json();
      }
    } catch (localErr) {
      console.warn('Local ahmedabad_wards.geojson not found or blocked without Live Server. Using L.circle fallback.');
    }
  }

  // Clear existing layers
  if (geojsonLayer) {
    map.removeLayer(geojsonLayer);
    geojsonLayer = null;
  }
  fallbackCirclesGroup.clearLayers();

  // 3. If neither backend nor local GeoJSON loaded, render L.circle zones instead of boxes
  if (!geojsonData || !geojsonData.features || geojsonData.features.length === 0) {
    renderCircleFallback();
    return;
  }

  // 4. Render real GeoJSON ward polygons
  geojsonLayer = L.geoJSON(geojsonData, {
    style: (feature) => {
      const idx = geojsonData.features.indexOf(feature);
      const risk = getWardRisk(feature, idx >= 0 ? idx : 0);
      return { fillColor: riskColors[risk], weight: 1.5, opacity: 0.9, color: '#0f172a', fillOpacity: 0.65 };
    },
    onEachFeature: (feature, layer) => {
      const idx = geojsonData.features.indexOf(feature);
      const props = feature?.properties || {};
      const wardName = props.sourcewardname || props.ward_name || props.Name || props.NAME || `Ward ${idx + 1}`;
      const wardNo = props.sourcewardcode || props.ward_number || (idx + 1);
      const riskLevel = getWardRisk(feature, idx >= 0 ? idx : 0);
      const tempVal = props.wbgt_temp || liveTemps[riskLevel];
      layer.bindTooltip(`<b>${wardName}</b><br>Risk: ${riskLevel} (${tempVal})`);
      layer.on('mouseover', () => { if (layer !== selectedLayer) layer.setStyle({ fillOpacity: 0.85, weight: 3 }); });
      layer.on('mouseout', () => { if (layer !== selectedLayer) layer.setStyle({ fillOpacity: 0.65, weight: 1.5 }); });
      layer.on('click', (e) => {
        L.DomEvent.stopPropagation(e);
        resetSelectedLayerStyle();
        selectedLayer = layer;
        selectedLayer.setStyle({ weight: 4, color: '#38bdf8', fillOpacity: 0.85 });
        selectedLayer.bringToFront();
        selectedWardData = { name: wardName, number: wardNo, risk: riskLevel, temp: tempVal };
        displayWardForecast(selectedWardData);
      });
    }
  }).addTo(map);

  if (geojsonLayer.getBounds().isValid()) {
    map.fitBounds(geojsonLayer.getBounds(), { maxZoom: 13 });
  }
}

function displayWardForecast(ward) {
  document.getElementById('ward-info-content').innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center;">
      <h3>Ward: <strong>${ward.name}</strong> (No. ${ward.number})</h3>
      <span class="legend-item ${ward.risk.toLowerCase()}">${ward.risk} Risk (${ward.temp})</span>
    </div>
  `;
  document.getElementById('alert-action-area').classList.remove('hidden');
  document.getElementById('alert-msg').value = `[HEATWAVE WARNING] Emergency advisory for ${ward.name}: Current heat risk is ${ward.risk} (${ward.temp}). Hydrate and seek cooling shelters.`;
  document.getElementById('send-alert-btn').disabled = false;
}

async function sendAlert() {
  if (!selectedWardData) return;
  const msg = document.getElementById('alert-msg').value;
  try {
    const res = await fetch('http://localhost:8000/api/trigger-alert', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        ward_name: selectedWardData.name,
        risk_level: selectedWardData.risk,
        mode: currentMode,
        message: msg,
        dispatch_channels: ["SMS", "WebPush", "WhatsApp"]
      })
    });
    const data = await res.json();
    if (data.success) alert(`✓ Emergency Advisory Dispatched via SMS & Web Push for ${selectedWardData.name}!`);
  } catch (err) {
    alert('Failed to connect to backend server.');
  }
}

function submitReport(e) {
  e.preventDefault();
  const type = document.getElementById('report-type').value;
  const loc = document.getElementById('report-location').value;
  const desc = document.getElementById('report-desc').value;
  const container = document.getElementById('feed-container');
  const newItem = document.createElement('div');
  newItem.className = 'feed-item urgent';
  newItem.innerHTML = `<span class="time">Just now</span><strong>${type}</strong> - ${loc}<p>${desc}</p>`;
  container.prepend(newItem);
  e.target.reset();
  alert('Field incident report logged successfully!');
}

// CHATBOT WIDGET LOGIC
function toggleChat() {
  const win = document.getElementById('chat-window');
  win.classList.toggle('hidden');
}

function handleChatKeyPress(e) {
  if (e.key === 'Enter') sendChatMessage();
}

function sendChatMessage() {
  const input = document.getElementById('chat-input');
  const query = input.value.trim();
  if (!query) return;
  const msgContainer = document.getElementById('chat-messages');
  const userBubble = document.createElement('div');
  userBubble.className = 'chat-bubble user';
  userBubble.textContent = query;
  msgContainer.appendChild(userBubble);
  input.value = '';
  msgContainer.scrollTop = msgContainer.scrollHeight;
  
  setTimeout(() => {
    const botBubble = document.createElement('div');
    botBubble.className = 'chat-bubble bot';
    botBubble.innerHTML = generateBotResponse(query);
    msgContainer.appendChild(botBubble);
    msgContainer.scrollTop = msgContainer.scrollHeight;
  }, 400);
}

// REASONABLE, LOGICAL & HELPFUL STEP-BY-STEP CHATBOT RESPONSE ENGINE
function generateBotResponse(q) {
  const query = q.toLowerCase().trim();

  if (query.includes('hi') || query.includes('hello') || query.includes('hey') || query.includes('start')) {
    return "<strong>Hello! I am your HeatResilience Decision Support Assistant.</strong><br>" +
           "I can guide you step-by-step through heat emergencies, system features, and routing.<br><br>" +
           "<strong>You can ask me:</strong><br>" +
           "• <em>'What should I do for heat stroke?'</em><br>" +
           "• <em>'How do I route to the nearest hospital?'</em><br>" +
           "• <em>'Show me emergency hotline numbers'</em><br>" +
           "• <em>'Explain WBGT and AI models'</em>";
  }

  if (query.includes('symptom') || query.includes('stroke') || query.includes('exhaustion') || query.includes('faint') || query.includes('first aid') || query.includes('cramp') || query.includes('sick')) {
    return "<strong>🚨 Heat Stroke & Exhaustion First Aid Guide:</strong><br><br>" +
           "<strong>Step 1: Immediate Removal</strong><br>" +
           "• Move the patient out of sunlight into a cool, shaded, or air-conditioned shelter.<br><br>" +
           "<strong>Step 2: Rapid Cooling</strong><br>" +
           "• Loosen tight clothing and apply cool wet sponges/cloths to the neck, armpits, and groin.<br><br>" +
           "<strong>Step 3: Rehydration</strong><br>" +
           "• If conscious, offer small sips of cool ORS water or electrolyte drinks. Avoid plain water in excess if sweating profusely.<br><br>" +
           "<strong>Step 4: Emergency Dispatch</strong><br>" +
           "• Call <strong>108</strong> immediately if the person is confused, vomiting, or loses consciousness.";
  }

  if (query.includes('hotline') || query.includes('phone') || query.includes('number') || query.includes('contact') || query.includes('call') || query.includes('helpline')) {
    return "<strong>📞 Emergency Helplines & Direct Contacts:</strong><br><br>" +
           "• <strong>Medical Ambulance:</strong> 108<br>" +
           "• <strong>Disaster Control Room:</strong> 1070<br>" +
           "• <strong>State Heat Helpline:</strong> 1077<br>" +
           "• <strong>Municipal Control Desk:</strong> 155303<br>" +
           "• <strong>Red Cross Relief Unit:</strong> 1800-11-2828";
  }

  if (query.includes('hospital') || query.includes('doctor') || query.includes('bed') || query.includes('icu') || query.includes('trauma')) {
    return "<strong>🏥 How to Find & Route to Emergency Hospitals:</strong><br><br>" +
           "<strong>Step 1: Open Hospital Taskbar</strong><br>" +
           "• Click the blue <strong>'Hospital Finder Taskbar'</strong> button at the top right of the GIS map.<br><br>" +
           "<strong>Step 2: View Bed Availability</strong><br>" +
           "• Check live ICU bed availability for Civil Hospital, SVP Institute, LG Hospital, and Shardaben Hospital.<br><br>" +
           "<strong>Step 3: Plot Emergency Route</strong><br>" +
           "• Click <strong>'Route Here'</strong> on any hospital card, or select a ward polygon and click <strong>'Route to Nearest Hospital'</strong>.";
  }

  if (query.includes('shelter') || query.includes('water') || query.includes('cool') || query.includes('shade') || query.includes('atm') || query.includes('kiosk')) {
    return "<strong>⛲ How to Locate Cooling Shelters & Water Points:</strong><br><br>" +
           "<strong>Step 1: Select Your Location Zone</strong><br>" +
           "• Click on your ward polygon on the GIS Command Center map.<br><br>" +
           "<strong>Step 2: Generate Safe Path</strong><br>" +
           "• Click <strong>'Route to Nearest Cooling Shelter'</strong> in the bottom action bar.<br><br>" +
           "<strong>Step 3: Shelter Directory</strong><br>" +
           "• Go to the <strong>'Cooling Shelters'</strong> tab on the left sidebar to view hall capacities, AC status, and ORS availability.";
  }

  if (query.includes('wbgt') || query.includes('temp') || query.includes('heat') || query.includes('forecast') || query.includes('ai') || query.includes('model') || query.includes('predict')) {
    return "<strong>🌡️ WBGT Index & XGBoost AI Model:</strong><br><br>" +
           "• <strong>What is WBGT?</strong><br>" +
           "  Wet Bulb Globe Temperature calculates heat stress using air temp, humidity, wind speed, and solar radiation.<br><br>" +
           "• <strong>48-Hour AI Predictions:</strong><br>" +
           "  Our machine learning model analyzes IoT sensor telemetry to predict 48-hour WBGT spikes.<br><br>" +
           "• <strong>Accessing Analytics:</strong><br>" +
           "  Click the <strong>'Heat Trends & AI'</strong> tab on the sidebar to view 7-day trends and ward vulnerability charts.";
  }

  if (query.includes('concept') || query.includes('what is this') || query.includes('about') || query.includes('sih') || query.includes('dss') || query.includes('project')) {
    return "<strong>💡 HeatAlert DSS Concept (SIH Problem Statement 83):</strong><br><br>" +
           "This Emergency Decision Support System integrates four key layers:<br>" +
           "1. <strong>Spatial GIS:</strong> Ward-level thermal vulnerability mapping.<br>" +
           "2. <strong>IoT Telemetry:</strong> Real-time urban micro-climate monitoring.<br>" +
           "3. <strong>Predictive AI:</strong> Machine learning forecasts for heatwave warnings.<br>" +
           "4. <strong>Citizen Desk:</strong> Crowd-sourced incident tracking and automated alert dispatches.";
  }

  if (query.includes('report') || query.includes('complain') || query.includes('incident') || query.includes('issue') || query.includes('pump') || query.includes('desk')) {
    return "<strong>📢 How to Submit a Field Incident Report:</strong><br><br>" +
           "<strong>Step 1: Navigate to Incident Desk</strong><br>" +
           "• Click <strong>'Citizen Incident Desk'</strong> in the sidebar menu.<br><br>" +
           "<strong>Step 2: Enter Field Details</strong><br>" +
           "• Select incident type (e.g., Water ATM Broken, Unshaded Public Zone, or Heat Exhaustion).<br>" +
           "• Type the location name and provide details.<br><br>" +
           "<strong>Step 3: Broadcast</strong><br>" +
           "• Click <strong>'Submit Field Report'</strong> to publish it immediately onto the live public feed.";
  }

  return "<strong>How can I assist you with Heat Emergency Support?</strong><br><br>" +
         "<strong>Try asking:</strong><br>" +
         "• <em>'What are the symptoms of heat exhaustion?'</em><br>" +
         "• <em>'How to route to a hospital?'</em><br>" +
         "• <em>'Show emergency numbers'</em><br>" +
         "• <em>'Explain project concept'</em>";
}

// CHARTS INITIALIZATION
function initCharts() {
  const ctx1 = document.getElementById('trendChart')?.getContext('2d');
  if (ctx1) {
    if (trendChartInstance) trendChartInstance.destroy();
    trendChartInstance = new Chart(ctx1, {
      type: 'line',
      data: {
        labels: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
        datasets: [
          { label: 'WBGT Temp (°C)', data: [31, 33, 35, 37, 36, 34, 32], borderColor: '#ef4444', backgroundColor: 'rgba(239, 68, 68, 0.1)', fill: true, tension: 0.3 },
          { label: 'Humidity (%)', data: [65, 58, 52, 48, 50, 60, 62], borderColor: '#38bdf8', tension: 0.3 }
        ]
      },
      options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { labels: { color: '#f8fafc' } } } }
    });
  }
  const ctx2 = document.getElementById('vulnerabilityChart')?.getContext('2d');
  if (ctx2) {
    if (vulnerabilityChartInstance) vulnerabilityChartInstance.destroy();
    vulnerabilityChartInstance = new Chart(ctx2, {
      type: 'bar',
      data: {
        labels: ['Ward 1', 'Ward 5', 'Ward 12', 'Ward 18', 'Ward 24'],
        datasets: [
          { label: 'Elderly Density (%)', data: [22, 34, 18, 29, 41], backgroundColor: '#f97316' },
          { label: 'Green Canopy Cover (%)', data: [12, 8, 25, 14, 6], backgroundColor: '#22c55e' }
        ]
      },
      options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { labels: { color: '#f8fafc' } } } }
    });
  }
}

// INITIALIZATION CALLS
loadWardData();
renderIoTSensors();
populateHospitals();
initCharts();