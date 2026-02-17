#!/usr/bin/env python3
"""
Autonomous Workers Dashboard Generator

Reads jobs.json and produces a self-contained HTML dashboard
with inline CSS + JS. No external dependencies.

Usage:
    python .autonomous-workers/dashboard/dashboard.py
    python dashboard/dashboard.py  (from source repo)
"""

import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime, timezone
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
# When installed: .autonomous-workers/dashboard/ -> data is at .autonomous-workers/data/
# When running from source: dashboard/ -> data is at data/
_DATA_DIR = SCRIPT_DIR.parent / "data"
if not _DATA_DIR.exists():
    _DATA_DIR = SCRIPT_DIR / "data"
JOBS_PATH = _DATA_DIR / "jobs.json"
OUTPUT_PATH = _DATA_DIR / "dashboard.html"
REPO_NAME = SCRIPT_DIR.parent.parent.name  # e.g. "zre-projects", "ak-gtd"

STATUS_COLORS = {
    "running": "#3b82f6",
    "completed": "#22c55e",
    "merged": "#a855f7",
    "abandoned": "#6b7280",
    "failed": "#ef4444",
    "pending": "#f59e0b",
}

STATUS_ORDER = ["running", "completed", "merged", "abandoned", "failed"]


class DashboardGenerator:
    def __init__(self, jobs_path=JOBS_PATH, output_path=OUTPUT_PATH):
        self.jobs_path = Path(jobs_path)
        self.output_path = Path(output_path)
        self.data = None
        self.jobs = []
        self.stats = {}

    def load_data(self):
        with open(self.jobs_path) as f:
            self.data = json.load(f)
        raw = self.data.get("jobs", {})
        self.jobs = []
        known_personas = set()
        for job in raw.values():
            p = job.get("persona", "")
            if p and len(p) < 30:
                known_personas.add(p)
        for jid, job in raw.items():
            job["id"] = job.get("id", jid)
            # Fix swapped persona/task fields
            if job.get("persona") and job["persona"] not in known_personas:
                job["persona"], job["task"] = job.get("task", "unknown"), job["persona"]
            job["duration_min"] = self._compute_duration(job)
            self.jobs.append(job)
        self.jobs.sort(key=lambda j: j.get("created_at") or "", reverse=True)

    def _compute_duration(self, job):
        start = job.get("started_at") or job.get("created_at")
        end = job.get("ended_at") or job.get("merged_at")
        if not start:
            return None
        try:
            t0 = datetime.fromisoformat(start.replace("Z", "+00:00"))
            if end:
                t1 = datetime.fromisoformat(end.replace("Z", "+00:00"))
            elif job.get("status") == "running":
                t1 = datetime.now(timezone.utc)
            else:
                return None
            return max(0, (t1 - t0).total_seconds() / 60)
        except (ValueError, TypeError):
            return None

    def compute_stats(self):
        total = len(self.jobs)
        by_status = {}
        for j in self.jobs:
            s = j.get("status", "unknown")
            by_status[s] = by_status.get(s, 0) + 1

        running = by_status.get("running", 0)
        completed = by_status.get("completed", 0)
        merged = by_status.get("merged", 0)
        abandoned = by_status.get("abandoned", 0)
        failed = by_status.get("failed", 0)
        finished = completed + merged + abandoned + failed
        success_rate = ((completed + merged) / finished * 100) if finished else 0
        abandon_rate = (abandoned / finished * 100) if finished else 0

        personas = {}
        for j in self.jobs:
            p = j.get("persona", "unknown")
            personas[p] = personas.get(p, 0) + 1

        total_commits = sum(j.get("commits", 0) for j in self.jobs)

        durations = [j["duration_min"] for j in self.jobs if j["duration_min"] is not None]
        avg_duration = sum(durations) / len(durations) if durations else 0

        self.stats = {
            "total": total,
            "running": running,
            "completed": completed,
            "merged": merged,
            "abandoned": abandoned,
            "failed": failed,
            "success_rate": round(success_rate, 1),
            "abandon_rate": round(abandon_rate, 1),
            "by_status": by_status,
            "personas": personas,
            "total_commits": total_commits,
            "avg_duration": round(avg_duration, 1),
        }

    def render_html(self):
        status_colors_json = json.dumps(STATUS_COLORS)
        return HTML_TEMPLATE.replace("{{STATUS_COLORS}}", status_colors_json).replace("{REPO_NAME}", REPO_NAME)

    def get_data(self):
        """Re-read jobs.json and return fresh data payload."""
        self.load_data()
        self.compute_stats()
        return {"jobs": self.jobs, "stats": self.stats}

    def save_static(self):
        """Generate a static HTML file (legacy mode)."""
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        html = self.render_html()
        self.output_path.write_text(html, encoding="utf-8")
        print(f"Dashboard generated: {self.output_path}")


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Autonomous Workers — {REPO_NAME}</title>
<style>
:root {
  --bg: #101014; --surface: #18181c; --surface2: #1f1f25; --border: #27272e;
  --text: #dcdce4; --text2: #8e8ea0; --text3: #56566a;
  --accent: #6366f1; --accent2: #818cf8;
  --green: #34d399; --purple: #a78bfa; --gray: #52525e; --red: #f87171; --amber: #fbbf24; --blue: #60a5fa;
  --mono: 'SF Mono', 'Cascadia Code', 'Fira Code', 'JetBrains Mono', ui-monospace, monospace;
  --sans: -apple-system, BlinkMacSystemFont, 'Inter', 'Segoe UI', system-ui, sans-serif;
  --radius: 8px;
}
@media (prefers-color-scheme: light) {
  :root {
    --bg: #fafafa; --surface: #fff; --surface2: #f4f4f5; --border: #e4e4e7;
    --text: #18181b; --text2: #71717a; --text3: #a1a1aa;
    --accent: #4f46e5; --accent2: #6366f1;
  }
}
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: var(--sans); background: var(--bg); color: var(--text); line-height: 1.5; padding: 32px 40px; max-width: 1360px; margin: 0 auto; font-size: 14px; -webkit-font-smoothing: antialiased; }
.header { margin-bottom: 32px; }
.header h1 { font-size: 20px; font-weight: 600; letter-spacing: -0.02em; }
.header p { color: var(--text3); font-size: 12px; margin-top: 2px; }
.section { margin-bottom: 36px; }
.section-title { font-size: 11px; font-weight: 600; color: var(--text3); letter-spacing: 0.06em; text-transform: uppercase; margin-bottom: 12px; }

/* Cards */
.cards { display: grid; grid-template-columns: repeat(6, 1fr); gap: 1px; background: var(--border); border-radius: var(--radius); overflow: hidden; }
.card { background: var(--surface); padding: 16px 20px; }
.card-label { font-size: 11px; color: var(--text3); letter-spacing: 0.02em; margin-bottom: 6px; }
.card-value { font-size: 28px; font-weight: 600; font-family: var(--mono); letter-spacing: -0.03em; line-height: 1; }
.card-value.green { color: var(--green); } .card-value.blue { color: var(--blue); }
.card-value.purple { color: var(--purple); } .card-value.amber { color: var(--amber); }
.card-value.red { color: var(--red); } .card-value.gray { color: var(--gray); }
@keyframes pulse { 0%,100%{opacity:1} 50%{opacity:.4} }
.pulse { animation: pulse 2s ease-in-out infinite; }

/* Status bars */
.bar-chart { display: flex; flex-direction: column; gap: 5px; }
.bar-row { display: flex; align-items: center; font-size: 12px; }
.bar-label { width: 100px; color: var(--text3); }
.bar-track { flex: 1; background: var(--surface2); border-radius: 3px; height: 20px; overflow: hidden; }
.bar-fill { height: 100%; border-radius: 3px; display: flex; align-items: center; padding-left: 8px; font-size: 11px; font-weight: 600; color: #fff; font-family: var(--mono); }
.bar-pct { width: 48px; text-align: right; color: var(--text3); font-family: var(--mono); font-size: 11px; margin-left: 8px; }

/* Status line */
.status-line { font-size: 13px; color: var(--text2); line-height: 1.6; margin-top: 6px; }
.status-line strong { color: var(--text); font-weight: 600; }
.status-line .hl-review { color: var(--green); font-weight: 600; }
.status-line .hl-running { color: var(--blue); font-weight: 600; }

/* Needs review */
.review-card { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 14px 18px; margin-bottom: 8px; border-left: 3px solid var(--green); }
.review-card .rc-top { display: flex; align-items: flex-start; gap: 12px; }
.review-card .rc-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--green); flex-shrink: 0; margin-top: 5px; }
.review-card .rc-body { flex: 1; min-width: 0; }
.review-card .rc-id { font-family: var(--mono); font-size: 11px; color: var(--green); font-weight: 600; }
.review-card .rc-task { font-size: 13px; margin: 2px 0 6px; }
.review-card .rc-meta { color: var(--text3); font-size: 11px; display: flex; gap: 14px; flex-wrap: wrap; }
.review-card .rc-actions { display: flex; gap: 6px; flex-shrink: 0; align-self: center; }
/* Summary & output viewer */
.rc-summary { margin-top: 10px; }
.rc-conclusion { padding: 8px 12px; font-size: 12px; color: var(--text2); line-height: 1.6; }
.rc-conclusion strong { color: var(--text); }
.rc-conclusion code { font-family: var(--mono); font-size: 11px; background: var(--surface2); padding: 1px 5px; border-radius: 3px; color: var(--accent2); }
.rc-output-toggle { display: flex; align-items: center; gap: 8px; padding: 6px 0; cursor: pointer; user-select: none; }
.rc-output-toggle:hover .rc-output-fname { color: var(--accent2); }
.rc-output-arrow { font-size: 10px; color: var(--text3); transition: transform 0.15s; }
.rc-output-arrow.open { transform: rotate(90deg); }
.rc-output-fname { font-family: var(--mono); font-size: 11px; color: var(--text2); font-weight: 500; transition: color 0.1s; }
.rc-output-viewer { background: var(--surface2); border-radius: 6px; padding: 16px 20px; max-height: 500px; overflow-y: auto; font-size: 12px; line-height: 1.7; color: var(--text); display: none; }
.rc-output-viewer.open { display: block; }
.rc-output-viewer .out-h1 { font-size: 16px; font-weight: 700; color: var(--text); margin: 0 0 10px; padding-bottom: 6px; border-bottom: 2px solid var(--border); }
.rc-output-viewer .out-h2 { font-size: 14px; font-weight: 600; color: var(--text); margin: 16px 0 6px; padding-bottom: 3px; border-bottom: 1px solid var(--border); }
.rc-output-viewer .out-h3 { font-size: 12px; font-weight: 600; color: var(--accent2); margin: 12px 0 4px; }
.rc-output-viewer .out-h4 { font-size: 11px; font-weight: 600; color: var(--text2); margin: 10px 0 3px; }
.rc-output-viewer .out-li { padding: 1px 0 1px 16px; position: relative; color: var(--text2); }
.rc-output-viewer .out-li::before { content: "\2022"; position: absolute; left: 4px; color: var(--text3); }
.rc-output-viewer .out-li-indent { padding-left: 32px; }
.rc-output-viewer .out-ol { padding: 1px 0 1px 16px; position: relative; color: var(--text2); }
.rc-output-viewer .out-ol .ol-num { position: absolute; left: 0; color: var(--text3); font-family: var(--mono); font-size: 11px; }
.rc-output-viewer .out-p { margin: 4px 0; color: var(--text2); }
.rc-output-viewer .out-hr { border: none; border-top: 1px solid var(--border); margin: 12px 0; }
.rc-output-viewer .out-table { width: 100%; border-collapse: collapse; margin: 8px 0; font-size: 11px; }
.rc-output-viewer .out-table th { text-align: left; padding: 4px 8px; border-bottom: 2px solid var(--border); color: var(--text); font-weight: 600; font-size: 10px; text-transform: uppercase; letter-spacing: 0.03em; }
.rc-output-viewer .out-table td { padding: 3px 8px; border-bottom: 1px solid var(--border); color: var(--text2); }
.rc-output-viewer .out-table tr:hover td { background: var(--bg); }
.rc-output-viewer strong { color: var(--text); font-weight: 600; }
.rc-output-viewer code { font-family: var(--mono); font-size: 11px; background: var(--bg); padding: 1px 5px; border-radius: 3px; color: var(--accent2); }
.rc-output-viewer .out-empty { color: var(--text3); }
.active-summary { margin: 8px 0; padding: 8px 12px; background: var(--surface2); border-radius: 6px; border-left: 2px solid var(--blue); font-size: 11px; color: var(--text2); line-height: 1.5; max-height: 60px; overflow: hidden; }

/* Active */
.active-card { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 16px 20px; margin-bottom: 8px; border-left: 3px solid var(--accent); }
.active-card .job-id { font-family: var(--mono); font-size: 12px; color: var(--accent2); font-weight: 600; }
.active-card .task-desc { margin: 4px 0 8px; font-size: 13px; }
.active-card .meta { color: var(--text3); font-size: 11px; display: flex; gap: 16px; margin-bottom: 10px; }
.live-empty { color: var(--text3); font-size: 12px; font-style: italic; }
.health-indicator { display: inline-flex; align-items: center; gap: 5px; font-size: 10px; font-family: var(--mono); font-weight: 500; margin-left: 12px; }
.health-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
.health-dot.active { background: var(--green); animation: pulse 2s ease-in-out infinite; }
.health-dot.thinking { background: var(--amber); }
.health-dot.stale { background: var(--red); }
.health-dot.unknown { background: var(--gray); }
.health-label { text-transform: uppercase; letter-spacing: 0.04em; }
.health-label.active { color: var(--green); }
.health-label.thinking { color: var(--amber); }
.health-label.stale { color: var(--red); }
.health-label.unknown { color: var(--gray); }
.log-toggle { background: none; border: 1px solid var(--border); color: var(--text3); border-radius: 4px; padding: 3px 8px; font-size: 10px; cursor: pointer; font-family: var(--mono); transition: all 0.1s; }
.log-toggle:hover { color: var(--text); border-color: var(--text2); }
.log-toggle.on { color: var(--accent2); border-color: var(--accent); }
.log-viewer { margin-top: 8px; background: var(--surface2); border-radius: 6px; padding: 16px 18px; max-height: 400px; min-height: 60px; overflow-y: auto; font-size: 12px; line-height: 1.7; color: var(--text); display: none; }
.log-viewer.open { display: block; }
.log-viewer .log-h2 { font-size: 14px; font-weight: 600; color: var(--text); margin: 12px 0 6px; padding-bottom: 4px; border-bottom: 1px solid var(--border); }
.log-viewer .log-h2:first-child { margin-top: 0; }
.log-viewer .log-h3 { font-size: 12px; font-weight: 600; color: var(--accent2); margin: 10px 0 4px; }
.log-viewer .log-li { padding: 1px 0 1px 16px; position: relative; color: var(--text2); }
.log-viewer .log-li::before { content: "\2022"; position: absolute; left: 4px; color: var(--text3); }
.log-viewer .log-ol { padding: 1px 0 1px 16px; position: relative; color: var(--text2); }
.log-viewer .log-ol .ol-num { position: absolute; left: 0; color: var(--text3); font-family: var(--mono); font-size: 11px; }
.log-viewer .log-p { margin: 4px 0; color: var(--text2); }
.log-viewer .log-empty { margin: 2px 0; }
.log-viewer code { font-family: var(--mono); font-size: 11px; background: var(--bg); padding: 1px 5px; border-radius: 3px; color: var(--accent2); }
.log-viewer strong { color: var(--text); font-weight: 600; }
.copy-btn { background: var(--surface2); border: 1px solid var(--border); color: var(--text2); border-radius: 4px; padding: 3px 8px; font-size: 11px; cursor: pointer; font-family: var(--mono); transition: all 0.1s; }
.copy-btn:hover { background: var(--border); color: var(--text); }
.copy-btn.copied { background: var(--green); color: #000; border-color: var(--green); }
.empty-state { color: var(--text3); font-size: 13px; padding: 20px; text-align: center; border: 1px dashed var(--border); border-radius: var(--radius); }

/* Timeline toolbar */
.tl-toolbar { display: flex; align-items: center; gap: 8px; margin-bottom: 12px; flex-wrap: wrap; }
.tl-zoom-group { display: flex; border: 1px solid var(--border); border-radius: 6px; overflow: hidden; }
.tl-zoom-btn { background: var(--surface); border: none; color: var(--text3); padding: 4px 12px; font-size: 11px; font-weight: 500; cursor: pointer; font-family: var(--sans); border-right: 1px solid var(--border); transition: all 0.1s; }
.tl-zoom-btn:last-child { border-right: none; }
.tl-zoom-btn:hover { color: var(--text); background: var(--surface2); }
.tl-zoom-btn.active { background: var(--accent); color: #fff; }
.tl-nav-btn { background: none; border: 1px solid var(--border); color: var(--text2); border-radius: 4px; padding: 3px 8px; cursor: pointer; font-size: 12px; transition: all 0.1s; }
.tl-nav-btn:hover { background: var(--surface2); color: var(--text); }
.tl-range-label { font-size: 12px; color: var(--text); font-weight: 500; min-width: 160px; text-align: center; font-family: var(--mono); }
.tl-sep { width: 1px; height: 18px; background: var(--border); margin: 0 2px; }
.tl-filter-label { font-size: 10px; color: var(--text3); letter-spacing: 0.05em; text-transform: uppercase; margin-right: 2px; }
.tl-chips { display: flex; gap: 4px; flex-wrap: wrap; }
.tl-chip { padding: 2px 8px; border-radius: 10px; font-size: 10px; font-weight: 600; cursor: pointer; border: 1px solid var(--border); background: transparent; color: var(--text3); text-transform: capitalize; transition: all 0.1s; user-select: none; }
.tl-chip:hover { border-color: var(--text2); color: var(--text2); }
.tl-chip.on { background: var(--accent); color: #fff; border-color: var(--accent); }
.tl-chip.status-chip.on { border-color: transparent; }

/* Timeline chart */
.timeline-container { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 16px 20px; overflow-x: auto; }
.timeline-axis { position: relative; height: 18px; margin-left: 90px; font-size: 10px; color: var(--text3); font-family: var(--mono); border-bottom: 1px solid var(--border); margin-bottom: 6px; min-width: 600px; }
.timeline-axis span { position: absolute; transform: translateX(-50%); white-space: nowrap; }
.timeline-axis span:first-child { transform: none; }
.timeline-axis span:last-child { transform: translateX(-100%); }
.tl-gridlines { position: absolute; top: 0; left: 0; right: 0; bottom: 0; pointer-events: none; }
.tl-gridline { position: absolute; top: 0; bottom: 0; width: 1px; background: var(--border); opacity: 0.35; }
.tl-now-line { position: absolute; top: 0; bottom: 0; width: 1.5px; background: var(--red); opacity: 0.5; }
.swim-lane { display: flex; align-items: flex-start; min-height: 28px; margin-bottom: 2px; min-width: 600px; }
.lane-label { width: 90px; flex-shrink: 0; font-size: 11px; color: var(--text2); text-transform: capitalize; font-weight: 600; padding-top: 4px; }
.lane-track { flex: 1; position: relative; }
.lane-bar { position: absolute; height: 16px; border-radius: 3px; cursor: pointer; opacity: 0.8; transition: opacity 0.1s; min-width: 3px; }
.lane-bar:hover { opacity: 1; z-index: 10; }
.tl-empty { color: var(--text3); font-size: 12px; padding: 16px; text-align: center; }

/* Period summary table */
.period-summary { margin-top: 12px; }
.ps-table { width: 100%; border-collapse: collapse; font-size: 12px; }
.ps-table th { text-align: left; padding: 6px 12px; font-size: 10px; color: var(--text3); font-weight: 600; letter-spacing: 0.04em; text-transform: uppercase; border-bottom: 1px solid var(--border); }
.ps-table td { padding: 5px 12px; border-bottom: 1px solid var(--border); color: var(--text2); }
.ps-table td:first-child { color: var(--text); text-transform: capitalize; font-weight: 500; }
.ps-table .num { font-family: var(--mono); font-size: 11px; text-align: right; }
.ps-table tr.total td { font-weight: 600; color: var(--text); border-top: 2px solid var(--border); border-bottom: none; }
.ps-badges { display: flex; gap: 3px; }
.ps-mini-badge { font-size: 9px; padding: 1px 5px; border-radius: 8px; font-weight: 600; font-family: var(--mono); }
.ps-work { margin-top: 14px; display: grid; gap: 10px; }
.ps-agent-block { background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 10px 14px; }
.ps-agent-header { font-size: 11px; font-weight: 600; text-transform: capitalize; color: var(--text); margin-bottom: 6px; display: flex; align-items: center; gap: 6px; }
.ps-agent-header .ps-count { font-size: 9px; font-weight: 500; color: var(--text3); font-family: var(--mono); }
.ps-task-list { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 3px; }
.ps-task-item { display: flex; align-items: flex-start; gap: 8px; font-size: 11px; color: var(--text2); line-height: 1.4; padding: 2px 0; }
.ps-task-dot { width: 6px; height: 6px; border-radius: 50%; flex-shrink: 0; margin-top: 4px; }
.ps-task-desc { flex: 1; }
.ps-task-meta { font-family: var(--mono); font-size: 10px; color: var(--text3); white-space: nowrap; flex-shrink: 0; }
.ps-status-group { margin-top: 6px; padding-top: 6px; border-top: 1px solid var(--border); }
.ps-status-group:first-child { margin-top: 0; padding-top: 0; border-top: none; }
.ps-status-label { font-size: 10px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; margin-bottom: 4px; display: flex; align-items: center; gap: 6px; }
.ps-status-hint { font-weight: 400; text-transform: none; letter-spacing: 0; color: var(--text3); font-size: 10px; }
.ps-action { font-size: 9px; font-family: var(--mono); font-weight: 600; padding: 1px 6px; border-radius: 4px; cursor: pointer; flex-shrink: 0; border: 1px solid var(--green); color: var(--green); background: transparent; transition: background 0.15s, color 0.15s; }
.ps-action:hover { background: var(--green); color: #fff; }
.ps-action.copied { border-color: var(--text3); color: var(--text3); }
.legend { display: flex; flex-wrap: wrap; gap: 4px 16px; margin-top: 8px; }
.legend-item { display: flex; align-items: center; gap: 5px; font-size: 11px; color: var(--text3); }
.legend-dot { width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; }
.legend-label { font-weight: 500; color: var(--text2); }
.legend-desc { }

/* Tooltip */
#tl-tooltip { display: none; position: fixed; background: var(--surface); border: 1px solid var(--border); border-radius: 6px; padding: 10px 14px; font-size: 12px; z-index: 9999; box-shadow: 0 8px 32px rgba(0,0,0,0.35); pointer-events: none; line-height: 1.5; max-width: 340px; }
#tl-tooltip .tt-id { font-family: var(--mono); font-weight: 600; font-size: 11px; color: var(--accent2); margin-bottom: 2px; }
#tl-tooltip .tt-task { color: var(--text); white-space: normal; word-break: break-word; font-size: 12px; }
#tl-tooltip .tt-meta { color: var(--text3); font-size: 10px; font-family: var(--mono); margin-top: 4px; }

/* History table */
.filters { display: flex; gap: 8px; margin-bottom: 10px; flex-wrap: wrap; align-items: center; }
.filters select, .filters input { background: var(--surface); border: 1px solid var(--border); color: var(--text); border-radius: 6px; padding: 5px 10px; font-size: 12px; font-family: var(--sans); }
.filters input { flex: 1; min-width: 160px; }
.filters input::placeholder { color: var(--text3); }
.filters select { min-width: 110px; }
table { width: 100%; border-collapse: collapse; font-size: 12px; }
thead th { text-align: left; padding: 8px 12px; border-bottom: 1px solid var(--border); color: var(--text3); font-weight: 600; cursor: pointer; white-space: nowrap; user-select: none; font-size: 10px; letter-spacing: 0.04em; text-transform: uppercase; }
thead th:hover { color: var(--text2); }
thead th .sort-arrow { margin-left: 3px; font-size: 9px; }
tbody tr { border-bottom: 1px solid var(--border); cursor: pointer; transition: background 0.08s; }
tbody tr:hover { background: var(--surface2); }
tbody td { padding: 7px 12px; vertical-align: top; }
.status-badge { display: inline-block; padding: 1px 7px; border-radius: 8px; font-size: 10px; font-weight: 600; text-transform: capitalize; }
.task-cell { max-width: 320px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.details-row { display: none; }
.details-row.open { display: table-row; }
.details-row td { padding: 12px 16px; background: var(--surface2); font-size: 12px; line-height: 1.7; }
.details-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 4px 20px; }
.details-grid dt { color: var(--text3); font-size: 10px; text-transform: uppercase; letter-spacing: 0.03em; }
.details-grid dd { margin-bottom: 6px; word-break: break-all; font-family: var(--mono); font-size: 11px; }
.prompt-text { max-height: 100px; overflow-y: auto; white-space: pre-wrap; font-family: var(--mono); font-size: 11px; background: var(--bg); padding: 10px; border-radius: 6px; margin-top: 6px; color: var(--text2); }
.footer-stats { display: flex; gap: 20px; padding: 10px 12px; color: var(--text3); font-size: 11px; font-family: var(--mono); border-top: 1px solid var(--border); }
@media (max-width: 900px) { .cards { grid-template-columns: repeat(3, 1fr); } body { padding: 16px; } }
@media (max-width: 600px) { .cards { grid-template-columns: repeat(2, 1fr); } }
</style>
</head>
<body>

<div class="header">
  <h1>Autonomous Workers <span style="color:var(--accent2);font-weight:400;font-size:14px">&mdash; {REPO_NAME}</span></h1>
  <p style="color:var(--text2);font-size:12px;margin:4px 0 10px;max-width:680px;line-height:1.5">Background Claude Code agents running in isolated git worktrees. Each worker operates on a dedicated branch &mdash; changes are reviewed and merged into main independently.</p>
  <p><button id="refresh-btn" class="copy-btn" onclick="loadData()" style="margin-right:6px">refresh</button> <span style="color:var(--text3);font-size:11px">Last updated: <span id="refresh-ts">-</span></span></p>
  <div id="status-line" class="status-line"></div>
  <div class="legend">
    <div class="legend-item"><span class="legend-dot" style="background:#3b82f6"></span><span class="legend-label">In Progress</span> &mdash; agent is actively working</div>
    <div class="legend-item"><span class="legend-dot" style="background:#22c55e"></span><span class="legend-label">Needs Review</span> &mdash; finished, changes ready for review</div>
    <div class="legend-item"><span class="legend-dot" style="background:#a855f7"></span><span class="legend-label">Done</span> &mdash; reviewed and merged into main</div>
    <div class="legend-item"><span class="legend-dot" style="background:#6b7280"></span><span class="legend-label">Discarded</span> &mdash; changes thrown away</div>
    <div class="legend-item"><span class="legend-dot" style="background:#ef4444"></span><span class="legend-label">Failed</span> &mdash; agent errored out</div>
  </div>
</div>

<div class="section"><div class="section-title">Live</div><div id="active"></div></div>
<div class="section"><div class="section-title">Needs Review</div><div id="needs-review"></div></div>
<div class="section"><div class="section-title">Recent Work</div><div id="timeline"></div></div>
<div class="section"><div class="section-title">Performance</div><div id="performance"></div></div>
<div class="section"><div class="section-title">All Jobs</div><div id="history"></div></div>
<div id="tl-tooltip"></div>

<script>
let JOBS = [];
let STATS = {};
const STATUS_COLORS = {{STATUS_COLORS}};
const STATUS_ORDER = ["running","completed","merged","abandoned","failed"];
const STATUS_LABELS = {"pending":"Queued","running":"In Progress","completed":"Needs Review","merged":"Done","abandoned":"Discarded","failed":"Failed"};
function statusLabel(s) { return STATUS_LABELS[s] || s; }
let _loading = false;

function fmtDuration(min) {
  if (min == null) return "-";
  if (min < 1) return "<1m";
  const h = Math.floor(min / 60), m = Math.round(min % 60);
  return h > 0 ? h + "h " + m + "m" : m + "m";
}
function fmtDate(iso) {
  if (!iso) return "-";
  const d = new Date(iso);
  const M = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
  return M[d.getMonth()] + " " + d.getDate() + ", " + String(d.getHours()).padStart(2,"0") + ":" + String(d.getMinutes()).padStart(2,"0");
}
function statusBadge(s) {
  const c = STATUS_COLORS[s] || "#888";
  return '<span class="status-badge" style="background:' + c + '18;color:' + c + '">' + statusLabel(s) + '</span>';
}
function escHtml(s) {
  if (!s) return "";
  return s.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
}

// --- Status line ---
function renderStatusLine() {
  const el = document.getElementById("status-line");
  const parts = [];
  if (STATS.completed > 0) parts.push('<span class="hl-review">' + STATS.completed + ' job' + (STATS.completed!==1?'s':'') + ' awaiting review</span>');
  else parts.push('No jobs awaiting review');
  if (STATS.running > 0) parts.push('<span class="hl-running">' + STATS.running + ' worker' + (STATS.running!==1?'s':'') + ' running</span>');
  else parts.push('No workers running');
  // recent period summary: merged in last 7 days
  const week = Date.now() - 7*864e5;
  const recent = JOBS.filter(j => j.status==='merged' && j.merged_at && new Date(j.merged_at).getTime()>week);
  const recentCommits = recent.reduce((a,j)=>a+(j.commits||0),0);
  if (recent.length) parts.push('Last 7 days: <strong>' + recent.length + ' done</strong>, ' + recentCommits + ' commits');
  // Count active lineage chains (root jobs that have children)
  const chains = JOBS.filter(j => (j.children||[]).length > 0 && !j.parent_id).length;
  if (chains > 0) parts.push(chains + ' lineage chain' + (chains!==1?'s':''));
  parts.push('<strong>' + STATS.total + '</strong> total jobs');
  el.innerHTML = parts.join(' &middot; ');
}

// --- Needs Review ---
function renderNeedsReview() {
  const el = document.getElementById("needs-review");
  const review = JOBS.filter(j => j.status === "completed");
  if (!review.length) { el.innerHTML = '<div class="empty-state">All clear \u2014 no jobs need review</div>'; return; }
  let html = "";
  for (const j of review) {
    const eid = escHtml(j.id);
    const dur = j.duration_min != null ? fmtDuration(j.duration_min) : "-";
    const files = j.files_changed && j.files_changed.length ? j.files_changed : [];
    html += '<div class="review-card"><div class="rc-top"><span class="rc-dot"></span><div class="rc-body"><div class="rc-id">' + eid + (j.generation > 0 ? ' <span style="color:var(--text3);font-size:10px;font-weight:400">[child gen ' + j.generation + ']</span>' : '') + '</div><div class="rc-task">' + escHtml(j.task) + '</div><div class="rc-meta"><span>' + escHtml(j.persona) + '</span><span>' + dur + '</span><span>' + (j.commits||0) + ' commits</span><span>' + files.length + ' files</span><span>' + fmtDate(j.created_at) + '</span></div>';
    // Lineage breadcrumb
    if (j.parent_id) {
      var chain = [], cur = j;
      while (cur && cur.parent_id) { var p = JOBS.find(function(x){return x.id===cur.parent_id}); if (!p) break; chain.unshift(p); cur = p; }
      if (chain.length) {
        html += '<div style="margin-top:4px;font-size:10px;color:var(--text3)">Lineage: ';
        chain.forEach(function(a,i) { html += '<span style="color:var(--accent2)">' + escHtml(a.id) + '</span>'; if (i<chain.length-1) html += ' &rarr; '; });
        html += ' &rarr; <span style="color:var(--green)">' + eid + '</span></div>';
      }
    }
    html += '</div><div class="rc-actions">'
      + '<button class="copy-btn" onclick="copyCmd(this,\'/autonomous-review ' + eid + '\')">review</button>'
      + '<button class="copy-btn" onclick="copyCmd(this,\'/autonomous-merge ' + eid + '\')">merge</button>'
      + '<button class="copy-btn" onclick="copyCmd(this,\'/autonomous-continue ' + eid + ' \\x22...\\x22\')">continue</button>'
      + '<button class="copy-btn" onclick="copyCmd(this,\'/autonomous-abandon ' + eid + '\')">abandon</button>'
      + '</div></div>';
    html += '<div class="rc-summary" id="summary-' + eid + '" data-prompt="' + escHtml(j.prompt || '') + '"><div style="padding:8px 12px;color:var(--text3);font-size:12px">Loading summary...</div></div>';
    html += '</div>';
  }
  el.innerHTML = html;
  // Fetch summaries for all review cards
  review.forEach(function(j) { fetchSummary(j.id, 'summary-' + j.id); });
}

// --- Live ---
const _logPollers = {};
function renderActive() {
  const el = document.getElementById("active");
  const active = JOBS.filter(j => j.status === "running");
  // Stop pollers for jobs no longer running
  for (const id of Object.keys(_logPollers)) {
    if (!active.find(j => j.id === id)) { clearInterval(_logPollers[id]); delete _logPollers[id]; }
  }
  if (!active.length) { el.innerHTML = '<span class="live-empty">No workers currently running.</span>'; return; }
  let html = "";
  for (const j of active) {
    const dur = j.duration_min != null ? fmtDuration(j.duration_min) : "...";
    const eid = escHtml(j.id);
    html += '<div class="active-card"><div class="job-id">' + eid + '<span class="health-indicator" id="health-' + eid + '"><span class="health-dot unknown"></span><span class="health-label unknown">checking</span></span></div><div class="task-desc">' + escHtml(j.task) + '</div><div class="meta"><span>' + escHtml(j.persona) + '</span><span>' + dur + '</span><span>' + (j.commits||0) + ' commits</span></div>'
      + '<div class="active-summary" id="active-summary-' + eid + '" style="display:none"></div>'
      + '<button class="log-toggle" id="log-btn-' + eid + '" onclick="toggleLog(\'' + eid + '\')">show log</button> '
      + '<button class="copy-btn" onclick="copyCmd(this,\'tmux attach -t ' + escHtml(j.tmux_session||j.id) + '\')">attach</button>'
      + '<div class="log-viewer" id="log-' + eid + '"></div></div>';
  }
  el.innerHTML = html;
  // Auto-fetch health and summary for all running jobs
  active.forEach(function(j) {
    fetchHealth(j.id);
    fetchSummary(j.id, 'active-summary-' + j.id);
  });
  if (active.length && !_healthPoller) {
    _healthPoller = setInterval(function() {
      var running = JOBS.filter(function(j) { return j.status === "running"; });
      if (!running.length) { clearInterval(_healthPoller); _healthPoller = null; return; }
      running.forEach(function(j) {
        fetchHealth(j.id);
        fetchSummary(j.id, 'active-summary-' + j.id);
      });
    }, 5000);
  }
}
let _healthPoller = null;
function fetchHealth(id) {
  fetch("/log/" + encodeURIComponent(id)).then(function(r) { return r.json(); }).then(function(d) {
    var healthEl = document.getElementById("health-" + id);
    if (!healthEl) return;
    if (d.last_activity != null) {
      var state = d.last_activity < 60 ? "active" : d.last_activity < 180 ? "thinking" : "stale";
      var secs = Math.round(d.last_activity);
      var ago = secs < 60 ? secs + "s" : Math.round(secs/60) + "m";
      healthEl.innerHTML = '<span class="health-dot ' + state + '"></span><span class="health-label ' + state + '">' + state + ' (' + ago + ' ago)</span>';
    } else {
      healthEl.innerHTML = '<span class="health-dot unknown"></span><span class="health-label unknown">unknown</span>';
    }
  }).catch(function() {});
}
function renderMarkdown(text) {
  // Render markdown to HTML for output file viewer
  var lines = text.split('\n'), html = '', i = 0;
  while (i < lines.length) {
    var line = lines[i];
    // Horizontal rule
    if (/^---+$/.test(line.trim()) || /^\*\*\*+$/.test(line.trim())) { html += '<hr class="out-hr">'; i++; continue; }
    // # Heading
    if (/^# [^#]/.test(line)) { html += '<div class="out-h1">' + fmtLogLine(line.slice(2)) + '</div>'; i++; continue; }
    // ## Heading
    if (/^## [^#]/.test(line)) { html += '<div class="out-h2">' + fmtLogLine(line.slice(3)) + '</div>'; i++; continue; }
    // ### Heading
    if (/^### [^#]/.test(line)) { html += '<div class="out-h3">' + fmtLogLine(line.slice(4)) + '</div>'; i++; continue; }
    // #### Heading
    if (/^#### /.test(line)) { html += '<div class="out-h4">' + fmtLogLine(line.slice(5)) + '</div>'; i++; continue; }
    // Table: detect | delimited lines
    if (/^\|/.test(line.trim()) && i + 1 < lines.length && /^\|[\s\-:|]+\|/.test(lines[i+1].trim())) {
      html += '<table class="out-table"><thead><tr>';
      var hCells = line.split('|').filter(function(c) { return c.trim() !== ''; });
      hCells.forEach(function(c) { html += '<th>' + fmtLogLine(c.trim()) + '</th>'; });
      html += '</tr></thead><tbody>';
      i += 2; // skip header + separator
      while (i < lines.length && /^\|/.test(lines[i].trim())) {
        html += '<tr>';
        var cells = lines[i].split('|').filter(function(c) { return c.trim() !== ''; });
        cells.forEach(function(c) { html += '<td>' + fmtLogLine(c.trim()) + '</td>'; });
        html += '</tr>';
        i++;
      }
      html += '</tbody></table>';
      continue;
    }
    // Numbered list
    var olMatch = line.match(/^(\d+)[.)]\s+(.*)/);
    if (olMatch) { html += '<div class="out-ol"><span class="ol-num">' + olMatch[1] + '.</span>' + fmtLogLine(olMatch[2]) + '</div>'; i++; continue; }
    // Bullet
    if (/^[-*]\s+/.test(line)) { html += '<div class="out-li">' + fmtLogLine(line.replace(/^[-*]\s+/, '')) + '</div>'; i++; continue; }
    // Indented bullet
    if (/^\s+[-*]\s+/.test(line)) { html += '<div class="out-li out-li-indent">' + fmtLogLine(line.replace(/^\s+[-*]\s+/, '')) + '</div>'; i++; continue; }
    // Empty line
    if (!line.trim()) { i++; continue; }
    // Paragraph
    html += '<div class="out-p">' + fmtLogLine(line) + '</div>';
    i++;
  }
  return html;
}
function fetchSummary(id, target) {
  fetch("/summary/" + encodeURIComponent(id)).then(function(r) { return r.json(); }).then(function(d) {
    var el = document.getElementById(target);
    if (!el) return;

    // Live cards: show most recent assistant text
    if (target.startsWith('active-summary-')) {
      var text = d.latest || d.conclusion || '';
      if (text) {
        var snippet = text.replace(/[#*`]/g, '').substring(0, 200);
        if (text.length > 200) snippet += '...';
        el.textContent = snippet;
        el.style.display = 'block';
      }
      return;
    }

    // Review cards: conclusion + output file viewer + prompt + conversation log
    var html = '';
    if (d.conclusion) {
      html += '<div class="rc-conclusion">' + renderLog(d.conclusion.split('\n')) + '</div>';
    }
    if (d.files && d.files.length) {
      for (var i = 0; i < d.files.length; i++) {
        var f = d.files[i];
        var fid = id + '-file-' + i;
        html += '<div class="rc-output-toggle" onclick="toggleOutput(\'' + fid + '\')">';
        html += '<span class="rc-output-arrow" id="arrow-' + fid + '">\u25b6</span>';
        html += '<span class="rc-output-fname">' + escHtml(f.file) + '</span>';
        html += '</div>';
        html += '<div class="rc-output-viewer" id="output-' + fid + '">' + renderMarkdown(f.content) + '</div>';
      }
    }
    // Prompt (collapsible)
    var prompt = el.getAttribute('data-prompt');
    if (prompt) {
      var pid = id + '-prompt';
      html += '<div class="rc-output-toggle" onclick="toggleOutput(\'' + pid + '\')">';
      html += '<span class="rc-output-arrow" id="arrow-' + pid + '">\u25b6</span>';
      html += '<span class="rc-output-fname" style="color:var(--text3)">Prompt</span>';
      html += '</div>';
      html += '<div class="rc-output-viewer" id="output-' + pid + '"><div class="out-p" style="white-space:pre-wrap">' + escHtml(prompt) + '</div></div>';
    }
    // Conversation log (collapsible)
    var lid = id + '-log';
    html += '<div class="rc-output-toggle" onclick="toggleOutput(\'' + lid + '\');fetchReviewLog(\'' + id + '\',\'' + lid + '\')">';
    html += '<span class="rc-output-arrow" id="arrow-' + lid + '">\u25b6</span>';
    html += '<span class="rc-output-fname" style="color:var(--text3)">Conversation log</span>';
    html += '</div>';
    html += '<div class="rc-output-viewer" id="output-' + lid + '"><div style="color:var(--text3)">Loading...</div></div>';
    if (!d.conclusion && (!d.files || !d.files.length)) {
      html = '<div style="padding:8px 12px;color:var(--text3);font-size:12px">No output available yet</div>';
    }
    el.innerHTML = html;
  }).catch(function() {
    var el = document.getElementById(target);
    if (el && target.startsWith('summary-')) {
      el.innerHTML = '<div style="padding:8px 12px;color:var(--text3);font-size:12px">Could not load summary</div>';
    }
  });
}
function toggleOutput(fid) {
  var viewer = document.getElementById('output-' + fid);
  var arrow = document.getElementById('arrow-' + fid);
  if (!viewer) return;
  viewer.classList.toggle('open');
  if (arrow) arrow.classList.toggle('open');
}
var _reviewLogFetched = {};
function fetchReviewLog(jobId, lid) {
  if (_reviewLogFetched[jobId]) return;
  _reviewLogFetched[jobId] = true;
  var viewer = document.getElementById('output-' + lid);
  if (!viewer) return;
  fetch("/log/" + encodeURIComponent(jobId)).then(function(r) { return r.json(); }).then(function(d) {
    var lines = d.lines || [];
    if (!lines.length) { viewer.innerHTML = '<div style="color:var(--text3)">No conversation log available</div>'; return; }
    viewer.innerHTML = renderLog(lines);
  }).catch(function(e) { viewer.innerHTML = '<div style="color:var(--red)">[error: ' + escHtml(String(e)) + ']</div>'; });
}
function toggleLog(id) {
  const viewer = document.getElementById("log-" + id);
  const btn = document.getElementById("log-btn-" + id);
  if (!viewer) return;
  const opening = !viewer.classList.contains("open");
  viewer.classList.toggle("open");
  if (opening) {
    btn.textContent = "hide log"; btn.classList.add("on");
    viewer.innerHTML = '<div style="color:#888">Loading log...</div>';
    fetchLog(id);
    _logPollers[id] = setInterval(function() { fetchLog(id); }, 3000);
  } else {
    btn.textContent = "show log"; btn.classList.remove("on");
    if (_logPollers[id]) { clearInterval(_logPollers[id]); delete _logPollers[id]; }
  }
}
function fmtLogLine(line) {
  // Inline formatting: **bold**, `code`
  var s = escHtml(line);
  s = s.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
  s = s.replace(/`([^`]+)`/g, '<code>$1</code>');
  return s;
}
function renderLog(lines) {
  var html = "", i = 0;
  while (i < lines.length) {
    var line = lines[i];
    // ## Heading
    if (/^## /.test(line)) { html += '<div class="log-h2">' + fmtLogLine(line.slice(3)) + '</div>'; i++; continue; }
    // ### Heading
    if (/^### /.test(line)) { html += '<div class="log-h3">' + fmtLogLine(line.slice(4)) + '</div>'; i++; continue; }
    // Numbered list: 1. or 1)
    var olMatch = line.match(/^(\d+)[.)]\s+(.*)/);
    if (olMatch) { html += '<div class="log-ol"><span class="ol-num">' + olMatch[1] + '.</span>' + fmtLogLine(olMatch[2]) + '</div>'; i++; continue; }
    // Bullet: - or *
    if (/^[-*]\s+/.test(line)) { html += '<div class="log-li">' + fmtLogLine(line.replace(/^[-*]\s+/, '')) + '</div>'; i++; continue; }
    // Indented bullet: starts with spaces/tab then - or *
    if (/^\s+[-*]\s+/.test(line)) { html += '<div class="log-li" style="padding-left:32px">' + fmtLogLine(line.replace(/^\s+[-*]\s+/, '')) + '</div>'; i++; continue; }
    // Empty line
    if (!line.trim()) { html += '<div class="log-empty"></div>'; i++; continue; }
    // Regular paragraph
    html += '<div class="log-p">' + fmtLogLine(line) + '</div>';
    i++;
  }
  return html;
}
function fetchLog(id) {
  const viewer = document.getElementById("log-" + id);
  if (!viewer || !viewer.classList.contains("open")) return;
  fetch("/log/" + encodeURIComponent(id)).then(function(r) { return r.json(); }).then(function(d) {
    const wasAtBottom = viewer.scrollHeight - viewer.scrollTop - viewer.clientHeight < 30;
    const lines = d.lines || [];
    if (!lines.length) { viewer.innerHTML = '<div style="color:var(--text3)">No output yet \u2014 waiting for activity...</div>'; return; }
    viewer.innerHTML = renderLog(lines);
    if (wasAtBottom) viewer.scrollTop = viewer.scrollHeight;
    // Update health indicator
    var healthEl = document.getElementById("health-" + id);
    if (healthEl && d.last_activity != null) {
      var state = d.last_activity < 60 ? "active" : d.last_activity < 180 ? "thinking" : "stale";
      var sLabel = state;
      var secs = Math.round(d.last_activity);
      var ago = secs < 60 ? secs + "s" : Math.round(secs/60) + "m";
      healthEl.innerHTML = '<span class="health-dot ' + state + '"></span><span class="health-label ' + state + '">' + sLabel + ' (' + ago + ' ago)</span>';
    } else if (healthEl && d.last_activity == null) {
      healthEl.innerHTML = '<span class="health-dot unknown"></span><span class="health-label unknown">unknown</span>';
    }
  }).catch(function(e) { viewer.innerHTML = '<div style="color:#f87171">[fetch error: ' + escHtml(String(e)) + ']</div>'; });
}
function copyCmd(btn, text) {
  navigator.clipboard.writeText(text).then(function() {
    btn.classList.add("copied"); const o = btn.textContent; btn.textContent = "copied";
    setTimeout(function() { btn.classList.remove("copied"); btn.textContent = o; }, 1000);
  });
}

// --- Performance ---
function renderPerformance() {
  const el = document.getElementById("performance");
  const rc = STATS.success_rate >= 50 ? "green" : STATS.success_rate >= 30 ? "amber" : "red";
  const ac = STATS.abandon_rate <= 30 ? "green" : STATS.abandon_rate <= 50 ? "amber" : "red";
  let html = '<div class="cards">'
    + card("Total", STATS.total, "")
    + card("In Progress", STATS.running, "blue" + (STATS.running > 0 ? " pulse" : ""))
    + card("Needs Review", STATS.completed, "green")
    + card("Done", STATS.merged, "purple")
    + card("Success", STATS.success_rate + "%", rc)
    + card("Discarded", STATS.abandon_rate + "%", ac)
    + '</div>';
  html += '<div style="margin-top:16px"><div class="bar-chart">';
  for (const s of STATUS_ORDER) {
    const count = STATS.by_status[s] || 0;
    if (!count) continue;
    const pct = Math.max((count / STATS.total) * 100, 2);
    const c = STATUS_COLORS[s] || "#888";
    html += '<div class="bar-row"><span class="bar-label">' + statusLabel(s) + '</span><div class="bar-track"><div class="bar-fill" style="width:' + pct + '%;background:' + c + '">' + count + '</div></div><span class="bar-pct">' + Math.round(count/STATS.total*100) + '%</span></div>';
  }
  html += '</div></div>';
  el.innerHTML = html;
}
function card(l, v, c) {
  return '<div class="card"><div class="card-label">' + l + '</div><div class="card-value ' + c + '">' + v + '</div></div>';
}

// --- Timeline state ---
let tlZoom = "all", tlOffset = 0, tlPersonas = {}, tlStatuses = {};

function tlGetWindow() {
  const now = new Date();
  if (tlZoom === "all") return null;
  let s, e;
  if (tlZoom === "day") {
    s = new Date(now.getFullYear(), now.getMonth(), now.getDate() + tlOffset);
    e = new Date(s); e.setDate(e.getDate() + 1);
  } else if (tlZoom === "week") {
    const dow = now.getDay(), mo = dow === 0 ? -6 : 1 - dow;
    s = new Date(now.getFullYear(), now.getMonth(), now.getDate() + mo + tlOffset * 7);
    e = new Date(s); e.setDate(e.getDate() + 7);
  } else {
    s = new Date(now.getFullYear(), now.getMonth() + tlOffset, 1);
    e = new Date(now.getFullYear(), now.getMonth() + tlOffset + 1, 1);
  }
  return { start: s.getTime(), end: e.getTime() };
}

function tlRangeLabel() {
  if (tlZoom === "all") return "All Time";
  const w = tlGetWindow(), s = new Date(w.start), e = new Date(w.end);
  const M = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
  const D = ["Sun","Mon","Tue","Wed","Thu","Fri","Sat"];
  if (tlZoom === "day") return D[s.getDay()] + ", " + M[s.getMonth()] + " " + s.getDate();
  if (tlZoom === "week") return M[s.getMonth()] + " " + s.getDate() + " \u2013 " + M[e.getMonth()] + " " + (e.getDate()-1);
  return M[s.getMonth()] + " " + s.getFullYear();
}

function tlAxisLabels(minT, maxT, zoom) {
  const labels = [], M = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"], D = ["Sun","Mon","Tue","Wed","Thu","Fri","Sat"];
  if (zoom === "day") { for (let h=0;h<=24;h+=4) labels.push({pos:(h/24)*100,text:h===24?"24:00":String(h).padStart(2,"0")+":00"}); }
  else if (zoom === "week") { for (let d=0;d<7;d++) { const t=new Date(minT); t.setDate(t.getDate()+d); labels.push({pos:(d/7)*100,text:D[t.getDay()]+" "+t.getDate()}); } }
  else if (zoom === "month") { const td = Math.round((maxT-minT)/864e5), st = Math.max(1,Math.round(td/6)); for (let d=0;d<td;d+=st) { const t=new Date(minT); t.setDate(t.getDate()+d); labels.push({pos:(d/td)*100,text:M[t.getMonth()]+" "+t.getDate()}); } }
  else { const r=maxT-minT; for (let i=0;i<6;i++) { const t=new Date(minT+(r*i/5)); labels.push({pos:(i/5)*100,text:M[t.getMonth()]+" "+t.getDate()}); } }
  return labels;
}

function setTlZoom(z) { tlZoom = z; tlOffset = 0; renderTimeline(); }
function tlNav(dir) { tlOffset += dir; renderTimeline(); }
function toggleTlPersona(p) { tlPersonas[p] = !tlPersonas[p]; renderTimeline(); }
function toggleTlStatus(s) { tlStatuses[s] = !tlStatuses[s]; renderTimeline(); }

function renderTimeline() {
  const el = document.getElementById("timeline");
  const allJobs = JOBS.filter(j => j.created_at);
  if (!allJobs.length) { el.innerHTML = '<div class="empty-state">No timeline data</div>'; return; }
  // Auto-add new personas/statuses to filter maps (first load + new jobs)
  allJobs.forEach(j => { if (tlPersonas[j.persona]===undefined) tlPersonas[j.persona]=true; if (tlStatuses[j.status]===undefined) tlStatuses[j.status]=true; });

  const filtered = allJobs.filter(j => tlPersonas[j.persona] && tlStatuses[j.status]);
  const win = tlGetWindow();
  let minT, maxT;
  if (win) { minT = win.start; maxT = win.end; }
  else {
    const ds = filtered.map(j => new Date(j.created_at).getTime());
    const es = filtered.map(j => new Date(j.ended_at||j.merged_at||j.created_at).getTime());
    if (!ds.length) { minT = Date.now()-864e5; maxT = Date.now(); }
    else { minT = Math.min(...ds); maxT = Math.max(...ds,...es); }
    const pad = (maxT-minT)*0.03; minT -= pad; maxT += pad;
  }
  const range = maxT - minT || 1;
  const visible = filtered.filter(j => { const s=new Date(j.created_at).getTime(), e=new Date(j.ended_at||j.merged_at||j.created_at).getTime(); return e >= minT && s <= maxT; });

  // Toolbar
  const ap = [...new Set(allJobs.map(j=>j.persona))].sort(), as = [...new Set(allJobs.map(j=>j.status))].sort();
  let tb = '<div class="tl-toolbar"><div class="tl-zoom-group">';
  ["all","month","week","day"].forEach(z => { tb += '<button class="tl-zoom-btn'+(tlZoom===z?' active':'')+'" onclick="setTlZoom(\''+z+'\')">'+z[0].toUpperCase()+z.slice(1)+'</button>'; });
  tb += '</div>';
  if (tlZoom !== "all") tb += '<button class="tl-nav-btn" onclick="tlNav(-1)">\u2039</button><span class="tl-range-label">'+tlRangeLabel()+'</span><button class="tl-nav-btn" onclick="tlNav(1)">\u203a</button>';
  tb += '<div class="tl-sep"></div><span class="tl-filter-label">Agent</span><div class="tl-chips">';
  ap.forEach(p => { tb += '<span class="tl-chip'+(tlPersonas[p]?' on':'')+'" onclick="toggleTlPersona(\''+escHtml(p)+'\')">'+escHtml(p)+'</span>'; });
  tb += '</div><div class="tl-sep"></div><span class="tl-filter-label">Status</span><div class="tl-chips">';
  as.forEach(s => { const c=STATUS_COLORS[s]||"#888"; tb += '<span class="tl-chip status-chip'+(tlStatuses[s]?' on':'')+'" style="'+(tlStatuses[s]?'background:'+c+';color:#fff':'')+'" onclick="toggleTlStatus(\''+s+'\')">'+statusLabel(s)+'</span>'; });
  tb += '</div></div>';

  // Axis + grid
  const labels = tlAxisLabels(minT, maxT, tlZoom);
  let axis = '<div class="timeline-axis">'; labels.forEach(l => { axis += '<span style="left:'+l.pos+'%">'+l.text+'</span>'; }); axis += '</div>';
  let grid = '<div class="tl-gridlines">'; labels.forEach(l => { grid += '<div class="tl-gridline" style="left:'+l.pos+'%"></div>'; });
  const nowT = Date.now();
  if (nowT >= minT && nowT <= maxT) grid += '<div class="tl-now-line" style="left:'+((nowT-minT)/range*100)+'%"></div>';
  grid += '</div>';

  // Lanes — with sub-row collision detection for overlapping bars
  const byP = {};
  visible.forEach(j => { const p = j.persona||"unknown"; (byP[p] = byP[p]||[]).push(j); });
  let lanes = "";
  const pkeys = Object.keys(byP).sort();
  const ROW_H = 20; // px per sub-row (16px bar + 4px gap)
  if (!pkeys.length) lanes = '<div class="tl-empty">No jobs in this window</div>';
  for (const p of pkeys) {
    // Compute pixel-range for each bar, then assign sub-rows
    const items = byP[p].map(j => {
      const s = new Date(j.created_at).getTime(), e = new Date(j.ended_at||j.merged_at||j.created_at).getTime();
      const cs = Math.max(s,minT), ce = Math.min(e,maxT);
      const l = ((cs-minT)/range)*100, w = Math.max(((ce-cs)/range)*100, 0.3);
      return { j, l, w, cs, ce, row: 0 };
    });
    // Sort by start time then assign rows greedily
    items.sort((a,b) => a.cs - b.cs);
    const rowEnds = []; // rowEnds[r] = rightmost end-time in row r
    for (const it of items) {
      let placed = false;
      for (let r = 0; r < rowEnds.length; r++) {
        if (it.cs >= rowEnds[r]) { it.row = r; rowEnds[r] = it.ce; placed = true; break; }
      }
      if (!placed) { it.row = rowEnds.length; rowEnds.push(it.ce); }
    }
    const numRows = Math.max(rowEnds.length, 1);
    const trackH = numRows * ROW_H;
    let bars = grid;
    for (const it of items) {
      const c = STATUS_COLORS[it.j.status]||"#888";
      const top = it.row * ROW_H + 2;
      var barStyle = 'left:'+it.l+'%;width:'+it.w+'%;top:'+top+'px;background:'+c;
      if (it.j.parent_id) barStyle += ';border:1px dashed rgba(255,255,255,0.3)';
      var ttMeta = fmtDate(it.j.created_at)+' \u00b7 '+statusLabel(it.j.status)+(it.j.duration_min!=null?' \u00b7 '+fmtDuration(it.j.duration_min):'')+(it.j.parent_id?' \u00b7 Parent: '+escHtml(it.j.parent_id):'');
      bars += '<div class="lane-bar" style="'+barStyle+'" data-tt-id="'+escHtml(it.j.id)+'" data-tt-task="'+escHtml((it.j.task||"").substring(0,80))+'" data-tt-meta="'+ttMeta+'" onmouseenter="showTlTooltip(event)" onmouseleave="hideTlTooltip()"></div>';
    }
    lanes += '<div class="swim-lane"><span class="lane-label">'+escHtml(p)+'</span><div class="lane-track" style="height:'+trackH+'px">'+bars+'</div></div>';
  }

  // Period summary table
  let ps = '<div class="period-summary"><table class="ps-table"><thead><tr><th>Agent</th><th class="num">Jobs</th><th>Outcomes</th><th class="num">Commits</th><th class="num">Time</th><th class="num">Avg</th></tr></thead><tbody>';
  const allP = [...new Set(visible.map(j=>j.persona))].sort();
  let totJobs=0, totCommits=0, totTime=0, totCount=0;
  for (const p of allP) {
    const pj = visible.filter(j=>j.persona===p);
    const commits = pj.reduce((a,j)=>a+(j.commits||0),0);
    const durs = pj.filter(j=>j.duration_min!=null).map(j=>j.duration_min);
    const totalMin = durs.reduce((a,b)=>a+b,0);
    const avgMin = durs.length ? totalMin/durs.length : 0;
    // outcome badges
    const bySt = {};
    pj.forEach(j => { bySt[j.status] = (bySt[j.status]||0)+1; });
    let badges = '<div class="ps-badges">';
    for (const st of STATUS_ORDER) {
      if (bySt[st]) badges += '<span class="ps-mini-badge" style="background:'+(STATUS_COLORS[st]||"#888")+'20;color:'+(STATUS_COLORS[st]||"#888")+'">'+bySt[st]+' '+statusLabel(st)+'</span>';
    }
    badges += '</div>';
    ps += '<tr><td>'+escHtml(p)+'</td><td class="num">'+pj.length+'</td><td>'+badges+'</td><td class="num">'+commits+'</td><td class="num">'+fmtDuration(totalMin)+'</td><td class="num">'+fmtDuration(avgMin)+'</td></tr>';
    totJobs += pj.length; totCommits += commits; totTime += totalMin; totCount += durs.length;
  }
  const totAvg = totCount ? totTime/totCount : 0;
  ps += '<tr class="total"><td>Total</td><td class="num">'+totJobs+'</td><td></td><td class="num">'+totCommits+'</td><td class="num">'+fmtDuration(totTime)+'</td><td class="num">'+fmtDuration(totAvg)+'</td></tr>';
  ps += '</tbody></table>';

  // Descriptive work accomplished
  if (visible.length) {
    ps += '<div class="ps-work">';
    for (const p of allP) {
      const pj = visible.filter(j=>j.persona===p);
      // Group by status, prioritize: merged > completed > running > abandoned > failed
      const grouped = {};
      pj.forEach(j => { (grouped[j.status] = grouped[j.status]||[]).push(j); });
      const STATUS_HINTS = {
        running: "currently executing in isolated worktrees",
        completed: "finished, awaiting review and merge",
        merged: "reviewed, approved, and merged into main",
        abandoned: "changes thrown away",
        failed: "errored out before completing"
      };
      ps += '<div class="ps-agent-block"><div class="ps-agent-header">'+escHtml(p)+' <span class="ps-count">'+pj.length+' job'+(pj.length!==1?'s':'')+'</span></div>';
      for (const st of STATUS_ORDER) {
        if (!grouped[st]) continue;
        const c = STATUS_COLORS[st]||"#888";
        ps += '<div class="ps-status-group"><div class="ps-status-label" style="color:'+c+'">'+statusLabel(st)+' <span class="ps-status-hint">&mdash; '+(STATUS_HINTS[st]||'')+'</span></div><ul class="ps-task-list">';
        for (const j of grouped[st]) {
          const desc = j.task || j.id;
          const meta = [];
          if (j.created_at) meta.push(fmtDate(j.created_at));
          if (j.duration_min != null) meta.push(fmtDuration(j.duration_min));
          if (j.commits) meta.push(j.commits+' commit'+(j.commits!==1?'s':''));
          const metaStr = meta.length ? meta.join(' \u00b7 ') : '';
          const action = j.status==='completed' ? '<button class="ps-action" onclick="event.stopPropagation();copyReview(this,\''+escHtml(j.id)+'\')">review</button>' : '';
          ps += '<li class="ps-task-item"><span class="ps-task-dot" style="background:'+c+'"></span><span class="ps-task-desc">'+escHtml(desc)+'</span>'+(metaStr?'<span class="ps-task-meta">'+metaStr+'</span>':'')+action+'</li>';
        }
        ps += '</ul></div>';
      }
      ps += '</div>';
    }
    ps += '</div>';
  }
  ps += '</div>';

  el.innerHTML = tb + '<div class="timeline-container">' + axis + lanes + '</div>' + ps;
}

// --- History ---
let sortCol = "created_at", sortDir = -1, filterStatus = "", filterPersona = "", filterText = "";

function renderHistory() {
  const el = document.getElementById("history");
  const statuses = [...new Set(JOBS.map(j=>j.status))].sort();
  const personas = [...new Set(JOBS.map(j=>j.persona))].sort();
  let filtered = JOBS.filter(j => {
    if (filterStatus && j.status !== filterStatus) return false;
    if (filterPersona && j.persona !== filterPersona) return false;
    if (filterText && !(j.id+" "+j.task+" "+(j.prompt||"")).toLowerCase().includes(filterText.toLowerCase())) return false;
    return true;
  });
  filtered.sort(function(a,b) {
    let va=a[sortCol], vb=b[sortCol];
    if (va==null) va=""; if (vb==null) vb="";
    if (sortCol==="commits"||sortCol==="duration_min") { va=Number(va)||0; vb=Number(vb)||0; }
    return va < vb ? -sortDir : va > vb ? sortDir : 0;
  });
  const tc = filtered.reduce((s,j)=>s+(j.commits||0),0);
  const ds = filtered.filter(j=>j.duration_min!=null).map(j=>j.duration_min);
  const ad = ds.length ? ds.reduce((a,b)=>a+b,0)/ds.length : 0;

  let html = '<div class="filters">'
    + '<select onchange="filterStatus=this.value;renderHistory()"><option value="">All statuses</option>'+statuses.map(s=>'<option value="'+s+'"'+(s===filterStatus?' selected':'')+'>'+statusLabel(s)+'</option>').join('')+'</select>'
    + '<select onchange="filterPersona=this.value;renderHistory()"><option value="">All agents</option>'+personas.map(p=>'<option value="'+p+'"'+(p===filterPersona?' selected':'')+'>'+p+'</option>').join('')+'</select>'
    + '<input type="text" placeholder="Search..." value="'+escHtml(filterText)+'" oninput="filterText=this.value;renderHistory()"></div>';
  const cols = [{key:"id",label:"Job ID"},{key:"persona",label:"Agent"},{key:"task",label:"Task"},{key:"status",label:"Status"},{key:"created_at",label:"Created"},{key:"duration_min",label:"Duration"},{key:"commits",label:"Commits"}];
  html += '<div style="overflow-x:auto"><table><thead><tr>';
  for (const c of cols) { const a = sortCol===c.key?(sortDir===1?" \u25b4":" \u25be"):""; html += '<th onclick="toggleSort(\''+c.key+'\')">'+c.label+'<span class="sort-arrow">'+a+'</span></th>'; }
  html += '</tr></thead><tbody>';
  for (const j of filtered) {
    // Lineage badge for Job ID cell
    var idBadge = '';
    if (j.parent_id && j.generation > 0) idBadge = ' <span style="font-size:9px;padding:1px 5px;border-radius:8px;background:var(--accent)20;color:var(--accent2)">gen '+j.generation+'</span>';
    else if ((j.children||[]).length > 0) idBadge = ' <span style="font-size:9px;padding:1px 5px;border-radius:8px;background:var(--purple)20;color:var(--purple)">'+(j.children||[]).length+' child'+(j.children.length!==1?'ren':'')+'</span>';
    var idPad = j.parent_id ? 'padding-left:24px;' : '';
    html += '<tr onclick="toggleDetails(\''+escHtml(j.id)+'\')">'
      + '<td style="font-family:var(--mono);font-size:11px;white-space:nowrap;'+idPad+'">'+escHtml(j.id)+idBadge+'</td>'
      + '<td style="text-transform:capitalize">'+escHtml(j.persona)+'</td>'
      + '<td class="task-cell" title="'+escHtml(j.task)+'">'+escHtml(j.task)+'</td>'
      + '<td>'+statusBadge(j.status)+'</td>'
      + '<td style="white-space:nowrap;font-family:var(--mono);font-size:11px">'+fmtDate(j.created_at)+'</td>'
      + '<td style="font-family:var(--mono);font-size:11px">'+fmtDuration(j.duration_min)+'</td>'
      + '<td style="font-family:var(--mono);font-size:11px">'+(j.commits||0)+'</td></tr>';
    // Details row with lineage info
    var detailsExtra = '';
    if (j.parent_id) detailsExtra += '<dt>Parent</dt><dd>'+escHtml(j.parent_id)+'</dd>';
    if ((j.children||[]).length > 0) detailsExtra += '<dt>Children</dt><dd>'+(j.children||[]).map(escHtml).join(', ')+'</dd>';
    if (j.generation > 0) detailsExtra += '<dt>Generation</dt><dd>'+j.generation+'</dd>';
    html += '<tr class="details-row" id="details-'+escHtml(j.id)+'"><td colspan="7"><div class="details-grid">'
      + '<dt>Branch</dt><dd>'+escHtml(j.branch)+'</dd><dt>Started</dt><dd>'+fmtDate(j.started_at)+'</dd><dt>Ended</dt><dd>'+fmtDate(j.ended_at)+'</dd><dt>Merged</dt><dd>'+fmtDate(j.merged_at)+'</dd><dt>Worktree</dt><dd>'+escHtml(j.worktree)+'</dd><dt>Files</dt><dd>'+(j.files_changed&&j.files_changed.length?j.files_changed.map(escHtml).join(", "):"none")+'</dd>'
      + detailsExtra
      + '</div>'+(j.prompt?'<div style="margin-top:8px"><span style="font-size:10px;color:var(--text3);text-transform:uppercase;letter-spacing:0.04em">Prompt</span><div class="prompt-text">'+escHtml(j.prompt)+'</div></div>':'')+'</td></tr>';
  }
  html += '</tbody></table></div><div class="footer-stats"><span>'+filtered.length+' of '+JOBS.length+' jobs</span><span>avg '+fmtDuration(ad)+'</span><span>'+tc+' commits</span></div>';
  el.innerHTML = html;
}

function toggleSort(col) { if (sortCol===col) sortDir*=-1; else { sortCol=col; sortDir=-1; } renderHistory(); }
function toggleDetails(id) { const r=document.getElementById("details-"+id); if(r) r.classList.toggle("open"); }

// --- Tooltip ---
function showTlTooltip(e) {
  const b = e.currentTarget, tt = document.getElementById("tl-tooltip");
  tt.innerHTML = '<div class="tt-id">'+(b.dataset.ttId||"")+'</div><div class="tt-task">'+(b.dataset.ttTask||"")+'</div><div class="tt-meta">'+(b.dataset.ttMeta||"")+'</div>';
  tt.style.display = "block";
  const r = b.getBoundingClientRect(), tr = tt.getBoundingClientRect();
  let top = r.top - tr.height - 6; if (top < 4) top = r.bottom + 6;
  let left = r.left + r.width/2 - tr.width/2;
  if (left < 4) left = 4; if (left+tr.width > window.innerWidth-4) left = window.innerWidth-tr.width-4;
  tt.style.top = top+"px"; tt.style.left = left+"px";
}
function hideTlTooltip() { document.getElementById("tl-tooltip").style.display = "none"; }
function copyReview(btn, id) { navigator.clipboard.writeText("/autonomous-review " + id).then(function() { btn.textContent = "copied"; btn.classList.add("copied"); setTimeout(function() { btn.textContent = "review"; btn.classList.remove("copied"); }, 1500); }); }

function renderAll() {
  renderStatusLine(); renderNeedsReview(); renderActive(); renderTimeline(); renderPerformance(); renderHistory();
  document.getElementById("refresh-ts").textContent = new Date().toLocaleTimeString();
}
function loadData() {
  if (_loading) return;
  _loading = true;
  const btn = document.getElementById("refresh-btn");
  if (btn) { btn.disabled = true; btn.textContent = "refreshing..."; }
  fetch("/data").then(r => r.json()).then(d => {
    JOBS = d.jobs; STATS = d.stats;
    renderAll();
  }).catch(e => { console.error("Refresh failed:", e); })
  .finally(() => { _loading = false; if (btn) { btn.disabled = false; btn.textContent = "refresh"; } });
}
loadData();
</script>
</body>
</html>"""


# Load port and tmux session name from config, with sensible defaults
_CONFIG_PATH = SCRIPT_DIR.parent / "config.json"
_config = {}
if _CONFIG_PATH.exists():
    with open(_CONFIG_PATH) as _f:
        _config = json.load(_f)
PORT = int(os.environ.get("CLAUDE_WORKERS_PORT", str(_config.get("port", 8420))))
TMUX_SESSION = _config.get("tmux_session", f"{REPO_NAME}-dashboard")


def _extract_summary(jsonl_path, worktree, files_changed):
    """Extract a high-level summary: last conclusion + file outlines."""
    conclusion = ""
    latest = ""
    file_outlines = []

    # 1. Get last substantial assistant text from JSONL
    if jsonl_path and Path(jsonl_path).exists():
        assistant_texts = []
        try:
            with open(jsonl_path, "r", errors="replace") as f:
                for raw in f:
                    raw = raw.strip()
                    if not raw:
                        continue
                    try:
                        entry = json.loads(raw)
                    except json.JSONDecodeError:
                        continue
                    msg = entry.get("message", {})
                    role = msg.get("role", "")
                    if role != "assistant":
                        continue
                    content_blocks = msg.get("content", [])
                    if isinstance(content_blocks, str):
                        content_blocks = [{"type": "text", "text": content_blocks}]
                    for block in content_blocks:
                        if block.get("type") == "text":
                            text = block.get("text", "").strip()
                            if text and len(text) > 30:
                                assistant_texts.append(text)
        except Exception:
            pass

        # Take the last substantial assistant text as conclusion
        if assistant_texts:
            latest = assistant_texts[-1]
            # For conclusion, prefer the last text > 100 chars (likely a summary)
            conclusion = latest
            for t in reversed(assistant_texts):
                if len(t) > 100:
                    conclusion = t
                    break
            if len(conclusion) > 1500:
                conclusion = conclusion[:1500] + "..."
            if len(latest) > 300:
                latest = latest[:300] + "..."

    # 2. Read full content from markdown output files in worktree
    #    If files_changed is empty (running job), discover via git diff
    file_contents = []
    actual_files = list(files_changed) if files_changed else []
    wt = Path(worktree) if worktree else None
    if wt and wt.exists() and not actual_files:
        try:
            result = subprocess.run(
                ["git", "diff", "--name-only", "main...HEAD"],
                cwd=str(wt), capture_output=True, text=True, timeout=5
            )
            if result.returncode == 0:
                actual_files = [f.strip() for f in result.stdout.strip().split("\n") if f.strip()]
        except Exception:
            pass
    if wt and actual_files:
        for fname in actual_files:
            if not fname.endswith(".md"):
                continue
            fpath = wt / fname
            if not fpath.exists():
                continue
            try:
                with open(fpath, "r", errors="replace") as f:
                    content = f.read(20000)  # Cap at 20KB
                if content.strip():
                    file_contents.append({"file": fname, "content": content})
            except Exception:
                pass

    return {"conclusion": conclusion, "latest": latest, "files": file_contents}


def _parse_jsonl(jsonl_path, max_entries=80):
    """Parse JSONL conversation file into human-readable lines."""
    lines = []
    try:
        with open(jsonl_path, "r", errors="replace") as f:
            for raw in f:
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    entry = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                msg = entry.get("message", {})
                role = msg.get("role") or entry.get("type", "")
                content_blocks = msg.get("content", [])
                if isinstance(content_blocks, str):
                    content_blocks = [{"type": "text", "text": content_blocks}]
                for block in content_blocks:
                    btype = block.get("type", "")
                    if btype == "text":
                        text = block.get("text", "").strip()
                        if text:
                            # Truncate very long text blocks
                            if len(text) > 500:
                                text = text[:500] + "..."
                            prefix = "**Assistant:**" if role == "assistant" else "**User:**" if role == "human" else ""
                            if prefix:
                                lines.append(prefix)
                            for tl in text.split("\n"):
                                lines.append(tl)
                            lines.append("")
                    elif btype == "tool_use":
                        name = block.get("name", "?")
                        inp = block.get("input", {})
                        # Summarize tool input
                        if isinstance(inp, dict):
                            summary_parts = []
                            for k, v in list(inp.items())[:3]:
                                vs = str(v)
                                if len(vs) > 80:
                                    vs = vs[:80] + "..."
                                summary_parts.append(f"{k}: {vs}")
                            summary = ", ".join(summary_parts)
                        else:
                            summary = str(inp)[:120]
                        lines.append(f"`{name}` {summary}")
                    elif btype == "tool_result":
                        # Skip tool results — they're verbose
                        pass
    except Exception:
        lines = ["[error reading JSONL]"]
    return lines[-max_entries:]


def make_handler(gen):
    html_content = gen.render_html()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/data":
                data = gen.get_data()
                payload = json.dumps(data, default=str).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            elif self.path.startswith("/log/"):
                job_id = self.path[5:]
                lines = []
                source = "log"
                # Re-read jobs.json for fresh JSONL path
                try:
                    with open(gen.jobs_path) as jf:
                        _jdata = json.load(jf)
                except Exception:
                    _jdata = {}
                job_data = _jdata.get("jobs", {}).get(job_id, {})
                jsonl_path = job_data.get("jsonl_path")
                last_activity = None
                if jsonl_path and Path(jsonl_path).exists():
                    source = "jsonl"
                    lines = _parse_jsonl(jsonl_path)
                    try:
                        mtime = Path(jsonl_path).stat().st_mtime
                        last_activity = round(time.time() - mtime, 1)
                    except Exception:
                        pass
                else:
                    # Fall back to static log
                    log_path = Path(f"/tmp/autonomous-{job_id}.log")
                    if log_path.exists():
                        try:
                            with open(log_path, "r", errors="replace") as f:
                                all_lines = f.readlines()
                                lines = all_lines[-60:]
                        except Exception:
                            lines = ["[error reading log]"]
                lines = [l.rstrip() if isinstance(l, str) else l for l in lines]
                resp = {"lines": lines, "source": source}
                if last_activity is not None:
                    resp["last_activity"] = last_activity
                payload = json.dumps(resp).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            elif self.path.startswith("/summary/"):
                job_id = self.path[9:]
                # Re-read jobs.json for fresh data
                try:
                    with open(gen.jobs_path) as jf:
                        _jdata = json.load(jf)
                except Exception:
                    _jdata = {}
                job_data = _jdata.get("jobs", {}).get(job_id, {})
                jsonl_path = job_data.get("jsonl_path")
                worktree = job_data.get("worktree")
                files_changed = job_data.get("files_changed", [])
                summary = _extract_summary(jsonl_path, worktree, files_changed)
                payload = json.dumps(summary).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            elif self.path == "/" or self.path == "":
                content = html_content.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
            else:
                self.send_error(404)

        def log_message(self, format, *args):
            pass  # Suppress request logs

    return Handler


def _tmux_session_exists():
    """Check if the dashboard tmux session is running."""
    result = subprocess.run(
        ["tmux", "has-session", "-t", TMUX_SESSION],
        capture_output=True,
    )
    return result.returncode == 0


def _serve():
    """Run the HTTP server (called inside tmux session)."""
    gen = DashboardGenerator()
    gen.load_data()
    gen.compute_stats()

    handler = make_handler(gen)
    HTTPServer.allow_reuse_address = True
    server = HTTPServer(("127.0.0.1", PORT), handler)
    url = f"http://127.0.0.1:{PORT}"

    print(f"Dashboard server running at {url} (PID {os.getpid()})")
    print(f"Press Ctrl+C to stop, or: tmux kill-session -t {TMUX_SESSION}")

    signal.signal(signal.SIGINT, lambda *_: (server.shutdown(), sys.exit(0)))
    signal.signal(signal.SIGTERM, lambda *_: (server.shutdown(), sys.exit(0)))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        print("\nServer stopped.")


def main():
    url = f"http://127.0.0.1:{PORT}"

    if "--serve" in sys.argv:
        # Internal: run server directly (called from tmux)
        _serve()
        return

    if "--stop" in sys.argv:
        if _tmux_session_exists():
            subprocess.run(["tmux", "kill-session", "-t", TMUX_SESSION])
            print(f"Dashboard stopped (killed tmux session '{TMUX_SESSION}')")
        else:
            print("Dashboard is not running.")
        return

    if _tmux_session_exists():
        # Server already running — just open browser
        print(f"Dashboard already running in tmux session '{TMUX_SESSION}'")
        webbrowser.open(url)
        return

    # Launch server in new tmux session
    script_path = Path(__file__).resolve()
    python_path = sys.executable
    subprocess.run([
        "tmux", "new-session", "-d",
        "-s", TMUX_SESSION,
        f"{python_path} {script_path} --serve",
    ])
    time.sleep(1)

    if _tmux_session_exists():
        print(f"Dashboard started in tmux session '{TMUX_SESSION}'")
        print(f"  URL:     {url}")
        print(f"  Attach:  tmux attach -t {TMUX_SESSION}")
        print(f"  Stop:    python {script_path} --stop")
        webbrowser.open(url)
    else:
        print("Failed to start dashboard tmux session.", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
