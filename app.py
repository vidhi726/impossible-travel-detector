from flask import Flask, render_template, jsonify, redirect, url_for
from parser import parse_logs, get_login_pairs
from distance import analyze_pair
from risk_engine import calculate_risk, is_impossible_travel
import os
import sqlite3
import json
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IS_VERCEL = os.environ.get("VERCEL") == "1" or bool(os.environ.get("VERCEL_ENV"))

app = Flask(__name__)
DB_FILE = "/tmp/alerts.db" if IS_VERCEL else os.path.join(BASE_DIR, "alerts.db")
SAMPLE_LOGS_PATH = os.path.join(BASE_DIR, "sample_logs", "login_logs.csv")


def init_db():
    """Create alerts table in SQLite if it doesn't exist."""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user TEXT,
            time1 TEXT,
            time2 TEXT,
            city1 TEXT,
            country1 TEXT,
            city2 TEXT,
            country2 TEXT,
            distance_km REAL,
            speed_kmh REAL,
            lat1 REAL,
            lon1 REAL,
            lat2 REAL,
            lon2 REAL,
            risk_score INTEGER,
            severity TEXT,
            recommendation TEXT,
            reasons TEXT,
            is_tor INTEGER,
            is_vpn INTEGER,
            is_hosting INTEGER,
            status TEXT DEFAULT 'OPEN',
            resolved_at TEXT,
            created_at TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS analysis_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            total_pairs_analyzed INTEGER,
            run_at TEXT
        )
    ''')
    conn.commit()
    conn.close()


def save_alert(risk):
    """Save a risk result into SQLite database."""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO alerts (
            user, time1, time2, city1, country1, city2, country2,
            distance_km, speed_kmh, lat1, lon1, lat2, lon2,
            risk_score, severity, recommendation, reasons,
            is_tor, is_vpn, is_hosting, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        risk['user'],
        str(risk['time1']),
        str(risk['time2']),
        risk['city1'],
        risk['country1'],
        risk['city2'],
        risk['country2'],
        risk['distance_km'],
        risk['speed_kmh'],
        risk['lat1'],
        risk['lon1'],
        risk['lat2'],
        risk['lon2'],
        risk['risk_score'],
        risk['severity'],
        risk['recommendation'],
        json.dumps(risk['reasons']),
        int(risk['is_tor']),
        int(risk['is_vpn']),
        int(risk['is_hosting']),
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))
    conn.commit()
    conn.close()


def get_all_alerts():
    """Fetch all alerts from SQLite."""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM alerts ORDER BY risk_score DESC")
    rows = cursor.fetchall()
    conn.close()
    alerts = []
    for row in rows:
        alert = dict(row)
        alert['reasons'] = json.loads(alert['reasons'])
        alerts.append(alert)
    return alerts

def save_total_pairs_analyzed(count):
    """Save the total number of login pairs checked — always overwrites previous value."""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM analysis_stats")
    cursor.execute('''
        INSERT INTO analysis_stats (total_pairs_analyzed, run_at)
        VALUES (?, ?)
    ''', (count, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()


def get_total_pairs_analyzed():
    """Get the total login pairs analyzed in the most recent run."""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT total_pairs_analyzed FROM analysis_stats LIMIT 1")
    result = cursor.fetchone()
    conn.close()
    return result[0] if result else 0


def alert_already_exists(risk):
    """
    Check if this exact login event (user + time1 + time2) 
    has already been recorded, to avoid duplicate alerts on re-analysis.
    """
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''
        SELECT COUNT(*) FROM alerts 
        WHERE user = ? AND time1 = ? AND time2 = ?
    ''', (risk['user'], str(risk['time1']), str(risk['time2'])))
    count = cursor.fetchone()[0]
    conn.close()
    return count > 0


def run_analysis():
    """
    Run full pipeline and save NEW results to DB.
    Existing alerts (including approved ones) are never touched.
    Also tracks total login pairs analyzed for transparency stats.
    """
    df = parse_logs(SAMPLE_LOGS_PATH)
    pairs = get_login_pairs(df)

    new_count = 0
    for pair in pairs:
        result = analyze_pair(pair)
        if result is None:
            continue
        if is_impossible_travel(result):
            risk = calculate_risk(result)
            if not alert_already_exists(risk):
                save_alert(risk)
                new_count += 1

    save_total_pairs_analyzed(len(pairs))
    print(f"[+] Analysis complete. {len(pairs)} pairs checked, {new_count} new alert(s) added.")


@app.route('/')
def index():
    total_pairs = get_total_pairs_analyzed()
    if IS_VERCEL and total_pairs == 0:
        run_analysis()
        total_pairs = get_total_pairs_analyzed()
    alerts = get_all_alerts()
    return render_template('index.html', alerts=alerts, total_pairs=total_pairs)


@app.route('/analyze')
def analyze():
    """Run analysis on logs, adding only new alerts. Approved alerts persist."""
    run_analysis()
    return redirect(url_for('index'))


@app.route('/approve/<int:alert_id>')
def approve_alert(alert_id):
    """Mark an alert as approved (legitimate business travel)."""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE alerts 
        SET status = 'APPROVED', resolved_at = ?
        WHERE id = ?
    ''', (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), alert_id))
    conn.commit()
    conn.close()
    return redirect(url_for('index'))

@app.route('/reopen/<int:alert_id>')
def reopen_alert(alert_id):
    """Revert an approved alert back to OPEN status."""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE alerts 
        SET status = 'OPEN', resolved_at = NULL
        WHERE id = ?
    ''', (alert_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('index'))

@app.route('/api/alerts')
def api_alerts():
    alerts = get_all_alerts()
    return jsonify(alerts)


# Ensure database tables exist on startup (including serverless cold starts)
init_db()


if __name__ == '__main__':
    print("[+] Starting Impossible Travel Detector Dashboard...")
    print("[+] Open http://127.0.0.1:5000 in your browser")
    app.run(debug=True)