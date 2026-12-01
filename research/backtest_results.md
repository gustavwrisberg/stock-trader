# Backtest results

Price-only backtest of the trading rules, with real Danish costs, to choose the parameters.

    python research/backtest.py            # needs Yahoo Finance access (run it via GitHub Actions)

What it can and cannot tell you
- It tests the parts that depend only on prices: momentum ranking, the 200-day trend filter,
  number of holdings, rebalance frequency, keep band, whole shares, fees, FX and tax drag.
- It CANNOT test the skill's fundamental score: free data has no point-in-time history of
  statements, and using today's statements on old prices would be look-ahead bias.
- The universe is today's large companies, so returns are flattered by survivorship bias. Use the
  results to compare variants with each other, not as a forecast.

Period 2012-01-03 to 2026-11-30, values in DKK after Saxo costs and 17% ASK tax.
value_of_80k_after_10y_real_kr: 80,000 kr put in 10 years before the end, in start-month kroner after Danish inflation (Statistics Denmark PRIS01).

## Baselines, 10,000 kr

| name                                        |   cagr_pct |   cagr_2012_2018_pct |   cagr_2019_now_pct |   sharpe |   max_drawdown_pct |   worst_year_pct |
|:--------------------------------------------|-----------:|---------------------:|--------------------:|---------:|-------------------:|-----------------:|
| S&P 500 ETF, buy and hold                   |      13.34 |                12.07 |               14.49 |     0.77 |              -33.1 |            -17.4 |
| Same 113 stocks, equal weight, buy and hold |      16.86 |                 6.52 |               26.9  |     0.8  |              -44.5 |            -39.4 |

## Starting with 10,000 kr (sorted by Sharpe)

| name                                                           |   cagr_pct |   cagr_2012_2018_pct |   cagr_2019_now_pct |   sharpe |   max_drawdown_pct |   worst_year_pct |   costs_pct_per_year |   turnover_x_per_year |   value_of_80k_after_10y_real_kr |
|:---------------------------------------------------------------|-----------:|---------------------:|--------------------:|---------:|-------------------:|-----------------:|---------------------:|----------------------:|---------------------------------:|
| 3 stocks, monthly, keep top 6, no filter, 12-1m momentum       |      40.55 |                32.8  |               48.32 |     1.17 |              -32.5 |             -1.2 |                 1.43 |                  1.88 |                          2614054 |
| 3 stocks, monthly, keep top 6, trend filter, 12-1m momentum    |      37.3  |                30.19 |               44.72 |     1.12 |              -39.9 |             -0.6 |                 1.6  |                  2.1  |                          1999910 |
| 3 stocks, quarterly, keep top 6, no filter, 12-1m momentum     |      38.25 |                28.18 |               47.58 |     1.1  |              -41.3 |            -13.9 |                 0.88 |                  1.15 |                          2162306 |
| 6 stocks, quarterly, keep top 12, no filter, 12-1m momentum    |      32.39 |                24.57 |               39.77 |     1.1  |              -34.9 |             -7.3 |                 0.95 |                  1.22 |                          1229263 |
| 5 stocks, monthly, keep top 10, NO COSTS (reference)           |      33.32 |                27.76 |               38.99 |     1.1  |              -31.9 |             -4.9 |                 0    |                  1.93 |                          1433844 |
| 4 stocks, quarterly, keep top 4, no filter, 12-1m momentum     |      35.48 |                24.24 |               46.34 |     1.1  |              -34.9 |             -6.9 |                 1.29 |                  1.68 |                          1939755 |
| 4 stocks, monthly, keep top 8, trend filter, 12-1m momentum    |      34.21 |                28.14 |               40.41 |     1.09 |              -34.8 |             -7.3 |                 1.38 |                  1.8  |                          1460733 |
| 4 stocks, quarterly, keep top 4, trend filter, 12-1m momentum  |      34.95 |                25.99 |               43.28 |     1.09 |              -39.5 |             -6.3 |                 1.27 |                  1.66 |                          1670014 |
| 5 stocks, quarterly, keep top 10, trend filter, 12-1m momentum |      32.88 |                24.5  |               40.89 |     1.08 |              -34.2 |             -6.7 |                 0.98 |                  1.26 |                          1468118 |
| 5 stocks, quarterly, keep top 5, no filter, 12-1m momentum     |      32.75 |                24.13 |               40.88 |     1.07 |              -37   |             -7.1 |                 1.18 |                  1.53 |                          1384700 |
| 3 stocks, monthly, keep top 3, trend filter, 12-1m momentum    |      35.34 |                33.25 |               37.71 |     1.06 |              -43.9 |            -13.4 |                 2.87 |                  3.76 |                          1497314 |
| 5 stocks, monthly, keep top 10, no filter, 12-1m momentum      |      31.33 |                26.1  |               36.62 |     1.06 |              -32.9 |             -5.7 |                 1.29 |                  1.66 |                          1206140 |
| 5 stocks, monthly, keep top 10, trend filter, 12-1m momentum   |      31.47 |                25.47 |               37.54 |     1.05 |              -31.7 |             -5.6 |                 1.48 |                  1.9  |                          1294672 |
| 6 stocks, quarterly, keep top 12, trend filter, 12-1m momentum |      30.47 |                22.49 |               37.89 |     1.05 |              -37.2 |             -5.8 |                 1    |                  1.28 |                          1134377 |
| 6 stocks, quarterly, keep top 6, no filter, 12-1m momentum     |      30.97 |                23.53 |               37.89 |     1.05 |              -36.9 |             -5.7 |                 1.29 |                  1.65 |                          1149190 |
| 8 stocks, quarterly, keep top 8, no filter, 12-1m momentum     |      27.98 |                19.5  |               36.05 |     1.04 |              -33.9 |             -3.4 |                 1.32 |                  1.64 |                           992010 |
| 3 stocks, monthly, keep top 3, no filter, 12-1m momentum       |      35.36 |                34.27 |               36.8  |     1.04 |              -41.9 |            -10.2 |                 2.67 |                  3.51 |                          1381745 |
| 3 stocks, quarterly, keep top 3, no filter, 12-1m momentum     |      35.01 |                32.63 |               37.78 |     1.04 |              -40.4 |             -9.2 |                 1.41 |                  1.85 |                          1536910 |
| 5 stocks, monthly, keep top 5, trend filter, 12-1m momentum    |      30.96 |                25.66 |               36.41 |     1.04 |              -35   |              3.2 |                 2.64 |                  3.42 |                          1255525 |
| 3 stocks, quarterly, keep top 3, trend filter, 12-1m momentum  |      33.88 |                31.82 |               36.34 |     1.03 |              -40.4 |             -9.4 |                 1.43 |                  1.87 |                          1377761 |
| 4 stocks, monthly, keep top 8, no filter, 12-1m momentum       |      31.73 |                27.78 |               35.78 |     1.03 |              -41.3 |            -10.1 |                 1.5  |                  1.95 |                          1093740 |
| 5 stocks, quarterly, keep top 10, no filter, 12-1m momentum    |      30.96 |                23.91 |               37.5  |     1.03 |              -37   |            -14.8 |                 1.01 |                  1.31 |                          1155613 |
| 5 stocks, quarterly, keep top 5, trend filter, 12-1m momentum  |      30.89 |                23.24 |               38.05 |     1.03 |              -37   |             -6.8 |                 1.22 |                  1.58 |                          1181161 |
| 6 stocks, monthly, keep top 6, no filter, 12-1m momentum       |      28.87 |                24.89 |               32.83 |     1.02 |              -34.5 |             -9   |                 2.49 |                  3.2  |                           814320 |
| 6 stocks, quarterly, keep top 6, trend filter, 12-1m momentum  |      29.37 |                22.71 |               35.55 |     1.02 |              -36.7 |             -4.6 |                 1.27 |                  1.62 |                          1009709 |
| 8 stocks, quarterly, keep top 16, no filter, 12-1m momentum    |      27.54 |                18.7  |               35.9  |     1.02 |              -34.3 |             -4.5 |                 0.91 |                  1.12 |                           941345 |
| 4 stocks, quarterly, keep top 8, trend filter, 12-1m momentum  |      32.18 |                24.59 |               39.16 |     1.02 |              -40   |            -17.3 |                 1.1  |                  1.44 |                          1240626 |
| 4 stocks, quarterly, keep top 8, no filter, 12-1m momentum     |      31.69 |                24.72 |               38.09 |     1.01 |              -38.1 |            -18.4 |                 1.02 |                  1.34 |                          1195641 |
| 5 stocks, quarterly, keep top 10, no filter, 6-1m momentum     |      28.62 |                18.5  |               38.5  |     1.01 |              -35.9 |             -2.5 |                 1.84 |                  2.36 |                          1191530 |
| 3 stocks, quarterly, keep top 6, no filter, 6-1m momentum      |      32.61 |                18.71 |               46.77 |     1.01 |              -41.5 |             -9.9 |                 1.85 |                  2.41 |                          1820456 |

## Baselines, 100,000 kr

| name                                        |   cagr_pct |   cagr_2012_2018_pct |   cagr_2019_now_pct |   sharpe |   max_drawdown_pct |   worst_year_pct |
|:--------------------------------------------|-----------:|---------------------:|--------------------:|---------:|-------------------:|-----------------:|
| S&P 500 ETF, buy and hold                   |      13.35 |                12.09 |               14.5  |     0.78 |              -33.1 |            -17.4 |
| Same 113 stocks, equal weight, buy and hold |      16.81 |                13.25 |               20.09 |     0.96 |              -32.7 |            -21.8 |

## Starting with 100,000 kr (sorted by Sharpe)

| name                                                           |   cagr_pct |   cagr_2012_2018_pct |   cagr_2019_now_pct |   sharpe |   max_drawdown_pct |   worst_year_pct |   costs_pct_per_year |   turnover_x_per_year |   value_of_80k_after_10y_real_kr |
|:---------------------------------------------------------------|-----------:|---------------------:|--------------------:|---------:|-------------------:|-----------------:|---------------------:|----------------------:|---------------------------------:|
| 3 stocks, monthly, keep top 6, no filter, 12-1m momentum       |      40.71 |                33.12 |               48.34 |     1.17 |              -32.7 |             -1.2 |                 1.43 |                  1.89 |                          2620876 |
| 3 stocks, monthly, keep top 6, trend filter, 12-1m momentum    |      37.45 |                30.42 |               44.78 |     1.12 |              -39.9 |             -0.3 |                 1.6  |                  2.1  |                          2008182 |
| 3 stocks, quarterly, keep top 6, no filter, 12-1m momentum     |      38.39 |                28.44 |               47.6  |     1.1  |              -40.9 |            -14   |                 0.88 |                  1.15 |                          2182908 |
| 6 stocks, quarterly, keep top 12, no filter, 12-1m momentum    |      32.29 |                24.2  |               39.84 |     1.1  |              -36.8 |             -7.6 |                 0.93 |                  1.23 |                          1219881 |
| 5 stocks, monthly, keep top 10, NO COSTS (reference)           |      33.27 |                27.62 |               39.03 |     1.1  |              -32.2 |             -5.1 |                 0    |                  1.93 |                          1431164 |
| 4 stocks, quarterly, keep top 4, trend filter, 12-1m momentum  |      34.85 |                25.96 |               43.35 |     1.09 |              -34.6 |             -6.2 |                 1.26 |                  1.66 |                          1650181 |
| 4 stocks, monthly, keep top 8, trend filter, 12-1m momentum    |      34.24 |                28.04 |               40.54 |     1.09 |              -35   |             -6.9 |                 1.38 |                  1.81 |                          1442112 |
| 5 stocks, quarterly, keep top 10, trend filter, 12-1m momentum |      33.33 |                25.39 |               40.94 |     1.09 |              -33.6 |             -6.9 |                 0.96 |                  1.27 |                          1476017 |
| 4 stocks, quarterly, keep top 4, no filter, 12-1m momentum     |      35.53 |                23.32 |               47.2  |     1.09 |              -40   |             -6.8 |                 1.28 |                  1.69 |                          1927755 |
| 6 stocks, quarterly, keep top 6, no filter, 12-1m momentum     |      31.91 |                24.59 |               38.74 |     1.07 |              -36.8 |             -6   |                 1.22 |                  1.6  |                          1221021 |
| 5 stocks, quarterly, keep top 5, no filter, 12-1m momentum     |      33.06 |                24.81 |               40.84 |     1.07 |              -37   |             -6.3 |                 1.18 |                  1.55 |                          1384655 |
| 3 stocks, monthly, keep top 3, trend filter, 12-1m momentum    |      35.33 |                33.24 |               37.68 |     1.06 |              -44   |            -13.6 |                 2.87 |                  3.78 |                          1489801 |
| 5 stocks, monthly, keep top 10, no filter, 12-1m momentum      |      31.76 |                27.06 |               36.56 |     1.06 |              -33.1 |             -5.4 |                 1.27 |                  1.67 |                          1209881 |
| 5 stocks, monthly, keep top 10, trend filter, 12-1m momentum   |      31.68 |                26.03 |               37.4  |     1.06 |              -32.1 |             -5.7 |                 1.46 |                  1.91 |                          1284283 |
| 6 stocks, quarterly, keep top 12, trend filter, 12-1m momentum |      30.92 |                23.61 |               37.79 |     1.06 |              -35.3 |             -6.1 |                 0.98 |                  1.29 |                          1124230 |
| 8 stocks, quarterly, keep top 8, no filter, 12-1m momentum     |      28.71 |                20.92 |               36.11 |     1.06 |              -33.6 |             -3.7 |                 1.25 |                  1.64 |                          1007443 |
| 5 stocks, monthly, keep top 5, trend filter, 12-1m momentum    |      31.51 |                26.71 |               36.49 |     1.05 |              -35   |              3.1 |                 2.61 |                  3.43 |                          1251305 |
| 3 stocks, quarterly, keep top 3, no filter, 12-1m momentum     |      34.96 |                32.55 |               37.74 |     1.04 |              -40.5 |             -9.3 |                 1.41 |                  1.86 |                          1521009 |
| 3 stocks, monthly, keep top 3, no filter, 12-1m momentum       |      35.48 |                34.53 |               36.81 |     1.04 |              -42   |            -10.3 |                 2.68 |                  3.52 |                          1381666 |
| 8 stocks, quarterly, keep top 16, no filter, 12-1m momentum    |      28.21 |                19.12 |               36.82 |     1.04 |              -34.5 |             -2.2 |                 0.85 |                  1.12 |                          1022311 |
| 5 stocks, quarterly, keep top 5, trend filter, 12-1m momentum  |      31.46 |                24.16 |               38.3  |     1.04 |              -36.9 |             -5.8 |                 1.21 |                  1.59 |                          1198537 |
| 6 stocks, monthly, keep top 6, no filter, 12-1m momentum       |      29.62 |                25.85 |               33.38 |     1.04 |              -34.2 |             -9.9 |                 2.46 |                  3.24 |                           868635 |
| 6 stocks, quarterly, keep top 6, trend filter, 12-1m momentum  |      29.96 |                23.79 |               35.68 |     1.03 |              -36.7 |             -4.4 |                 1.24 |                  1.62 |                          1020627 |
| 3 stocks, quarterly, keep top 3, trend filter, 12-1m momentum  |      33.97 |                31.97 |               36.35 |     1.03 |              -40.5 |             -9.3 |                 1.43 |                  1.88 |                          1372306 |
| 4 stocks, monthly, keep top 8, no filter, 12-1m momentum       |      31.99 |                28.18 |               35.89 |     1.03 |              -41.5 |            -10.3 |                 1.49 |                  1.96 |                          1095369 |
| 5 stocks, quarterly, keep top 10, no filter, 12-1m momentum    |      31.04 |                24.92 |               36.67 |     1.03 |              -37.3 |            -15.6 |                 1.01 |                  1.32 |                          1096863 |
| 5 stocks, monthly, keep top 5, no filter, 12-1m momentum       |      30.33 |                27.39 |               33.62 |     1.02 |              -38.9 |             -7.4 |                 2.53 |                  3.32 |                          1095727 |
| 4 stocks, quarterly, keep top 8, trend filter, 12-1m momentum  |      32.18 |                24.73 |               39.03 |     1.02 |              -39.3 |            -17.8 |                 1.1  |                  1.44 |                          1250302 |
| 3 stocks, quarterly, keep top 6, trend filter, 12-1m momentum  |      33.64 |                26.32 |               40.37 |     1.02 |              -40.5 |            -20.4 |                 0.9  |                  1.18 |                          1490032 |
| 3 stocks, quarterly, keep top 6, no filter, 6-1m momentum      |      32.77 |                18.28 |               47.55 |     1.01 |              -41.8 |             -8.3 |                 1.84 |                  2.42 |                          1875958 |
