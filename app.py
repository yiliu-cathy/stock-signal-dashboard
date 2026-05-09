"""
Stock Trading Signal Dashboard
Streamlit app: watchlist → batch scan → signal dashboard → AI deep analysis
"""
import streamlit as st
import pandas as pd
import time
from datetime import datetime

import config as cfg
from scanner import scan_batch, signals_to_dataframe, StockSignal
from ai_analyst import analyze_single, format_analysis_text

# ─── Page config ───
st.set_page_config(
    page_title="Stock Signal Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom CSS ───
st.markdown("""
<style>
    /* 最大化内容宽度 */
    .block-container { max-width: 98% !important; padding-left: 2rem !important; padding-right: 2rem !important; }
    .signal-buy  { background: #dcfce7; color: #166534; padding: 4px 12px; border-radius: 6px; font-weight: 600; }
    .signal-sell { background: #fee2e2; color: #991b1b; padding: 4px 12px; border-radius: 6px; font-weight: 600; }
    .signal-hold { background: #fef9c3; color: #854d0e; padding: 4px 12px; border-radius: 6px; font-weight: 600; }
    .score-pos { color: #166534; font-weight: 700; }
    .score-neg { color: #991b1b; font-weight: 700; }
    div[data-testid="stMetric"] { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 12px; overflow: visible; }
    /* Allow metric value to wrap to multiple lines and shrink font so full text is readable */
    [data-testid="stMetricValue"] > div {
        font-size: 1.15rem !important;
        white-space: normal !important;
        overflow-wrap: break-word !important;
        word-break: break-word !important;
        line-height: 1.35 !important;
    }
    [data-testid="stMetricLabel"] > div {
        white-space: normal !important;
        overflow-wrap: break-word !important;
    }
    [data-testid="stMetricDelta"] {
        white-space: normal !important;
    }
    /* 分析区域背景 */
    .analysis-section { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 16px; margin-bottom: 12px; }
</style>
""", unsafe_allow_html=True)


# ─── Session state ───
if "signals" not in st.session_state:
    st.session_state.signals = []
if "last_scan" not in st.session_state:
    st.session_state.last_scan = None
if "ai_results" not in st.session_state:
    st.session_state.ai_results = {}


# ─── Sidebar: Watchlist management ───
with st.sidebar:
    st.title("⚙️ Settings")

    # Watchlist
    st.subheader("📋 Watchlist")
    watchlist = cfg.load_watchlist()
    tickers_text = st.text_area(
        "Tickers (one per line or comma-separated)",
        value=", ".join(watchlist),
        height=120,
    )

    # Parse tickers
    parsed = [t.strip().upper() for t in tickers_text.replace("\n", ",").split(",") if t.strip()]

    col1, col2 = st.columns(2)
    with col1:
        if st.button("💾 Save", use_container_width=True):
            cfg.save_watchlist(parsed)
            st.success(f"Saved {len(parsed)} tickers")
    with col2:
        if st.button("🔄 Reset", use_container_width=True):
            cfg.save_watchlist(cfg.DEFAULT_WATCHLIST)
            st.rerun()

    st.divider()
    st.caption(f"Tickers: {len(parsed)}")


# ─── Main area ───
title_col, manual_col = st.columns([4, 1])
with title_col:
    st.title("📊 Stock Trading Signal Dashboard")
with manual_col:
    st.write("")  # vertical spacer to align with title baseline
    if st.button("Open Manual", use_container_width=True):
        st.switch_page("pages/1_Manual.py")

# ─── Scan controls ───
col_scan, col_info = st.columns([2, 3])
with col_scan:
    scan_clicked = st.button("🔍 Scan All Stocks", type="primary", use_container_width=True)
with col_info:
    if st.session_state.last_scan:
        st.caption(f"Last scan: {st.session_state.last_scan}")

# ─── Run scan ───
if scan_clicked:
    with st.spinner(f"Scanning {len(parsed)} stocks..."):
        start_time = time.time()
        signals = scan_batch(parsed)
        elapsed = time.time() - start_time

    st.session_state.signals = signals
    st.session_state.last_scan = f"{datetime.now().strftime('%H:%M:%S')} ({elapsed:.1f}s)"
    st.session_state.ai_results = {}  # clear old AI results
    st.rerun()


# ─── Display results ───
signals: list[StockSignal] = st.session_state.signals

if not signals:
    st.info("Click **Scan All Stocks** to start. This will fetch market data and compute technical signals.")
    st.stop()

# ─── Summary metrics ───
valid = [s for s in signals if not s.error]
buys = [s for s in valid if s.signal == "BUY"]
sells = [s for s in valid if s.signal == "SELL"]
holds = [s for s in valid if s.signal == "HOLD"]

m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Total Scanned", len(valid))
m2.metric("🟢 BUY", len(buys))
m3.metric("🟡 HOLD", len(holds))
m4.metric("🔴 SELL", len(sells))
avg_score = sum(s.score for s in valid) / len(valid) if valid else 0
m5.metric("Avg Score", f"{avg_score:+.0f}")

st.divider()

# ─── Signal table ───
st.subheader("Signal Overview")

df = signals_to_dataframe(signals)

# Color-code the signal column
def style_signal(val):
    if val == "BUY":
        return "background-color: #dcfce7; color: #166534; font-weight: 700"
    elif val == "SELL":
        return "background-color: #fee2e2; color: #991b1b; font-weight: 700"
    elif val == "HOLD":
        return "background-color: #fef9c3; color: #854d0e; font-weight: 700"
    return ""

def style_score(val):
    if pd.isna(val):
        return ""
    if val > 0:
        return "color: #166534; font-weight: 700"
    elif val < 0:
        return "color: #991b1b; font-weight: 700"
    return ""

# Filter options
filter_col1, filter_col2 = st.columns([1, 3])
with filter_col1:
    signal_filter = st.selectbox("Filter", ["All", "BUY", "HOLD", "SELL"])

if signal_filter != "All":
    df_display = df[df["Signal"] == signal_filter]
else:
    df_display = df

styled = df_display.style.map(style_signal, subset=["Signal"]).map(style_score, subset=["Score"])
st.dataframe(styled, use_container_width=True, height=min(400, 40 + 35 * len(df_display)))

# ─── Detailed charts per stock ───
st.divider()
st.subheader("📈 Stock Detail & AI Analysis")

# Ticker selector
ticker_options = [s.ticker for s in valid]
if not ticker_options:
    st.warning("No valid stock data.")
    st.stop()

selected_ticker = st.selectbox("Select stock for detail", ticker_options)
selected_signal = next((s for s in valid if s.ticker == selected_ticker), None)

if selected_signal:
    # ─── Technical detail cards ───
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Price", f"${selected_signal.price}", f"{selected_signal.change_pct:+.2f}%")
    c2.metric("RSI", f"{selected_signal.rsi}")
    c3.metric("MACD Hist", f"{selected_signal.macd_hist:+.4f}")
    c4.metric("BB Position", f"{selected_signal.bb_position:.2f}")
    c5.metric("Volume Ratio", f"{selected_signal.volume_ratio:.1f}x")

    # ─── Signal reasons ───
    if selected_signal.reasons:
        reasons_md = " · ".join(f"`{r}`" for r in selected_signal.reasons)
        st.markdown(f"**Signal reasons**: {reasons_md}")
    else:
        st.markdown("**Signal reasons**: No strong signals detected")

    # ─── Price chart ───
    import yfinance as yf
    from datetime import timedelta

    with st.spinner("Loading chart..."):
        tk = yf.Ticker(selected_ticker)
        hist = tk.history(period="6mo")

    if not hist.empty:
        # Compute overlays
        hist["SMA20"] = hist["Close"].rolling(20).mean()
        hist["SMA50"] = hist["Close"].rolling(50).mean()

        st.markdown("##### 📈 Price & Moving Averages (6 months)")
        st.caption("Close price overlaid with SMA20 (short-term trend) and SMA50 (medium-term trend). A golden/death cross between these lines drives the SMA component of the signal score.")
        chart_data = hist[["Close", "SMA20", "SMA50"]].dropna()
        st.line_chart(chart_data, height=300)

        st.markdown("##### 📊 Daily Trading Volume (last 60 days)")
        st.caption("Number of shares traded per day. The scanner compares today's volume to its 20-day average — a ratio > 1.5× is treated as 'volume confirmation' and amplifies whatever signal the price action is producing.")
        st.bar_chart(hist["Volume"].tail(60), height=150)

    # ─── AI Analysis ───
    st.divider()

    btn_col, _ = st.columns([1, 4])
    with btn_col:
        run_ai = st.button("📊 Run Analysis", type="primary", use_container_width=True)

    if run_ai:
        with st.spinner(f"Analyzing {selected_ticker}..."):
            result = analyze_single(selected_signal)
            if result:
                st.session_state.ai_results[selected_ticker] = result

    # Display cached AI result (full page width)
    if selected_ticker in st.session_state.ai_results:
        analysis = st.session_state.ai_results[selected_ticker]

        if "error" in analysis:
            st.error(f"Analysis error: {analysis['error']}")
        else:
            rec = analysis.get("recommendation", {})
            tech = analysis.get("technical_view", {})
            fund = analysis.get("fundamental_view", {})
            risk = analysis.get("risk_assessment", {})

            # Recommendation header
            action = rec.get("action", "N/A")
            confidence = rec.get("confidence", 0)
            action_color = {"STRONG BUY": "🟢🟢", "BUY": "🟢", "HOLD": "🟡", "SELL": "🔴", "STRONG SELL": "🔴🔴"}.get(action, "⚪")
            st.markdown(f"### {action_color} AI Recommendation: **{action}** (confidence: {confidence:.0%})")

            # ── Technical View (full width) ──
            st.markdown("#### 📈 Technical View")
            stance = tech.get("stance", "neutral")
            stance_emoji = {"bullish": "🟢", "bearish": "🔴", "neutral": "🟡"}.get(stance, "⚪")
            st.markdown(f"**Stance**: {stance_emoji} {stance.upper()}")
            st.markdown(tech.get("summary", ""))
            levels = tech.get("key_levels", {})
            if levels:
                lv1, lv2, _ = st.columns([2, 2, 3])
                lv1.metric("Support", f"${levels.get('support', 'N/A')}")
                lv2.metric("Resistance", f"${levels.get('resistance', 'N/A')}")

            st.divider()

            # ── Fundamental View (full width) ──
            st.markdown("#### 🏦 Fundamental View")
            fstance = fund.get("stance", "neutral")
            fstance_emoji = {"bullish": "🟢", "bearish": "🔴", "neutral": "🟡"}.get(fstance, "⚪")
            st.markdown(f"**Stance**: {fstance_emoji} {fstance.upper()}")
            st.markdown(fund.get("summary", ""))

            st.divider()

            # ── Risk Assessment (full width) ──
            st.markdown("#### ⚠️ Risk Assessment")
            risk_level = risk.get("risk_level", "medium")
            risk_emoji = {"low": "🟢", "medium": "🟡", "high": "🔴"}.get(risk_level, "⚪")
            r1, r2, _ = st.columns([2, 2, 3])
            r1.metric("Risk Level", f"{risk_emoji} {risk_level.upper()}")
            r2.metric("Max Drawdown", risk.get("max_drawdown_est", "N/A"))
            for r in risk.get("key_risks", []):
                st.markdown(f"- {r}")

            st.divider()

            # ── Trading Plan (full width) ──
            st.markdown("#### 📋 Trading Plan")
            tp1, tp2, tp3, tp4 = st.columns(4)
            tp1.metric("Recommendation", action)
            tp2.metric("Position Size", rec.get("position_size", "N/A"))
            tp3.metric("Stop Loss", rec.get("stop_loss", "N/A"))
            tp4.metric("Take Profit", rec.get("take_profit", "N/A"))

            st.info(f"**Rationale**: {rec.get('rationale', '')}")

# ─── Batch AI scan (actionable only) ───
st.divider()
st.subheader("🤖 Batch AI Analysis (BUY/SELL signals only)")

actionable = [s for s in valid if s.signal in ("BUY", "SELL")]

if not actionable:
    st.info("No actionable (BUY/SELL) signals found. All stocks are HOLD.")
else:
    st.caption(f"{len(actionable)} actionable signals found.")
    if st.button(f"🚀 Analyze all {len(actionable)} actionable stocks"):
        progress = st.progress(0)
        for i, sig in enumerate(actionable):
            if sig.ticker not in st.session_state.ai_results:
                with st.spinner(f"Analyzing {sig.ticker} ({i+1}/{len(actionable)})..."):
                    result = analyze_single(sig)
                    if result:
                        st.session_state.ai_results[sig.ticker] = result
            progress.progress((i + 1) / len(actionable))

        st.success("Batch analysis complete!")
        st.rerun()

    # Display batch results
    for sig in actionable:
        if sig.ticker in st.session_state.ai_results:
            analysis = st.session_state.ai_results[sig.ticker]
            if "error" not in analysis:
                rec = analysis.get("recommendation", {})
                action = rec.get("action", "N/A")
                conf = rec.get("confidence", 0)
                with st.expander(f"{sig.ticker} — {action} ({conf:.0%} confidence) | Scanner: {sig.signal} ({sig.score:+d})"):
                    st.markdown(format_analysis_text(sig.ticker, analysis))
