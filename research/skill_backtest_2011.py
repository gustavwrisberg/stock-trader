"""The skill-score backtest on the S&P 100 as it stood at the end of 2011, losers included.

    python research/skill_backtest_2011.py   # run it via Actions -> Backtest, script skill_backtest_2011

Today's stock list only holds companies that did well, which flatters momentum and hides what a quality
screen protects you from. This runs the same test (research/skill_backtest.py) on the 100 large US companies
an investor could actually have picked from on 30 Dec 2011: Intel, GE, Citigroup, Ford, Xerox, Alcoa and
Freeport-McMoRan as well as Apple and Microsoft. Companies whose price history Yahoo no longer has (mostly
takeovers; also Avon and Sprint) are left out and listed in the results.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from skill_backtest import main  # noqa: E402

if __name__ == "__main__":
    main("universe_sp100_2011.json", "skill_backtest_2011")
