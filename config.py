"""Stock Dashboard Configuration"""
import os, json
from pathlib import Path

# --- Claude API ---
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
CLAUDE_MODEL = "claude-sonnet-4-20250514"
CLAUDE_MAX_TOKENS = 4096

# --- Default watchlist ---
DEFAULT_WATCHLIST = [
    "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA",
    "META", "TSLA", "JPM", "V", "UNH",
]

# --- Technical indicator params ---
RSI_PERIOD = 14
MACD_FAST, MACD_SLOW, MACD_SIGNAL = 12, 26, 9
BB_PERIOD, BB_STD = 20, 2
SMA_SHORT, SMA_LONG = 20, 50
VOLUME_AVG_PERIOD = 20

# --- Signal thresholds ---
RSI_OVERSOLD, RSI_OVERBOUGHT = 30, 70

# --- Data settings ---
LOOKBACK_DAYS = 120

# --- Watchlist persistence ---
WATCHLIST_FILE = Path(__file__).parent / "watchlist.json"

def load_watchlist() -> list[str]:
    if WATCHLIST_FILE.exists():
        with open(WATCHLIST_FILE) as f:
            return json.load(f)
    return DEFAULT_WATCHLIST.copy()

def save_watchlist(tickers: list[str]):
    with open(WATCHLIST_FILE, "w") as f:
        json.dump(sorted(set(t.upper().strip() for t in tickers if t.strip())), f, indent=2)
