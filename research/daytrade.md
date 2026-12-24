# Day trading backtest

Two years of hourly bars, 10,000 kr split between a European and a US session, normal Saxo account (no currency charge per trade), commission with minimums, 0.03% spread each way, 27% Danish share tax on yearly net gains. Nothing held overnight. Paper research, not investment advice.

| Rule | Per year | US session | EU session | Worst drop | Round trips a day |
|---|---|---|---|---|---|
| gap reversal, 1 per session, NO COSTS | 88.3% | 3.9 | 132.4 | -24.7% | 1.95 |
| gap reversal, 2 per session, market filter, NO COSTS | 76.5% | 80.3 | 72.1 | -9.4% | 1.93 |
| gap reversal, 1 per session, market filter, NO COSTS | 68.2% | 70.3 | 65.5 | -11.7% | 0.96 |
| gap reversal, 2 per session, NO COSTS | 60.9% | 27.3 | 85.4 | -23.1% | 3.9 |
| gap reversal, 2 per session, market filter, 100,000 kr | 30.6% | 33.1 | 27.9 | -13.2% | 1.93 |
| first-hour momentum, 1 per session, NO COSTS | 29.7% | 36.3 | 25.0 | -17.8% | 1.96 |
| gap reversal, 1 per session, market filter, 100,000 kr | 26.8% | 27.1 | 24.3 | -19.6% | 0.96 |
| opening-range break, 1 per session, NO COSTS | 20.3% | 19.5 | 23.0 | -19.2% | 1.88 |
| first-hour momentum, 2 per session, NO COSTS | 19.2% | 17.8 | 21.7 | -16.0% | 3.91 |
| Buy and hold: half S&P 500, half STOXX Europe 600 (not day trading) | 11.3% |  |  | -18.8% | 0.0 |
| opening-range break, 2 per session, NO COSTS | 11.1% | 5.0 | 17.4 | -14.5% | 3.85 |
| first-hour momentum, 2 per session, market filter, NO COSTS | 9.8% | 10.7 | 9.0 | -10.3% | 1.93 |
| gap momentum, 1 per session, market filter, NO COSTS | 7.4% | 31.3 | -36.9 | -22.8% | 0.96 |
| opening-range break, 2 per session, market filter, NO COSTS | 6.9% | 4.3 | 9.4 | -9.0% | 1.91 |
| first-hour momentum, 1 per session, market filter, NO COSTS | 6.4% | 9.3 | 3.3 | -18.5% | 0.97 |
| opening-range break, 1 per session, market filter, NO COSTS | 4.7% | 3.9 | 5.4 | -15.5% | 0.94 |
| first-hour reversal, 2 per session, NO COSTS | 4.4% | 20.3 | -19.0 | -24.2% | 3.91 |
| first-hour reversal, 1 per session, market filter, NO COSTS | 3.4% | 11.1 | -5.3 | -23.4% | 0.97 |
| gap momentum, 2 per session, market filter, NO COSTS | 2.8% | 21.9 | -27.7 | -16.1% | 1.93 |
| first-hour reversal, 1 per session, NO COSTS | 2.2% | 18.0 | -20.3 | -32.3% | 1.96 |
| first-hour reversal, 2 per session, market filter, NO COSTS | 0.1% | 6.7 | -7.5 | -18.9% | 1.93 |
| gap reversal, 1 per session, 100,000 kr | -0.1% | -39.8 | 22.5 | -70.8% | 1.95 |
| gap momentum, 1 per session, NO COSTS | -12.0% | 10.2 | -64.7 | -63.3% | 1.95 |
| hourly rotation, 1 per session, NO COSTS | -16.2% | -17.2 | -14.0 | -46.4% | 11.12 |
| first-hour momentum, 1 per session, market filter, 100,000 kr | -19.6% | -17.5 | -21.7 | -53.4% | 0.97 |
| gap momentum, 1 per session, market filter, 100,000 kr | -19.9% | -0.9 | -58.9 | -58.2% | 0.96 |
| opening-range break, 1 per session, market filter, 100,000 kr | -20.2% | -20.6 | -19.8 | -54.3% | 0.94 |
| gap reversal, 1 per session, market filter, 10,000 kr | -20.5% | 0.9 | -100.0 | -74.8% | 0.66 |
| first-hour reversal, 1 per session, market filter, 100,000 kr | -22.6% | -16.1 | -29.9 | -56.9% | 0.97 |
| first-hour momentum, 2 per session, market filter, 100,000 kr | -23.6% | -16.4 | -32.1 | -58.4% | 1.93 |
| opening-range break, 2 per session, market filter, 100,000 kr | -26.2% | -21.1 | -31.9 | -61.8% | 1.91 |
| hourly rotation, 2 per session, NO COSTS | -26.9% | -22.8 | -31.2 | -62.5% | 21.93 |
| gap momentum, 2 per session, market filter, 100,000 kr | -27.5% | -7.9 | -100.0 | -65.1% | 1.92 |
| first-hour momentum, 1 per session, 100,000 kr | -28.1% | -21.0 | -35.1 | -70.4% | 1.96 |
| gap momentum, 2 per session, NO COSTS | -31.1% | -16.3 | -58.1 | -70.1% | 3.9 |
| first-hour reversal, 2 per session, market filter, 100,000 kr | -31.9% | -19.4 | -51.4 | -68.6% | 1.93 |
| opening-range break, 1 per session, 100,000 kr | -32.5% | -28.8 | -35.3 | -73.8% | 1.88 |
| gap momentum, 1 per session, market filter, 10,000 kr | -36.2% | -18.9 | -100.0 | -76.0% | 0.62 |
| gap reversal, 2 per session, 100,000 kr | -39.3% | -26.3 | -61.5 | -77.1% | 3.9 |
| first-hour reversal, 2 per session, 100,000 kr | -44.9% | -30.3 | -100.0 | -83.4% | 3.09 |
| first-hour reversal, 1 per session, 100,000 kr | -46.1% | -31.7 | -100.0 | -84.8% | 1.79 |
| first-hour momentum, 2 per session, 100,000 kr | -46.6% | -32.0 | -100.0 | -87.4% | 3.34 |
| gap momentum, 1 per session, 100,000 kr | -49.6% | -36.1 | -100.0 | -89.6% | 1.75 |
| opening-range break, 2 per session, 100,000 kr | -52.9% | -39.9 | -100.0 | -90.4% | 3.25 |
| opening-range break, 1 per session, market filter, 10,000 kr | -58.6% | -47.4 | -100.0 | -93.0% | 0.6 |
| first-hour reversal, 1 per session, market filter, 10,000 kr | -60.4% | -49.6 | -100.0 | -93.2% | 0.64 |
| first-hour momentum, 1 per session, market filter, 10,000 kr | -61.1% | -50.6 | -100.0 | -94.3% | 0.63 |
| gap momentum, 2 per session, 100,000 kr | -69.3% | -61.1 | -100.0 | -96.8% | 2.85 |
| first-hour momentum, 1 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.63 |
| first-hour momentum, 2 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.62 |
| first-hour momentum, 2 per session, market filter, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.64 |
| first-hour reversal, 1 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.64 |
| first-hour reversal, 2 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.64 |
| first-hour reversal, 2 per session, market filter, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.68 |
| gap reversal, 1 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.45 |
| gap reversal, 2 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.59 |
| gap reversal, 2 per session, market filter, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.85 |
| gap momentum, 1 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.61 |
| gap momentum, 2 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.63 |
| gap momentum, 2 per session, market filter, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.68 |
| opening-range break, 1 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.71 |
| opening-range break, 2 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.63 |
| opening-range break, 2 per session, market filter, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.64 |
| hourly rotation, 1 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 11.12 |
| hourly rotation, 1 per session, 100,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 11.12 |
| hourly rotation, 2 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 21.93 |
| hourly rotation, 2 per session, 100,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 21.93 |
