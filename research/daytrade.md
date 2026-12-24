# Day trading backtest

Two years of hourly bars, 10,000 kr split between a European and a US session, normal Saxo account (no currency charge per trade), commission with minimums, 0.03% spread each way, 27% Danish share tax on yearly net gains. Nothing held overnight. Paper research, not investment advice.

| Rule | Per year | US session | EU session | Worst drop | Round trips a day |
|---|---|---|---|---|---|
| gap reversal, 1 per session, NO COSTS | 81.4% | 6.4 | 122.5 | -24.7% | 1.95 |
| gap reversal, 2 per session, NO COSTS | 58.6% | 27.7 | 81.7 | -21.9% | 3.89 |
| first-hour momentum, 1 per session, NO COSTS | 30.9% | 39.0 | 24.4 | -17.8% | 1.95 |
| opening-range break, 1 per session, NO COSTS | 21.2% | 22.5 | 21.8 | -20.5% | 1.88 |
| first-hour momentum, 2 per session, NO COSTS | 19.3% | 18.3 | 21.4 | -16.6% | 3.9 |
| opening-range break, 2 per session, NO COSTS | 12.0% | 7.3 | 17.2 | -13.8% | 3.84 |
| Buy and hold: half S&P 500, half STOXX Europe 600 (not day trading) | 11.4% |  |  | -18.8% | 0.0 |
| first-hour momentum, 2 per session, market filter, NO COSTS | 11.1% | 13.1 | 9.0 | -10.3% | 1.93 |
| first-hour momentum, 1 per session, market filter, NO COSTS | 8.9% | 13.8 | 3.4 | -18.5% | 0.96 |
| opening-range break, 2 per session, market filter, NO COSTS | 8.0% | 6.8 | 9.2 | -9.0% | 1.91 |
| opening-range break, 1 per session, market filter, NO COSTS | 5.8% | 6.1 | 5.5 | -14.4% | 0.94 |
| first-hour reversal, 2 per session, NO COSTS | 4.1% | 19.0 | -17.4 | -24.2% | 3.9 |
| first-hour reversal, 1 per session, market filter, NO COSTS | 3.9% | 11.5 | -4.7 | -23.4% | 0.96 |
| first-hour reversal, 1 per session, NO COSTS | 0.9% | 15.7 | -19.7 | -32.3% | 1.95 |
| first-hour reversal, 2 per session, market filter, NO COSTS | 0.9% | 7.8 | -7.1 | -18.9% | 1.93 |
| gap reversal, 1 per session, 100,000 kr | -3.3% | -38.3 | 17.6 | -70.8% | 1.95 |
| gap momentum, 1 per session, NO COSTS | -10.8% | 11.7 | -63.3 | -61.2% | 1.95 |
| hourly rotation, 1 per session, NO COSTS | -15.9% | -16.0 | -14.6 | -45.9% | 11.09 |
| first-hour momentum, 1 per session, market filter, 100,000 kr | -17.7% | -13.9 | -21.6 | -50.9% | 0.96 |
| opening-range break, 1 per session, market filter, 100,000 kr | -19.4% | -18.9 | -19.7 | -53.6% | 0.94 |
| first-hour reversal, 1 per session, market filter, 100,000 kr | -22.1% | -15.7 | -29.5 | -55.9% | 0.96 |
| first-hour momentum, 2 per session, market filter, 100,000 kr | -22.6% | -14.5 | -32.4 | -57.1% | 1.93 |
| opening-range break, 2 per session, market filter, 100,000 kr | -25.2% | -19.0 | -32.2 | -60.6% | 1.91 |
| hourly rotation, 2 per session, NO COSTS | -26.6% | -21.9 | -31.7 | -62.1% | 21.87 |
| first-hour momentum, 1 per session, 100,000 kr | -27.1% | -19.4 | -35.2 | -70.0% | 1.95 |
| gap momentum, 2 per session, NO COSTS | -30.4% | -15.7 | -56.8 | -68.9% | 3.89 |
| first-hour reversal, 2 per session, market filter, 100,000 kr | -31.3% | -18.5 | -51.3 | -67.7% | 1.93 |
| opening-range break, 1 per session, 100,000 kr | -31.5% | -26.8 | -35.7 | -73.6% | 1.88 |
| gap reversal, 2 per session, 100,000 kr | -39.6% | -26.0 | -64.1 | -77.4% | 3.89 |
| first-hour reversal, 2 per session, 100,000 kr | -45.4% | -31.0 | -100.0 | -83.6% | 3.09 |
| first-hour momentum, 2 per session, 100,000 kr | -46.3% | -31.6 | -100.0 | -87.1% | 3.34 |
| first-hour reversal, 1 per session, 100,000 kr | -47.1% | -32.9 | -100.0 | -85.3% | 1.79 |
| gap momentum, 1 per session, 100,000 kr | -48.9% | -35.3 | -100.0 | -89.7% | 1.75 |
| opening-range break, 2 per session, 100,000 kr | -51.6% | -38.3 | -100.0 | -89.7% | 3.25 |
| opening-range break, 1 per session, market filter, 10,000 kr | -57.2% | -45.6 | -100.0 | -92.3% | 0.6 |
| first-hour momentum, 1 per session, market filter, 10,000 kr | -58.6% | -47.5 | -100.0 | -93.1% | 0.63 |
| first-hour reversal, 1 per session, market filter, 10,000 kr | -59.2% | -48.1 | -100.0 | -92.6% | 0.63 |
| gap momentum, 2 per session, 100,000 kr | -68.8% | -60.4 | -100.0 | -96.7% | 2.85 |
| first-hour momentum, 1 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.63 |
| first-hour momentum, 2 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.62 |
| first-hour momentum, 2 per session, market filter, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.64 |
| first-hour reversal, 1 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.64 |
| first-hour reversal, 2 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.64 |
| first-hour reversal, 2 per session, market filter, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.68 |
| gap reversal, 1 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.45 |
| gap reversal, 2 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.59 |
| gap momentum, 1 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.61 |
| gap momentum, 2 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.63 |
| opening-range break, 1 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.71 |
| opening-range break, 2 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.63 |
| opening-range break, 2 per session, market filter, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 0.64 |
| hourly rotation, 1 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 11.09 |
| hourly rotation, 1 per session, 100,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 11.09 |
| hourly rotation, 2 per session, 10,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 21.87 |
| hourly rotation, 2 per session, 100,000 kr | -100.0% | -100.0 | -100.0 | -100.0% | 21.87 |
