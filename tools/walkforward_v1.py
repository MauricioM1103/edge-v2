"""Walk-forward test on the first-pitch (V1) pick record. See backtest/walkforward.py.

    python tools/walkforward_v1.py            # report
    python tools/walkforward_v1.py --refresh  # pull the newest V1 logs first
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest import walkforward  # noqa: E402

if __name__ == "__main__":
    if "--refresh" in sys.argv[1:]:
        print(walkforward.refresh_logs())
    walkforward.print_report(walkforward.report())
