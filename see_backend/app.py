from flask import Flask, request, jsonify
from flask_cors import CORS
import database
import scraper
import logging
import os

# Initialize Flask App
app = Flask(__name__)
CORS(app) # Enable CORS for all routes

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("server.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Initialize Database
database.init_db()

@app.route('/api/get-captcha', methods=['GET'])
def get_captcha():
    """Fetches real captcha from the official portal."""
    use_mock = os.environ.get("MOCK_MODE", "false").lower() == "true"
    if use_mock:
        # Return a static placeholder for mock mode
        return jsonify({"success": True, "mock": True, "image": "MOCK_CAPTCHA"})
        
    see_scraper = scraper.SEEScraper(headless=True)
    img_data = see_scraper.get_captcha()
    if img_data:
        return jsonify({"success": True, "image": img_data})
    return jsonify({"success": False, "error": "Failed to fetch captcha"}), 500

@app.route('/api/result', methods=['POST'])
def get_result():
    data = request.json
    if not data:
        return jsonify({"success": False, "error": "No data provided"}), 400

    symbol = data.get('symbol_number')
    dob = data.get('dob')
    captcha = data.get('captcha') # Optional

    if not symbol or not dob:
        return jsonify({"success": False, "error": "Symbol Number and DOB are required"}), 400

    logger.info(f"Processing request for Symbol: {symbol}, DOB: {dob}")

    # 1. Check Cache
    cached = database.get_cached_result(symbol, dob)
    if cached:
        logger.info(f"Cache hit for {symbol}")
        return jsonify({
            "success": True,
            "source": "cache",
            "data": cached
        })

    # 2. Live Scrape
    logger.info(f"Cache miss for {symbol}. Starting live scrape...")
    # Use mock mode if MOCK_MODE env var is set to "true"
    use_mock = os.environ.get("MOCK_MODE", "false").lower() == "true"
    see_scraper = scraper.SEEScraper(headless=True, use_mock=use_mock) 
    
    live_data = see_scraper.scrape(symbol, dob, captcha_value=captcha)

    if live_data:
        # 3. Save to Cache
        database.save_result(live_data)
        logger.info(f"Successfully scraped and cached result for {symbol}")
        return jsonify({
            "success": True,
            "source": "live",
            "data": live_data
        })
    else:
        logger.error(f"Failed to fetch result for {symbol}")
        return jsonify({
            "success": False, 
            "error": "Failed to fetch result from official portal. Please check your details or try again later."
        }), 500

@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Returns system stats for monitoring."""
    conn = database.sqlite3.connect(database.DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM results")
    total_cached = cursor.fetchone()[0]
    
    cursor.execute("SELECT symbol_number, created_at FROM results ORDER BY created_at DESC LIMIT 5")
    recent = [{"symbol": r[0], "time": r[1]} for r in cursor.fetchall()]
    conn.close()
    
    return jsonify({
        "total_cached": total_cached,
        "recent_scrapes": recent,
        "status": "online"
    })

@app.route('/admin')
def admin_dashboard():
    """Simple live monitoring dashboard."""
    return """
    <html>
        <head>
            <title>SEE Portal Monitor</title>
            <style>
                body { font-family: sans-serif; padding: 2rem; background: #f4f7f6; }
                .card { background: white; padding: 2rem; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
                h1 { color: #0d47a1; }
                .stat { font-size: 2rem; font-weight: bold; color: #1976d2; }
                table { width: 100%; border-collapse: collapse; margin-top: 1rem; }
                th, td { padding: 10px; border-bottom: 1px solid #ddd; text-align: left; }
            </style>
            <script>
                async function updateStats() {
                    const res = await fetch('/api/stats');
                    const data = await res.json();
                    document.getElementById('total').innerText = data.total_cached;
                    const list = document.getElementById('recent');
                    list.innerHTML = data.recent_scrapes.map(s => `<tr><td>${s.symbol}</td><td>${s.time}</td></tr>`).join('');
                }
                setInterval(updateStats, 5000);
                window.onload = updateStats;
            </script>
        </head>
        <body>
            <div class="card">
                <h1>🚀 SEE Portal Monitor</h1>
                <p>Total Cached Results: <span class="stat" id="total">0</span></p>
                <h3>Recent Activity</h3>
                <table>
                    <thead><tr><th>Symbol</th><th>Time</th></tr></thead>
                    <tbody id="recent"></tbody>
                </table>
            </div>
        </body>
    </html>
    """

if __name__ == '__main__':
    # Get port from environment variable or default to 5000
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
