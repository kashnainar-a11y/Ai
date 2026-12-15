"""
Zero-Dependency Localhost Server (No Visual C++ or Compiler Required)
Runs on any Python version (including Python 3.12, 3.13+) without needing C++ Build Tools.
"""

import os
import json
import urllib.parse
from http.server import HTTPServer, SimpleHTTPRequestHandler
import webbrowser
import threading
import time

from crypto_helper import (
    CRYPTO_DATABASE,
    detect_crypto_mentions,
    fetch_live_crypto_prices,
    fetch_sparkline_or_history,
    calculate_mom_performance,
    analyze_video_predictions,
    calculate_social_sentiment_and_correlation,
    fetch_fear_and_greed_index
)
from youtube_helper import (
    DEFAULT_CHANNELS,
    resolve_channel_id,
    fetch_channel_videos
)

DATA_DIR = os.path.dirname(os.path.abspath(__file__))
CHANNELS_FILE = os.path.join(DATA_DIR, "channels.json")
PORT = int(os.environ.get("PORT", 5000))


def load_channels():
    if os.path.exists(CHANNELS_FILE):
        try:
            with open(CHANNELS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return DEFAULT_CHANNELS.copy()


def save_channels(channels):
    with open(CHANNELS_FILE, "w", encoding="utf-8") as f:
        json.dump(channels, f, indent=2)


class CryptoTubeHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        if self.path.startswith("/api/"):
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
            self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)

        if parsed.path == "/" or parsed.path == "/index.html":
            self.path = "/index.html"
            return super().do_GET()

        if parsed.path == "/api/data":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()

            channels = load_channels()
            prices = fetch_live_crypto_prices()

            all_videos = []
            mention_counts = {}

            # Fetch videos and detect crypto mentions
            for ch in channels:
                vids = fetch_channel_videos(ch["channel_id"], channel_name=ch["name"], max_results=12)
                for v in vids:
                    text_to_scan = f"{v['title']}\n{v['description']}"
                    detected = detect_crypto_mentions(text_to_scan)
                    v["detected_cryptos"] = detected
                    all_videos.append(v)

                    for coin in detected:
                        cid = coin["id"]
                        if cid not in mention_counts:
                            mention_counts[cid] = {
                                "id": cid,
                                "name": coin["name"],
                                "symbol": coin["symbol"],
                                "count": 0,
                                "channels": set(),
                                "videos": []
                            }
                        mention_counts[cid]["count"] += 1
                        mention_counts[cid]["channels"].add(v["channel_name"])
                        mention_counts[cid]["videos"].append({
                            "title": v["title"],
                            "url": v["url"],
                            "channel": v["channel_name"],
                            "published": v["published_date"]
                        })

            # Run video content price prediction analysis
            prediction_analysis = analyze_video_predictions(all_videos, prices)
            predictions_map = {item["coin_id"]: item for item in prediction_analysis.get("consensus", [])}

            # Format mentions list sorted by count descending
            mentions_list = []
            for cid, data in mention_counts.items():
                pinfo = prices.get(cid, {})
                live_p = pinfo.get("price", 0.0)
                mom_hist = calculate_mom_performance(cid, live_p)
                pred_data = predictions_map.get(cid, {})

                mentions_list.append({
                    "id": cid,
                    "name": data["name"],
                    "symbol": data["symbol"],
                    "count": data["count"],
                    "price": live_p,
                    "change_24h": pinfo.get("change_24h", 0.0),
                    "market_cap": pinfo.get("market_cap", 0.0),
                    "channels": list(data["channels"]),
                    "videos": data["videos"],
                    "mom": mom_hist,
                    "prediction": pred_data
                })

            mentions_list.sort(key=lambda x: x["count"], reverse=True)

            # Build Top 10 MoM specifically using the cryptos in mentions section
            top_10_mom = []
            existing_ids = set()

            for rank, m in enumerate(mentions_list[:10], start=1):
                m_copy = dict(m["mom"])
                m_copy["rank"] = rank
                m_copy["mention_count"] = m["count"]
                m_copy["channels"] = m["channels"]
                top_10_mom.append(m_copy)
                existing_ids.add(m["id"])

            if len(top_10_mom) < 10:
                for c in CRYPTO_DATABASE:
                    if c["id"] not in existing_ids:
                        live_p = prices.get(c["id"], {}).get("price", 0.0)
                        h = calculate_mom_performance(c["id"], live_p)
                        h["rank"] = len(top_10_mom) + 1
                        h["mention_count"] = 0
                        h["channels"] = []
                        top_10_mom.append(h)
                        existing_ids.add(c["id"])
                        if len(top_10_mom) >= 10:
                            break

            # Run social media stats & sentiment correlation analysis
            social_analysis = calculate_social_sentiment_and_correlation(
                mentions_list,
                prices,
                prediction_analysis.get("consensus", [])
            )

            response_data = {
                "channels": channels,
                "prices": prices,
                "videos": all_videos,
                "mentions": mentions_list,
                "top_10_mom": top_10_mom,
                "predictions_summary": prediction_analysis.get("consensus", []),
                "video_predictions": prediction_analysis.get("video_predictions", []),
                "social_analysis": social_analysis,
                "crypto_db": CRYPTO_DATABASE
            }
            self.wfile.write(json.dumps(response_data).encode("utf-8"))
            return

        if parsed.path.startswith("/api/history"):
            query = urllib.parse.parse_qs(parsed.query)
            coin_id = query.get("id", ["bitcoin"])[0]
            history = fetch_sparkline_or_history(coin_id, days=7)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(history).encode("utf-8"))
            return

        return super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)

        if parsed.path == "/api/add_channel":
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length).decode("utf-8")
            data = json.loads(body)
            channel_input = data.get("input", "")

            resolved = resolve_channel_id(channel_input)
            if resolved:
                channels = load_channels()
                if not any(c["channel_id"] == resolved["channel_id"] for c in channels):
                    channels.append(resolved)
                    save_channels(channels)
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"success": True, "channel": resolved}).encode("utf-8"))
                    return
                else:
                    self.send_response(400)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"error": "Channel already added"}).encode("utf-8"))
                    return
            else:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "Could not find channel"}).encode("utf-8"))
                return

        if parsed.path == "/api/remove_channel":
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length).decode("utf-8")
            data = json.loads(body)
            channel_id = data.get("channel_id", "")

            channels = load_channels()
            channels = [c for c in channels if c["channel_id"] != channel_id]
            save_channels(channels)

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"success": True}).encode("utf-8"))
            return

        self.send_response(404)
        self.end_headers()


def start_server():
    os.chdir(DATA_DIR)
    server_address = ("0.0.0.0", PORT)
    httpd = HTTPServer(server_address, CryptoTubeHandler)
    url = f"http://localhost:{PORT}"
    print(f"\n=======================================================")
    print(f" CryptoTube is running at: {url} (Listening on 0.0.0.0:{PORT})")
    print(f" (Zero C++ compilation needed!) Press Ctrl+C to stop.")
    print(f"=======================================================")

    # Only open browser automatically on local machines (not in headless cloud)
    if "RENDER" not in os.environ and "PORT" not in os.environ:
        def open_browser():
            time.sleep(1)
            try:
                webbrowser.open(url)
            except Exception:
                pass

        threading.Thread(target=open_browser, daemon=True).start()

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")


if __name__ == "__main__":
    start_server()
