import os
from datetime import datetime, timezone, timedelta

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, send_from_directory


load_dotenv()

app = Flask(__name__)
FINNHUB_API_KEY = os.getenv("FINNHUB_API_KEY")
FINNHUB_BASE_URL = "https://finnhub.io/api/v1"

WATCHLIST = [
    {"symbol": "AAPL", "name": "Apple", "currency": "USD"},
    {"symbol": "NVDA", "name": "NVIDIA", "currency": "USD"},
    {"symbol": "TSLA", "name": "Tesla", "currency": "USD"},
    {"symbol": "MSFT", "name": "Microsoft", "currency": "USD"},
    {"symbol": "AZN.LSE", "name": "AstraZeneca", "display_symbol": "AZN.L", "currency": "GBP"},
    {"symbol": "SHEL.LSE", "name": "Shell", "display_symbol": "SHEL.L", "currency": "GBP"},
]


def finnhub_get(path, params=None):
    if not FINNHUB_API_KEY:
        return None, "FINNHUB_API_KEY is not configured"

    try:
        response = requests.get(
            f"{FINNHUB_BASE_URL}{path}",
            params={**(params or {}), "token": FINNHUB_API_KEY},
            timeout=10,
        )
        response.raise_for_status()
        return response.json(), None
    except requests.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else None
        if status == 401:
            return None, "Finnhub rejected the API key"
        return None, f"Finnhub returned HTTP {status or 'an unknown status'}"
    except requests.RequestException:
        return None, "Finnhub request failed"


@app.get("/")
def index():
    return send_from_directory(app.root_path, "index.html")


@app.get("/api/status")
def status():
    return jsonify({"configured": bool(FINNHUB_API_KEY)})


@app.get("/api/quotes")
def quotes():
    if not FINNHUB_API_KEY:
        return jsonify({"error": "FINNHUB_API_KEY is not configured"}), 503

    results = []
    for stock in WATCHLIST:
        data, error = finnhub_get("/quote", {"symbol": stock["symbol"]})
        if error:
            continue

        price = data.get("c")
        change_percent = data.get("dp")
        if not isinstance(price, (int, float)) or price <= 0:
            continue
        results.append(
            {
                "name": f"{stock['name']} ({stock.get('display_symbol', stock['symbol'])})",
                "symbol": stock.get("display_symbol", stock["symbol"]),
                "currency": stock["currency"],
                "price": price,
                "change": change_percent,
            }
        )

    return jsonify(results)


@app.get("/api/news")
def news():
    if not FINNHUB_API_KEY:
        return jsonify({"error": "FINNHUB_API_KEY is not configured"}), 503

    today = datetime.now(timezone.utc).date()
    week_ago = today - timedelta(days=7)
    data, error = finnhub_get(
        "/company-news",
        {
            "symbol": "AAPL",
            "from": week_ago.isoformat(),
            "to": today.isoformat(),
        },
    )
    if error:
        return jsonify({"error": error}), 502

    return jsonify(
        [
            {
                "headline": item["headline"],
                "source": item.get("source", "Unknown"),
                "url": item.get("url"),
                "datetime": item.get("datetime"),
            }
            for item in data[:6]
        ]
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)