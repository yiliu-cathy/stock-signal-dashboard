"""
Batch stock scanner with technical indicators.
Computes RSI, MACD, Bollinger Bands, MA crossovers, volume signals.
Outputs a unified signal score per ticker.
"""
from __future__ import annotations
import warnings
warnings.filterwarnings("ignore")

import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field

import config as cfg


@dataclass
class StockSignal:
    ticker: str
    price: float = 0.0
    change_pct: float = 0.0
    # Technical indicators
    rsi: float = 50.0
    macd_hist: float = 0.0
    macd_cross: str = ""        # "bullish_cross" / "bearish_cross" / ""
    bb_position: float = 0.5    # 0=lower band, 1=upper band
    sma_trend: str = ""         # "golden_cross" / "death_cross" / "above" / "below"
    volume_ratio: float = 1.0   # current vol / avg vol
    # Fundamentals (from yfinance info)
    pe_ratio: float | None = None
    market_cap: float | None = None
    sector: str = ""
    name: str = ""
    # Composite
    score: int = 0              # -100 to +100
    signal: str = "HOLD"        # BUY / HOLD / SELL
    reasons: list[str] = field(default_factory=list)
    error: str = ""


def _compute_rsi(series: pd.Series, period: int = cfg.RSI_PERIOD) -> pd.Series:
    delta = series.diff()
    gain = delta.where(delta > 0, 0.0).rolling(period).mean()
    loss = (-delta.where(delta < 0, 0.0)).rolling(period).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def _compute_macd(series: pd.Series) -> tuple[pd.Series, pd.Series, pd.Series]:
    ema_fast = series.ewm(span=cfg.MACD_FAST, adjust=False).mean()
    ema_slow = series.ewm(span=cfg.MACD_SLOW, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=cfg.MACD_SIGNAL, adjust=False).mean()
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram


def _compute_bollinger(series: pd.Series) -> tuple[pd.Series, pd.Series, pd.Series]:
    mid = series.rolling(cfg.BB_PERIOD).mean()
    std = series.rolling(cfg.BB_PERIOD).std()
    upper = mid + cfg.BB_STD * std
    lower = mid - cfg.BB_STD * std
    return upper, mid, lower


def scan_single(ticker: str) -> StockSignal:
    """Scan a single stock and return its signal."""
    sig = StockSignal(ticker=ticker)
    try:
        end = datetime.now()
        start = end - timedelta(days=cfg.LOOKBACK_DAYS)
        tk = yf.Ticker(ticker)
        df = tk.history(start=start.strftime("%Y-%m-%d"), end=end.strftime("%Y-%m-%d"))

        if df.empty or len(df) < cfg.SMA_LONG + 5:
            sig.error = "Insufficient data"
            return sig

        close = df["Close"]
        volume = df["Volume"]

        # --- Basic price info ---
        sig.price = round(close.iloc[-1], 2)
        sig.change_pct = round((close.iloc[-1] / close.iloc[-2] - 1) * 100, 2) if len(close) > 1 else 0

        # --- RSI ---
        rsi = _compute_rsi(close)
        sig.rsi = round(rsi.iloc[-1], 1)

        # --- MACD ---
        macd_line, signal_line, histogram = _compute_macd(close)
        sig.macd_hist = round(histogram.iloc[-1], 4)
        if len(histogram) >= 2:
            if histogram.iloc[-1] > 0 and histogram.iloc[-2] <= 0:
                sig.macd_cross = "bullish_cross"
            elif histogram.iloc[-1] < 0 and histogram.iloc[-2] >= 0:
                sig.macd_cross = "bearish_cross"

        # --- Bollinger Bands ---
        bb_upper, bb_mid, bb_lower = _compute_bollinger(close)
        bb_range = bb_upper.iloc[-1] - bb_lower.iloc[-1]
        if bb_range > 0:
            sig.bb_position = round((close.iloc[-1] - bb_lower.iloc[-1]) / bb_range, 2)

        # --- SMA trend ---
        sma_short = close.rolling(cfg.SMA_SHORT).mean()
        sma_long = close.rolling(cfg.SMA_LONG).mean()
        if len(sma_short) >= 2 and len(sma_long) >= 2:
            curr_above = sma_short.iloc[-1] > sma_long.iloc[-1]
            prev_above = sma_short.iloc[-2] > sma_long.iloc[-2]
            if curr_above and not prev_above:
                sig.sma_trend = "golden_cross"
            elif not curr_above and prev_above:
                sig.sma_trend = "death_cross"
            elif curr_above:
                sig.sma_trend = "above"
            else:
                sig.sma_trend = "below"

        # --- Volume ---
        avg_vol = volume.rolling(cfg.VOLUME_AVG_PERIOD).mean().iloc[-1]
        if avg_vol > 0:
            sig.volume_ratio = round(volume.iloc[-1] / avg_vol, 2)

        # --- Fundamentals ---
        try:
            info = tk.info
            sig.name = info.get("shortName", ticker)
            sig.pe_ratio = info.get("trailingPE")
            sig.market_cap = info.get("marketCap")
            sig.sector = info.get("sector", "")
        except Exception:
            sig.name = ticker

        # --- Composite score (-100 to +100) ---
        score = 0
        reasons = []

        # RSI contribution (-30 to +30)
        if sig.rsi < cfg.RSI_OVERSOLD:
            s = min(30, int((cfg.RSI_OVERSOLD - sig.rsi) * 1.5))
            score += s
            reasons.append(f"RSI oversold ({sig.rsi})")
        elif sig.rsi > cfg.RSI_OVERBOUGHT:
            s = min(30, int((sig.rsi - cfg.RSI_OVERBOUGHT) * 1.5))
            score -= s
            reasons.append(f"RSI overbought ({sig.rsi})")

        # MACD contribution (-20 to +20)
        if sig.macd_cross == "bullish_cross":
            score += 20
            reasons.append("MACD bullish crossover")
        elif sig.macd_cross == "bearish_cross":
            score -= 20
            reasons.append("MACD bearish crossover")
        elif sig.macd_hist > 0:
            score += 5
        else:
            score -= 5

        # Bollinger contribution (-15 to +15)
        if sig.bb_position < 0.1:
            score += 15
            reasons.append("Near lower Bollinger band")
        elif sig.bb_position > 0.9:
            score -= 15
            reasons.append("Near upper Bollinger band")

        # SMA contribution (-20 to +20)
        if sig.sma_trend == "golden_cross":
            score += 20
            reasons.append("SMA golden cross")
        elif sig.sma_trend == "death_cross":
            score -= 20
            reasons.append("SMA death cross")
        elif sig.sma_trend == "above":
            score += 5
        elif sig.sma_trend == "below":
            score -= 5

        # Volume confirmation (-15 to +15)
        if sig.volume_ratio > 1.5:
            if score > 0:
                score += 15
                reasons.append(f"High volume confirms ({sig.volume_ratio}x)")
            elif score < 0:
                score -= 15
                reasons.append(f"High volume confirms sell ({sig.volume_ratio}x)")

        sig.score = max(-100, min(100, score))
        sig.reasons = reasons

        if sig.score >= 25:
            sig.signal = "BUY"
        elif sig.score <= -25:
            sig.signal = "SELL"
        else:
            sig.signal = "HOLD"

    except Exception as e:
        sig.error = str(e)

    return sig


def scan_batch(tickers: list[str], max_workers: int = 5) -> list[StockSignal]:
    """Scan multiple stocks in parallel."""
    results = []
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(scan_single, t): t for t in tickers}
        for fut in as_completed(futures):
            results.append(fut.result())
    # Sort by score descending
    results.sort(key=lambda s: s.score, reverse=True)
    return results


def signals_to_dataframe(signals: list[StockSignal]) -> pd.DataFrame:
    """Convert signal list to a display-ready DataFrame."""
    rows = []
    for s in signals:
        if s.error:
            rows.append({
                "Ticker": s.ticker, "Name": s.name, "Signal": "ERROR",
                "Score": None, "Price": None, "Change%": None,
                "RSI": None, "MACD": None, "BB Pos": None,
                "SMA Trend": None, "Vol Ratio": None, "Reasons": s.error,
            })
        else:
            rows.append({
                "Ticker": s.ticker,
                "Name": s.name,
                "Signal": s.signal,
                "Score": s.score,
                "Price": s.price,
                "Change%": s.change_pct,
                "RSI": s.rsi,
                "MACD": round(s.macd_hist, 4),
                "BB Pos": s.bb_position,
                "SMA Trend": s.sma_trend.replace("_", " "),
                "Vol Ratio": s.volume_ratio,
                "Reasons": "; ".join(s.reasons) if s.reasons else "-",
            })
    return pd.DataFrame(rows)


if __name__ == "__main__":
    # Quick test
    signals = scan_batch(["AAPL", "NVDA", "TSLA"])
    df = signals_to_dataframe(signals)
    print(df.to_string(index=False))
