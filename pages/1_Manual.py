"""
Manual / Indicator Guide
Standalone Streamlit page that documents every technical indicator
used by the scanner and how they combine into the composite signal score.
"""
import streamlit as st

st.set_page_config(
    page_title="Manual — Indicator Guide",
    layout="wide",
)

st.markdown("""
<style>
    .block-container { max-width: 1100px !important; padding-left: 2rem !important; padding-right: 2rem !important; }
    h2 { margin-top: 1.5rem !important; }
    h3 { color: #1e40af; margin-top: 1.2rem !important; }
    code { background: #f1f5f9; padding: 2px 6px; border-radius: 4px; }
    .formula { background: #f8fafc; border-left: 4px solid #3b82f6; padding: 12px 16px; margin: 8px 0; border-radius: 4px; font-family: monospace; }
    .note { background: #fef9c3; border-left: 4px solid #ca8a04; padding: 10px 14px; margin: 8px 0; border-radius: 4px; }
</style>
""", unsafe_allow_html=True)

st.title("Indicator Manual")
st.caption("How every signal is computed and how the BUY / HOLD / SELL recommendation is produced.")

# Quick navigation back
if st.button("← Back to Dashboard", key="back_top"):
    st.switch_page("app.py")

st.divider()

# ─────────────────────────────────────────────────
# OVERVIEW
# ─────────────────────────────────────────────────
st.header("Overview")
st.markdown("""
For each ticker the scanner pulls **120 trading days** of daily OHLCV data from Yahoo Finance,
then computes five independent technical indicators. Each indicator contributes a number of
points (positive = bullish, negative = bearish) to a composite **score ∈ [−100, +100]**.
The final BUY / HOLD / SELL label is decided purely by the score thresholds.

| Step | What happens | Source |
|---|---|---|
| 1. Fetch | 120-day daily candles via `yfinance` | `scanner.py:71-82` |
| 2. Compute | 5 indicators (RSI, MACD, BB, SMA, Volume) | `scanner.py:88-125` |
| 3. Score | Each indicator adds/subtracts points | `scanner.py:137-192` |
| 4. Label | `score ≥ 25` → BUY · `≤ −25` → SELL · else HOLD | `scanner.py:195-200` |
""")

st.divider()

# ─────────────────────────────────────────────────
# RSI
# ─────────────────────────────────────────────────
st.header("① RSI — Relative Strength Index")
st.markdown("**Question it answers:** *Is the stock overbought or oversold right now?*")

st.markdown("### Formula")
st.markdown("""
<div class="formula">
RSI = 100 − 100 / (1 + RS)<br>
RS = (avg gain over 14 days) / (avg loss over 14 days)
</div>
""", unsafe_allow_html=True)

st.markdown("""
- **Period:** 14 days (`config.py: RSI_PERIOD = 14`)
- **Range:** 0 – 100
- **Interpretation:**
  - **RSI < 30** → *oversold* — recent selling has been extreme; mean-reversion is statistically likely.
  - **RSI > 70** → *overbought* — recent buying is stretched; pullback risk is elevated.
  - **30 ≤ RSI ≤ 70** → neutral, no extreme reading.

### Score contribution
| Condition | Points |
|---|---|
| `RSI < 30` | `+min(30, (30 − RSI) × 1.5)` — up to **+30** |
| `RSI > 70` | `−min(30, (RSI − 70) × 1.5)` — up to **−30** |
| otherwise | 0 |
""")

st.markdown("""<div class="note">⚠️ <b>Caveat:</b> in a strong trending market, RSI can stay > 70 (or < 30) for weeks while the stock keeps moving in that direction. The scanner does not detect trending vs. ranging regimes — RSI extremes get the same weight in both.</div>""", unsafe_allow_html=True)

st.divider()

# ─────────────────────────────────────────────────
# MACD
# ─────────────────────────────────────────────────
st.header("② MACD — Moving Average Convergence Divergence")
st.markdown("**Question it answers:** *Is short-term momentum accelerating or decelerating relative to the medium term?*")

st.markdown("### Formula")
st.markdown("""
<div class="formula">
MACD line = EMA(close, 12) − EMA(close, 26)<br>
Signal line = EMA(MACD line, 9)<br>
Histogram = MACD line − Signal line
</div>
""", unsafe_allow_html=True)

st.markdown("""
The **histogram** is what the scanner watches:
- `histogram > 0` → MACD line is above its signal line → bullish momentum.
- `histogram < 0` → bearish momentum.
- A *crossover* — sign change between yesterday's bar and today's — is the highest-conviction event.

### Score contribution
| Condition | Points |
|---|---|
| Bullish crossover (`hist[-1] > 0` & `hist[-2] ≤ 0`) | **+20** |
| Bearish crossover (`hist[-1] < 0` & `hist[-2] ≥ 0`) | **−20** |
| Histogram positive (no crossover) | +5 |
| Histogram negative (no crossover) | −5 |
""")

st.markdown("""<div class="note">💡 The +20 / −20 fires <b>only on the day the crossover happens</b>. The day after, it decays to ±5. So you get one shot at the high-weight signal.</div>""", unsafe_allow_html=True)

st.divider()

# ─────────────────────────────────────────────────
# BOLLINGER BANDS
# ─────────────────────────────────────────────────
st.header("③ Bollinger Bands")
st.markdown("**Question it answers:** *Has the price stretched far away from its recent typical range?*")

st.markdown("### Formula")
st.markdown("""
<div class="formula">
Mid band   = 20-day SMA of close<br>
Upper band = Mid + 2 × (20-day std dev)<br>
Lower band = Mid − 2 × (20-day std dev)<br>
<br>
BB position = (close − lower) / (upper − lower)
</div>
""", unsafe_allow_html=True)

st.markdown("""
- **`bb_position`** is the price's location *inside* the channel:
  - `0.0` = price is exactly on the lower band
  - `0.5` = price is on the mid band
  - `1.0` = price is exactly on the upper band

### Score contribution
| Condition | Points | Meaning |
|---|---|---|
| `bb_position < 0.1` | **+15** | Price is hugging the lower band — statistically extreme to the downside |
| `bb_position > 0.9` | **−15** | Price is hugging the upper band — stretched to the upside |
| otherwise | 0 | inside normal range |
""")

st.divider()

# ─────────────────────────────────────────────────
# SMA TREND
# ─────────────────────────────────────────────────
st.header("④ SMA Trend — Dual Moving Average")
st.markdown("**Question it answers:** *Is the medium-term trend up or down, and did it just flip?*")

st.markdown("### Setup")
st.markdown("""
- `SMA20` = simple moving average of the last 20 closes (short-term trend).
- `SMA50` = simple moving average of the last 50 closes (medium-term trend).

### The four states tracked
| State | Condition | Meaning |
|---|---|---|
| `golden_cross` | SMA20 crossed **above** SMA50 today | Classic bullish trend-change signal |
| `death_cross` | SMA20 crossed **below** SMA50 today | Classic bearish trend-change signal |
| `above` | SMA20 has been above SMA50 for ≥ 2 days | Sustained uptrend |
| `below` | SMA20 has been below SMA50 for ≥ 2 days | Sustained downtrend |

### Score contribution
| State | Points |
|---|---|
| `golden_cross` | **+20** |
| `death_cross` | **−20** |
| `above` | +5 |
| `below` | −5 |
""")

st.markdown("""<div class="note">⚠️ Like MACD, the ±20 only fires on the cross day; afterwards it decays to ±5.</div>""", unsafe_allow_html=True)

st.divider()

# ─────────────────────────────────────────────────
# VOLUME
# ─────────────────────────────────────────────────
st.header("⑤ Volume Ratio — Conviction Confirmer")
st.markdown("**Question it answers:** *Is today's price action backed by unusual participation?*")

st.markdown("### Formula")
st.markdown("""
<div class="formula">
volume_ratio = today's volume / 20-day average volume
</div>
""", unsafe_allow_html=True)

st.markdown("""
Volume is **not** directional on its own — large volume happens both when buyers and when sellers
overwhelm the order book. The scanner uses it as an **amplifier** of whatever direction the
other indicators already point to.

### Score contribution
| Condition | Effect |
|---|---|
| `volume_ratio > 1.5×` AND `score > 0` | **+15** (amplifies bullish bias) |
| `volume_ratio > 1.5×` AND `score < 0` | **−15** (amplifies bearish bias) |
| `volume_ratio > 1.5×` AND `score == 0` | nothing — no direction to confirm |
| `volume_ratio ≤ 1.5×` | 0 |
""")

st.divider()

# ─────────────────────────────────────────────────
# COMPOSITE SCORE
# ─────────────────────────────────────────────────
st.header("Composite Score & Signal Decision")

st.markdown("""
After all five indicators contribute, the score is clamped:
""")
st.markdown("""<div class="formula">score = max(−100, min(+100, sum_of_contributions))</div>""", unsafe_allow_html=True)

st.markdown("""
### Maximum possible scores

The theoretical **single-bar maximum** is:

| Direction | Indicators stacking | Max |
|---|---|---|
| Bullish | RSI deeply oversold (+30) + MACD golden cross (+20) + BB lower (+15) + SMA golden cross (+20) + volume (+15) | **+100** |
| Bearish | symmetric | **−100** |

In practice, scores above **+60** or below **−60** are rare — they require *simultaneous* extreme readings, which usually only happen at major turning points.

### Signal thresholds

```python
if   score >= +25 : signal = "BUY"
elif score <= −25 : signal = "SELL"
else              : signal = "HOLD"
```

| Score range | Signal | Typical interpretation |
|---|---|---|
| `[+50, +100]` | strong BUY | multiple indicators aligned, often near a reversal |
| `[+25, +49]` | BUY | one or two strong signals |
| `(−25, +25)` | HOLD | mixed or no extreme readings |
| `[−49, −25]` | SELL | one or two bearish signals |
| `[−100, −50]` | strong SELL | multiple bearish indicators aligned |
""")

st.divider()

# ─────────────────────────────────────────────────
# WORKED EXAMPLE
# ─────────────────────────────────────────────────
st.header("Worked Example")

st.markdown("""
Suppose the scanner returns for ticker XYZ:
- `RSI = 27`
- `MACD histogram` just turned positive (bullish cross)
- `bb_position = 0.08` (near lower band)
- `sma_trend = "above"` (no fresh cross, just sustained uptrend)
- `volume_ratio = 1.8x`

Step-by-step contribution:

| Indicator | Trigger | Points |
|---|---|---|
| RSI | 27 < 30 → oversold, `(30−27)×1.5 = 4.5` | **+4** |
| MACD | bullish_cross | **+20** |
| BB | 0.08 < 0.1 → near lower band | **+15** |
| SMA | `above` (not a cross) | **+5** |
| **Subtotal before volume** | | **+44** |
| Volume | 1.8 > 1.5 AND subtotal > 0 → confirms bullish | **+15** |
| **Final score** | | **+59** |

Result: `score = +59` → **BUY** (close to strong-buy threshold of +50).

The `reasons` list would contain:
`["RSI oversold (27)", "MACD bullish crossover", "Near lower Bollinger band", "High volume confirms (1.8x)"]`
""")

st.divider()

# ─────────────────────────────────────────────────
# DESIGN CAVEATS
# ─────────────────────────────────────────────────
st.header("Design Caveats")
st.markdown("""
A short list of things this model **doesn't** do, so you know its limits:

1. **No regime detection** — RSI and MACD work very differently in trending vs. ranging markets,
   but the same weights apply in both regimes.
2. **No interaction terms** — contributions are summed linearly. "RSI oversold + MACD cross + volume"
   is just `30 + 20 + 15 = 65`, not non-linearly amplified.
3. **No fundamentals in score** — `pe_ratio`, `market_cap`, and `sector` are pulled but only
   shown in the AI Analysis text; they don't change the BUY/SELL decision.
4. **Daily candles only** — no intraday, no weekly. A 4-hour breakout won't be reflected until end-of-day.
5. **Crossover decay** — both MACD and SMA crossovers fire ±20 only on the exact day of the cross;
   miss that day and the signal is already worth only ±5. There is no "recently crossed" memory.
6. **Symmetric thresholds** — BUY and SELL trigger at the same `±25`. There is no asymmetry
   for, e.g., "be slower to go short."
""")

st.divider()

# Quick navigation back
if st.button("← Back to Dashboard", key="back_bottom"):
    st.switch_page("app.py")
