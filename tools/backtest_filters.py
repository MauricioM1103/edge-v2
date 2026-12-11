"""Backtest pick filters on real results. See backtest/filter_backtest.py.

    python tools/backtest_filters.py            # table of every filter
    python tools/backtest_filters.py --refresh  # re-download final scores
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest import filter_backtest  # noqa: E402

if __name__ == "__main__":
    filter_backtest.run(refresh="--refresh" in sys.argv[1:])
