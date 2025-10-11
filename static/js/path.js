document.addEventListener('DOMContentLoaded', () => {
  // Start the page transition sequence
  startPageTransition();
  
  try {
    const map2 = L.map('map').setView([56.1304, -106.3468], 4);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; OpenStreetMap contributors'
    }).addTo(map2);

    const segmentsDiv = document.getElementById('segments');
    segmentsDiv.innerHTML = '<p>Loading route...</p>';

    async function computeRoute() {
      try {
        let payload = {};
        try {
          payload = JSON.parse(sessionStorage.getItem('tripPayload') || '{}');
        } catch (_) { payload = {}; }
        if (!payload.places || payload.places.length < 2) {
          try { payload = JSON.parse(localStorage.getItem('tripPayload') || '{}'); } catch (_) { payload = {}; }
        }
        if (!payload.places || payload.places.length < 2) {
          segmentsDiv.innerHTML = '<p>No trip payload found. Go back and select at least two places.</p>';
          return;
        }
        segmentsDiv.innerHTML = `
          <div class="loading-container">
            <div class="loading-spinner"></div>
            <div class="loading-text">
              <h4>🗺️ Crafting Your Perfect Journey</h4>
              <p>Our AI is optimizing your route for the best experience...</p>
            </div>
          </div>
        `;

        const controller = new AbortController();
        const timeout = setTimeout(() => controller.abort(), 30000); // Increased to 30 seconds
        let res;
        try {
          res = await fetch('/api/route', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'same-origin',
            body: JSON.stringify(payload),
            signal: controller.signal,
          });
        } catch (e) {
          if (e.name === 'AbortError') {
            segmentsDiv.innerHTML = '<p>Route optimization is taking longer than expected. This might happen with many destinations. Please try with fewer places or try again.</p>';
          } else {
            segmentsDiv.innerHTML = '<p>Network error while requesting route. Please check your connection and try again.</p>';
          }
          return;
        } finally {
          clearTimeout(timeout);
        }
        const contentType = res.headers.get('content-type') || '';
        if (!res.ok) {
          if (res.status === 401) {
            segmentsDiv.innerHTML = '<p>Session expired. Please <a href="/login">log in again</a>.</p>';
            return;
          }
          const t = await res.text();
          segmentsDiv.innerHTML = `<p>Routing failed: ${t}</p>`;
          return;
        }
        if (!contentType.includes('application/json')) {
          const t = await res.text();
          segmentsDiv.innerHTML = '<p>Unexpected response (not JSON). You may have been logged out.</p>';
          console.error('Non-JSON response from /api/route', t);
          return;
        }
        const json = await res.json();
        const feature = json.feature;
        const orderedPlaces = json.orderedPlaces || [];
        
        // Add route line
        const geojson = L.geoJSON(feature, {
          style: { color: '#8b5cf6', weight: 6, opacity: 0.8 }
        }).addTo(map2);
        
        // Add markers for each place with names
        orderedPlaces.forEach((place, index) => {
          const customIcon = L.divIcon({
            className: 'custom-marker',
            html: `
              <div class="marker-container">
                <div class="marker-pin" style="background: linear-gradient(135deg, #10b981, #059669);"></div>
                <div class="marker-label" style="background: rgba(16, 185, 129, 0.9);">${place.name}</div>
              </div>
            `,
            iconSize: [200, 40],
            iconAnchor: [100, 40],
            popupAnchor: [0, -40]
          });
          
          L.marker([place.lat, place.lng], { icon: customIcon })
            .addTo(map2)
            .bindPopup(`
              <div class="marker-popup">
                <h4>${place.name}</h4>
                <p>Stop ${index + 1} on your route</p>
              </div>
            `)
            .on('click', function() {
              // Zoom to the clicked marker
              map2.setView([place.lat, place.lng], 12, {
                animate: true,
                duration: 1.0
              });
            });
        });
        
        map2.fitBounds(geojson.getBounds(), { padding: [20, 20] });

        const segs = feature.properties.segmentDistancesKm || [];
        const total = feature.properties.totalDistanceKm ?? 0;
        
        segmentsDiv.innerHTML = '';
        
        // Add route header
        const headerDiv = document.createElement('div');
        headerDiv.className = 'place-row';
        headerDiv.style.fontWeight = '600';
        headerDiv.style.marginBottom = '12px';
        headerDiv.style.borderBottom = '2px solid rgba(255,255,255,0.1)';
        headerDiv.style.paddingBottom = '8px';
        headerDiv.textContent = 'Your Travel Route';
        segmentsDiv.appendChild(headerDiv);
        
        // Show each segment with from-to information
        segs.forEach((km, idx) => {
          const div = document.createElement('div');
          div.className = 'place-row';
          div.style.marginBottom = '8px';
          div.style.padding = '12px';
          div.style.background = 'rgba(255,255,255,0.03)';
          div.style.borderRadius = '8px';
          div.style.border = '1px solid rgba(255,255,255,0.06)';
          
          const fromPlace = orderedPlaces[idx]?.name || `Point ${idx + 1}`;
          const toPlace = orderedPlaces[idx + 1]?.name || `Point ${idx + 2}`;
          
          div.innerHTML = `
            <div style="display: flex; justify-content: space-between; align-items: center;">
              <div>
                <div style="font-weight: 500; color: var(--text);">${fromPlace} → ${toPlace}</div>
                <div style="font-size: 12px; color: var(--muted); margin-top: 2px;">Segment ${idx + 1}</div>
              </div>
              <div style="font-weight: 600; color: var(--primary);">${km} km</div>
            </div>
          `;
          segmentsDiv.appendChild(div);
        });
        
        // Add total distance
        const totalDiv = document.createElement('div');
        totalDiv.className = 'place-row';
        totalDiv.style.marginTop = '16px';
        totalDiv.style.padding = '16px';
        totalDiv.style.background = 'linear-gradient(135deg, var(--primary), var(--accent))';
        totalDiv.style.borderRadius = '12px';
        totalDiv.style.color = '#0b1020';
        totalDiv.style.fontWeight = '600';
        totalDiv.style.textAlign = 'center';
        totalDiv.innerHTML = `Total Distance: ${total} km`;
        segmentsDiv.appendChild(totalDiv);
        
      } catch (err) {
        console.error('Route compute failed', err);
        segmentsDiv.innerHTML = '<p>Could not compute route. See console for details.</p>';
      }
    }

    computeRoute();
    
    // Add back button functionality
    const backBtn = document.getElementById('back-btn');
    if (backBtn) {
      backBtn.addEventListener('click', function() {
        goBackToMap();
      });
    }
  } catch (err) {
    console.error('Path view init failed', err);
    alert('Path view failed to initialize.');
  }
});

// Page transition function
function startPageTransition() {
  const pageTransition = document.getElementById('page-transition');
  const mapLayout = document.getElementById('map-layout');
  const mapElement = document.getElementById('map');
  const sideList = document.getElementById('side-list');
  
  // Step 1: Show transition overlay for 1 second
  setTimeout(() => {
    // Step 2: Fade out transition overlay
    pageTransition.classList.add('fade-out');
    
    // Step 3: Show map layout container
    setTimeout(() => {
      mapLayout.classList.add('show');
      
      // Step 4: Show map with scale animation
      setTimeout(() => {
        mapElement.classList.add('show');
        
        // Step 5: Show sidebar with slide animation
        setTimeout(() => {
          sideList.classList.add('show');
        }, 800); // Wait for map animation to mostly complete
        
      }, 200); // Small delay after layout appears
      
    }, 300); // Wait for transition overlay to fade
    
  }, 1000); // Initial loading time
}

// Back to map transition function
function goBackToMap() {
  // Mark navigation to prevent logout
  if (window.__markNavigating) { 
    try { 
      window.__markNavigating(); 
    } catch (_) {} 
  }
  
  // Create exit transition overlay
  const exitOverlay = document.createElement('div');
  exitOverlay.className = 'page-transition-overlay';
  exitOverlay.innerHTML = `
    <div class="transition-content">
      <div class="transition-spinner"></div>
      <div class="transition-text">🗺️ Returning to Map</div>
    </div>
  `;
  document.body.appendChild(exitOverlay);
  
  // Add exit animation to current page
  const mapLayout = document.getElementById('map-layout');
  mapLayout.classList.add('page-exit');
  
  // Navigate after animation
  setTimeout(() => {
    window.location.href = '/map';
  }, 500);
}



