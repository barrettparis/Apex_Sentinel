// Global State
let currentMissionId = null;
let missionSocket = null;
let autoScrollEnabled = true;
let severityChart = null;
let scanTimerInterval;
let scanStartTime;
let eventCount = 0;
let speedInterval;
let portsFound = 0;
let findingsCount = 0;
let authToken = localStorage.getItem('apex_token');
let isRegistering = false;

// Initialization
document.addEventListener('DOMContentLoaded', function() {
    console.log("Apex Sentinel UI Initialized");
    checkAuth();
    initChart();
    
    // Start Pollers
    setInterval(updateSystemResources, 2000);
    setInterval(loadNotifications, 30000);
    
    // Initialize Lucide
    if (typeof lucide !== 'undefined') lucide.createIcons();
});

// Auth Logic
function checkAuth() {
    if (!authToken) {
        document.getElementById('login-modal').classList.add('show');
    } else {
        loadDashboardStats();
        loadNotifications();
    }
}

function toggleRegisterMode() {
    isRegistering = !isRegistering;
    const title = document.querySelector('#login-modal .modal-title');
    const btn = document.querySelector('#login-modal .btn-save');
    const toggleBtn = document.querySelector('#login-modal .btn-cancel');
    
    if (isRegistering) {
        title.innerText = "Register New Agent";
        btn.innerText = "Register";
        toggleBtn.innerText = "Back to Login";
    } else {
        title.innerText = "Apex Sentinel Login";
        btn.innerText = "Login";
        toggleBtn.innerText = "Need an account?";
    }
}

async function performLogin() {
    const username = document.getElementById('login-username').value;
    const password = document.getElementById('login-password').value;
    const errorEl = document.getElementById('login-error');
    
    if (!username || !password) {
        errorEl.innerText = "Please enter username and password";
        errorEl.style.display = 'block';
        return;
    }

    try {
        let response;
        if (isRegistering) {
            response = await fetch('/register', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ username, password })
            });
        } else {
            const formData = new URLSearchParams();
            formData.append('username', username);
            formData.append('password', password);
            response = await fetch('/token', {
                method: 'POST',
                headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
                body: formData
            });
        }

        if (response.ok) {
            const data = await response.json();
            authToken = data.access_token;
            localStorage.setItem('apex_token', authToken);
            document.getElementById('login-modal').classList.remove('show');
            errorEl.style.display = 'none';
            loadDashboardStats();
        } else {
            const err = await response.json();
            errorEl.innerText = err.detail || "Authentication failed";
            errorEl.style.display = 'block';
        }
    } catch (e) {
        errorEl.innerText = "Connection error";
        errorEl.style.display = 'block';
    }
}

function logout() {
    localStorage.removeItem('apex_token');
    location.reload();
}

// Chart Logic
function initChart() {
    if (typeof Chart === 'undefined') return;
    const ctx = document.getElementById('severityChart').getContext('2d');
    severityChart = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: ['Critical', 'High', 'Medium', 'Low'],
            datasets: [{
                data: [0, 0, 0, 0],
                backgroundColor: ['#ef4444', '#f59e0b', '#eab308', '#10b981'],
                borderWidth: 0
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            cutout: '70%'
        }
    });
}

// Mission Control
async function startScan() {
    const target = document.getElementById('target-input').value;
    if (!target) { alert("Please enter a target."); return; }

    const mode = document.getElementById('selected-mode').innerText;
    const description = document.getElementById('ai-prompt-text').value || "Standard assessment";
    
    const selectedTools = [];
    document.querySelectorAll('.custom-checkbox.checked').forEach(cb => {
        const toolName = cb.getAttribute('data-tool');
        if (toolName) selectedTools.push(toolName);
    });

    const btnStart = document.getElementById('btn-start');
    const btnStop = document.getElementById('btn-stop');
    btnStart.disabled = true;
    btnStart.innerText = "Starting...";

    try {
        const response = await fetch('/missions/', {
            method: 'POST',
            headers: { 
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${authToken}`
            },
            body: JSON.stringify({
                target: target,
                mode: mode !== "Select Mode" ? mode : "Quick Scan",
                description: description,
                selected_tools: selectedTools
            })
        });
        
        if (response.status === 401) {
            logout();
            return;
        }

        const data = await response.json();
        currentMissionId = data.mission_id;
        
        btnStart.innerText = "Scanning...";
        btnStop.disabled = false;
        
        connectWebSocket(currentMissionId);
        switchTab('live-logs');
        
        // Enable terminal
        const input = document.getElementById('manual-cmd-input');
        input.disabled = false;
        input.focus();
        document.getElementById('logs-content').innerHTML = '';
        addTerminalLine("System", "Session started. Interactive shell ready.", "success");
        
        startLiveStats();

    } catch (error) {
        console.error("Start scan failed:", error);
        alert("Failed to start scan.");
        btnStart.disabled = false;
        btnStart.innerText = "Start Scan";
    }
}

async function stopScan() {
    if (!currentMissionId) return;
    try {
        await fetch(`/missions/${currentMissionId}/stop`, { 
            method: 'POST',
            headers: { 'Authorization': `Bearer ${authToken}` }
        });
        document.getElementById('btn-start').disabled = false;
        document.getElementById('btn-start').innerText = "Start Scan";
        document.getElementById('btn-stop').disabled = true;
        if (missionSocket) missionSocket.close();
        stopLiveStats();
        addTerminalLine("System", "Mission stopped by user.", "info");
    } catch (error) {
        console.error("Stop scan failed:", error);
    }
}

// WebSocket & Events
function connectWebSocket(missionId) {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws/missions/${missionId}`;
    missionSocket = new WebSocket(wsUrl);
    
    missionSocket.onmessage = function(event) {
        const data = JSON.parse(event.data);
        handleMissionEvent(data);
    };
}

function handleMissionEvent(data) {
    eventCount++;
    
    if (data.type === 'log') {
        let style = "output";
        let prefix = "";
        if (data.level === 'USER') { style = "user-cmd"; prefix = "root@apex:~# "; }
        else if (data.level === 'WARNING' && data.message.startsWith('Executing:')) {
            style = "ai-cmd"; prefix = "AI@apex:~# ";
            data.message = data.message.replace('Executing: ', '');
        }
        else if (data.level === 'ERROR') style = "error";
        else if (data.level === 'SUCCESS') style = "success";
        
        addTerminalLine(data.level, prefix + data.message, style);
    }
    else if (data.type === 'progress') {
        updateProgress(data.phase, data.percent);
    }
    else if (data.type === 'status' && data.status === 'completed') {
        document.getElementById('btn-start').disabled = false;
        document.getElementById('btn-start').innerText = "Start Scan";
        document.getElementById('btn-stop').disabled = true;
        document.getElementById('manual-cmd-input').disabled = true;
        addTerminalLine("System", "Session closed.", "info");
        stopLiveStats();
        loadReports();
    }
    else if (data.type === 'finding') {
        addFinding(data.data);
    }
    else if (data.type === 'stat') {
        updateStatUI(data.key, data.value);
    }
}

// UI Updates
function updateProgress(phase, percent) {
    const phaseText = document.querySelector('.status-text');
    const progLabel = document.querySelector('.progress-label span:first-child');
    const progPercent = document.querySelector('.progress-label span:last-child');
    const progBar = document.querySelector('.progress-bar-fill');
    const statProgress = document.getElementById('stat-progress');
    
    if (phaseText) phaseText.innerText = phase;
    if (progLabel) progLabel.innerText = phase;
    if (progPercent) progPercent.innerText = percent + "%";
    if (progBar) progBar.style.width = percent + "%";
    if (statProgress) statProgress.innerText = percent + "%";
}

function addFinding(finding) {
    findingsCount++;
    updateStatUI('found', findingsCount);

    // Update Cards
    const totalEl = document.getElementById('stat-total-vuln');
    if (totalEl) totalEl.innerText = parseInt(totalEl.innerText || 0) + 1;

    if (finding.severity.toLowerCase() === 'critical' || finding.severity.toLowerCase() === 'high') {
        const critEl = document.getElementById('stat-critical');
        if (critEl) critEl.innerText = parseInt(critEl.innerText || 0) + 1;
    }

    // Update Chart
    if (severityChart) {
        const sev = finding.severity.toLowerCase();
        const idx = ['critical', 'high', 'medium', 'low'].indexOf(sev);
        if (idx !== -1) {
            severityChart.data.datasets[0].data[idx]++;
            severityChart.update();
        }
    }

    // Add to Table
    const resultsContainer = document.getElementById('scan-results-rows');
    if (resultsContainer) {
        if (resultsContainer.querySelector('.text-center')) resultsContainer.innerHTML = '';
        
        const row = document.createElement('div');
        row.className = 'table-row';
        let sevColor = '#10b981';
        const sev = finding.severity.toLowerCase();
        if(sev === 'medium') sevColor = '#eab308';
        if(sev === 'high') sevColor = '#f59e0b';
        if(sev === 'critical') sevColor = '#ef4444';
        
        row.style.borderLeftColor = sevColor;
        row.innerHTML = `
            <div class="custom-checkbox"><i data-lucide="check"></i></div>
            <div class="severity-badge" style="color:${sevColor}; background-color:${sevColor}15; border-color:${sevColor}30">
                ${sev.toUpperCase()}
            </div>
            <div style="overflow:hidden;">
                <span class="vuln-title">${finding.title}</span>
                <span class="vuln-subtitle">${finding.description ? finding.description.substring(0, 60) : ''}</span>
            </div>
            <div><span class="location-tag">${finding.location}</span></div>
            <div class="cvss-score"><span class="score-num" style="color:${sevColor}">-</span></div>
            <div><span class="status-badge status-new">New</span></div>
            <div class="row-actions">
                <button class="row-action-btn"><i data-lucide="eye" width="14" height="14"></i></button>
            </div>
        `;
        resultsContainer.prepend(row);
        if (typeof lucide !== 'undefined') lucide.createIcons();
    }
}

// Live Stats
function startLiveStats() {
    portsFound = 0; eventCount = 0; findingsCount = 0;
    scanStartTime = Date.now();
    updateStatUI('ports', 0);
    updateStatUI('found', 0);

    if (scanTimerInterval) clearInterval(scanTimerInterval);
    scanTimerInterval = setInterval(() => {
        const now = Date.now();
        const diff = Math.floor((now - scanStartTime) / 1000);
        const minutes = Math.floor(diff / 60).toString().padStart(2, '0');
        const seconds = (diff % 60).toString().padStart(2, '0');
        const timeStr = `${minutes}:${seconds}`;
        
        const timeEl = document.querySelector('.stat-item:nth-child(1) .stat-value');
        if(timeEl) timeEl.innerText = timeStr;
        const rightTimeEl = document.querySelector('.stat-mini-card:nth-child(2) .stat-mini-value');
        if(rightTimeEl) rightTimeEl.innerText = timeStr;
    }, 1000);

    if (speedInterval) clearInterval(speedInterval);
    speedInterval = setInterval(() => {
        const speedEl = document.querySelector('.stat-item:nth-child(2) .stat-value');
        if(speedEl) speedEl.innerText = `${eventCount}/s`;
        const rightSpeedEl = document.querySelector('.stat-mini-card:nth-child(3) .stat-mini-value');
        if(rightSpeedEl) rightSpeedEl.innerText = eventCount;
        eventCount = 0;
    }, 1000);
}

function stopLiveStats() {
    clearInterval(scanTimerInterval);
    clearInterval(speedInterval);
}

function updateStatUI(type, value) {
    if (type === 'ports') {
        const el = document.querySelector('.stat-mini-card:nth-child(1) .stat-mini-value');
        if(el) el.innerText = value;
    } else if (type === 'found') {
        const el = document.querySelector('.stat-item:nth-child(3) .stat-value');
        if(el) el.innerText = value;
    }
}

// Terminal
function addTerminalLine(level, message, styleType) {
    const container = document.getElementById('logs-content');
    const entry = document.createElement('div');
    entry.className = 'log-entry';
    entry.style.padding = '2px 0';
    entry.style.border = 'none';
    
    let contentClass = 'term-output';
    if (styleType === 'user-cmd') contentClass = 'term-user-cmd';
    if (styleType === 'ai-cmd') contentClass = 'term-ai-cmd';
    if (styleType === 'error') contentClass = 'term-error';
    if (styleType === 'success') contentClass = 'term-success';
    
    entry.innerHTML = `<span class="${contentClass} term-text">${message}</span>`;
    container.appendChild(entry);
    if (autoScrollEnabled) container.parentElement.scrollTop = container.parentElement.scrollHeight;
}

document.getElementById('manual-cmd-input').addEventListener('keydown', async function(e) {
    if (e.key === 'Enter') {
        const cmd = this.value.trim();
        if (!cmd) return;
        if (!currentMissionId) {
            addTerminalLine("System", "No active mission.", "error");
            this.value = '';
            return;
        }
        this.value = '';
        addTerminalLine("USER", "root@apex:~# " + cmd, "user-cmd");
        try {
            await fetch(`/missions/${currentMissionId}/command`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${authToken}` },
                body: JSON.stringify({ command: cmd })
            });
        } catch (err) {
            addTerminalLine("System", "Connection error.", "error");
        }
    }
});

// General UI
function toggleSidebar() {
    const sidebar = document.getElementById('sidebar');
    const icon = document.getElementById('collapse-icon');
    sidebar.classList.toggle('collapsed');
    if (sidebar.classList.contains('collapsed')) {
        icon.setAttribute('data-lucide', 'chevron-right');
    } else {
        icon.setAttribute('data-lucide', 'chevron-left');
    }
    if (typeof lucide !== 'undefined') lucide.createIcons();
}

function toggleCategory(header) {
    header.classList.toggle('active');
    header.nextElementSibling.classList.toggle('open');
}

function toggleCheckbox(el, event) {
    event.stopPropagation();
    el.classList.toggle('checked');
    const count = document.querySelectorAll('.custom-checkbox.checked').length;
    document.getElementById('selected-count').innerText = count + " Tools Selected";
}

function clearAllTools() {
    document.querySelectorAll('.custom-checkbox.checked').forEach(cb => cb.classList.remove('checked'));
    document.getElementById('selected-count').innerText = "0 Tools Selected";
}

function switchTab(tabId) {
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.classList.remove('active');
        if (btn.getAttribute('onclick').includes(tabId)) btn.classList.add('active');
    });
    document.querySelectorAll('.tab-pane').forEach(pane => pane.classList.remove('active'));
    document.getElementById(tabId).classList.add('active');
    
    const rightSidebar = document.getElementById('right-sidebar');
    const mainContent = document.getElementById('main-content');
    const statusBar = document.getElementById('status-bar');
    
    if (tabId === 'ai-chat') {
        rightSidebar.style.display = 'none';
        mainContent.classList.remove('with-right-sidebar');
        statusBar.style.right = '0';
    } else {
        rightSidebar.style.display = 'flex';
        if (!rightSidebar.classList.contains('collapsed')) {
            mainContent.classList.add('with-right-sidebar');
            statusBar.style.right = '320px';
        } else {
            statusBar.style.right = '0';
        }
    }

    if (tabId === 'reports') loadReports();
    if (tabId === 'dashboard') loadDashboardStats();
    if (tabId === 'vulnerabilities') loadVulnerabilities();
}

function toggleRightSidebar() {
    const sidebar = document.getElementById('right-sidebar');
    const icon = document.getElementById('right-collapse-icon');
    const mainContent = document.getElementById('main-content');
    const statusBar = document.getElementById('status-bar');
    
    sidebar.classList.toggle('collapsed');
    if (sidebar.classList.contains('collapsed')) {
        icon.setAttribute('data-lucide', 'chevron-left');
        mainContent.classList.remove('with-right-sidebar');
        statusBar.style.right = '0';
    } else {
        icon.setAttribute('data-lucide', 'chevron-right');
        mainContent.classList.add('with-right-sidebar');
        statusBar.style.right = '320px';
    }
    if (typeof lucide !== 'undefined') lucide.createIcons();
}

function toggleDropdown() {
    document.getElementById('mode-dropdown').classList.toggle('show');
}

function selectMode(mode) {
    document.getElementById('selected-mode').innerText = mode;
    document.getElementById('mode-dropdown').classList.remove('show');
    document.querySelectorAll('.dropdown-item').forEach(item => {
        item.classList.toggle('selected', item.innerText === mode);
    });
}

function toggleUserMenu() {
    document.getElementById('user-dropdown').classList.toggle('show');
}

function toggleNotifications() {
    document.getElementById('notification-dropdown').classList.toggle('show');
}

function toggleSettingsModal() {
    document.getElementById('settings-modal').classList.toggle('show');
}

async function saveCustomSettings() {
    const url = document.getElementById('custom-endpoint').value;
    const key = document.getElementById('custom-api-key').value;
    const model = document.getElementById('custom-api-model').value;
    
    if (!url || !key) {
        alert("Please provide both URL and API Key");
        return;
    }

    try {
        const response = await fetch('/api/settings/ai', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                custom_api_url: url,
                custom_api_key: key,
                custom_api_model: model
            })
        });
        
        const data = await response.json();
        if (data.success) {
            alert("Custom API settings saved successfully");
            toggleSettingsModal();
        } else {
            alert("Failed to save settings");
        }
    } catch (e) {
        console.error(e);
        alert("Connection error while saving settings");
    }
}

async function saveNetworkSettings() {
    const torEnabled = document.getElementById('tor-switch').checked;
    const torProxy = document.getElementById('tor-proxy-input').value;

    try {
        const response = await fetch('/api/settings/network', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                tor_enabled: torEnabled,
                tor_socks_proxy: torProxy
            })
        });
        
        const data = await response.json();
        if (data.success) {
            alert("Network settings saved successfully");
        } else {
            alert("Failed to save network settings");
        }
    } catch (e) {
        console.error(e);
        alert("Connection error while saving network settings");
    }
}

function toggleShadowHawk() {
    const switchEl = document.getElementById('shadowhawk-switch');
    switchEl.classList.toggle('active');
    const isActive = switchEl.classList.contains('active');
    switchEl.style.backgroundColor = isActive ? '#ef4444' : '#475569';
    fetch('/settings', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({unrestricted_mode: isActive})
    });
}

function toggleAutoScroll() {
    autoScrollEnabled = !autoScrollEnabled;
    document.getElementById('auto-scroll-switch').classList.toggle('active');
}

function clearLogs() {
    document.getElementById('logs-content').innerHTML = '';
}

function downloadCurrentLogs() {
    if (currentMissionId) window.open(`/api/missions/${currentMissionId}/logs/download`, '_blank');
    else alert("No active mission.");
}

function exportScanResults() {
    if (currentMissionId) window.open(`/api/reports/${currentMissionId}/export?format=csv`, '_blank');
    else alert("No scan data.");
}

function generateNewReport() {
    if (currentMissionId) window.open(`/api/reports/${currentMissionId}/export?format=html`, '_blank');
    else alert("No active mission.");
}

async function loadDashboardStats() {
    try {
        const response = await fetch('/api/stats');
        if (!response.ok) return;
        const stats = await response.json();
        document.getElementById('stat-total-vuln').innerText = stats.total_vulnerabilities;
        document.getElementById('stat-critical').innerText = stats.critical_risks;
        const risk = (stats.critical_risks * 10) + (stats.total_vulnerabilities * 1);
        document.getElementById('stat-risk').innerText = risk > 100 ? '9.9' : (risk / 10).toFixed(1);
    } catch (e) { console.error(e); }
}

async function loadReports() {
    try {
        const response = await fetch('/api/reports');
        const reports = await response.json();
        const grid = document.querySelector('.reports-grid');
        grid.innerHTML = '';
        if (reports.length === 0) {
            grid.innerHTML = '<div style="grid-column: 1/-1; text-align: center; color: #6b7280; padding: 40px;">No reports generated yet.</div>';
            return;
        }
        reports.forEach(report => {
            const card = document.createElement('div');
            card.className = 'report-card';
            card.innerHTML = `
                <div class="report-card-header">
                    <div class="report-icon-box"><i data-lucide="file-json" width="24" height="24"></i></div>
                </div>
                <div class="report-content">
                    <span class="report-title">${report.target || 'Unknown'}</span>
                    <span class="report-date">${new Date(report.timestamp).toLocaleString()}</span>
                    <div class="report-tags">
                        <span class="report-tag">${report.vuln_count} Vulns</span>
                    </div>
                </div>
                <div class="report-card-footer">
                    <button class="report-download-btn" onclick="window.open('/api/reports/${report.id}/export?format=json', '_blank')">JSON</button>
                    <button class="report-preview-btn" onclick="window.open('/api/reports/${report.id}/export?format=html', '_blank')"><i data-lucide="eye" width="16" height="16"></i></button>
                </div>
            `;
            grid.appendChild(card);
        });
        if (typeof lucide !== 'undefined') lucide.createIcons();
    } catch (e) { console.error(e); }
}

async function loadVulnerabilities() {
    try {
        const response = await fetch('/api/reports');
        const reports = await response.json();
        const grid = document.getElementById('cve-grid-container');
        grid.innerHTML = '';
        let hasFindings = false;
        for (const report of reports) {
            const detailResp = await fetch(`/api/reports/${report.id}`);
            const detail = await detailResp.json();
            if (detail.vulnerabilities && detail.vulnerabilities.length > 0) {
                hasFindings = true;
                detail.vulnerabilities.forEach(v => {
                    const card = document.createElement('div');
                    card.className = 'cve-card';
                    let color = '#10b981';
                    if(v.severity === 'medium') color = '#eab308';
                    if(v.severity === 'high') color = '#f59e0b';
                    if(v.severity === 'critical') color = '#ef4444';
                    card.style.borderColor = color;
                    card.innerHTML = `
                        <div class="cve-top">
                            <span class="cve-id" style="color: ${color}">${v.title}</span>
                            <div class="cvss-badge" style="border: 2px solid ${color}"><span class="cvss-score-text">${v.cvss || '-'}</span></div>
                        </div>
                        <div class="cve-desc">${v.description}</div>
                        <div class="cve-footer"><span class="patch-badge" style="color:${color}">${v.severity.toUpperCase()}</span></div>
                    `;
                    grid.appendChild(card);
                });
            }
        }
        if (!hasFindings) grid.innerHTML = '<div style="grid-column: 1/-1; text-align: center; padding: 40px; color: #6b7280;">No vulnerabilities detected yet.</div>';
    } catch (e) { console.error(e); }
}

async function updateSystemResources() {
    try {
        const response = await fetch('/api/resources');
        const data = await response.json();
        document.querySelector('.resource-item:nth-child(1) .resource-value').innerText = data.cpu + "%";
        document.querySelector('.resource-item:nth-child(1) .resource-bar-fill').style.width = data.cpu + "%";
        document.querySelector('.resource-item:nth-child(2) .resource-value').innerText = data.memory + "%";
        document.querySelector('.resource-item:nth-child(2) .resource-bar-fill').style.width = data.memory + "%";
    } catch (e) {}
}

async function loadNotifications() {
    try {
        const response = await fetch('/notifications');
        const notifications = await response.json();
        const list = document.getElementById('notification-list');
        const badge = document.getElementById('notification-badge');
        list.innerHTML = '';
        let unread = 0;
        notifications.forEach(n => {
            if (!n.read) unread++;
            const item = document.createElement('div');
            item.className = `notification-item ${n.read ? '' : 'unread'}`;
            item.innerHTML = `<div class="notif-content"><div class="notif-title">${n.title}</div><div class="notif-msg">${n.message}</div></div>`;
            list.appendChild(item);
        });
        badge.style.display = unread > 0 ? 'flex' : 'none';
        badge.innerText = unread;
    } catch (e) {}
}

async function markNotificationsRead() {
    await fetch('/notifications/mark-read', { method: 'POST' });
    loadNotifications();
}

// Close dropdowns on click outside
window.onclick = function(event) {
    if (!event.target.matches('.dropdown-btn') && !event.target.closest('.dropdown-btn')) {
        document.querySelectorAll('.dropdown-menu.show').forEach(d => d.classList.remove('show'));
    }
}
