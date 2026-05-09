"""
Rule-based analyst: generates multi-dimensional stock analysis
from technical indicators without requiring an API key.
"""
from __future__ import annotations
from scanner import StockSignal


def _technical_view(sig: StockSignal) -> dict:
    parts = []

    # RSI
    if sig.rsi < 30:
        parts.append(f"RSI({sig.rsi}) is in oversold territory, suggesting potential mean reversion.")
    elif sig.rsi > 70:
        parts.append(f"RSI({sig.rsi}) is overbought, indicating possible near-term pullback risk.")
    else:
        parts.append(f"RSI({sig.rsi}) is in neutral range.")

    # MACD
    if sig.macd_cross == "bullish_cross":
        parts.append("MACD histogram just turned positive — a fresh bullish crossover.")
    elif sig.macd_cross == "bearish_cross":
        parts.append("MACD histogram just turned negative — a fresh bearish crossover.")
    elif sig.macd_hist > 0:
        parts.append("MACD histogram is positive, momentum is bullish.")
    else:
        parts.append("MACD histogram is negative, momentum is bearish.")

    # SMA
    sma_map = {
        "golden_cross": "SMA(20) just crossed above SMA(50), a classic bullish signal.",
        "death_cross":  "SMA(20) just crossed below SMA(50), a classic bearish signal.",
        "above":        "Price is trading above both moving averages, trend is up.",
        "below":        "Price is trading below both moving averages, trend is down.",
    }
    if sig.sma_trend in sma_map:
        parts.append(sma_map[sig.sma_trend])

    summary = " ".join(parts)

    # Stance
    if sig.score >= 20:
        stance = "bullish"
    elif sig.score <= -20:
        stance = "bearish"
    else:
        stance = "neutral"

    # Key levels (estimated from BB position and current price)
    support = round(sig.price * (1 - 0.05 * (1 + (1 - sig.bb_position))), 2)
    resistance = round(sig.price * (1 + 0.05 * (1 + sig.bb_position)), 2)

    return {
        "stance": stance,
        "summary": summary,
        "key_levels": {"support": support, "resistance": resistance},
    }


def _fundamental_view(sig: StockSignal) -> dict:
    parts = []

    # P/E
    if sig.pe_ratio is None:
        parts.append("P/E ratio is unavailable.")
    elif sig.pe_ratio < 15:
        parts.append(f"P/E of {sig.pe_ratio:.1f} looks relatively cheap vs. market average.")
        stance = "bullish"
    elif sig.pe_ratio < 25:
        parts.append(f"P/E of {sig.pe_ratio:.1f} is in fair-value range.")
        stance = "neutral"
    else:
        parts.append(f"P/E of {sig.pe_ratio:.1f} is elevated — implies high growth expectations.")
        stance = "bearish"

    if sig.pe_ratio is None:
        stance = "neutral"

    # Market cap
    if sig.market_cap:
        if sig.market_cap >= 200e9:
            parts.append("Large-cap stock with strong liquidity.")
        elif sig.market_cap >= 10e9:
            parts.append("Mid-cap stock.")
        else:
            parts.append("Small-cap stock — higher volatility risk.")

    # Sector
    if sig.sector:
        parts.append(f"Sector: {sig.sector}.")

    return {
        "stance": stance,
        "summary": " ".join(parts),
    }


def _risk_assessment(sig: StockSignal) -> dict:
    risks = []

    # RSI extreme
    if sig.rsi > 75:
        risks.append("Overbought RSI increases mean-reversion risk")
    if sig.rsi < 25:
        risks.append("Deeply oversold — further downside possible if trend continues")

    # Volume
    if sig.volume_ratio > 2.5:
        risks.append(f"Very high volume ({sig.volume_ratio}x avg) — elevated volatility")

    # BB extremes
    if sig.bb_position > 0.95:
        risks.append("Price near upper Bollinger band — stretched upside")
    if sig.bb_position < 0.05:
        risks.append("Price near lower Bollinger band — potential continued weakness")

    # SMA
    if sig.sma_trend == "death_cross":
        risks.append("Fresh death cross — medium-term downtrend signal")

    if not risks:
        risks.append("No extreme signals detected")

    # Risk level
    risk_score = abs(sig.score)
    if risk_score >= 50 or sig.rsi > 75 or sig.rsi < 25:
        risk_level = "high"
        drawdown = "10–20%"
    elif risk_score >= 25:
        risk_level = "medium"
        drawdown = "5–10%"
    else:
        risk_level = "low"
        drawdown = "3–5%"

    return {
        "risk_level": risk_level,
        "max_drawdown_est": drawdown,
        "key_risks": risks,
    }


def _recommendation(sig: StockSignal) -> dict:
    score = sig.score

    if score >= 50:
        action = "STRONG BUY"
        confidence = 0.85
        position_size = "5–8% of portfolio"
    elif score >= 25:
        action = "BUY"
        confidence = 0.65
        position_size = "3–5% of portfolio"
    elif score <= -50:
        action = "STRONG SELL"
        confidence = 0.85
        position_size = "Exit / short 3–5%"
    elif score <= -25:
        action = "SELL"
        confidence = 0.65
        position_size = "Reduce or exit"
    else:
        action = "HOLD"
        confidence = 0.55
        position_size = "Maintain current position"

    # Stop loss / take profit
    if action in ("BUY", "STRONG BUY"):
        stop_loss = f"${sig.price * 0.93:.2f} (−7%)"
        take_profit = f"${sig.price * 1.15:.2f} (+15%)"
    elif action in ("SELL", "STRONG SELL"):
        stop_loss = f"${sig.price * 1.05:.2f} (+5%)"
        take_profit = f"${sig.price * 0.88:.2f} (−12%)"
    else:
        stop_loss = f"${sig.price * 0.95:.2f} (−5%)"
        take_profit = f"${sig.price * 1.08:.2f} (+8%)"

    # Rationale
    reason_text = "; ".join(sig.reasons) if sig.reasons else "mixed signals"
    rationale = (
        f"Signal score of {score:+d}/100 driven by: {reason_text}. "
        f"Overall indicator alignment supports a {action} stance. "
        f"Risk-reward is acceptable at current levels with the suggested stop."
    )

    return {
        "action": action,
        "confidence": confidence,
        "position_size": position_size,
        "stop_loss": stop_loss,
        "take_profit": take_profit,
        "rationale": rationale,
    }


def analyze_single(sig: StockSignal) -> dict | None:
    """Generate rule-based analysis for a single stock signal."""
    if sig.error:
        return None
    return {
        "technical_view": _technical_view(sig),
        "fundamental_view": _fundamental_view(sig),
        "risk_assessment": _risk_assessment(sig),
        "recommendation": _recommendation(sig),
    }


def analyze_batch(signals: list[StockSignal], only_actionable: bool = False) -> dict[str, dict]:
    results = {}
    for sig in signals:
        if only_actionable and sig.signal == "HOLD":
            continue
        analysis = analyze_single(sig)
        if analysis:
            results[sig.ticker] = analysis
    return results


def format_analysis_text(ticker: str, analysis: dict) -> str:
    if "error" in analysis:
        return f"**{ticker}**: Analysis failed — {analysis['error']}"

    rec = analysis.get("recommendation", {})
    tech = analysis.get("technical_view", {})
    risk = analysis.get("risk_assessment", {})

    lines = [
        f"## {ticker} — {rec.get('action', 'N/A')} (confidence: {rec.get('confidence', 0):.0%})",
        "",
        f"**Technical**: {tech.get('stance', 'N/A').upper()} — {tech.get('summary', '')}",
        f"**Risk**: {risk.get('risk_level', 'N/A').upper()} — Risks: {', '.join(risk.get('key_risks', []))}",
        "",
        f"**Position**: {rec.get('position_size', 'N/A')} | "
        f"Stop-loss: {rec.get('stop_loss', 'N/A')} | "
        f"Take-profit: {rec.get('take_profit', 'N/A')}",
        "",
        f"**Rationale**: {rec.get('rationale', '')}",
    ]
    return "\n".join(lines)
