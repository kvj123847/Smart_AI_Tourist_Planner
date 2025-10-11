// Map will be initialized after welcome screen
let map;

let attractions = [];
let selected = [];
const markers = [];

function renderAttractions() {
  const list = document.getElementById('places-list');
  list.innerHTML = '';
  console.log('Rendering attractions:', attractions.length);
  attractions.forEach((p) => {
    console.log('Rendering attraction:', p.name, p.id);
    const item = document.createElement('div');
    item.className = 'attraction-item';
    
    const header = document.createElement('div');
    header.className = 'attraction-header';
    header.onclick = () => toggleAttraction(item);
    
    const name = document.createElement('div');
    name.className = 'attraction-name';
    name.textContent = p.name;
    
    const arrow = document.createElement('div');
    arrow.className = 'attraction-arrow';
    arrow.innerHTML = '▼';
    
    header.appendChild(name);
    header.appendChild(arrow);
    
    const content = document.createElement('div');
    content.className = 'attraction-content';
    
    const details = document.createElement('div');
    details.className = 'attraction-details';
    
    const addBtn = document.createElement('button');
    addBtn.className = 'btn';
    addBtn.textContent = 'Add to Visit List';
    addBtn.id = `add-btn-${p.id}`;
    addBtn.onclick = (e) => {
      e.stopPropagation();
      addToVisit(p);
    };
    
    // Check if this place is already selected
    const isSelected = selected.find((s) => s.id === p.id);
    if (isSelected) {
      addBtn.style.display = 'none';
      
      // Add "Added" indicator
      const addedIndicator = document.createElement('span');
      addedIndicator.className = 'added-indicator';
      addedIndicator.id = `added-${p.id}`;
      addedIndicator.innerHTML = '✓ Added to List';
      addedIndicator.style.color = 'var(--primary)';
      addedIndicator.style.fontWeight = '500';
      addedIndicator.style.fontSize = '14px';
      
      details.appendChild(addedIndicator);
    }
    
    const detailsBtn = document.createElement('button');
    detailsBtn.className = 'details-btn';
    detailsBtn.textContent = 'Details';
    detailsBtn.onclick = (e) => {
      e.stopPropagation();
      showAttractionDetails(p);
    };
    
    details.appendChild(addBtn);
    details.appendChild(detailsBtn);
    content.appendChild(details);
    
    item.appendChild(header);
    item.appendChild(content);
    list.appendChild(item);
  });
}

function toggleAttraction(item) {
  const content = item.querySelector('.attraction-content');
  const arrow = item.querySelector('.attraction-arrow');
  const isExpanded = content.classList.contains('expanded');
  
  if (isExpanded) {
    content.classList.remove('expanded');
    arrow.classList.remove('expanded');
  } else {
    content.classList.add('expanded');
    arrow.classList.add('expanded');
  }
}

function showAttractionDetails(attraction) {
  // Create modal overlay
  const overlay = document.createElement('div');
  overlay.className = 'modal-overlay';
  overlay.onclick = (e) => {
    if (e.target === overlay) closeModal();
  };
  
  // Create modal content
  const content = document.createElement('div');
  content.className = 'modal-content';
  
  const header = document.createElement('div');
  header.className = 'modal-header';
  
  const title = document.createElement('h2');
  title.className = 'modal-title';
  title.textContent = attraction.name;
  
  const closeBtn = document.createElement('button');
  closeBtn.className = 'modal-close';
  closeBtn.innerHTML = '×';
  closeBtn.onclick = closeModal;
  
  header.appendChild(title);
  header.appendChild(closeBtn);
  
  const image = document.createElement('img');
  image.className = 'modal-image';
  image.src = attraction.image;
  image.alt = attraction.name;
  image.onerror = () => {
    image.src = 'https://images.unsplash.com/photo-1506905925346-21bda4d32df4?w=500&h=300&fit=crop';
  };
  
  const description = document.createElement('p');
  description.className = 'modal-description';
  description.textContent = attraction.description;
  
  content.appendChild(header);
  content.appendChild(image);
  content.appendChild(description);
  overlay.appendChild(content);
  
  document.body.appendChild(overlay);
  
  // Show modal with animation
  setTimeout(() => overlay.classList.add('show'), 10);
  
  function closeModal() {
    overlay.classList.remove('show');
    setTimeout(() => {
      if (overlay.parentNode) {
        overlay.parentNode.removeChild(overlay);
      }
    }, 300);
  }
  
  // Close on Escape key
  const handleEscape = (e) => {
    if (e.key === 'Escape') {
      closeModal();
      document.removeEventListener('keydown', handleEscape);
    }
  };
  document.addEventListener('keydown', handleEscape);
}

function addToVisit(place) {
  if (selected.find((s) => s.id === place.id)) return;
  selected.push(place);
  
  // Hide the add button for this attraction
  const addBtn = document.getElementById(`add-btn-${place.id}`);
  if (addBtn) {
    addBtn.style.display = 'none';
    
    // Add "Added" indicator
    const addedIndicator = document.createElement('span');
    addedIndicator.className = 'added-indicator';
    addedIndicator.id = `added-${place.id}`;
    addedIndicator.innerHTML = '✓ Added to List';
    addedIndicator.style.color = 'var(--primary)';
    addedIndicator.style.fontWeight = '500';
    addedIndicator.style.fontSize = '14px';
    
    addBtn.parentNode.insertBefore(addedIndicator, addBtn);
  }
  
  renderVisit();
}

function removeFromVisit(id) {
  selected = selected.filter((p) => p.id !== id);
  
  // Show the add button again for this attraction
  const addBtn = document.getElementById(`add-btn-${id}`);
  const addedIndicator = document.getElementById(`added-${id}`);
  
  if (addBtn) {
    addBtn.style.display = 'inline-block';
  }
  
  if (addedIndicator) {
    addedIndicator.remove();
  }
  
  renderVisit();
}

function renderVisit() {
  const list = document.getElementById('visit-list');
  list.innerHTML = '';
  selected.forEach((p) => {
    const chip = document.createElement('div');
    chip.className = 'chip';
    chip.textContent = p.name;
    chip.onclick = () => removeFromVisit(p.id);
    list.appendChild(chip);
  });
  document.getElementById('proceed-btn').disabled = selected.length < 2;
}

// Trip type toggle logic
document.addEventListener('DOMContentLoaded', () => {
  const tripToggle = document.getElementById('trip-toggle');
  const destinationContainer = document.getElementById('destination-container');
  let isRoundTrip = false;
  
  if (tripToggle && destinationContainer) {
    // Initialize as One Way (show destination)
    destinationContainer.classList.add('show');
    
    tripToggle.addEventListener('click', function() {
      isRoundTrip = !isRoundTrip;
      
      if (isRoundTrip) {
        tripToggle.classList.add('round-trip');
        destinationContainer.classList.remove('show');
      } else {
        tripToggle.classList.remove('round-trip');
        destinationContainer.classList.add('show');
      }
    });
  }

  document.getElementById('proceed-btn').addEventListener('click', async () => {
    const startName = document.getElementById('start-name').value.trim();
    const destinationName = document.getElementById('destination-name').value.trim();
    const tripToggle = document.getElementById('trip-toggle');
    const currentIsRoundTrip = tripToggle && tripToggle.classList.contains('round-trip');
    
    const payload = {
      name: 'My Trip',
      optimizeOrder: true, // Always optimize for best path regardless of order
      places: selected.map((p) => ({ id: p.id, name: p.name, lat: p.lat, lng: p.lng })),
      tripType: currentIsRoundTrip ? 'round' : 'oneway',
    };
    
    if (startName) {
      payload.start_name = startName;
    }
    
    if (!currentIsRoundTrip && destinationName) {
      payload.destination_name = destinationName;
    } else if (currentIsRoundTrip && startName) {
      // For round trip, destination is the same as start
      payload.destination_name = startName;
    }
    
    sessionStorage.setItem('tripPayload', JSON.stringify(payload));
    if (window.__markNavigating) { try { window.__markNavigating(); } catch (_) {} }
    window.location.href = '/path';
  });
});


async function loadAttractions() {
  try {
    const res = await fetch('/api/attractions', { credentials: 'same-origin' });
    const contentType = res.headers.get('content-type') || '';
    if (!res.ok) {
      console.error('Failed to load attractions', res.status);
      showAttractionsError('Failed to load attractions.');
      return;
    }
    if (!contentType.includes('application/json')) {
      const text = await res.text();
      console.error('Non-JSON attractions response (likely redirected to login)', text);
      showAttractionsError('Session expired. Please log in again.');
      return;
    }
    const json = await res.json();
    attractions = Array.isArray(json.data) ? json.data : [];
    console.log('Loaded attractions:', attractions.length);
    drawMarkers();
    renderAttractions();
  } catch (err) {
    console.error('Attractions fetch error', err);
    showAttractionsError('Network error while loading attractions.');
  }
}

function showAttractionsError(msg) {
  const list = document.getElementById('places-list');
  list.innerHTML = `<div class="error">${msg}</div>`;
}

function showMarkerDetails(attraction, latlng) {
  // Remove any existing marker details popup
  const existingPopup = document.querySelector('.marker-details-popup');
  if (existingPopup) {
    existingPopup.remove();
  }
  
  // Create stylish popup container
  const popup = document.createElement('div');
  popup.className = 'marker-details-popup';
  
  // Create popup content
  popup.innerHTML = `
    <div class="marker-details-content">
      <div class="marker-details-header">
        <h3 class="marker-details-title">${attraction.name}</h3>
        <button class="marker-details-close" onclick="this.closest('.marker-details-popup').remove()">×</button>
      </div>
      <div class="marker-details-image-container">
        <img class="marker-details-image" src="${attraction.image}" alt="${attraction.name}" 
             onerror="this.src='https://images.unsplash.com/photo-1506905925346-21bda4d32df4?w=300&h=200&fit=crop'">
      </div>
      <div class="marker-details-body">
        <p class="marker-details-description">${attraction.description}</p>
        <button class="marker-details-btn" onclick="showAttractionDetails({id: ${attraction.id}, name: '${attraction.name.replace(/'/g, "\\'")}', description: '${attraction.description.replace(/'/g, "\\'")}', image: '${attraction.image}', lat: ${attraction.lat}, lng: ${attraction.lng}})">
          <span class="marker-details-btn-icon">ℹ️</span>
          View Full Details
        </button>
      </div>
    </div>
  `;
  
  // Position popup on the map
  const point = map.latLngToContainerPoint(latlng);
  popup.style.position = 'absolute';
  popup.style.left = (point.x + 10) + 'px';
  popup.style.top = (point.y - 200) + 'px';
  popup.style.zIndex = '1000';
  
  // Add popup to map container
  const mapContainer = document.getElementById('map');
  mapContainer.appendChild(popup);
  
  // Show popup with animation
  setTimeout(() => popup.classList.add('show'), 10);
  
  // Auto-hide after 8 seconds
  setTimeout(() => {
    if (popup.parentNode) {
      popup.classList.remove('show');
      setTimeout(() => {
        if (popup.parentNode) {
          popup.remove();
        }
      }, 300);
    }
  }, 8000);
}

function drawMarkers() {
  // Clear existing markers
  markers.forEach(marker => map.removeLayer(marker));
  markers.length = 0;
  
  // Add markers for each attraction
  attractions.forEach((attraction) => {
    const marker = L.marker([attraction.lat, attraction.lng])
      .addTo(map)
      .on('click', function(e) {
        // First zoom in to the marker location
        map.setView([attraction.lat, attraction.lng], Math.max(map.getZoom() + 2, 10), {
          animate: true,
          duration: 0.8
        });
        
        // Show stylish details popup after zoom completes
        setTimeout(() => {
          showMarkerDetails(attraction, e.latlng);
        }, 900); // Slightly longer than zoom duration to ensure it completes
      });
    markers.push(marker);
  });
}


// Initialize map
function initializeMap() {
  map = L.map('map').setView([56.1304, -106.3468], 4);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; OpenStreetMap contributors'
  }).addTo(map);
}

// Handle Canada Map Loading screen transition
function showCanadaWelcome() {
  const welcome = document.getElementById('canada-welcome');
  const mapContainer = document.getElementById('map-container');
  const sidePanel = document.getElementById('side-panel');
  
  console.log('Welcome element found:', !!welcome);
  console.log('Map container found:', !!mapContainer);
  console.log('Side panel found:', !!sidePanel);
  
  if (welcome && mapContainer && sidePanel) {
    // Ensure welcome screen is visible
    welcome.style.display = 'flex';
    welcome.style.opacity = '1';
    
    // Show loading screen for 2 seconds
    setTimeout(() => {
      console.log('Starting fade out...');
      welcome.classList.add('fade-out');
      
      // Show map first with smooth transition
      setTimeout(() => {
        console.log('Showing map...');
        welcome.style.display = 'none';
        
        // Remove hidden class and add show class
        mapContainer.classList.remove('map-hidden');
        mapContainer.classList.add('show');
        
        initializeMap();
        
        // Show sidebars after map appears
        setTimeout(() => {
          console.log('Showing sidebars...');
          sidePanel.classList.remove('side-hidden');
          sidePanel.classList.add('show');
          loadAttractions();
        }, 500);
      }, 800);
    }, 2000);
  } else {
    console.log('Elements not found, using fallback');
    // Fallback if elements not found
    if (mapContainer) {
      mapContainer.classList.remove('map-hidden');
      mapContainer.classList.add('show');
    }
    if (sidePanel) {
      sidePanel.classList.remove('side-hidden');
      sidePanel.classList.add('show');
    }
    initializeMap();
    loadAttractions();
  }
}

// Start the welcome sequence when page loads
document.addEventListener('DOMContentLoaded', function() {
  showCanadaWelcome();
});


