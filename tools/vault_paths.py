"""Where things live in the Handicapper Desk vault. Every script that writes the vault reads its folders from here."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VAULT = os.environ.get("EDGE_VAULT") or os.path.join(ROOT, "Handicapper Desk")

DESK = "01 Desk"
STRAT_MM = "02 Strategies/Market Making"
STRAT_SB = "02 Strategies/Sportsbook"
BACKTESTS = "03 Backtests"
RESEARCH = "04 Research"
MODELS = "05 Models"
JOURNAL = "06 Journal"
RESULTS = "07 Results"
ARCHIVE = "08 Archive"
TEMPLATES = "Templates"
META = "_Meta"

DASHBOARD = "Dashboard"
#: The only values `status` may take on a strategy note (see _Meta/Taxonomy).
STATUSES = ("idea", "testing", "tested", "candidate", "not-proven", "retired")

#: The model note a market-making strategy rests on, read from its one-line description.
_MODELS = (("classic", "Classic Avellaneda-Stoikov model"), ("binary", "Binary-adapted model"), ("rodlaf", "Reference bot model"),
           ("pair", "Pair selling model"), ("two markets", "Pair selling model"), ("hybrid", "Sharp fair value model"),
           ("simplified", "Simplified inventory model"), ("control", "Join the touch control"))


def model_for(description: str) -> str:
    """Name of the model note, or "" when the description is not recognised (the vault test then flags the strategy)."""
    low = (description or "").lower()
    return next((note for word, note in _MODELS if word in low), "")


def path(*parts: str) -> str:
    return os.path.join(VAULT, *parts)
