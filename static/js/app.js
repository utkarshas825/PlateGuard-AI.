// State Management
let streamActive = false;
let audioContext = null;

// Initialize when DOM ready
document.addEventListener("DOMContentLoaded", () => {
  initClock();
  refreshDashboard();
  setInterval(refreshDashboard, 6000);
});

// Update Digital Clock
function initClock() {
  const clockEl = document.getElementById("clock-display");
  function tick() {
    const now = new Date();
    clockEl.textContent = now.toLocaleTimeString() + " | " + now.toISOString().split("T")[0];
  }
  tick();
  setInterval(tick, 1000);
}

// Tab Switching
function switchTab(tabId, element) {
  document.querySelectorAll(".tab-content").forEach(tab => tab.classList.remove("active"));
  document.querySelectorAll(".nav-item").forEach(item => item.classList.remove("active"));
  
  const target = document.getElementById(tabId);
  if (target) {
    target.classList.add("active");
  }
  if (element) {
    element.classList.add("active");
  }

  if (tabId === "logs-tab") fetchDetectionLogs();
  if (tabId === "registry-tab") fetchRegistryVehicles();
}

// Refresh Dashboard Metrics & Feeds
async function refreshDashboard() {
  await Promise.all([
    fetchStats(),
    fetchRecentFeed()
  ]);
}

// Fetch KPI metrics
async function fetchStats() {
  try {
    const res = await fetch("/api/stats");
    if (!res.ok) return;
    const data = await res.json();
    document.getElementById("kpi-total-scans").textContent = data.total_scans || 0;
    document.getElementById("kpi-outdated-count").textContent = data.outdated_count || 0;
    document.getElementById("kpi-allowed-count").textContent = data.allowed_count || 0;
    document.getElementById("kpi-unregistered-count").textContent = data.unregistered_count || 0;
  } catch (err) {
    console.error("Failed to load statistics:", err);
  }
}

// Fetch Recent Live Detections
async function fetchRecentFeed() {
  try {
    const res = await fetch("/api/detections?limit=15");
    if (!res.ok) return;
    const data = await res.json();
    const list = document.getElementById("realtime-feed-list");
    list.innerHTML = "";

    if (!data.detections || data.detections.length === 0) {
      list.innerHTML = `<div style="text-align:center; padding:30px; color:var(--text-dim); font-size:0.85rem;">No recent detections recorded.</div>`;
      return;
    }

    data.detections.forEach(item => {
      const isOutdated = (item.status || "").toUpperCase() === "OUTDATED";
      const isAllowed = (item.status || "").toUpperCase() === "ALLOWED";
      const pillClass = isOutdated ? "status-outdated" : (isAllowed ? "status-allowed" : "status-unregistered");

      const div = document.createElement("div");
      div.className = "feed-item";
      div.innerHTML = `
        <div class="feed-item-top">
          <span class="plate-badge">${escapeHtml(item.vehicle_number)}</span>
          <span class="status-pill ${pillClass}">${escapeHtml(item.status)}</span>
        </div>
        <div class="feed-meta">
          <span><strong>Owner:</strong> ${escapeHtml(item.owner_name || "Unregistered")} &bull; <em>${escapeHtml(item.vehicle_model || "")}</em></span>
          <span><strong>Age/Fuel:</strong> ${item.age !== null ? item.age + " yrs" : "--"} (${escapeHtml(item.fuel_type || "N/A")})</span>
          <span style="color: ${isOutdated ? 'var(--accent-danger)' : 'var(--text-dim)'}; font-size:0.75rem; margin-top:2px;">
            ${escapeHtml(item.reason || "")}
          </span>
          <span style="font-size:0.7rem; color:var(--text-dim); margin-top:3px;">⏱ ${escapeHtml(item.timestamp)}</span>
        </div>
      `;
      list.appendChild(div);
    });
  } catch (err) {
    console.error("Failed to load recent feed:", err);
  }
}

// Camera Streaming Control
function startCameraStream() {
  const img = document.getElementById("live-stream-img");
  const placeholder = document.getElementById("stream-placeholder");
  const startBtn = document.getElementById("btn-start-stream");
  const stopBtn = document.getElementById("btn-stop-stream");

  img.src = "/api/stream?" + new Date().getTime();
  img.style.display = "block";
  placeholder.style.display = "none";
  streamActive = true;

  startBtn.classList.remove("btn-primary");
  startBtn.classList.add("btn-secondary");
  stopBtn.classList.remove("btn-secondary");
  stopBtn.classList.add("btn-danger");

  img.onerror = () => {
    alert("Camera stream unavailable. Ensure your webcam is connected or use 'Test Image Frame' to upload snapshots.");
    stopCameraStream();
  };
}

function stopCameraStream() {
  const img = document.getElementById("live-stream-img");
  const placeholder = document.getElementById("stream-placeholder");
  const startBtn = document.getElementById("btn-start-stream");
  const stopBtn = document.getElementById("btn-stop-stream");

  img.src = "";
  img.style.display = "none";
  placeholder.style.display = "block";
  streamActive = false;

  startBtn.classList.add("btn-primary");
  startBtn.classList.remove("btn-secondary");
  stopBtn.classList.add("btn-secondary");
  stopBtn.classList.remove("btn-danger");
}

// Trigger Violation Sound
function playAlarmSound() {
  const toggle = document.getElementById("audio-alarm-toggle");
  if (!toggle || !toggle.checked) return;

  try {
    if (!audioContext) {
      audioContext = new (window.AudioContext || window.webkitAudioContext)();
    }
    const osc = audioContext.createOscillator();
    const gain = audioContext.createGain();
    osc.type = "sawtooth";
    osc.frequency.setValueAtTime(880, audioContext.currentTime); // High pitch A5
    osc.frequency.exponentialRampToValueAtTime(440, audioContext.currentTime + 0.35);

    gain.gain.setValueAtTime(0.3, audioContext.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.01, audioContext.currentTime + 0.35);

    osc.connect(gain);
    gain.connect(audioContext.destination);

    osc.start();
    osc.stop(audioContext.currentTime + 0.35);
  } catch (e) {
    console.warn("Audio Context could not play:", e);
  }
}

// Instant Image Scan & Alert Trigger
async function handleInstantUpload(input) {
  if (!input.files || input.files.length === 0) return;
  const file = input.files[0];
  await processImageFile(file, true);
  input.value = "";
}

async function handleStudioUpload(input) {
  if (!input.files || input.files.length === 0) return;
  const file = input.files[0];
  await processImageFile(file, false);
  input.value = "";
}

async function processImageFile(file, showInLiveMonitor = false) {
  const formData = new FormData();
  formData.append("file", file);

  try {
    const res = await fetch("/api/scan-image", {
      method: "POST",
      body: formData
    });

    if (!res.ok) {
      const err = await res.json();
      alert("Error scanning image: " + (err.detail || "Server error"));
      return;
    }

    const data = await res.json();

    if (showInLiveMonitor) {
      const img = document.getElementById("live-stream-img");
      const placeholder = document.getElementById("stream-placeholder");
      img.src = data.annotated_image_b64;
      img.style.display = "block";
      placeholder.style.display = "none";
    }

    // Update Studio tab
    const studioImg = document.getElementById("studio-result-img");
    const studioPlaceholder = document.getElementById("studio-placeholder");
    const studioDetails = document.getElementById("studio-details");

    studioImg.src = data.annotated_image_b64;
    studioImg.style.display = "block";
    studioPlaceholder.style.display = "none";
    studioDetails.style.display = "block";

    if (data.detections && data.detections.length > 0) {
      const d = data.detections[0];
      document.getElementById("studio-plate-display").textContent = d.vehicle_number;
      
      const pill = document.getElementById("studio-status-pill");
      pill.textContent = d.status;
      const isOutdated = (d.status || "").toUpperCase() === "OUTDATED";
      const isAllowed = (d.status || "").toUpperCase() === "ALLOWED";

      pill.className = "status-pill " + (isOutdated ? "status-outdated" : (isAllowed ? "status-allowed" : "status-unregistered"));

      document.getElementById("studio-owner").textContent = d.owner_name || "Unregistered / Unknown";
      document.getElementById("studio-model").textContent = d.vehicle_model || "N/A";
      document.getElementById("studio-year").textContent = d.registration_year || "N/A";
      document.getElementById("studio-age").textContent = d.age !== null ? d.age : "N/A";
      document.getElementById("studio-fuel").textContent = d.fuel_type || "N/A";
      document.getElementById("studio-verdict").textContent = d.reason;

      if (isOutdated) {
        triggerAlert(d.vehicle_number, `${d.vehicle_model || 'Vehicle'} - ${d.reason}`);
      }
    } else {
      document.getElementById("studio-plate-display").textContent = "NO PLATE FOUND";
      document.getElementById("studio-status-pill").textContent = "N/A";
      document.getElementById("studio-verdict").textContent = "No valid license plate detected in image.";
    }

    refreshDashboard();
  } catch (err) {
    console.error("Scan failed:", err);
    alert("Scan failed: " + err.message);
  }
}

// Display Live Alert Banner
function triggerAlert(plate, desc) {
  const banner = document.getElementById("live-alert-banner");
  document.getElementById("alert-title").textContent = `OVERAGED VEHICLE DETECTED: ${plate}`;
  document.getElementById("alert-desc").textContent = desc;
  banner.classList.add("visible");
  playAlarmSound();
}

function dismissAlert() {
  document.getElementById("live-alert-banner").classList.remove("visible");
}

// Generate Realistic Simulated Plate Canvas to test YOLO / OCR end-to-end
async function testSimulatedPlate(plateNumber) {
  switchTab("studio-tab", document.getElementById("nav-studio"));
  
  // Render synthetic high-res plate image to canvas
  const canvas = document.createElement("canvas");
  canvas.width = 640;
  canvas.height = 400;
  const ctx = canvas.getContext("2d");

  // Car bumper / background
  ctx.fillStyle = "#1e2430";
  ctx.fillRect(0, 0, 640, 400);

  // License plate plate body (White with black border)
  const px = 140, py = 150, pw = 360, ph = 100;
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(px, py, pw, ph);
  ctx.lineWidth = 6;
  ctx.strokeStyle = "#000000";
  ctx.strokeRect(px, py, pw, ph);

  // Blue IND stripe
  ctx.fillStyle = "#003399";
  ctx.fillRect(px, py, 40, ph);
  ctx.fillStyle = "#ffffff";
  ctx.font = "bold 14px 'Inter', sans-serif";
  ctx.fillText("IND", px + 6, py + 55);

  // Plate Text
  ctx.fillStyle = "#000000";
  ctx.font = "bold 44px 'JetBrains Mono', monospace";
  ctx.fillText(plateNumber, px + 55, py + 66);

  // Convert canvas to Blob and submit
  canvas.toBlob(async (blob) => {
    const file = new File([blob], `simulated_${plateNumber}.jpg`, { type: "image/jpeg" });
    await processImageFile(file, false);
  }, "image/jpeg", 0.95);
}

// Fetch Violation Logs Table
async function fetchDetectionLogs() {
  const statusFilter = document.getElementById("log-filter-status").value;
  try {
    const res = await fetch(`/api/detections?limit=100&status=${statusFilter}`);
    if (!res.ok) return;
    const data = await res.json();
    const tbody = document.getElementById("logs-table-body");
    tbody.innerHTML = "";

    if (!data.detections || data.detections.length === 0) {
      tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; padding:30px; color:var(--text-dim);">No detection records match filter.</td></tr>`;
      return;
    }

    data.detections.forEach(row => {
      const isOutdated = (row.status || "").toUpperCase() === "OUTDATED";
      const isAllowed = (row.status || "").toUpperCase() === "ALLOWED";
      const pillClass = isOutdated ? "status-outdated" : (isAllowed ? "status-allowed" : "status-unregistered");

      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td style="font-size:0.75rem; color:var(--text-dim); font-family:var(--font-mono);">${escapeHtml(row.timestamp)}</td>
        <td><span class="plate-badge">${escapeHtml(row.vehicle_number)}</span></td>
        <td><strong>${escapeHtml(row.owner_name || "Unregistered")}</strong></td>
        <td>${escapeHtml(row.vehicle_model || "--")} <br><small style="color:var(--text-dim)">${escapeHtml(row.fuel_type || "--")}</small></td>
        <td>${row.age !== null ? row.age + " yrs" : "--"}</td>
        <td><span class="status-pill ${pillClass}">${escapeHtml(row.status)}</span></td>
        <td style="font-size:0.8rem; color:${isOutdated ? 'var(--accent-danger)' : 'var(--text-muted)'}">${escapeHtml(row.reason || "")}</td>
        <td>
          ${row.cropped_plate_path ? `<a href="${row.cropped_plate_path}" target="_blank" style="color:var(--accent-cyan); text-decoration:none; font-size:0.75rem;">🖼️ View Plate</a>` : '<span style="color:var(--text-dim)">--</span>'}
        </td>
      `;
      tbody.appendChild(tr);
    });
  } catch (err) {
    console.error("Failed to load logs:", err);
  }
}

// Fetch RTO Registry Vehicles
async function fetchRegistryVehicles() {
  const search = document.getElementById("registry-search").value;
  try {
    const res = await fetch(`/api/vehicles?limit=100&search=${encodeURIComponent(search)}`);
    if (!res.ok) return;
    const data = await res.json();
    const tbody = document.getElementById("registry-table-body");
    tbody.innerHTML = "";

    const currentYear = new Date().getFullYear();

    if (!data.vehicles || data.vehicles.length === 0) {
      tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; padding:30px; color:var(--text-dim);">No vehicles found in RTO registry.</td></tr>`;
      return;
    }

    data.vehicles.forEach(v => {
      const age = Math.max(0, currentYear - v.registration_year);
      const fuel = (v.fuel_type || "").toLowerCase();
      let isOutdated = false;
      let statusText = "Compliant";

      if (fuel.includes("diesel") && age > 10) {
        isOutdated = true;
        statusText = "OUTDATED (>10y Diesel)";
      } else if ((fuel.includes("petrol") || fuel.includes("cng")) && age > 15) {
        isOutdated = true;
        statusText = "OUTDATED (>15y Petrol/CNG)";
      }

      const pillClass = isOutdated ? "status-outdated" : "status-allowed";

      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td><span class="plate-badge">${escapeHtml(v.vehicle_number)}</span></td>
        <td><strong>${escapeHtml(v.owner_name)}</strong><br><small style="color:var(--text-dim)">${escapeHtml(v.email || "")}</small></td>
        <td>${escapeHtml(v.vehicle_model)}</td>
        <td>${v.registration_year}</td>
        <td>${escapeHtml(v.fuel_type)}</td>
        <td>${age} yrs</td>
        <td><span class="status-pill ${pillClass}">${statusText}</span></td>
        <td>
          <button class="btn btn-secondary" style="padding:4px 8px; font-size:0.72rem; color:var(--accent-danger);" onclick="deleteVehicleRecord('${escapeHtml(v.vehicle_number)}')">🗑 Delete</button>
        </td>
      `;
      tbody.appendChild(tr);
    });
  } catch (err) {
    console.error("Failed to load registry:", err);
  }
}

// Add Vehicle to Registry
async function handleRegisterVehicle(e) {
  e.preventDefault();
  const vNum = document.getElementById("v-number").value.trim();
  const owner = document.getElementById("v-owner").value.trim();
  const model = document.getElementById("v-model").value.trim();
  const year = parseInt(document.getElementById("v-year").value, 10);
  const fuel = document.getElementById("v-fuel").value;
  const email = document.getElementById("v-email").value.trim();

  try {
    const res = await fetch("/api/vehicles", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        vehicle_number: vNum,
        owner_name: owner,
        vehicle_model: model,
        registration_year: year,
        fuel_type: fuel,
        email: email
      })
    });

    if (!res.ok) {
      const err = await res.json();
      alert("Error: " + (err.detail || "Could not register vehicle"));
      return;
    }

    alert(`Vehicle ${vNum} added successfully to RTO database.`);
    document.getElementById("add-vehicle-form").reset();
    fetchRegistryVehicles();
    refreshDashboard();
  } catch (err) {
    console.error("Failed to register vehicle:", err);
  }
}

// Delete Vehicle from Registry
async function deleteVehicleRecord(vNum) {
  if (!confirm(`Are you sure you want to remove ${vNum} from the RTO registry?`)) return;

  try {
    const res = await fetch(`/api/vehicles/${encodeURIComponent(vNum)}`, {
      method: "DELETE"
    });
    if (!res.ok) {
      alert("Failed to delete record.");
      return;
    }
    fetchRegistryVehicles();
    refreshDashboard();
  } catch (err) {
    console.error("Failed to delete vehicle:", err);
  }
}

// Security Helper: Escape HTML
function escapeHtml(text) {
  if (!text) return "";
  const map = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#039;' };
  return String(text).replace(/[&<>"']/g, m => map[m]);
}
