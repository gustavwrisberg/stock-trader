# Skill score backtest (point-in-time, SEC EDGAR)

Stock list: universe_sp100_2011.json

Backtest of the stock-analysis skill's score, using only the annual reports filed at each date.

    python research/skill_backtest.py     # needs Yahoo Finance and SEC EDGAR (run it via Actions -> Backtest)

The question: does the skill's score add anything on top of momentum? So the live rules (4 stocks, quarterly,
keep while ranked in the top 8, 50% skill score + 50% momentum, skip companies scoring below 5 or vetoed by a
red-flag gate) are compared with momentum alone on exactly the same stocks.

How the score is rebuilt at each quarterly rebalance
- Statements: SEC EDGAR company facts (research/edgar.py). Only numbers filed on or before the rebalance day
  are used, as first reported. Four fiscal years, like the live bot gets from Yahoo.
- Metrics: the live code (trader/fundamentals.py); score: the skill's own score.py, unmodified.
- Valuation: market value at the rebalance day = today's market value scaled by the price change and the
  share-count change since (stock splits taken out), converted to the reporting currency at that day's rate.
- Manual red flags (config/flags.json) are left out: they were written with today's knowledge.

Limits
- Only companies listed in the US file with the SEC: the European listings are not covered. Foreign companies
  (TSM, BABA, SONY...) filed machine-readable 20-F reports only from about 2018, so before that they have no
  score and the skill strategy cannot pick them; the fair control ("momentum, same scored stocks") has the same
  restriction.
- The universe is today's companies (survivorship bias), and that bias works AGAINST the skill: the stock list
  only holds companies that turned out well, including ones that were unprofitable or expensive for years
  (Tesla, Nvidia...). Momentum rode those; the skill's quality and valuation screens avoided them. The companies
  the skill would have saved you from -- the ones that went bust or shrank -- are not in the list. So this test
  understates what the skill's filter is worth, and the gap to momentum should be read as an upper bound.
- Valuation for some US-listed Asian companies (ADRs) is anchored on Yahoo's market value, which is wrong for a
  few (SMFG, Baidu); the "without valuation" variant shows the result does not hinge on that.

## Left out (no price history)

- AVP: Avon Products: shrank for years, sold to Natura in 2020 for shares
- BHI: Baker Hughes: merged with GE's oil business in 2017
- DELL: Dell: taken private in 2013 for cash
- DOW: Dow Chemical: merged with DuPont in 2017 (today's DOW is a 2019 spin-off)
- EMC: EMC: bought by Dell in 2016
- HNZ: H.J. Heinz: bought by Berkshire Hathaway and 3G in 2013 for cash
- MON: Monsanto: bought by Bayer in 2018 for cash
- NWSA: News Corp: split in 2013; the old company became 21st Century Fox, bought by Disney in 2019
- NYX: NYSE Euronext: bought by ICE in 2013
- RTN: Raytheon: merged into United Technologies (RTX) in 2020
- S: Sprint Nextel: lost money for years, merged into T-Mobile in 2020
- SLE: Sara Lee: split up in 2012
- TWX: Time Warner: bought by AT&T in 2018
- BK: Bank of New York Mellon: no price history on Yahoo any more
- WAG: Walgreen (Walgreens Boots Alliance): no price history on Yahoo any more

Period 2012-01-03 to 2026-11-30. 84 stocks covered.

## 10,000 kr

| name                                                                   |   cagr_pct |   cagr_2012_2018_pct |   cagr_2019_now_pct |   sharpe |   max_drawdown_pct |   worst_year_pct |   costs_pct_per_year |   value_of_80k_after_10y_real_kr |
|:-----------------------------------------------------------------------|-----------:|---------------------:|--------------------:|---------:|-------------------:|-----------------:|---------------------:|---------------------------------:|
| Skill score + momentum (the live rules)                                |       9.77 |                 9.87 |                9.67 |     0.54 |              -35.7 |            -12.4 |                 1.03 |                           134944 |
| Momentum only, same scored stocks (fair control)                       |      17.44 |                 9.99 |               24.34 |     0.73 |              -39.6 |             -8.9 |                 1.27 |                           349061 |
| Momentum only, all covered stocks                                      |      16.14 |                 9.05 |               22.69 |     0.69 |              -42.4 |             -8   |                 1.31 |                           316878 |
| Skill score only (no momentum)                                         |      13.32 |                14.84 |               12.05 |     0.7  |              -43.1 |            -16.7 |                 0.23 |                           182874 |
| Momentum, skill used only as a filter (skip vetoed and scores below 5) |      20.1  |                11.2  |               28.6  |     0.83 |              -38.1 |             -7.7 |                 1.03 |                           539139 |
| 25% skill score + 75% momentum                                         |      12.49 |                12.14 |               12.79 |     0.63 |              -34.7 |            -14.7 |                 1.17 |                           200413 |
| Skill score without valuation + momentum                               |       9.67 |                10.53 |                8.85 |     0.53 |              -31.4 |            -14.9 |                 0.98 |                           132260 |
| S&P 500 index fund, held                                               |      13.34 |                12.07 |               14.49 |     0.77 |              -33.1 |            -17.4 |                 0.04 |                           200473 |
| Same 84 stocks, equal weight, held                                     |       7.9  |                 4.85 |               10.62 |     0.65 |              -23   |             -7.9 |                 0.1  |                           146996 |

## 100,000 kr

| name                                                                   |   cagr_pct |   cagr_2012_2018_pct |   cagr_2019_now_pct |   sharpe |   max_drawdown_pct |   worst_year_pct |   costs_pct_per_year |   value_of_80k_after_10y_real_kr |
|:-----------------------------------------------------------------------|-----------:|---------------------:|--------------------:|---------:|-------------------:|-----------------:|---------------------:|---------------------------------:|
| Skill score + momentum (the live rules)                                |       9.98 |                10.4  |                9.62 |     0.54 |              -35.7 |            -13.1 |                 0.93 |                           136582 |
| Momentum only, same scored stocks (fair control)                       |      18.06 |                10.85 |               24.72 |     0.74 |              -40.3 |             -9.1 |                 1.19 |                           368858 |
| Momentum only, all covered stocks                                      |      16.66 |                 9.84 |               22.94 |     0.7  |              -43.6 |             -8.5 |                 1.21 |                           332234 |
| Skill score only (no momentum)                                         |      13.53 |                15    |               12.29 |     0.7  |              -43.3 |            -16.9 |                 0.21 |                           185875 |
| Momentum, skill used only as a filter (skip vetoed and scores below 5) |      20.2  |                11.65 |               28.38 |     0.83 |              -38.3 |             -7.7 |                 1    |                           538677 |
| 25% skill score + 75% momentum                                         |      13.13 |                12.83 |               13.36 |     0.64 |              -34.3 |            -14.2 |                 1.12 |                           210269 |
| Skill score without valuation + momentum                               |      10.33 |                11.52 |                9.24 |     0.54 |              -32.6 |            -15.3 |                 0.9  |                           141258 |
| S&P 500 index fund, held                                               |      13.35 |                12.09 |               14.5  |     0.78 |              -33.1 |            -17.4 |                 0.02 |                           200716 |
| Same 84 stocks, equal weight, held                                     |      12.49 |                12.36 |               12.63 |     0.76 |              -34.6 |             -8.8 |                 0.03 |                           174542 |

## Stocks with a score at each rebalance

| date       |   scored |   eligible |   vetoed |
|:-----------|---------:|-----------:|---------:|
| 2012-01-03 |       79 |         71 |        0 |
| 2013-01-02 |       79 |         73 |        0 |
| 2014-01-02 |       79 |         73 |        0 |
| 2015-01-02 |       79 |         72 |        0 |
| 2016-01-04 |       80 |         75 |        0 |
| 2017-01-03 |       81 |         72 |        0 |
| 2018-01-02 |       81 |         67 |        0 |
| 2019-01-02 |       82 |         68 |        0 |
| 2020-01-02 |       83 |         72 |        0 |
| 2021-01-04 |       84 |         75 |        0 |
| 2022-01-03 |       84 |         69 |        0 |
| 2023-01-03 |       84 |         78 |        0 |
| 2024-01-02 |       84 |         72 |        0 |
| 2025-01-02 |       84 |         72 |        0 |
| 2026-01-02 |       84 |         78 |        0 |

## Sanity check on the latest rebalance: P/E rebuilt from EDGAR vs Yahoo's trailing P/E

| ticker   | reports_in   | first_filing   |   score_now |   score_no_valuation |   pe_backtest |   pe_yahoo |   net_income | period   |             k |   price |        shares |   split_factor | fx   |    mcap_rep |
|:---------|:-------------|:---------------|------------:|---------------------:|--------------:|-----------:|-------------:|:---------|--------------:|--------:|--------------:|---------------:|:-----|------------:|
| HWM      | USD          | 2010-02-18     |        8.13 |                 9.82 |         60.3  |   43.3902  |  1.506e+09   | FY2025   |      0.979459 |  228.38 |   4.06e+08    |              1 |      | 9.08177e+10 |
| AAPL     | USD          | 2009-10-27     |        7.6  |                 8.36 |         43.68 |   38.9011  |  1.1201e+11  | FY2025   |      0.98722  |  330.32 |   1.50047e+10 |              1 |      | 4.89301e+12 |
| ABT      | USD          | 2010-02-19     |        6.27 |                 6.43 |         25.76 |   39.6381  |  6.5e+09     | FY2025   |      0.990813 |   96.69 |   1.748e+09   |              1 |      | 1.67461e+11 |
| AEP      | USD          | 2010-02-26     |        5.89 |                 5.84 |         18.21 |   20.7549  |  3.58e+09    | FY2025   |      1.01313  |  119.75 |   5.37468e+08 |              1 |      | 6.5207e+10  |
| ALL      | USD          | 2010-02-25     |        9.71 |                10    |          5.46 |    6.03198 |  1.0165e+10  | FY2025   |      0.92643  |  224.41 |   2.671e+08   |              1 |      | 5.55301e+10 |
| AMGN     | USD          | 2010-03-01     |        6.75 |                 7.11 |         28.57 |   26.6127  |  7.711e+09   | FY2025   |      0.997992 |  407.27 |   5.42e+08    |              1 |      | 2.20297e+11 |
| AMZN     | USD          | 2010-01-29     |        7.03 |                 7.55 |         34.56 |   20.9167  |  7.767e+10   | FY2025   |      0.99872  |  248.23 |   1.0827e+10  |              1 |      | 2.68415e+12 |
| AXP      | USD          | 2010-02-26     |        9.22 |                 9.14 |         18.8  |   17.5667  |  1.0775e+10  | FY2025   |      0.963437 |  302.09 |   6.96e+08    |              1 |      | 2.02567e+11 |
| BA       | USD          | 2010-02-08     |        3.51 |                 4.11 |         80.62 |   17.6491  |  1.89e+09    | FY2025   |      1.03955  |  192.28 |   7.623e+08   |              1 |      | 1.52372e+11 |
| BAC      | USD          | 2010-02-26     |        6.1  |                 5.47 |         12.76 |   11.581   |  2.9055e+10  | FY2025   |      0.898359 |   53.73 |   7.6809e+09  |              1 |      | 3.70748e+11 |
| BAX      | USD          | 2010-02-23     |        3.82 |                 3.99 |        nan    |  nan       | -9.57e+08    | FY2025   |      1.00848  |   23.64 |   5.13e+08    |              1 |      | 1.22301e+10 |
| BMY      | USD          | 2010-02-19     |        8.53 |                 8.44 |         17.81 |   13.7805  |  7.054e+09   | FY2025   |      1.00249  |   61.46 |   2.039e+09   |              1 |      | 1.2563e+11  |
| BRK-B    | USD          | 2010-03-01     |        4    |                 4    |         15.88 |   16.0683  |  6.6968e+10  | FY2025   |   1292.71     |  500.5  |   1.64346e+06 |              1 |      | 1.06332e+12 |
| C        | USD          | 2010-02-26     |        5.25 |                 4.39 |         16.14 |   11.4152  |  1.3021e+10  | FY2025   |      0.883671 |  127    |   1.8731e+09  |              1 |      | 2.10211e+11 |
| CAT      | USD          | 2010-02-19     |        7.43 |                 8.25 |         42.56 |   22.46    |  8.884e+09   | FY2025   |      0.968863 |  826.35 |   4.723e+08   |              1 |      | 3.78133e+11 |
| CL       | USD          | 2010-02-25     |        7.97 |                 7.86 |         31.52 |   38.4047  |  2.132e+09   | FY2025   |      0.980052 |   84.53 |   8.111e+08   |              1 |      | 6.71946e+10 |
| CMCSA    | USD          | 2010-02-23     |        7.93 |                 7.56 |          3.85 |    7.95031 |  1.9998e+10  | FY2025   |      0.957403 |   21.7  |   3.709e+09   |              1 |      | 7.70568e+10 |
| COF      | USD          | 2010-02-26     |        4.19 |                 3.73 |         53.64 |   11.2665  |  2.181e+09   | FY2025   |      1.11128  |  194.48 |   5.413e+08   |              1 |      | 1.16986e+11 |
| COP      | USD          | 2010-02-25     |        6.26 |                 7.02 |         18.87 |   14.5922  |  7.961e+09   | FY2025   |      0.943268 |  127.06 |   1.25345e+09 |              1 |      | 1.50227e+11 |
| COST     | USD          | 2010-10-18     |        7.08 |                 7.78 |         50.1  |   51.4893  |  8.099e+09   | FY2025   |      0.99708  |  914.94 |   4.44803e+08 |              1 |      | 4.0578e+11  |
| CPB      | USD          | 2010-09-29     |        5.35 |                 4.45 |         14.64 |   18.3359  |  3.98e+08    | FY2026   |      0.996522 |   19.49 |   3e+08       |              1 |      | 5.82666e+09 |
| CSCO     | USD          | 2010-09-21     |        7.22 |                 7.75 |         32.32 |   26.0984  |  1.3267e+10  | FY2026   |      0.988826 |  108.76 |   3.987e+09   |              1 |      | 4.28781e+11 |
| CVS      | USD          | 2010-02-26     |        4.2  |                 4.08 |         61.66 |    9.58769 |  1.768e+09   | FY2025   |      1.00667  |   85.2  |   1.271e+09   |              1 |      | 1.09011e+11 |
| CVX      | USD          | 2010-02-25     |        5.51 |                 5.93 |         32.86 |   15.4512  |  1.2299e+10  | FY2025   |      1.05132  |  207.1  |   1.856e+09   |              1 |      | 4.04105e+11 |
| DD       | USD          | 2018-02-15     |        4.82 |                 5.25 |        nan    |   52.5782  | -7.79e+08    | FY2025   |      0.316155 |  129.2  |   4.192e+08   |              1 |      | 1.71232e+10 |
| DIS      | USD          | 2019-11-20     |        7.58 |                 7.52 |         14.37 |   22.3247  |  1.2404e+10  | FY2025   |      0.971023 |  101.33 |   1.811e+09   |              1 |      | 1.78191e+11 |
| DVN      | USD          | 2010-02-25     |        6.64 |                 6.88 |         20.34 |   10.3122  |  2.642e+09   | FY2025   |      1.8005   |   47.16 |   6.33e+08    |              1 |      | 5.37489e+10 |
| ETR      | USD          | 2010-02-26     |        4.7  |                 5.16 |         27.28 |   24.6911  |  1.75827e+09 | FY2025   |      1.06148  |  100.4  |   4.50152e+08 |              1 |      | 4.79738e+10 |
| EXC      | USD          | 2011-02-10     |        5.12 |                 5.35 |         15.13 |   17.9414  |  2.768e+09   | FY2025   |      1.02263  |   40.47 |   1.012e+09   |              1 |      | 4.18823e+10 |
| F        | USD          | 2010-02-25     |        6.03 |                 5.28 |        nan    |  nan       | -8.182e+09   | FY2025   |      1.00357  |   12.27 |   3.979e+09   |              1 |      | 4.89968e+10 |
| FCX      | USD          | 2010-02-26     |        7.07 |                 8.56 |         45.11 |   21.3067  |  2.204e+09   | FY2025   |      0.994412 |   69.28 |   1.443e+09   |              1 |      | 9.94124e+10 |
| FDX      | USD          | 2010-07-15     |        7.03 |                 7.06 |         15.19 |   17.0372  |  4.426e+09   | FY2026   |      0.979914 |  287.07 |   2.39e+08    |              1 |      | 6.72316e+10 |
| GD       | USD          | 2010-02-19     |        7.5  |                 7.77 |         21.36 |   21.1832  |  4.21e+09    | FY2025   |      0.99192  |  332.72 |   2.72425e+08 |              1 |      | 8.99088e+10 |
| GE       | USD          | 2010-02-19     |        7.66 |                 8.31 |         37.09 |   37.9086  |  8.704e+09   | FY2025   |      0.967558 |  312.39 |   1.068e+09   |              1 |      | 3.22809e+11 |
| GILD     | USD          | 2010-03-01     |        7.83 |                 8.19 |         21.5  |  nan       |  8.51e+09    | FY2025   |      0.988318 |  147.5  |   1.255e+09   |              1 |      | 1.8295e+11  |
| GOOGL    | USD          | 2016-02-11     |        8.24 |                 8.94 |         31.46 |   15.3091  |  1.3217e+11  | FY2025   |      1.00523  |  338.24 |   1.223e+10   |              1 |      | 4.15832e+12 |
| GS       | USD          | 2010-03-01     |        5.89 |                 5.78 |         15.87 |   11.7672  |  1.63e+10    | FY2025   |      0.908169 |  896.67 |   3.176e+08   |              1 |      | 2.58631e+11 |
| HAL      | USD          | 2010-02-17     |        7.01 |                 7.51 |         20.55 |   13.6303  |  1.283e+09   | FY2025   |      0.969667 |   31.88 |   8.53e+08    |              1 |      | 2.63688e+10 |
| HD       | USD          | 2010-03-25     |        7.11 |                 7.11 |         19.91 |   24.6729  |  1.4156e+10  | FY2026   |      1.00287  |  282.46 |   9.95e+08    |              1 |      | 2.81853e+11 |
| HON      | USD          | 2010-02-12     |        7.69 |                 7.53 |         14.35 |   11.147   |  4.729e+09   | FY2025   |      0.493713 |  213.8  |   6.428e+08   |              1 |      | 6.78513e+10 |
| HPQ      | USD          | 2009-12-17     |        6.63 |                 6.24 |         11.46 |   11.7023  |  2.529e+09   | FY2025   |      0.946265 |   32.15 |   9.53e+08    |              1 |      | 2.89926e+10 |
| IBM      | USD          | 2010-02-23     |        7.23 |                 7.06 |         20.13 |   20.9249  |  1.0593e+10  | FY2025   |      0.996253 |  225.62 |   9.48675e+08 |              1 |      | 2.13238e+11 |
| INTC     | USD          | 2010-02-22     |        1.88 |                 2.26 |        nan    |  nan       | -2.67e+08    | FY2025   |      1.17329  |  120    |   4.53e+09    |              1 |      | 6.378e+11   |
| JNJ      | USD          | 2010-03-01     |        7.77 |                 8.19 |         23.23 |   41.1168  |  2.6804e+10  | FY2025   |      0.990907 |  258.66 |   2.4294e+09  |              1 |      | 6.22675e+11 |
| JPM      | USD          | 2010-02-24     |        6.87 |                 7.18 |         15.89 |   13.5197  |  5.5681e+10  | FY2025   |      0.95474  |  333.18 |   2.7815e+09  |              1 |      | 8.84796e+11 |
| MDLZ     | USD          | 2010-02-25     |        5.88 |                 5.43 |         29.83 |   21.123   |  2.451e+09   | FY2025   |      0.975222 |   57.76 |   1.298e+09   |              1 |      | 7.31148e+10 |
| KO       | USD          | 2010-02-26     |        6.71 |                 6.84 |         28.26 |   28.3009  |  1.3107e+10  | FY2025   |      0.997427 |   86.1  |   4.313e+09   |              1 |      | 3.70394e+11 |
| LMT      | USD          | 2010-02-25     |        7.32 |                 7.46 |         23.28 |   21.685   |  5.017e+09   | FY2025   |      0.989313 |  505.5  |   2.335e+08   |              1 |      | 1.16773e+11 |
| LOW      | USD          | 2010-03-30     |        7.19 |                 6.95 |         15.42 |   19.7719  |  6.636e+09   | FY2026   |      1.00187  |  182.38 |   5.6e+08     |              1 |      | 1.02324e+11 |
| MA       | USD          | 2010-02-18     |        8.73 |                 9.27 |         32.01 |   34.7342  |  1.4968e+10  | FY2025   |      0.961563 |  550    |   9.06e+08    |              1 |      | 4.79147e+11 |
| MCD      | USD          | 2010-02-26     |        7.27 |                 7.04 |         19.11 |   22.0269  |  8.563e+09   | FY2025   | 985183        |  231.83 | 716.4         |              1 |      | 1.63622e+11 |
| MDT      | USD          | 2015-06-23     |        6.63 |                 6.71 |         23.03 |   23.2776  |  4.801e+09   | FY2026   |      0.993042 |   86.44 |   1.2881e+09  |              1 |      | 1.10569e+11 |
| MET      | USD          | 2010-02-26     |        9.32 |                10    |         18.69 |   13.0142  |  3.173e+09   | FY2025   |      0.933376 |   94.35 |   6.733e+08   |              1 |      | 5.92935e+10 |
| MMM      | USD          | 2010-02-16     |        6.72 |                 7.14 |         25.92 |   28.3642  |  3.25e+09    | FY2025   |      0.954608 |  163.02 |   5.413e+08   |              1 |      | 8.42373e+10 |
| MO       | USD          | 2010-02-24     |        7.98 |                 7.64 |         16.08 |   15.7588  |  6.927e+09   | FY2025   |      0.988376 |   66.95 |   1.683e+09   |              1 |      | 1.11367e+11 |
| MRK      | USD          | 2010-03-01     |        8    |                 8.34 |         19.42 |  142.16    |  1.8254e+10  | FY2025   |      0.983345 |  143.81 |   2.507e+09   |              1 |      | 3.54527e+11 |
| MS       | USD          | 2010-02-26     |        6.29 |                 6.58 |         18.09 |   13.6503  |  1.6249e+10  | FY2025   |      0.981811 |  188.01 |   1.592e+09   |              1 |      | 2.93868e+11 |
| MSFT     | USD          | 2010-07-30     |        8.27 |                 8.84 |         28.47 |   25.428   |  1.33749e+11 | FY2026   |      0.996403 |  512.8  |   7.453e+09   |              1 |      | 3.80815e+12 |
| NKE      | USD          | 2010-07-20     |        6.99 |                 6.85 |         16.8  |   17.4375  |  3.108e+09   | FY2026   |      1.00291  |   35.15 |   1.481e+09   |              1 |      | 5.22086e+10 |
| NOV      | USD          | 2010-02-26     |        5.62 |                 5.69 |         46.49 |   42.3902  |  1.45e+08    | FY2025   |      0.9507   |   18.91 |   3.75e+08    |              1 |      | 6.74165e+09 |
| NSC      | USD          | 2010-02-17     |        6.47 |                 6.8  |         24.28 |   27.4032  |  2.87e+09    | FY2025   |      0.996967 |  310.26 |   2.253e+08   |              1 |      | 6.96896e+10 |
| ORCL     | USD          | 2010-07-01     |        6.67 |                 7.08 |         25.35 |   17.3103  |  1.6984e+10  | FY2026   |      1.06991  |  138.07 |   2.914e+09   |              1 |      | 4.30462e+11 |
| OXY      | USD          | 2010-02-25     |        4.94 |                 4.88 |         35.88 |   12.2239  |  1.612e+09   | FY2025   |      0.999795 |   57.84 |   1.0001e+09  |              1 |      | 5.78339e+10 |
| PEP      | USD          | 2010-02-22     |        6.68 |                 6.33 |         20.77 |   17.5978  |  8.24e+09    | FY2025   |      0.992528 |  125.6  |   1.373e+09   |              1 |      | 1.7116e+11  |
| PFE      | USD          | 2010-02-26     |        5.54 |                 5.21 |         20.63 |   40.8429  |  7.771e+09   | FY2025   |      0.997699 |   28.12 |   5.713e+09   |              1 |      | 1.6028e+11  |
| PG       | USD          | 2010-08-13     |        7.62 |                 7.44 |         21.18 |   26.0875  |  1.5754e+10  | FY2026   |      0.956773 |  143.95 |   2.4225e+09  |              1 |      | 3.33645e+11 |
| PM       | USD          | 2010-02-26     |        7.89 |                 7.91 |         25.92 |   26.7095  |  1.1316e+10  | FY2025   |      1.00042  |  188.18 |   1.558e+09   |              1 |      | 2.93308e+11 |
| QCOM     | USD          | 2009-11-05     |        6.92 |                 6.93 |         36.21 |   12.7983  |  5.541e+09   | FY2025   |      0.997204 |  182.09 |   1.105e+09   |              1 |      | 2.00647e+11 |
| RF       | USD          | 2010-02-22     |        7.06 |                 6.55 |         11.1  |   10.8784  |  2.061e+09   | FY2025   |      0.947374 |   26.96 |   8.96e+08    |              1 |      | 2.28849e+10 |
| SLB      | USD          | 2010-02-05     |        7.44 |                 7.8  |         21.29 |   23.9903  |  3.374e+09   | FY2025   |      1.02716  |   48.66 |   1.437e+09   |              1 |      | 7.18236e+10 |
| SO       | USD          | 2010-02-25     |        4.75 |                 5.11 |         22.39 |   21.5525  |  4.341e+09   | FY2025   |      1.04983  |   83.47 |   1.109e+09   |              1 |      | 9.71809e+10 |
| T        | USD          | 2010-02-25     |        7.11 |                 6.6  |          7.48 |   12.3529  |  2.1889e+10  | FY2025   |      0.938358 |   24.3  |   7.179e+09   |              1 |      | 1.63696e+11 |
| TGT      | USD          | 2010-03-12     |        6.94 |                 6.82 |         19.15 |   15.9209  |  3.705e+09   | FY2026   |      0.993727 |  156.7  |   4.556e+08   |              1 |      | 7.09447e+10 |
| TXN      | USD          | 2010-02-23     |        5.48 |                 6.18 |         51.69 |   36.8924  |  4.973e+09   | FY2025   |      1.00084  |  281.31 |   9.13e+08    |              1 |      | 2.57053e+11 |
| UNH      | USD          | 2010-02-10     |        5.6  |                 5.58 |         27.14 |   20.27    |  1.2056e+10  | FY2025   |      0.983559 |  365.2  |   9.11e+08    |              1 |      | 3.27227e+11 |
| UPS      | USD          | 2010-02-26     |        7.16 |                 7.66 |         14.35 |   21.4688  |  5.572e+09   | FY2025   |      1.00173  |   93.89 |   8.5e+08     |              1 |      | 7.99445e+10 |
| USB      | USD          | 2010-02-26     |        6.37 |                 5.88 |         12.42 |   11.4163  |  7.194e+09   | FY2025   |      1.00013  |   57.36 |   1.558e+09   |              1 |      | 8.93789e+10 |
| RTX      | USD          | 2010-02-11     |        6.71 |                 7.15 |         37.09 |   31.9968  |  6.732e+09   | FY2025   |      0.994869 |  185.01 |   1.3564e+09  |              1 |      | 2.4966e+11  |
| VZ       | USD          | 2010-02-26     |        6.85 |                 6.35 |         11.1  |   11.9924  |  1.7174e+10  | FY2025   |      0.979579 |   45.98 |   4.231e+09   |              1 |      | 1.90569e+11 |
| WFC      | USD          | 2010-02-26     |        6.08 |                 5.45 |         11.88 |   11.4795  |  2.0285e+10  | FY2025   |      0.92584  |   80.25 |   3.2423e+09  |              1 |      | 2.40898e+11 |
| WMB      | USD          | 2010-02-26     |        5.87 |                 6.93 |         33.09 |   26.3269  |  2.615e+09   | FY2025   |      1.02057  |   69.22 |   1.225e+09   |              1 |      | 8.6539e+10  |
| WMT      | USD          | 2010-03-30     |        7.19 |                 7.65 |         37.78 |   49.2538  |  2.1893e+10  | FY2026   |      0.988999 |  104.26 |   8.022e+09   |              1 |      | 8.27172e+11 |
| WY       | USD          | 2010-02-26     |        5.45 |                 5.45 |         41.33 |   33.0317  |  3.24e+08    | FY2025   |      0.995546 |   18.59 |   7.23567e+08 |              1 |      | 1.33912e+10 |
| XRX      | USD          | 2020-02-28     |        5.12 |                 4.41 |        nan    |  nan       | -1.043e+09   | FY2025   |      1.10868  |    3.14 |   1.26473e+08 |              1 |      | 4.40283e+08 |
