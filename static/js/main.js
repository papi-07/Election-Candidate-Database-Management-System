// main.js - responsible for map and AJAX calls
document.addEventListener('DOMContentLoaded', function () {
  // Initialize Leaflet map centered roughly on Delhi
  var map = L.map('map').setView([28.61, 77.20], 11);

  // Use OpenStreetMap tiles
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 18
  }).addTo(map);

  // Load GeoJSON (constituencies). Make sure this file exists in static/geo/
  fetch('/static/geo/delhi_constituencies.geojson')
    .then(res => res.json())
    .then(geojson => {
      // add geojson to map
      function onEachFeature(feature, layer) {
        var name = feature.properties.name || 'Unknown';
        var cid = feature.properties.constituency_id || null;
        layer.bindPopup('<strong>' + name + '</strong>');
        layer.on('click', function() {
          if (cid) {
            showConstituency(cid, name);
          } else {
            // fallback: fetch via name (if you used different property)
            console.warn("constituency_id missing in feature properties");
          }
        });
      }
      L.geoJSON(geojson, {
        style: { color: '#2b7de9', weight: 1, fillOpacity: 0.2 },
        onEachFeature: onEachFeature
      }).addTo(map);
    })
    .catch(err => {
      console.warn("GeoJSON missing or invalid. Put a GeoJSON at static/geo/delhi_constituencies.geojson");
    });
});

// showConstituency called from list buttons and map clicks
function showConstituency(constituency_id, name) {
  document.getElementById('constituency-area').innerHTML = '<h4>Loading ' + name + '...</h4>';
  fetch('/api/constituency/' + constituency_id)
    .then(res => res.json())
    .then(data => {
      if (!data || data.length === 0) {
        document.getElementById('constituency-area').innerHTML = '<p>No candidates found.</p>';
        return;
      }
      var html = '<h4>' + name + ' — Candidates</h4><div class="list-group">';
      data.forEach(c => {
        var party = c.party_name || 'Independent';
        html += `<a href="/candidate/${c.candidate_id}" class="list-group-item list-group-item-action d-flex justify-content-between align-items-center">
                   <div><strong>${c.name}</strong><div class="small text-muted">${party} — ${c.education || ''}</div></div>
                   <div><span class="badge bg-secondary">Assets: ₹${c.total_assets}</span> <span class="badge bg-warning text-dark">Cases: ${c.total_cases}</span></div>
                 </a>`;
      });
      html += '</div>';
      document.getElementById('constituency-area').innerHTML = html;
    });
}

