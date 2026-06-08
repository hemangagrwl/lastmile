// ===== MAP SETUP =====
const map = L.map('map', { zoomControl: true }).setView([28.6139, 77.2090], 12);

// Theme-aware tile layers
const TILE_URLS = {
    dark: 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png',
    light: 'https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png'
};
let currentTheme = 'dark';
let tileLayer = L.tileLayer(TILE_URLS[currentTheme], {
    attribution: '&copy; OpenStreetMap &copy; CARTO',
    maxZoom: 19
}).addTo(map);

function setMapTheme(theme) {
    map.removeLayer(tileLayer);
    tileLayer = L.tileLayer(TILE_URLS[theme], {
        attribution: '&copy; OpenStreetMap &copy; CARTO',
        maxZoom: 19
    }).addTo(map);
}

// ===== THEME TOGGLE =====
const root = document.documentElement;
const themeBtn = document.getElementById('themeBtn');
themeBtn.addEventListener('click', () => {
    currentTheme = currentTheme === 'dark' ? 'light' : 'dark';
    root.setAttribute('data-theme', currentTheme);
    themeBtn.textContent = currentTheme === 'dark' ? '◐' : '◑';
    setMapTheme(currentTheme);
});


// ===== MARKER STORAGE =====
const agentMarkers = {};
const orderMarkers = {};


// ===== CUSTOM ICONS =====
function createIcon(color, label) {
    return L.divIcon({
        className: 'custom-marker',
        html: `<div style="
            background: ${color};
            width: 28px;
            height: 28px;
            border-radius: 50%;
            border: 3px solid white;
            box-shadow: 0 2px 6px rgba(0,0,0,0.4);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 11px;
            font-weight: bold;
            color: white;
        ">${label}</div>`,
        iconSize: [28, 28],
        iconAnchor: [14, 14]
    });
}

// Colors chosen to stay visible on BOTH light and dark map tiles
const icons = {
    agentOnline: createIcon('#16a34a', '🛵'),
    agentBusy: createIcon('#ea8c00', '🛵'),
    agentOffline: createIcon('#777', '🛵'),
    orderPickup: createIcon('#0ea5e9', 'P'),
    orderDelivery: createIcon('#e0245e', 'D'),
    orderPickupDone: createIcon('#2d6a4f', 'P'),
    orderDelivered: createIcon('#40916c', '✓'),
    gate: createIcon('#8b5cf6', 'G')
};


// ===== SMOOTH MARKER ANIMATION =====
function animateMarker(marker, newLat, newLng, duration) {
    const start = marker.getLatLng();
    const startTime = performance.now();

    function step(currentTime) {
        const elapsed = currentTime - startTime;
        const progress = Math.min(elapsed / duration, 1);
        const eased = 1 - Math.pow(1 - progress, 3);

        const lat = start.lat + (newLat - start.lat) * eased;
        const lng = start.lng + (newLng - start.lng) * eased;
        marker.setLatLng([lat, lng]);

        if (progress < 1) {
            requestAnimationFrame(step);
        }
    }

    requestAnimationFrame(step);
}

function setAgentRoute(agentId, coords) {
    if (agentPlannedRoutes[agentId]) {
        map.removeLayer(agentPlannedRoutes[agentId].remaining);
        map.removeLayer(agentPlannedRoutes[agentId].covered);
    }

    // Teal-orange = remaining path, muted = covered path
    const remaining = L.polyline(coords, {
        color: '#ff8c00', weight: 4, opacity: 0.85
    }).addTo(map);

    const covered = L.polyline([], {
        color: '#9ca3af', weight: 4, opacity: 0.45
    }).addTo(map);

    agentPlannedRoutes[agentId] = { remaining, covered, coords, index: 0 };
}
const agentPlannedRoutes = {};

function advanceAgentRoute(agentId, lat, lng) {
    const route = agentPlannedRoutes[agentId];
    if (!route) return;

    if (route.index < route.coords.length) {
        route.covered.addLatLng([lat, lng]);
        route.index++;
        const remainingCoords = route.coords.slice(route.index);
        route.remaining.setLatLngs(remainingCoords);
    }
}


// ===== DATA LOADING =====
const API_BASE = '/api/v1';

async function fetchJSON(url) {
    const res = await fetch(API_BASE + url);
    return res.json();
}

async function loadAgents() {
    const data = await fetchJSON('/agents');

    const currentIds = new Set(data.agents.map(a => a.id));
    Object.keys(agentMarkers).forEach(id => {
        if (!currentIds.has(id)) {
            map.removeLayer(agentMarkers[id]);
            delete agentMarkers[id];
        }
    });

    data.agents.forEach(agent => {
        if (agent.lat && agent.lng) {
            let icon = icons.agentOffline;
            if (agent.status === 'online') icon = icons.agentOnline;
            if (agent.status === 'busy') icon = icons.agentBusy;

            if (agentMarkers[agent.id]) {
                animateMarker(agentMarkers[agent.id], agent.lat, agent.lng, 500);
                agentMarkers[agent.id].setIcon(icon);
            } else {
                const marker = L.marker([agent.lat, agent.lng], { icon })
                    .bindPopup(`
                        <strong>${agent.name}</strong><br>
                        Status: ${agent.status}<br>
                        Speed: ${agent.speed_kmh} km/h
                    `)
                    .addTo(map);
                agentMarkers[agent.id] = marker;
            }
        }
    });
}

async function loadOrders() {
    const data = await fetchJSON('/orders');

    Object.values(orderMarkers).forEach(m => {
        if (m.pickup) map.removeLayer(m.pickup);
        if (m.delivery) map.removeLayer(m.delivery);
        if (m.line) map.removeLayer(m.line);
    });
    Object.keys(orderMarkers).forEach(k => delete orderMarkers[k]);

    data.orders.forEach(order => {
        let pickupIcon = icons.orderPickup;
        let deliveryIcon = icons.orderDelivery;
        let lineColor = '#0ea5e9';
        let lineOpacity = 0.5;

        if (order.status === 'delivered') {
            pickupIcon = icons.orderPickupDone;
            deliveryIcon = icons.orderDelivered;
            lineColor = '#40916c';
            lineOpacity = 0.25;
        } else if (order.status === 'cancelled') {
            return;
        } else if (order.status === 'picked_up' || order.status === 'in_transit') {
            pickupIcon = icons.orderPickupDone;
        }

        const pickup = L.marker([order.pickup_lat, order.pickup_lng], { icon: pickupIcon })
            .bindPopup(`
                <strong>Pickup — ${order.customer_name}</strong><br>
                Status: ${order.status}<br>
                Priority: ${order.priority}
            `)
            .addTo(map);

        const delivery = L.marker([order.delivery_lat, order.delivery_lng], { icon: deliveryIcon })
            .bindPopup(`
                <strong>Delivery — ${order.customer_name}</strong><br>
                Status: ${order.status}
            `)
            .addTo(map);

        const line = L.polyline(
            [[order.pickup_lat, order.pickup_lng], [order.delivery_lat, order.delivery_lng]],
            { color: lineColor, weight: 2, opacity: lineOpacity, dashArray: '5 5' }
        ).addTo(map);

        orderMarkers[order.id] = { pickup, delivery, line };
    });
}

async function loadStats() {
    const data = await fetchJSON('/analytics/dashboard');

    document.getElementById('stat-orders').textContent =
        data.orders.placed + data.orders.assigned + data.orders.in_transit;
    document.getElementById('stat-agents').textContent =
        data.agents.online + data.agents.busy;
    document.getElementById('stat-assignments').textContent =
        data.assignments.active;
    document.getElementById('stat-gates').textContent =
        data.gates.verified;

    document.getElementById('stat-high').textContent = data.orders.high;
    document.getElementById('stat-normal').textContent = data.orders.normal;
}

async function loadInsights() {
    const data = await fetchJSON('/analytics/insights');

    const eta = data.eta_accuracy;
    document.getElementById('ins-mae').textContent = `${eta.mae_minutes} min`;
    document.getElementById('ins-within5').textContent = eta.within_5min_percent;
    document.getElementById('ins-eta-sample').textContent =
        `based on ${eta.sample_size} deliveries`;

    const gates = data.gate_tiers;
    document.getElementById('ins-verified').textContent = gates.verified;
    document.getElementById('ins-building').textContent = gates.building_trust;
    document.getElementById('ins-unreliable').textContent = gates.unreliable;
    document.getElementById('ins-saved').textContent = gates.estimated_minutes_saved;

    const vrp = data.vrp_efficiency;
    document.getElementById('ins-avg-dist').textContent =
        `${vrp.avg_distance_per_delivery_km} km`;
    document.getElementById('ins-total-dist').textContent = vrp.total_distance_km;
}


// ===== SSE CONNECTION =====
function connectSSE() {
    const statusEl = document.getElementById('sse-status');
    const source = new EventSource(API_BASE + '/stream');

    source.onopen = () => {
        statusEl.innerHTML = '<span class="dot dot-online"></span> Connected';
    };

    source.onerror = () => {
        statusEl.innerHTML = '<span class="dot dot-offline"></span> Reconnecting...';
    };

    source.onmessage = (event) => {
        const parsed = JSON.parse(event.data);
        const type = parsed.event;
        const data = parsed.data;

        if (type === 'agent_location') {
            handleAgentMove(data);
        }

        if (type === 'order_status') {
            handleOrderStatusChange(data);
            addEventLog('status', `${data.customer_name}: ${data.status}`);
            loadStats();
            if (data.status === 'delivered') {
                loadInsights();
            }
        }

        if (type === 'new_assignment') {
            const eta = data.eta_seconds ? Math.round(data.eta_seconds / 60) : '?';
            addEventLog('assignment', `Order assigned (ETA: ${eta}min)`);
            loadOrders();
            loadStats();
        }

        if (type === 'agent_route') {
            setAgentRoute(data.agent_id, data.route);
        }
    };
}

function handleAgentMove(data) {
    const existing = agentMarkers[data.agent_id];

    if (existing) {
        advanceAgentRoute(data.agent_id, data.lat, data.lng);
        animateMarker(existing, data.lat, data.lng, 1800);
    } else {
        const icon = data.status === 'busy' ? icons.agentBusy : icons.agentOnline;
        agentMarkers[data.agent_id] = L.marker([data.lat, data.lng], { icon })
            .bindPopup(`<strong>${data.name}</strong><br>Status: ${data.status}`)
            .addTo(map);
    }
}

function handleOrderStatusChange(data) {
    const markers = orderMarkers[data.order_id];

    if (data.status === 'delivered') {
        if (markers) {
            markers.pickup.setIcon(icons.orderPickupDone);
            markers.delivery.setIcon(icons.orderDelivered);
            markers.pickup.setPopupContent(`<strong>Pickup — ${data.customer_name}</strong><br>Status: delivered`);
            markers.delivery.setPopupContent(`<strong>Delivered — ${data.customer_name}</strong><br>Status: delivered`);
            if (markers.line) {
                markers.line.setStyle({ color: '#40916c', opacity: 0.25 });
            }
        }
    } else if (data.status === 'picked_up' || data.status === 'in_transit') {
        if (markers) {
            markers.pickup.setIcon(icons.orderPickupDone);
            markers.pickup.setPopupContent(`<strong>Pickup — ${data.customer_name}</strong><br>Status: ${data.status}`);
            markers.delivery.setPopupContent(`<strong>Delivery — ${data.customer_name}</strong><br>Status: ${data.status}`);
        }
    } else if (data.status === 'cancelled') {
        if (markers) {
            if (markers.pickup) map.removeLayer(markers.pickup);
            if (markers.delivery) map.removeLayer(markers.delivery);
            if (markers.line) map.removeLayer(markers.line);
            delete orderMarkers[data.order_id];
        }
    }
}

function addEventLog(type, message) {
    const log = document.getElementById('event-log');
    const item = document.createElement('div');
    item.className = `event-item ${type}`;

    const time = new Date().toLocaleTimeString('en-IN', {
        hour: '2-digit', minute: '2-digit', second: '2-digit'
    });
    item.textContent = `[${time}] ${message}`;

    log.insertBefore(item, log.firstChild);

    item.style.opacity = '0';
    item.style.transform = 'translateY(-5px)';
    requestAnimationFrame(() => {
        item.style.transition = 'all 0.3s ease';
        item.style.opacity = '1';
        item.style.transform = 'translateY(0)';
    });

    while (log.children.length > 30) {
        log.removeChild(log.lastChild);
    }
}


// ===== CONTROLS =====
async function loadRoutes() {
    const data = await fetchJSON('/routes');
    if (data.routes) {
        Object.keys(data.routes).forEach(agentId => {
            const coords = data.routes[agentId];
            if (coords && coords.length > 0) {
                setAgentRoute(agentId, coords);
            }
        });
    }
}

async function refreshDashboard() {
    await Promise.all([loadAgents(), loadOrders(), loadStats(), loadRoutes(), loadInsights()]);
}

async function runVRP() {
    const btn = document.getElementById('btn-run-vrp');
    btn.textContent = 'Running...';
    btn.disabled = true;

    const res = await fetch(API_BASE + '/assignments/run', { method: 'POST' });
    const data = await res.json();

    const count = data.assignments ? data.assignments.length : 0;
    addEventLog('assignment', `VRP complete: ${count} orders assigned`);

    btn.textContent = 'Run VRP Solver';
    btn.disabled = false;
    refreshDashboard();
}


// ===== INIT =====
refreshDashboard();
connectSSE();
setInterval(() => {
    loadStats();
    loadOrders();
}, 15000);
