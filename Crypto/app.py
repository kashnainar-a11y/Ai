"""
CryptoTube Tracker - Localhost Streamlit Web Dashboard
Tracks cryptocurrencies mentioned in your favorite YouTube channels
combined with live market prices and 24h performance.
"""

import json
import os
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime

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
    fetch_channel_videos,
    fetch_video_transcript
)

# Page configuration
st.set_page_config(
    page_title="CryptoTube — YouTube Crypto Tracker",
    page_icon="🪙",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Persistence file for user's favorite channels
DATA_DIR = os.path.dirname(os.path.abspath(__file__))
CHANNELS_FILE = os.path.join(DATA_DIR, "channels.json")


def load_saved_channels():
    if os.path.exists(CHANNELS_FILE):
        try:
            with open(CHANNELS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return DEFAULT_CHANNELS.copy()


def save_channels(channels):
    try:
        with open(CHANNELS_FILE, "w", encoding="utf-8") as f:
            json.dump(channels, f, indent=2)
    except Exception as e:
        st.error(f"Failed to save channels: {e}")


# Initialize session state
if "channels" not in st.session_state:
    st.session_state.channels = load_saved_channels()

# Custom CSS for polished crypto UI
st.markdown("""
<style>
    .metric-card {
        background-color: #1e222d;
        border-radius: 10px;
        padding: 16px;
        border: 1px solid #2a2e39;
        margin-bottom: 12px;
    }
    .crypto-badge {
        display: inline-block;
        background: #262938;
        border: 1px solid #3b82f6;
        color: #60a5fa;
        border-radius: 6px;
        padding: 3px 8px;
        margin-right: 6px;
        margin-bottom: 6px;
        font-size: 0.82rem;
        font-weight: 600;
    }
    .video-card {
        background: #191c24;
        border: 1px solid #282c37;
        border-radius: 10px;
        padding: 14px;
        margin-bottom: 16px;
        transition: transform 0.2s ease, border-color 0.2s ease;
    }
    .video-card:hover {
        border-color: #3b82f6;
    }
    .video-title {
        font-weight: 700;
        font-size: 1.05rem;
        color: #f3f4f6;
        text-decoration: none;
    }
    .video-title:hover {
        color: #60a5fa;
    }
    .channel-name {
        font-size: 0.85rem;
        color: #9ca3af;
        margin-bottom: 6px;
    }
</style>
""", unsafe_allow_html=True)


# --- SIDEBAR: CHANNEL & SETTINGS MANAGEMENT ---
with st.sidebar:
    st.title("📺 Tracked Channels")
    st.caption("Add your favorite crypto channels by handle or URL.")

    # Form to add new channel
    with st.form("add_channel_form", clear_on_submit=True):
        new_channel_input = st.text_input(
            "Add Channel Handle / URL",
            placeholder="@CoinBureau or https://youtube.com/@..."
        )
        submitted = st.form_submit_button("➕ Add Channel")
        if submitted and new_channel_input:
            with st.spinner("Resolving channel..."):
                channel_info = resolve_channel_id(new_channel_input)
                if channel_info:
                    # Check if already added
                    existing_ids = [c["channel_id"] for c in st.session_state.channels]
                    if channel_info["channel_id"] in existing_ids:
                        st.warning("Channel already in list!")
                    else:
                        st.session_state.channels.append(channel_info)
                        save_channels(st.session_state.channels)
                        st.success(f"Added {channel_info['name']}!")
                        st.rerun()
                else:
                    st.error("Could not find channel. Try providing the full YouTube URL or @handle.")

    st.markdown("---")
    st.subheader(f"Current Channels ({len(st.session_state.channels)})")

    # List current channels with remove buttons
    for idx, ch in enumerate(st.session_state.channels):
        col1, col2 = st.columns([4, 1])
        with col1:
            st.markdown(f"**{ch['name']}**")
            if ch.get("handle"):
                st.caption(f"{ch['handle']}")
        with col2:
            if st.button("🗑️", key=f"del_{ch['channel_id']}_{idx}", help=f"Remove {ch['name']}"):
                st.session_state.channels = [c for c in st.session_state.channels if c["channel_id"] != ch["channel_id"]]
                save_channels(st.session_state.channels)
                st.rerun()

    st.markdown("---")
    st.subheader("⚙️ Analysis Options")
    videos_per_channel = st.slider("Videos per channel to scan", min_value=3, max_value=25, value=10, step=1)
    deep_transcript_scan = st.checkbox(
        "Scan full video transcripts (Slower)",
        value=False,
        help="Analyzes spoken subtitles in addition to video titles & descriptions"
    )

    if st.button("🔄 Refresh Data Now"):
        st.cache_data.clear()
        st.rerun()

    if st.button("↺ Reset to Default Channels"):
        st.session_state.channels = DEFAULT_CHANNELS.copy()
        save_channels(st.session_state.channels)
        st.rerun()


# --- DATA FETCHING & ANALYSIS ---
@st.cache_data(ttl=300)
def load_all_video_data(channels, max_vids, scan_transcripts):
    """Fetches videos from all active channels and extracts crypto mentions."""
    all_videos = []
    mention_records = []

    for ch in channels:
        vids = fetch_channel_videos(ch["channel_id"], channel_name=ch["name"], max_results=max_vids)
        for v in vids:
            text_to_scan = f"{v['title']}\n{v['description']}"
            if scan_transcripts:
                transcript_text = fetch_video_transcript(v["video_id"])
                if transcript_text:
                    text_to_scan += f"\n{transcript_text}"

            detected = detect_crypto_mentions(text_to_scan)
            v["detected_cryptos"] = detected
            all_videos.append(v)

            for coin in detected:
                mention_records.append({
                    "coin_id": coin["id"],
                    "coin_name": coin["name"],
                    "coin_symbol": coin["symbol"],
                    "channel_name": v["channel_name"],
                    "video_id": v["video_id"],
                    "video_title": v["title"],
                    "video_url": v["url"],
                    "published": v["published_date"]
                })

    return all_videos, mention_records


with st.spinner("Fetching YouTube feeds and scanning for crypto mentions..."):
    videos, mentions = load_all_video_data(
        st.session_state.channels,
        videos_per_channel,
        deep_transcript_scan
    )
    prices = fetch_live_crypto_prices()

# Build Mentions Dataframe
mentions_df = pd.DataFrame(mentions)


# --- TOP BANNER / LIVE TICKER ---
st.title("🪙 CryptoTube Dashboard")
st.markdown("Track what top crypto YouTubers are discussing alongside live market prices.")

# Quick live market banner for top coins
featured_coins = ["bitcoin", "ethereum", "solana", "ripple", "cardano", "dogecoin", "sui"]
ticker_cols = st.columns(len(featured_coins))
for i, cid in enumerate(featured_coins):
    with ticker_cols[i]:
        coin_info = prices.get(cid, {})
        price_val = coin_info.get("price", 0.0)
        chg_val = coin_info.get("change_24h", 0.0)
        sym = coin_info.get("symbol", cid.upper())
        formatted_price = f"${price_val:,.2f}" if price_val >= 1 else f"${price_val:.4f}"
        st.metric(
            label=sym,
            value=formatted_price,
            delta=f"{chg_val:+.2f}%"
        )

st.markdown("---")


# --- MAIN TABS ---
tab1, tab_mom, tab_social, tab2, tab3, tab4 = st.tabs([
    "📊 Crypto Leaderboard & Hype",
    "📈 MoM Price Movement (Top 10)",
    "🧠 Social Sentiment & Correlation",
    "📺 Video Feed & Mentions",
    "🔍 Coin Deep Dive",
    "📈 Channel Coverage"
])


# ==========================================
# ==========================================
# TAB 1: CRYPTO LEADERBOARD & PREDICTIONS
# ==========================================
with tab1:
    if mentions_df.empty:
        st.info("No crypto mentions found in the analyzed videos. Try adding more channels or increasing the video limit in the sidebar.")
    else:
        # Run video content price prediction analysis
        predictions_analysis = analyze_video_predictions(videos, prices)
        pred_consensus = predictions_analysis.get("consensus", [])
        pred_map = {item["coin_id"]: item for item in pred_consensus}
        total_video_preds = len(predictions_analysis.get("video_predictions", []))

        # Aggregation
        coin_summary = []
        unique_coins = mentions_df["coin_id"].unique()

        for cid in unique_coins:
            coin_mentions = mentions_df[mentions_df["coin_id"] == cid]
            coin_data = prices.get(cid, {})
            name = coin_mentions.iloc[0]["coin_name"]
            sym = coin_mentions.iloc[0]["coin_symbol"]
            channels_list = list(coin_mentions["channel_name"].unique())
            pred_item = pred_map.get(cid, {})

            coin_summary.append({
                "Coin": f"{name} ({sym})",
                "coin_id": cid,
                "Symbol": sym,
                "Mentions": len(coin_mentions),
                "Price ($)": coin_data.get("price", 0.0),
                "24h Change (%)": coin_data.get("change_24h", 0.0),
                "YouTuber Target": pred_item.get("target_range", f"${pred_item.get('avg_target', 0):,.2f}" if pred_item.get("avg_target", 0) >= 1 else f"${pred_item.get('avg_target', 0):.4f}") if pred_item else "N/A",
                "Target Upside (%)": pred_item.get("avg_upside_pct", 0.0) if pred_item else 0.0,
                "Stance": pred_item.get("consensus", "Neutral") if pred_item else "Neutral",
                "Market Cap ($)": coin_data.get("market_cap", 0.0),
                "Mentioned By": ", ".join(channels_list)
            })

        summary_df = pd.DataFrame(coin_summary).sort_values(by="Mentions", ascending=False)

        # Highlight Metrics
        top_coin = summary_df.iloc[0]
        col_m1, col_m2, col_m3, col_m4 = st.columns(4)
        with col_m1:
            st.metric("🔥 Most Discussed Coin", f"{top_coin['Symbol']}", f"{top_coin['Mentions']} mentions")
        with col_m2:
            if pred_consensus:
                avg_upside = sum(p.get("avg_upside_pct", 0) for p in pred_consensus) / len(pred_consensus)
                st.metric("🔮 Avg YouTuber Target Upside", f"{avg_upside:+.1f}%", f"{total_video_preds} predictions analyzed")
            else:
                st.metric("🔮 Avg YouTuber Target Upside", "N/A", "No predictions found")
        with col_m3:
            if pred_consensus:
                top_pred = sorted(pred_consensus, key=lambda x: x.get("avg_upside_pct", 0), reverse=True)[0]
                st.metric("🚀 Top Predicted Upside", f"{top_pred['symbol']}", f"+{top_pred['avg_upside_pct']:.1f}% Target Upside")
            else:
                st.metric("🚀 Top Predicted Upside", "N/A", "-")
        with col_m4:
            st.metric("📹 Videos Analyzed", f"{len(videos)} videos", f"{len(unique_coins)} coins found")

        st.markdown("---")

        # Dedicated YouTuber Video Price Predictions Section
        st.subheader("🔮 YouTuber Price Predictions & Consensus Targets")
        st.caption("Every video across your favorite channels has been scanned for explicit price targets ($100K, 10x), price forecasts, and bullish/bearish stances.")

        if pred_consensus:
            pred_display_rows = []
            for p in pred_consensus:
                cur_p = p.get("current_price", 0.0)
                cur_p_str = f"${cur_p:,.2f}" if cur_p >= 1 else f"${cur_p:.4f}"
                pred_display_rows.append({
                    "Coin": f"{p['name']} ({p['symbol']})",
                    "Live Price": cur_p_str,
                    "Predicted Target Price": p.get("target_range", f"${p.get('avg_target', 0):,.2f}"),
                    "Implied Upside": f"{p.get('avg_upside_pct', 0):+.1f}%",
                    "Consensus Stance": p.get("consensus", "Neutral"),
                    "Video Predictions": p.get("predictions_count", 0),
                    "Channels": ", ".join(p.get("channels", []))
                })

            st.dataframe(pd.DataFrame(pred_display_rows), use_container_width=True, hide_index=True)

            # Expandable video-by-video prediction breakdowns
            st.markdown("#### 📹 Video-by-Video Breakdown per Coin")
            for p in pred_consensus:
                with st.expander(f"▶ {p['name']} ({p['symbol']}) — Target: {p.get('target_range')} ({p.get('avg_upside_pct'):+.1f}% upside, {p.get('predictions_count')} videos)"):
                    for s in p.get("video_sources", []):
                        st.markdown(
                            f"- **[{s.get('title')}]({s.get('url')})** — *{s.get('channel')}*\n"
                            f"  - **Predicted Target:** `${s.get('target', 0):,.2f}` (`{s.get('upside', 0):+.1f}%` upside) | **Stance:** `{s.get('stance')}`\n"
                            f"  - *Reasoning / Basis:* {s.get('reason')}"
                        )
        else:
            st.info("No explicit price targets or sentiment predictions detected in this video batch.")

        st.markdown("---")

        st.markdown("### Most Mentioned Cryptocurrencies Across Channels")

        # Plotly horizontal bar chart
        fig = px.bar(
            summary_df.head(12),
            x="Mentions",
            y="Coin",
            orientation="h",
            color="Mentions",
            color_continuous_scale="Viridis",
            text="Mentions",
            title="Mention Frequency Across Your Tracked Channels"
        )
        fig.update_layout(yaxis={"categoryorder": "total ascending"}, height=420)
        st.plotly_chart(fig, use_container_width=True)

        # Full Leaderboard Table with Predictions
        st.markdown("### 📋 Full Crypto Mention & Price Target Table")
        display_df = summary_df[["Coin", "Mentions", "Price ($)", "24h Change (%)", "YouTuber Target", "Target Upside (%)", "Stance", "Mentioned By"]].copy()
        display_df["Price ($)"] = display_df["Price ($)"].apply(lambda p: f"${p:,.2f}" if p >= 1 else f"${p:.4f}")
        display_df["24h Change (%)"] = display_df["24h Change (%)"].apply(lambda c: f"{c:+.2f}%")
        display_df["Target Upside (%)"] = display_df["Target Upside (%)"].apply(lambda u: f"{u:+.1f}%" if u != 0 else "-")
        st.dataframe(display_df, use_container_width=True, hide_index=True)


# ==========================================
# TAB: MONTH-ON-MONTH (MoM) PRICE MOVEMENT
# ==========================================
with tab_mom:
    st.subheader("📈 Top 10 Mentioned: Month-on-Month (MoM) Price Movement")
    st.caption("Month-by-month percentage price changes (% movement vs prior month) for the top 10 cryptos in your Mentions section.")

    # Determine top 10 coins by mentions, padded with top cryptos
    top_10_cids = []
    if not mentions_df.empty:
        mentioned_order = mentions_df["coin_id"].value_counts().index.tolist()
        top_10_cids = mentioned_order[:10]

    fallback_popular = ["bitcoin", "ethereum", "solana", "ripple", "cardano", "dogecoin", "binancecoin", "avalanche-2", "chainlink", "sui"]
    for fid in fallback_popular:
        if len(top_10_cids) >= 10:
            break
        if fid not in top_10_cids:
            top_10_cids.append(fid)

    scale_choice = st.radio(
        "Chart Scale",
        options=["MoM % Change", "Monthly Price ($)"],
        horizontal=True
    )

    mom_rows = []
    chart_series = []

    for rank, cid in enumerate(top_10_cids, start=1):
        cur_p = prices.get(cid, {}).get("price", 0.0)
        h_data = calculate_mom_performance(cid, cur_p)
        mention_ct = len(mentions_df[mentions_df["coin_id"] == cid]) if not mentions_df.empty else 0

        is_up = h_data["latest_mom"] >= 0
        mom_rows.append({
            "Rank": f"#{rank}",
            "Coin": f"{h_data['name']} ({h_data['symbol']})",
            "Mentions": mention_ct,
            "Live Price ($)": f"${h_data['current_price']:,.2f}" if h_data['current_price'] >= 1 else f"${h_data['current_price']:.4f}",
            "Latest MoM Change": f"{'+' if is_up else ''}{h_data['latest_mom']:.2f}%",
            "Best Month": f"{h_data['best_month']['display']} (+{h_data['best_month']['mom_pct']}%)",
            "Worst Month": f"{h_data['worst_month']['display']} ({h_data['worst_month']['mom_pct']}%)",
            "Avg Monthly Movement": f"{'+' if h_data['avg_mom'] >= 0 else ''}{h_data['avg_mom']:.2f}%/mo"
        })

        for pt in h_data.get("points", []):
            chart_series.append({
                "Month": pt["display_month"],
                "Coin": f"{h_data['name']} ({h_data['symbol']})",
                "Value": pt["mom_pct"] if scale_choice == "MoM % Change" else pt["price"]
            })

    # Render Plotly Chart
    if chart_series:
        chart_df = pd.DataFrame(chart_series)
        y_title = "Month-on-Month Change (%)" if scale_choice == "MoM % Change" else "Price (USD)"
        fig_mom = px.line(
            chart_df,
            x="Month",
            y="Value",
            color="Coin",
            title=f"Month-on-Month Comparison: {scale_choice}"
        )
        if scale_choice == "MoM % Change":
            fig_mom.add_hline(y=0, line_dash="dash", line_color="#4b5563", annotation_text="0% Baseline")
        fig_mom.update_layout(
            height=460,
            yaxis_title=y_title,
            hovermode="x unified"
        )
        st.plotly_chart(fig_mom, use_container_width=True)

    # Render Table
    st.markdown("### 📋 Monthly Performance & Volatility Table")
    st.dataframe(pd.DataFrame(mom_rows), use_container_width=True, hide_index=True)


# ==========================================
# TAB: SOCIAL SENTIMENT & CORRELATION
# ==========================================
with tab_social:
    st.subheader("🧠 Social Media Stats & Sentiment Correlation")
    st.caption("Cross-correlating cryptocurrency market data, YouTube mentions, and target predictions with multi-platform social media metrics (Sentiment Index, 24h Social Buzz, Fear & Greed Index).")

    # Construct mentions list for social analysis
    mentions_list_for_social = []
    if not mentions_df.empty:
        for cid in mentions_df["coin_id"].unique():
            coin_mentions = mentions_df[mentions_df["coin_id"] == cid]
            cdata = prices.get(cid, {})
            mom_c = calculate_mom_performance(cid, cdata.get("price", 0.0))
            mentions_list_for_social.append({
                "id": cid,
                "name": coin_mentions.iloc[0]["coin_name"],
                "symbol": coin_mentions.iloc[0]["coin_symbol"],
                "count": len(coin_mentions),
                "price": cdata.get("price", 0.0),
                "change_24h": cdata.get("change_24h", 0.0),
                "market_cap": cdata.get("market_cap", 0.0),
                "mom": mom_c
            })

    pred_summary = predictions_analysis.get("consensus", []) if 'predictions_analysis' in locals() else []
    if not pred_summary:
        pred_res = analyze_video_predictions(videos, prices)
        pred_summary = pred_res.get("consensus", [])

    social_data = calculate_social_sentiment_and_correlation(
        mentions_list_for_social,
        prices,
        pred_summary
    )

    fng = social_data.get("fear_and_greed", {})
    corrs = social_data.get("correlations", {})
    coin_stats = social_data.get("coin_social_stats", [])

    # Top KPI Metrics
    col_s1, col_s2, col_s3, col_s4 = st.columns(4)
    with col_s1:
        st.metric(
            "🌡️ Market Fear & Greed",
            f"{fng.get('current_value', 50)}/100",
            f"{fng.get('classification', 'Neutral')}"
        )
    with col_s2:
        r_price = corrs.get("sentiment_vs_price24h", 0.0)
        st.metric(
            "📈 Sentiment vs Price Corr",
            f"{r_price:+.2f}",
            "Strong Positive Sync" if r_price >= 0.3 else ("Inverse / Divergence" if r_price <= -0.2 else "Moderate Alignment")
        )
    with col_s3:
        r_upside = corrs.get("buzz_vs_predicted_upside", 0.0)
        st.metric(
            "🔮 Buzz vs Target Upside Corr",
            f"{r_upside:+.2f}",
            "Pearson r coefficient"
        )
    with col_s4:
        total_vol = sum(c.get("social_volume_24h", 0) for c in coin_stats)
        st.metric(
            "💬 24h Social Volume",
            f"{total_vol / 1000:.1f}K posts" if total_vol >= 1000 else f"{total_vol} posts",
            f"{len(coin_stats)} assets tracked"
        )

    st.markdown("---")

    # Dynamic Narrative Insights
    st.markdown("#### ⚡ Correlation Insights & Market Takeaways")
    for takeaway in social_data.get("key_takeaways", []):
        st.info(takeaway)

    # Live Twitter / X Sentiment Monitor
    st.markdown("---")
    st.markdown("### 🐦 Live Twitter / X Crypto Sentiment Monitor & Stream")
    st.caption("Real-time Crypto Twitter (CT) sentiment score, bullish/bearish ratio, 24h tweet volume, active cashtags & analyst commentary.")

    if coin_stats:
        coin_opts = [c["id"] for c in coin_stats]
        def format_tw_opt(cid):
            c_match = next((c for c in coin_stats if c["id"] == cid), None)
            if not c_match:
                return cid
            tw = c_match.get("twitter", {})
            return f"{c_match.get('name')} ({c_match.get('symbol')}) • {tw.get('sentiment_score', 50)}/100 [{tw.get('stance', 'Neutral')}]"

        sel_tw_coin_id = st.selectbox(
            "Select Cryptocurrency to Inspect Live Twitter Sentiment & Posts",
            coin_opts,
            format_func=format_tw_opt,
            key="tw_coin_selector"
        )

        sel_coin = next((c for c in coin_stats if c["id"] == sel_tw_coin_id), coin_stats[0])
        tw_data = sel_coin.get("twitter", {})

        tw_col1, tw_col2, tw_col3, tw_col4 = st.columns(4)
        with tw_col1:
            st.metric(
                "🐦 Twitter Sentiment",
                f"{tw_data.get('sentiment_score', 50)}/100",
                f"{tw_data.get('stance', 'Neutral')} ({tw_data.get('bullish_pct', 50)}% Bull)"
            )
        with tw_col2:
            st.metric(
                "📊 24h Tweet Volume",
                tw_data.get("volume_display", "0"),
                f"⚡ {tw_data.get('velocity', '+0%')} velocity"
            )
        with tw_col3:
            st.metric(
                "🌐 Multi-Platform Stance",
                f"YT: {sel_coin.get('youtube_sentiment', 'Neutral')}",
                f"Reddit: {sel_coin.get('reddit_sentiment', 'Neutral')}"
            )
        with tw_col4:
            st.metric(
                "🎯 FOMO & Signal",
                f"{sel_coin.get('fomo_index', 50)}/100 FOMO",
                sel_coin.get('divergence', 'In-Sync')
            )

        # Active Cashtags
        cashtags = tw_data.get("cashtags", [])
        if cashtags:
            cashtags_md = " • ".join([f"[{tag}](https://x.com/search?q={tag.replace('#', '%23').replace('$', '%24')}&f=live)" for tag in cashtags])
            st.markdown(f"**Active Cashtags (Click to open live search on 𝕏):** {cashtags_md}")

        # Real-time CT tweets
        tweets_list = tw_data.get("tweets", [])
        if tweets_list:
            st.markdown(f"##### 💬 Real-Time CT Analyst Stream for {sel_coin.get('name')} (${sel_coin.get('symbol')})")
            t_cols = st.columns(min(len(tweets_list), 3))
            for idx, tweet in enumerate(tweets_list[:3]):
                with t_cols[idx]:
                    st.markdown(f"""
                    **{tweet.get('author')}** `{tweet.get('handle')}` • *{tweet.get('time_ago')}*  
                    🏷️ **{tweet.get('sentiment')}**  
                    > {tweet.get('text')}  
                    ❤️ {tweet.get('likes')} • 🔁 {tweet.get('retweets')} • [View on 𝕏]({tweet.get('url')})
                    """)

    st.markdown("---")

    # Charts Grid
    ch_col1, ch_col2 = st.columns(2)

    with ch_col1:
        st.markdown("#### 🎯 Hype vs Price Performance Quadrant")
        st.caption("X: Social Sentiment (0-100) • Y: 24h Price Change (%) • Bubble: Social Buzz Volume")
        if coin_stats:
            scatter_df = pd.DataFrame(coin_stats)
            fig_quad = px.scatter(
                scatter_df,
                x="social_sentiment_score",
                y="change_24h",
                size="social_volume_24h",
                color="quadrant",
                hover_name="name",
                hover_data={"symbol": True, "price": True, "social_volume_display": True, "quadrant": True},
                text="symbol",
                color_discrete_map={
                    "🚀 Momentum Leader": "#10b981",
                    "💎 Hidden Gem (Accumulation)": "#3b82f6",
                    "⚠️ Speculative Pump": "#f59e0b",
                    "❄️ Cooling Off / Laggard": "#f43f5e"
                }
            )
            fig_quad.add_vline(x=58, line_dash="dash", line_color="#4b5563")
            fig_quad.add_hline(y=0, line_dash="dash", line_color="#4b5563")
            fig_quad.update_traces(textposition="top center")
            fig_quad.update_layout(height=420, xaxis_title="Social Sentiment Score (0-100)", yaxis_title="24h Price Change (%)")
            st.plotly_chart(fig_quad, use_container_width=True)

    with ch_col2:
        st.markdown("#### 📊 Cross-Variable Correlation Strength (Pearson r)")
        st.caption("How strongly social sentiment & buzz drive prices and targets (-1.0 to +1.0)")
        bar_data = [
            {"Pair": "Sentiment vs 24h Price %", "Correlation": corrs.get("sentiment_vs_price24h", 0.0)},
            {"Pair": "Sentiment vs MoM Growth", "Correlation": corrs.get("sentiment_vs_mom", 0.0)},
            {"Pair": "Buzz vs Target Upside", "Correlation": corrs.get("buzz_vs_predicted_upside", 0.0)},
            {"Pair": "Buzz vs YouTube Mentions", "Correlation": corrs.get("buzz_vs_mentions", 0.0)},
            {"Pair": "Mentions vs 24h Price %", "Correlation": corrs.get("mentions_vs_price24h", 0.0)}
        ]
        bar_df = pd.DataFrame(bar_data)
        fig_bar = px.bar(
            bar_df,
            x="Correlation",
            y="Pair",
            orientation="h",
            color="Correlation",
            color_continuous_scale="RdYlGn",
            range_color=[-1.0, 1.0],
            text="Correlation"
        )
        fig_bar.update_layout(height=420, xaxis_range=[-1.0, 1.0])
        st.plotly_chart(fig_bar, use_container_width=True)

    # Detailed Table
    st.markdown("### 📋 Detailed Social Sentiment & Market Matrix")
    if coin_stats:
        table_rows = []
        for c in coin_stats:
            p_val = c.get("price", 0.0)
            p_str = f"${p_val:,.2f}" if p_val >= 1 else f"${p_val:.4f}"
            tw = c.get("twitter", {})
            table_rows.append({
                "Coin": f"{c.get('name')} ({c.get('symbol')})",
                "Live Price": p_str,
                "24h Change": f"{c.get('change_24h', 0.0):+.2f}%",
                "Twitter Sentiment": f"{tw.get('sentiment_score', 50)}/100 ({tw.get('stance', 'Neutral')})",
                "Bull / Bear Ratio": f"{tw.get('bullish_pct', 50)}% Bull / {tw.get('bearish_pct', 50)}% Bear",
                "24h Tweet Volume": tw.get("volume_display", c.get("social_volume_display")),
                "FOMO Index": f"{c.get('fomo_index')}/100",
                "Quadrant Status": c.get("quadrant"),
                "Divergence Signal": c.get("divergence"),
                "YouTuber Target": f"{c.get('target_range')} ({c.get('predicted_upside', 0):+.1f}%)"
            })
        st.dataframe(pd.DataFrame(table_rows), use_container_width=True, hide_index=True)


# ==========================================
# TAB 2: VIDEO FEED & MENTIONS
# ==========================================
with tab2:
    st.subheader("Latest Videos from Your Channels")

    col_f1, col_f2 = st.columns([2, 1])
    with col_f1:
        search_query = st.text_input("🔍 Search title or keyword", "")
    with col_f2:
        all_channel_names = ["All Channels"] + [c["name"] for c in st.session_state.channels]
        selected_ch_filter = st.selectbox("Filter by Channel", all_channel_names)

    filtered_videos = videos
    if selected_ch_filter != "All Channels":
        filtered_videos = [v for v in filtered_videos if v["channel_name"] == selected_ch_filter]
    if search_query:
        q = search_query.lower()
        filtered_videos = [v for v in filtered_videos if q in v["title"].lower() or q in v["description"].lower()]

    st.write(f"Showing **{len(filtered_videos)}** videos")

    for v in filtered_videos:
        with st.container():
            c1, c2 = st.columns([1, 3])
            with c1:
                st.image(v["thumbnail"], use_container_width=True)
            with c2:
                st.markdown(f"### [{v['title']}]({v['url']})")
                st.caption(f"**{v['channel_name']}** • Published: {v['published_date']}")

                # Render crypto badges
                detected_list = v.get("detected_cryptos", [])
                if detected_list:
                    badge_html = ""
                    for d in detected_list:
                        coin_p = prices.get(d["id"], {})
                        curr_p = coin_p.get("price", 0)
                        p_str = f"${curr_p:,.2f}" if curr_p >= 1 else (f"${curr_p:.4f}" if curr_p > 0 else "")
                        label = f"{d['symbol']} {p_str}".strip()
                        badge_html += f"<span class='crypto-badge'>{label}</span> "
                    st.markdown(badge_html, unsafe_allow_html=True)
                else:
                    st.caption("No specific supported crypto symbol recognized in title/description.")

                with st.expander("View video description snippet"):
                    st.text(v["description"][:500] + ("..." if len(v["description"]) > 500 else ""))
            st.markdown("---")


# ==========================================
# TAB 3: COIN DEEP DIVE
# ==========================================
with tab3:
    st.subheader("Cryptocurrency Deep Dive & Mention History")

    # Options of all cryptos
    all_available_coins = [(c["id"], f"{c['name']} ({c['symbol']})") for c in CRYPTO_DATABASE]
    coin_dict = dict(all_available_coins)

    # Put most mentioned coin as default if available
    default_index = 0
    if not mentions_df.empty:
        top_cid = mentions_df["coin_id"].value_counts().index[0]
        cids_list = [c[0] for c in all_available_coins]
        if top_cid in cids_list:
            default_index = cids_list.index(top_cid)

    selected_coin_id = st.selectbox(
        "Select Cryptocurrency to Inspect",
        options=[c[0] for c in all_available_coins],
        index=default_index,
        format_func=lambda x: coin_dict.get(x, x)
    )

    coin_meta = next((c for c in CRYPTO_DATABASE if c["id"] == selected_coin_id), None)
    c_live = prices.get(selected_coin_id, {})

    if coin_meta:
        # Metrics row
        col_d1, col_d2, col_d3, col_d4 = st.columns(4)
        with col_d1:
            p_val = c_live.get("price", 0.0)
            formatted_p = f"${p_val:,.2f}" if p_val >= 1 else f"${p_val:.4f}"
            st.metric("Price (USD)", formatted_p, f"{c_live.get('change_24h', 0.0):+.2f}%")
        with col_d2:
            mcap = c_live.get("market_cap", 0.0)
            st.metric("Market Cap", f"${mcap:,.0f}" if mcap > 0 else "N/A")
        with col_d3:
            vol = c_live.get("volume_24h", 0.0)
            st.metric("24h Volume", f"${vol:,.0f}" if vol > 0 else "N/A")
        with col_d4:
            count = len(mentions_df[mentions_df["coin_id"] == selected_coin_id]) if not mentions_df.empty else 0
            st.metric("Channel Mentions", f"{count} times")

        # 7-day price chart
        st.markdown("#### 7-Day Price Trend (CoinGecko)")
        history_points = fetch_sparkline_or_history(selected_coin_id, days=7)
        if history_points:
            hist_df = pd.DataFrame(history_points)
            hist_df["datetime"] = pd.to_datetime(hist_df["timestamp"], unit="ms")
            fig_hist = px.line(
                hist_df,
                x="datetime",
                y="price",
                title=f"{coin_meta['name']} 7-Day Price Movement",
                labels={"price": "Price (USD)", "datetime": "Time"}
            )
            fig_hist.update_traces(line_color="#3b82f6", line_width=2.5)
            st.plotly_chart(fig_hist, use_container_width=True)
        else:
            st.info("Historical sparkline chart currently unavailable.")

        # Mentions list
        st.markdown(f"#### Videos Mentioning {coin_meta['name']} ({coin_meta['symbol']})")
        if not mentions_df.empty:
            matching_mentions = mentions_df[mentions_df["coin_id"] == selected_coin_id]
            if not matching_mentions.empty:
                for _, row in matching_mentions.iterrows():
                    st.markdown(
                        f"- **[{row['video_title']}]({row['video_url']})**  \n"
                        f"  Channel: `{row['channel_name']}` • Published: `{row['published']}`"
                    )
            else:
                st.write(f"No recent videos found mentioning {coin_meta['name']} in the scanned video sample.")
        else:
            st.write("No mentions recorded yet.")


# ==========================================
# TAB 4: CHANNEL COVERAGE
# ==========================================
with tab4:
    st.subheader("Channel vs. Cryptocurrency Breakdown")

    if not mentions_df.empty:
        # Cross-tabulation of channel vs coin
        crosstab = pd.crosstab(mentions_df["channel_name"], mentions_df["coin_symbol"])

        fig_heat = px.bar(
            mentions_df,
            x="channel_name",
            color="coin_symbol",
            title="Cryptocurrencies Discussed by Each Channel",
            labels={"channel_name": "YouTube Channel", "coin_symbol": "Cryptocurrency"},
            barmode="stack"
        )
        st.plotly_chart(fig_heat, use_container_width=True)

        st.markdown("#### Mention Matrix")
        st.dataframe(crosstab, use_container_width=True)
    else:
        st.info("No channel mention data available to display.")
