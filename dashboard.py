import functools
import hashlib
import hmac
import os
from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template_string, request, session, url_for

import stats_db

load_dotenv()

app = Flask(__name__)

# Optional password lock via DASHBOARD_PASSWORD in .env
DASHBOARD_PASSWORD = os.getenv("DASHBOARD_PASSWORD", "").strip()
_secret_seed = os.getenv("FLASK_SECRET_KEY") or DASHBOARD_PASSWORD or "maddie-dashboard-local-key"
app.secret_key = hashlib.sha256(_secret_seed.encode("utf-8")).hexdigest()


def _password_matches(candidate: str) -> bool:
    if not DASHBOARD_PASSWORD:
        return True
    if not candidate:
        return False
    return hmac.compare_digest(candidate, DASHBOARD_PASSWORD)


def _is_authenticated() -> bool:
    if not DASHBOARD_PASSWORD:
        return True
    if session.get("authed"):
        return True
    # Allow API clients to pass key via header or query param
    header_key = request.headers.get("X-Dashboard-Key", "")
    query_key = request.args.get("key", "")
    return _password_matches(header_key) or _password_matches(query_key)


def require_auth(api: bool = False):
    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            if _is_authenticated():
                return fn(*args, **kwargs)
            if api:
                return jsonify({"error": "Unauthorized. Provide X-Dashboard-Key header or ?key=..."}), 401
            return redirect(url_for("login"))

        return wrapper

    return decorator


LOGIN_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Maddie Bot — Sign In</title>
    <style>
        body {
            font-family: system-ui, -apple-system, sans-serif;
            background: #0f172a;
            color: #e2e8f0;
            display: flex;
            align-items: center;
            justify-content: center;
            min-height: 100vh;
            margin: 0;
        }
        .box {
            background: #1e293b;
            border: 1px solid #334155;
            border-radius: 12px;
            padding: 32px;
            width: 100%;
            max-width: 360px;
            box-shadow: 0 12px 32px rgba(0,0,0,0.4);
        }
        h1 { margin: 0 0 8px; font-size: 1.4rem; color: #38bdf8; }
        p { margin: 0 0 20px; font-size: 0.9rem; color: #94a3b8; }
        input {
            width: 100%;
            box-sizing: border-box;
            padding: 10px 12px;
            border-radius: 8px;
            border: 1px solid #475569;
            background: #0f172a;
            color: #f8fafc;
            font-size: 0.95rem;
            margin-bottom: 14px;
        }
        button {
            width: 100%;
            padding: 10px 14px;
            border: none;
            border-radius: 8px;
            background: #0284c7;
            color: white;
            font-weight: 600;
            font-size: 0.95rem;
            cursor: pointer;
        }
        button:hover { background: #0369a1; }
        .err { color: #f87171; font-size: 0.85rem; margin-bottom: 12px; }
    </style>
</head>
<body>
    <form class="box" method="post">
        <h1>Maddie Bot Dashboard</h1>
        <p>Enter your dashboard password to continue.</p>
        {% if error %}<div class="err">{{ error }}</div>{% endif %}
        <input type="password" name="password" placeholder="Password" autofocus required>
        <button type="submit">Sign In</button>
    </form>
</body>
</html>
"""


DASHBOARD_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Maddie Bot Telemetry & Dashboard</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.3/dist/chart.umd.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/ag-grid-community@31.3.2/dist/ag-grid-community.min.noStyle.js"></script>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/ag-grid-community@31.3.2/styles/ag-grid.css">
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/ag-grid-community@31.3.2/styles/ag-theme-alpine.css">
    <style>
        :root {
            --bg: #0f172a;
            --surface: #1e293b;
            --surface-2: #273449;
            --border: #334155;
            --text: #e2e8f0;
            --muted: #94a3b8;
            --accent: #38bdf8;
            --green: #22c55e;
            --amber: #f59e0b;
            --purple: #a78bfa;
            --rose: #fb7185;
        }
        * { box-sizing: border-box; }
        body {
            font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
            background: var(--bg);
            color: var(--text);
            margin: 0;
            padding: 24px;
        }
        .container { max-width: 1400px; margin: 0 auto; }
        header {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 16px;
            margin-bottom: 20px;
            padding-bottom: 16px;
            border-bottom: 1px solid var(--border);
        }
        .title-group { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
        h1 { margin: 0; font-size: 1.5rem; color: var(--accent); }
        .badge {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 4px 10px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
            background: var(--surface);
            border: 1px solid var(--border);
        }
        .dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
        .dot.online { background: var(--green); box-shadow: 0 0 8px var(--green); }
        .dot.offline { background: var(--rose); }
        .controls { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
        .btn {
            background: var(--surface);
            color: var(--text);
            border: 1px solid var(--border);
            padding: 7px 14px;
            border-radius: 8px;
            font-size: 0.85rem;
            cursor: pointer;
            text-decoration: none;
        }
        .btn:hover { background: var(--surface-2); border-color: var(--accent); }
        .btn.primary { background: #0284c7; border-color: #0284c7; color: #fff; }
        .btn.primary:hover { background: #0369a1; }
        .notice {
            background: rgba(245, 158, 11, 0.12);
            border: 1px solid rgba(245, 158, 11, 0.35);
            color: #fcd34d;
            padding: 10px 14px;
            border-radius: 8px;
            font-size: 0.85rem;
            margin-bottom: 18px;
        }
        .tabs {
            display: flex;
            gap: 8px;
            margin-bottom: 20px;
            flex-wrap: wrap;
        }
        .tab {
            background: var(--surface);
            border: 1px solid var(--border);
            color: var(--muted);
            padding: 9px 18px;
            border-radius: 8px;
            cursor: pointer;
            font-weight: 600;
            font-size: 0.9rem;
        }
        .tab.active {
            background: #0284c7;
            border-color: #0284c7;
            color: #fff;
        }
        .panel { display: none; }
        .panel.active { display: block; }
        .kpi-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 14px;
            margin-bottom: 20px;
        }
        .card {
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 18px;
        }
        .kpi-label { font-size: 0.8rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
        .kpi-value { font-size: 2rem; font-weight: 700; color: #f8fafc; margin: 6px 0 4px; }
        .kpi-sub { font-size: 0.82rem; color: var(--muted); }
        .chart-grid {
            display: grid;
            grid-template-columns: 2fr 1fr;
            gap: 16px;
            margin-bottom: 16px;
        }
        @media (max-width: 960px) { .chart-grid { grid-template-columns: 1fr; } }
        .card h2 {
            margin: 0 0 14px;
            font-size: 1rem;
            color: #f1f5f9;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 10px;
        }
        .chart-wrap { position: relative; height: 290px; }
        .two-col {
            display: grid;
            grid-template-columns: 1fr 2fr;
            gap: 16px;
        }
        @media (max-width: 960px) { .two-col { grid-template-columns: 1fr; } }
        table { width: 100%; border-collapse: collapse; font-size: 0.86rem; }
        th, td { text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--border); }
        th { color: var(--muted); font-weight: 600; font-size: 0.78rem; text-transform: uppercase; }
        tr:hover td { background: rgba(255,255,255,0.03); }
        .pill {
            display: inline-block;
            padding: 2px 8px;
            border-radius: 999px;
            font-size: 0.74rem;
            font-weight: 600;
        }
        .pill-slash { background: rgba(56,189,248,0.18); color: #38bdf8; }
        .pill-prefix { background: rgba(245,158,11,0.18); color: #fbbf24; }
        .pill-component { background: rgba(167,139,250,0.18); color: #c4b5fd; }
        .pill-modal { background: rgba(251,113,133,0.18); color: #fda4af; }
        .grid-box { height: 580px; width: 100%; border-radius: 8px; overflow: hidden; }
        .filter-row { display: flex; gap: 10px; margin-bottom: 12px; flex-wrap: wrap; align-items: center; }
        .filter-row input, .filter-row select {
            background: var(--bg);
            color: var(--text);
            border: 1px solid var(--border);
            padding: 7px 11px;
            border-radius: 8px;
            font-size: 0.85rem;
        }
        .api-links {
            margin-top: 22px;
            font-size: 0.82rem;
            color: var(--muted);
            display: flex;
            flex-wrap: wrap;
            gap: 12px;
            align-items: center;
        }
        .api-links a { color: var(--accent); text-decoration: none; }
        .api-links a:hover { text-decoration: underline; }
        .mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 0.8rem; }
    </style>
</head>
<body>
<div class="container">
    <header>
        <div class="title-group">
            <h1>Maddie Bot Dashboard</h1>
            <span id="statusBadge" class="badge"><span class="dot offline"></span> Loading...</span>
            <span id="latencyBadge" class="badge" style="display:none;"></span>
        </div>
        <div class="controls">
            <select id="daysSelect" class="btn">
                <option value="7">Last 7 days</option>
                <option value="14">Last 14 days</option>
                <option value="30" selected>Last 30 days</option>
                <option value="90">Last 90 days</option>
                <option value="365">Last 1 year</option>
                <option value="0">All time</option>
            </select>
            <button id="refreshBtn" class="btn primary">Refresh</button>
            {% if auth_enabled %}
            <a href="/logout" class="btn">Sign Out</a>
            {% endif %}
        </div>
    </header>

    {% if not auth_enabled %}
    <div class="notice">
        Dashboard is currently open without a password. Set <code>DASHBOARD_PASSWORD=your-secret</code> in <code>.env</code> and restart to protect it.
    </div>
    {% endif %}

    <div class="tabs">
        <button class="tab active" data-tab="overview">Overview</button>
        <button class="tab" data-tab="commands">Commands &amp; Live Feed</button>
        <button class="tab" data-tab="guilds">Servers</button>
        <button class="tab" data-tab="characters">Characters</button>
    </div>

    <!-- TAB 1: OVERVIEW -->
    <section id="tab-overview" class="panel active">
        <div class="kpi-grid">
            <div class="card">
                <div class="kpi-label">Active Servers</div>
                <div class="kpi-value" id="kpiGuilds">-</div>
                <div class="kpi-sub" id="kpiGuildsSub">-</div>
            </div>
            <div class="card">
                <div class="kpi-label">Characters</div>
                <div class="kpi-value" id="kpiChars">-</div>
                <div class="kpi-sub" id="kpiCharsSub">-</div>
            </div>
            <div class="card">
                <div class="kpi-label">Commands (24h)</div>
                <div class="kpi-value" id="kpiCmd24h">-</div>
                <div class="kpi-sub" id="kpiCmd7d">-</div>
            </div>
            <div class="card">
                <div class="kpi-label">Total Commands</div>
                <div class="kpi-value" id="kpiCmdTotal">-</div>
                <div class="kpi-sub" id="kpiUsers7d">-</div>
            </div>
            <div class="card">
                <div class="kpi-label">Slash Adoption</div>
                <div class="kpi-value" id="kpiSlashPct">-</div>
                <div class="kpi-sub" id="kpiSlashSub">-</div>
            </div>
        </div>

        <div class="chart-grid">
            <div class="card">
                <h2>Daily Usage (Slash vs. Legacy ! vs. UI)</h2>
                <div class="chart-wrap"><canvas id="dailyChart"></canvas></div>
            </div>
            <div class="card">
                <h2>Interaction Breakdown</h2>
                <div class="chart-wrap"><canvas id="typeChart"></canvas></div>
            </div>
        </div>

        <div class="card">
            <h2>Playbook Popularity (Local ./adventures/)</h2>
            <div class="chart-wrap" style="height: 320px;"><canvas id="playbookChart"></canvas></div>
        </div>
    </section>

    <!-- TAB 2: COMMANDS & LIVE FEED -->
    <section id="tab-commands" class="panel">
        <div class="two-col">
            <div class="card">
                <h2>Top Commands</h2>
                <div style="overflow-x:auto;">
                    <table>
                        <thead><tr><th>Command</th><th>Type</th><th>Count</th></tr></thead>
                        <tbody id="topCommandsBody"></tbody>
                    </table>
                </div>
            </div>
            <div class="card">
                <h2>Recent Activity</h2>
                <div class="filter-row">
                    <select id="feedTypeFilter">
                        <option value="all">All types</option>
                        <option value="slash">Slash (/)</option>
                        <option value="prefix">Legacy (!)</option>
                        <option value="component">UI Buttons / Menus</option>
                        <option value="modal">Modals</option>
                    </select>
                    <input id="feedSearch" type="text" placeholder="Filter by command, server, or user..." style="flex:1; min-width:200px;">
                </div>
                <div style="overflow-x:auto; max-height: 540px; overflow-y:auto;">
                    <table>
                        <thead><tr><th>Time (UTC)</th><th>Type</th><th>Command</th><th>Server</th><th>Channel</th><th>User</th><th>Details</th></tr></thead>
                        <tbody id="recentFeedBody"></tbody>
                    </table>
                </div>
            </div>
        </div>
    </section>

    <!-- TAB 3: SERVERS -->
    <section id="tab-guilds" class="panel">
        <div class="card">
            <h2>Discord Servers</h2>
            <div class="filter-row">
                <input id="guildQuickFilter" type="text" placeholder="Quick search servers..." style="min-width:260px;">
            </div>
            <div id="guildsGrid" class="ag-theme-alpine grid-box"></div>
        </div>
    </section>

    <!-- TAB 4: CHARACTERS -->
    <section id="tab-characters" class="panel">
        <div class="card">
            <h2>Character Database (Live from ./adventures/)</h2>
            <div class="filter-row">
                <input id="charQuickFilter" type="text" placeholder="Quick search characters, players, playbooks, servers..." style="min-width:320px;">
            </div>
            <div id="charsGrid" class="ag-theme-alpine grid-box"></div>
        </div>
    </section>

    <div class="api-links">
        <span>JSON API endpoints (reusable in scripts or other apps):</span>
        <a href="/api/overview" target="_blank">/api/overview</a>
        <a href="/api/guilds" target="_blank">/api/guilds</a>
        <a href="/api/commands" target="_blank">/api/commands</a>
        <a href="/api/characters" target="_blank">/api/characters</a>
    </div>
</div>

<script>
    let dailyChart = null;
    let typeChart = null;
    let playbookChart = null;
    let guildsGridApi = null;
    let charsGridApi = null;
    let recentEventsCache = [];

    function esc(str) {
        return String(str ?? '').replace(/[&<>"']/g, s => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[s]));
    }

    function typePill(t) {
        const cls = {slash:'pill-slash', prefix:'pill-prefix', component:'pill-component', modal:'pill-modal'}[t] || 'pill-slash';
        return `<span class="pill ${cls}">${esc(t)}</span>`;
    }

    // Tab switching
    document.querySelectorAll('.tab').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.tab').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
            btn.classList.add('active');
            document.getElementById('tab-' + btn.dataset.tab).classList.add('active');
        });
    });

    function initGrids() {
        guildsGridApi = agGrid.createGrid(document.getElementById('guildsGrid'), {
            columnDefs: [
                { field: 'name', headerName: 'Server', filter: true, sortable: true, flex: 2 },
                { field: 'active', headerName: 'Active', filter: true, sortable: true, width: 105, valueFormatter: p => p.value ? 'Yes' : 'Left' },
                { field: 'member_count', headerName: 'Members', filter: 'agNumberColumnFilter', sortable: true, width: 120 },
                { field: 'characters', headerName: 'Characters', filter: 'agNumberColumnFilter', sortable: true, width: 125 },
                { field: 'total_commands', headerName: 'Commands', filter: 'agNumberColumnFilter', sortable: true, width: 125 },
                { field: 'last_command_at', headerName: 'Last Activity (UTC)', filter: true, sortable: true, flex: 1.3 },
                { field: 'guild_id', headerName: 'Guild ID', filter: true, flex: 1.2 },
            ],
            defaultColDef: { resizable: true, minWidth: 90 },
            pagination: true,
            paginationPageSize: 25,
            rowData: [],
        });

        charsGridApi = agGrid.createGrid(document.getElementById('charsGrid'), {
            columnDefs: [
                { field: 'guild_name', headerName: 'Server', filter: true, sortable: true, flex: 1.4 },
                { field: 'channel_name', headerName: 'Channel', filter: true, sortable: true, flex: 1.2 },
                { field: 'player_name', headerName: 'Player', filter: true, sortable: true, flex: 1.1 },
                { field: 'character_name', headerName: 'Character', filter: true, sortable: true, flex: 1.2 },
                { field: 'playbook', headerName: 'Playbook', filter: true, sortable: true, flex: 1 },
                { field: 'interactions', headerName: 'Interactions', filter: 'agNumberColumnFilter', sortable: true, sort: 'desc', width: 125 },
                { field: 'last_interaction_at', headerName: 'Last Active (UTC)', filter: true, sortable: true, flex: 1.2 },
                { field: 'potential', headerName: 'Potential', filter: 'agNumberColumnFilter', sortable: true, width: 105 },
                { field: 'pending_advancements', headerName: 'Adv.', filter: 'agNumberColumnFilter', sortable: true, width: 85 },
                { field: 'conditions_marked', headerName: 'Cond.', filter: 'agNumberColumnFilter', sortable: true, width: 90 },
                { field: 'last_updated', headerName: 'Sheet Saved (UTC)', filter: true, sortable: true, flex: 1.1 },
            ],
            defaultColDef: { resizable: true, minWidth: 80 },
            pagination: true,
            paginationPageSize: 25,
            rowData: [],
        });

        document.getElementById('guildQuickFilter').addEventListener('input', e => {
            guildsGridApi.setGridOption('quickFilterText', e.target.value);
        });
        document.getElementById('charQuickFilter').addEventListener('input', e => {
            charsGridApi.setGridOption('quickFilterText', e.target.value);
        });
    }

    function renderRecentFeed() {
        const typeVal = document.getElementById('feedTypeFilter').value;
        const q = document.getElementById('feedSearch').value.toLowerCase();
        const filtered = recentEventsCache.filter(ev => {
            if (typeVal !== 'all' && ev.command_type !== typeVal) return false;
            if (q) {
                const hay = `${ev.command_name} ${ev.guild_name} ${ev.channel_name} ${ev.user_name} ${ev.details}`.toLowerCase();
                if (!hay.includes(q)) return false;
            }
            return true;
        });
        const body = document.getElementById('recentFeedBody');
        if (!filtered.length) {
            body.innerHTML = '<tr><td colspan="7" style="color:#94a3b8;text-align:center;">No matching events yet.</td></tr>';
            return;
        }
        body.innerHTML = filtered.map(ev => `
            <tr>
                <td class="mono">${esc(ev.timestamp.replace('T', ' ').replace('Z', ''))}</td>
                <td>${typePill(ev.command_type)}</td>
                <td class="mono">${esc(ev.command_name)}</td>
                <td>${esc(ev.guild_name)}</td>
                <td class="mono">${ev.channel_name ? '#' + esc(ev.channel_name) : ''}</td>
                <td>${esc(ev.user_name)}</td>
                <td class="mono" style="color:#94a3b8; max-width:260px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;" title="${esc(ev.details)}">${esc(ev.details)}</td>
            </tr>
        `).join('');
    }

    function renderCharts(overview, commands) {
        const commonText = '#cbd5e1';
        const gridColor = 'rgba(148,163,184,0.12)';

        if (dailyChart) dailyChart.destroy();
        dailyChart = new Chart(document.getElementById('dailyChart'), {
            type: 'bar',
            data: {
                labels: commands.daily.dates,
                datasets: [
                    { label: 'Slash (/)', data: commands.daily.slash, backgroundColor: '#38bdf8' },
                    { label: 'Legacy (!)', data: commands.daily.prefix, backgroundColor: '#f59e0b' },
                    { label: 'UI Buttons/Menus', data: commands.daily.component, backgroundColor: '#a78bfa' },
                    { label: 'Modals', data: commands.daily.modal, backgroundColor: '#fb7185' },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: { stacked: true, ticks: { color: commonText, maxTicksLimit: 10 }, grid: { color: gridColor } },
                    y: { stacked: true, beginAtZero: true, ticks: { color: commonText, precision: 0 }, grid: { color: gridColor } },
                },
                plugins: { legend: { labels: { color: commonText } } },
            },
        });

        const ct = overview.command_types;
        if (typeChart) typeChart.destroy();
        typeChart = new Chart(document.getElementById('typeChart'), {
            type: 'doughnut',
            data: {
                labels: ['Slash (/)', 'Legacy (!)', 'UI Buttons/Menus', 'Modals'],
                datasets: [{
                    data: [ct.slash, ct.prefix, ct.component, ct.modal],
                    backgroundColor: ['#38bdf8', '#f59e0b', '#a78bfa', '#fb7185'],
                    borderWidth: 0,
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { position: 'bottom', labels: { color: commonText } } },
            },
        });

        const pbEntries = Object.entries(overview.playbooks || {}).slice(0, 15);
        if (playbookChart) playbookChart.destroy();
        playbookChart = new Chart(document.getElementById('playbookChart'), {
            type: 'bar',
            data: {
                labels: pbEntries.map(e => e[0]),
                datasets: [{
                    label: 'Characters',
                    data: pbEntries.map(e => e[1]),
                    backgroundColor: '#38bdf8',
                    borderRadius: 4,
                }],
            },
            options: {
                indexAxis: 'y',
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: { beginAtZero: true, ticks: { color: commonText, precision: 0 }, grid: { color: gridColor } },
                    y: { ticks: { color: commonText }, grid: { display: false } },
                },
                plugins: { legend: { display: false } },
            },
        });
    }

    async function loadAll() {
        const days = document.getElementById('daysSelect').value;
        const [overview, commands, guilds, chars] = await Promise.all([
            fetch('/api/overview').then(r => r.json()),
            fetch(`/api/commands?days=${days}&limit=100`).then(r => r.json()),
            fetch('/api/guilds').then(r => r.json()),
            fetch('/api/characters').then(r => r.json()),
        ]);

        // Status badge
        const st = overview.bot_status || {};
        const statusEl = document.getElementById('statusBadge');
        if (st.online) {
            statusEl.innerHTML = `<span class="dot online"></span> ${esc(st.bot_name || 'Maddie Bot')} Online`;
        } else {
            statusEl.innerHTML = `<span class="dot offline"></span> ${esc(st.bot_name || 'Maddie Bot')} Offline / Waiting`;
        }
        const latEl = document.getElementById('latencyBadge');
        if (st.latency_ms !== undefined) {
            latEl.style.display = 'inline-flex';
            latEl.textContent = `${st.latency_ms} ms • ${st.slash_command_count || 0} slash cmds`;
        }

        // KPIs
        const k = overview.kpis;
        document.getElementById('kpiGuilds').textContent = k.active_guilds.toLocaleString();
        document.getElementById('kpiGuildsSub').textContent = `${k.active_guilds_7d} active in last 7d • ${k.total_members.toLocaleString()} members`;
        document.getElementById('kpiChars').textContent = k.total_characters.toLocaleString();
        document.getElementById('kpiCharsSub').textContent = `Across ${k.active_channels.toLocaleString()} channels`;
        document.getElementById('kpiCmd24h').textContent = k.commands_24h.toLocaleString();
        document.getElementById('kpiCmd7d').textContent = `${k.commands_7d.toLocaleString()} in last 7 days`;
        document.getElementById('kpiCmdTotal').textContent = k.total_commands.toLocaleString();
        document.getElementById('kpiUsers7d').textContent = `${k.active_users_7d.toLocaleString()} active users (7d)`;

        const slashCnt = overview.command_types.slash;
        const prefixCnt = overview.command_types.prefix;
        const slashDenom = slashCnt + prefixCnt;
        const pct = slashDenom > 0 ? Math.round((slashCnt / slashDenom) * 100) : 0;
        document.getElementById('kpiSlashPct').textContent = slashDenom > 0 ? `${pct}%` : '—';
        document.getElementById('kpiSlashSub').textContent = `${slashCnt.toLocaleString()} slash vs ${prefixCnt.toLocaleString()} legacy (!)`;

        // Charts
        renderCharts(overview, commands);

        // Top commands
        const topBody = document.getElementById('topCommandsBody');
        if (!commands.top_commands.length) {
            topBody.innerHTML = '<tr><td colspan="3" style="color:#94a3b8;text-align:center;">No commands recorded yet.</td></tr>';
        } else {
            topBody.innerHTML = commands.top_commands.map(c => `
                <tr>
                    <td class="mono">${esc(c.command_name)}</td>
                    <td>${typePill(c.command_type)}</td>
                    <td><strong>${c.count.toLocaleString()}</strong></td>
                </tr>
            `).join('');
        }

        // Recent feed
        recentEventsCache = commands.recent || [];
        renderRecentFeed();

        // Grids
        guildsGridApi.setGridOption('rowData', guilds.guilds || []);
        charsGridApi.setGridOption('rowData', chars.characters || []);
    }

    document.addEventListener('DOMContentLoaded', () => {
        initGrids();
        loadAll();
        document.getElementById('refreshBtn').addEventListener('click', loadAll);
        document.getElementById('daysSelect').addEventListener('change', loadAll);
        document.getElementById('feedTypeFilter').addEventListener('change', renderRecentFeed);
        document.getElementById('feedSearch').addEventListener('input', renderRecentFeed);
    });
</script>
</body>
</html>
"""


@app.route("/login", methods=["GET", "POST"])
def login():
    if not DASHBOARD_PASSWORD:
        return redirect(url_for("index"))
    error = None
    if request.method == "POST":
        pw = request.form.get("password", "")
        if _password_matches(pw):
            session["authed"] = True
            return redirect(url_for("index"))
        error = "Incorrect password."
    return render_template_string(LOGIN_TEMPLATE, error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@require_auth(api=False)
def index():
    return render_template_string(DASHBOARD_TEMPLATE, auth_enabled=bool(DASHBOARD_PASSWORD))


@app.route("/api/overview")
@require_auth(api=True)
def api_overview():
    return jsonify(stats_db.get_overview_stats())


@app.route("/api/guilds")
@require_auth(api=True)
def api_guilds():
    guilds = stats_db.get_guilds_stats()
    return jsonify({"count": len(guilds), "guilds": guilds})


@app.route("/api/commands")
@require_auth(api=True)
def api_commands():
    try:
        raw_days = int(request.args.get("days", 30))
        days = 0 if raw_days == 0 else max(1, min(3650, raw_days))
    except ValueError:
        days = 30
    try:
        limit = max(1, min(500, int(request.args.get("limit", 50))))
    except ValueError:
        limit = 50
    return jsonify(stats_db.get_command_stats(days=days, recent_limit=limit))


@app.route("/api/characters")
@require_auth(api=True)
def api_characters():
    return jsonify(stats_db.get_characters_stats())


if __name__ == "__main__":
    stats_db.init_db()
    port = int(os.getenv("DASHBOARD_PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
