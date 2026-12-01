# Skill score backtest (point-in-time, SEC EDGAR)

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

Period 2012-01-03 to 2026-11-30. 61 stocks covered.

## 10,000 kr

| name                                                                   |   cagr_pct |   cagr_2012_2018_pct |   cagr_2019_now_pct |   sharpe |   max_drawdown_pct |   worst_year_pct |   costs_pct_per_year |   value_of_80k_after_10y_real_kr |
|:-----------------------------------------------------------------------|-----------:|---------------------:|--------------------:|---------:|-------------------:|-----------------:|---------------------:|---------------------------------:|
| Skill score + momentum (the live rules)                                |      16.96 |                15.97 |               17.8  |     0.72 |              -37.8 |            -21.8 |                 0.73 |                           263453 |
| Momentum only, same scored stocks (fair control)                       |      31.29 |                27.77 |               34.58 |     1    |              -38.4 |             -8.6 |                 1.12 |                          1018591 |
| Momentum only, all covered stocks                                      |      31.32 |                27.94 |               34.41 |     0.99 |              -38.5 |             -8.5 |                 1.11 |                           982544 |
| Skill score only (no momentum)                                         |      17.07 |                18.16 |               16.27 |     0.79 |              -35.4 |            -28.5 |                 0.47 |                           239538 |
| Momentum, skill used only as a filter (skip vetoed and scores below 5) |      19.46 |                22.26 |               16.9  |     0.77 |              -43.2 |            -20.2 |                 1.11 |                           262730 |
| 25% skill score + 75% momentum                                         |      20.59 |                22.31 |               19.03 |     0.8  |              -38.9 |            -22.4 |                 0.9  |                           299536 |
| Skill score without valuation + momentum                               |      23.24 |                22.18 |               24.15 |     0.88 |              -41.7 |            -15.9 |                 0.7  |                           427734 |
| Same 61 stocks, equal weight, held                                     |      21.67 |                12.55 |               30.42 |     0.88 |              -49   |            -43.3 |                 0.05 |                           633662 |

## 100,000 kr

| name                                                                   |   cagr_pct |   cagr_2012_2018_pct |   cagr_2019_now_pct |   sharpe |   max_drawdown_pct |   worst_year_pct |   costs_pct_per_year |   value_of_80k_after_10y_real_kr |
|:-----------------------------------------------------------------------|-----------:|---------------------:|--------------------:|---------:|-------------------:|-----------------:|---------------------:|---------------------------------:|
| Skill score + momentum (the live rules)                                |      17.26 |                16.46 |               17.93 |     0.72 |              -38.3 |            -22.6 |                 0.71 |                           264627 |
| Momentum only, same scored stocks (fair control)                       |      31.22 |                27.1  |               34.86 |     0.99 |              -39.8 |             -9   |                 1.11 |                           981877 |
| Momentum only, all covered stocks                                      |      31.36 |                28    |               34.48 |     0.99 |              -38.5 |             -9   |                 1.11 |                           981972 |
| Skill score only (no momentum)                                         |      17.73 |                18.29 |               17.4  |     0.79 |              -34.7 |            -27.8 |                 0.46 |                           254363 |
| Momentum, skill used only as a filter (skip vetoed and scores below 5) |      19.63 |                22.88 |               16.7  |     0.77 |              -43.1 |            -20.5 |                 1.1  |                           259963 |
| 25% skill score + 75% momentum                                         |      20.48 |                22.39 |               18.78 |     0.8  |              -38.1 |            -21.1 |                 0.9  |                           292347 |
| Skill score without valuation + momentum                               |      23.3  |                22.36 |               24.12 |     0.88 |              -41.1 |            -15.9 |                 0.7  |                           431757 |
| Same 61 stocks, equal weight, held                                     |      20.57 |                16.31 |               24.54 |     0.95 |              -33.1 |            -28.5 |                 0.02 |                           442143 |

## Stocks with a score at each rebalance

| date       |   scored |   eligible |   vetoed |
|:-----------|---------:|-----------:|---------:|
| 2012-01-03 |       36 |         29 |        0 |
| 2013-01-02 |       37 |         31 |        0 |
| 2014-01-02 |       38 |         33 |        0 |
| 2015-01-02 |       39 |         32 |        0 |
| 2016-01-04 |       41 |         36 |        0 |
| 2017-01-03 |       43 |         38 |        0 |
| 2018-01-02 |       44 |         36 |        0 |
| 2019-01-02 |       56 |         51 |        0 |
| 2020-01-02 |       58 |         49 |        0 |
| 2021-01-04 |       58 |         47 |        0 |
| 2022-01-03 |       58 |         51 |        0 |
| 2023-01-03 |       61 |         51 |        0 |
| 2024-01-02 |       61 |         49 |        0 |
| 2025-01-02 |       61 |         56 |        0 |
| 2026-01-02 |       61 |         55 |        0 |

## Sanity check on the latest rebalance: P/E rebuilt from EDGAR vs Yahoo's trailing P/E

| ticker   | reports_in   | first_filing   |   score_now |   score_no_valuation |   pe_backtest |   pe_yahoo |   net_income | period   |              k |   price |        shares |   split_factor |         fx |      mcap_rep |
|:---------|:-------------|:---------------|------------:|---------------------:|--------------:|-----------:|-------------:|:---------|---------------:|--------:|--------------:|---------------:|-----------:|--------------:|
| AAPL     | USD          | 2009-10-27     |        7.6  |                 8.36 |         43.68 |   38.9011  |  1.1201e+11  | FY2025   |      0.98722   |  330.32 |   1.50047e+10 |              1 |  nan       |   4.89301e+12 |
| MSFT     | USD          | 2010-07-30     |        8.27 |                 8.84 |         28.47 |   25.428   |  1.33749e+11 | FY2026   |      0.996403  |  512.8  |   7.453e+09   |              1 |  nan       |   3.80815e+12 |
| GOOGL    | USD          | 2016-02-11     |        8.24 |                 8.94 |         31.46 |   15.4131  |  1.3217e+11  | FY2025   |      1.00523   |  338.24 |   1.223e+10   |              1 |  nan       |   4.15832e+12 |
| META     | USD          | 2013-02-01     |        8.79 |                 9.37 |         30.69 |   20.8997  |  6.0458e+10  | FY2025   |      0.993101  |  725.93 |   2.574e+09   |              1 |  nan       |   1.85565e+12 |
| ORCL     | USD          | 2010-07-01     |        6.67 |                 7.08 |         25.35 |   17.3103  |  1.6984e+10  | FY2026   |      1.06991   |  138.07 |   2.914e+09   |              1 |  nan       |   4.30462e+11 |
| CRM      | USD          | 2010-03-11     |        7.75 |                 7.79 |         26.12 |   17.7091  |  7.457e+09   | FY2026   |      0.860879  |  236.69 |   9.56e+08    |              1 |  nan       |   1.94796e+11 |
| ADBE     | USD          | 2010-01-22     |        9.35 |                 9.23 |         13.17 |   12.6427  |  7.13e+09    | FY2025   |      0.911475  |  241.28 |   4.27e+08    |              1 |  nan       |   9.39062e+10 |
| NVDA     | USD          | 2010-03-18     |        7.96 |                 9.19 |         46.43 |   16.6176  |  1.20067e+11 | FY2026   |      0.985029  |  230.86 |   2.4514e+10  |              1 |  nan       |   5.57458e+12 |
| AVGO     | USD          | 2018-12-21     |        6.96 |                 8.19 |         70.93 |   41.4176  |  2.3126e+10  | FY2025   |      0.983645  |  343.64 |   4.853e+09   |              1 |  nan       |   1.64041e+12 |
| TSM      | TWD          | 2018-04-19     |        8.19 |                 9.57 |         65.52 |   23.6792  |  1.15838e+12 | FY2024   |      0.200021  |  459.2  |   2.59297e+10 |              1 |   31.8679  |   7.58975e+13 |
| ASML     | EUR          | 2010-02-26     |        8.01 |                 9.39 |         64.04 |   31.829   |  9.6094e+09  | FY2025   |      0.991046  | 1808.49 |   3.889e+08   |              1 |    0.88283 |   6.15354e+11 |
| AMZN     | USD          | 2010-01-29     |        7.03 |                 7.55 |         34.56 |   20.9167  |  7.767e+10   | FY2025   |      0.99872   |  248.23 |   1.0827e+10  |              1 |  nan       |   2.68415e+12 |
| COST     | USD          | 2010-10-18     |        7.08 |                 7.78 |         50.1  |   52.0101  |  8.099e+09   | FY2025   |      0.99708   |  914.94 |   4.44803e+08 |              1 |  nan       |   4.0578e+11  |
| WMT      | USD          | 2010-03-30     |        7.18 |                 7.65 |         37.9  |   47.1123  |  2.1893e+10  | FY2026   |      0.992032  |  104.26 |   8.022e+09   |              1 |  nan       |   8.29709e+11 |
| NVO      | DKK          | 2022-02-02     |        9.42 |                 9.63 |         10.62 |   10.3889  |  1.02434e+11 | FY2025   |      0.990679  |   37.4  |   4.4477e+09  |              1 |    6.59916 |   1.0875e+12  |
| LLY      | USD          | 2010-02-22     |        7.95 |                 9.1  |         49.62 |   45.2554  |  2.064e+10   | FY2025   |      0.990487  | 1149.85 |   8.993e+08   |              1 |  nan       |   1.02422e+12 |
| JNJ      | USD          | 2010-03-01     |        7.77 |                 8.19 |         23.23 |   41.1168  |  2.6804e+10  | FY2025   |      0.990907  |  258.66 |   2.4294e+09  |              1 |  nan       |   6.22675e+11 |
| ABBV     | USD          | 2014-02-21     |        5.61 |                 6.19 |        109.76 |   50.0172  |  4.186e+09   | FY2025   |      0.996964  |  259.93 |   1.773e+09   |              1 |  nan       |   4.59456e+11 |
| JPM      | USD          | 2010-02-24     |        6.87 |                 7.18 |         15.89 |   13.5197  |  5.5681e+10  | FY2025   |      0.95474   |  333.18 |   2.7815e+09  |              1 |  nan       |   8.84796e+11 |
| V        | USD          | 2009-11-20     |        8.17 |                 8.17 |        nan    |   34.8011  |  2.0058e+10  | FY2025   |    nan         |  359.85 | nan           |            nan |  nan       | nan           |
| MA       | USD          | 2010-02-18     |        8.73 |                 9.27 |         32.01 |   34.7342  |  1.4968e+10  | FY2025   |      0.961563  |  550    |   9.06e+08    |              1 |  nan       |   4.79147e+11 |
| BRK-B    | USD          | 2010-03-01     |        4    |                 4    |         15.88 |   16.0683  |  6.6968e+10  | FY2025   |   1292.71      |  500.5  |   1.64346e+06 |              1 |  nan       |   1.06332e+12 |
| BN       | USD          | 2018-04-19     |        1.6  |                 2.06 |         62.23 |   40.5437  |  1.307e+09   | FY2025   |      0.940085  |   36.54 |   2.3678e+09  |              1 |  nan       |   8.13356e+10 |
| SHEL     | USD          | 2018-03-15     |        6.37 |                 6.85 |         15.1  |    8.31597 |  1.7837e+10  | FY2025   |      0.473449  |   95.61 |   5.9486e+09  |              1 |  nan       |   2.69272e+11 |
| KO       | USD          | 2010-02-26     |        6.71 |                 6.84 |         28.26 |   28.3009  |  1.3107e+10  | FY2025   |      0.997427  |   86.1  |   4.313e+09   |              1 |  nan       |   3.70394e+11 |
| PG       | USD          | 2010-08-13     |        7.62 |                 7.44 |         21.18 |   26.0875  |  1.5754e+10  | FY2026   |      0.956773  |  143.95 |   2.4225e+09  |              1 |  nan       |   3.33645e+11 |
| MCD      | USD          | 2010-02-26     |        7.27 |                 7.04 |         19.11 |   22.0269  |  8.563e+09   | FY2025   | 985183         |  231.83 | 716.4         |              1 |  nan       |   1.63622e+11 |
| GE       | USD          | 2010-02-19     |        7.66 |                 8.31 |         37.09 |   37.9086  |  8.704e+09   | FY2025   |      0.967558  |  312.39 |   1.068e+09   |              1 |  nan       |   3.22809e+11 |
| CAT      | USD          | 2010-02-19     |        7.43 |                 8.25 |         42.56 |   22.46    |  8.884e+09   | FY2025   |      0.968863  |  826.35 |   4.723e+08   |              1 |  nan       |   3.78133e+11 |
| NEE      | USD          | 2010-02-26     |        4.92 |                 5.2  |         23.43 |   15.3153  |  6.835e+09   | FY2025   |      1.0129    |   76.35 |   2.0706e+09  |              1 |  nan       |   1.60129e+11 |
| TM       | JPY          | 2010-07-22     |        7.14 |                 6.73 |          7.11 |    9.69038 |  4.76509e+12 | FY2025   |      0.0885575 |  183.34 |   1.32525e+10 |              1 |  157.558   |   3.39016e+13 |
| TSLA     | USD          | 2012-02-27     |        5.31 |                 6.16 |        368.93 |  454.648   |  3.794e+09   | FY2025   |      1.1204    |  354.11 |   3.528e+09   |              1 |  nan       |   1.39971e+12 |
| UNP      | USD          | 2010-02-05     |        7.36 |                 7.86 |         22.68 |   23.3276  |  7.138e+09   | FY2025   |      0.997232  |  272.42 |   5.959e+08   |              1 |  nan       |   1.61886e+11 |
| WM       | USD          | 2010-02-16     |        7.02 |                 7.31 |         29.65 |   32.1654  |  2.708e+09   | FY2025   |      0.983758  |  201.9  |   4.042e+08   |              1 |  nan       |   8.02825e+10 |
| LIN      | USD          | 2018-03-23     |        7.2  |                 7.89 |         31.24 |   34.6854  |  6.898e+09   | FY2025   |      0.972233  |  469.45 |   4.72195e+08 |              1 |  nan       |   2.15517e+11 |
| BHP      | USD          | 2018-09-18     |        7.98 |                 8.93 |         23.85 |   18.2164  |  9.019e+09   | FY2025   |      0.499995  |   84.65 |   5.083e+09   |              1 |  nan       |   2.15136e+11 |
| ACN      | USD          | 2010-10-26     |        7.75 |                 7.79 |         16.73 |   17.4743  |  7.67843e+09 | FY2025   |      0.956662  |  212.3  |   6.32435e+08 |              1 |  nan       |   1.28447e+11 |
| BABA     | CNY          | 2015-06-25     |        6.94 |                 6.94 |         16.92 |   13.0802  |  1.05904e+11 | FY2026   |      0.129334  |  107.45 |   1.9235e+10  |              1 |    6.7045  |   1.79217e+12 |
| PDD      | CNY          | 2019-04-24     |        8.38 |                 8.07 |          7.46 |    9.71996 |  9.78425e+10 | FY2025   |      0.24005   |   76.5  |   5.92958e+09 |              1 |    6.7045  |   7.30052e+11 |
| JD       | CNY          | 2015-04-17     |        6.44 |                 6.04 |         12.16 |   15.7396  |  1.9631e+10  | FY2025   |      0.453487  |   26.37 |   2.97804e+09 |              1 |    6.7045  |   2.38765e+11 |
| BIDU     | CNY          | 2010-03-26     |        2.75 |                 3.07 |         41.84 |   20.1059  |  4.663e+09   | FY2025   |      9.73787   |   85.59 |   3.49178e+07 |              1 |    6.7045  |   1.9512e+11  |
| NTES     | CNY          | 2011-06-22     |        8.15 |                 7.82 |         15.34 |   14.3687  |  3.37598e+10 | FY2025   |      0.198948  |  120.61 |   3.21817e+09 |              1 |    6.7045  |   5.17724e+11 |
| TCOM     | CNY          | 2011-03-31     |        8.28 |                 8.07 |          4.91 |    8.31452 |  3.3294e+10  | FY2025   |      0.901667  |   38.76 |   6.98379e+08 |              1 |    6.7045  |   1.63639e+11 |
| YUMC     | USD          | 2017-03-08     |        7.78 |                 7.53 |         14.76 |   17.9792  |  9.29e+08    | FY2025   |      0.902548  |   40.96 |   3.71e+08    |              1 |  nan       |   1.37153e+10 |
| SONY     | JPY          | 2010-06-28     |        5.46 |                 5.16 |         18.9  |   20.7537  |  1.1416e+12  | FY2025   |      0.959373  |   23.49 |   6.07506e+09 |              1 |  157.558   |   2.15706e+13 |
| MUFG     | JPY          | 2010-08-16     |        5.18 |                 5.12 |         23.2  |   12.9613  |  1.72936e+12 | FY2026   |      0.987732  |   22.62 |   1.13984e+10 |              1 |  157.558   |   4.0125e+13  |
| SMFG     | JPY          | 2018-06-28     |        1.93 |                 1.2  |         52.63 |   14.0364  |  4.78132e+11 | FY2025   |      1.61702   |   25.28 |   3.9074e+09  |              1 |  157.558   |   2.51664e+13 |
| MFG      | JPY          | 2010-08-25     |        5.46 |                 5.22 |         17.67 |   12.9737  |  1.15803e+12 | FY2026   |      4.85914   |   10.76 |   2.48458e+09 |              1 |  157.558   |   2.04675e+13 |
| HMC      | JPY          | 2010-06-24     |        6.51 |                 6.66 |          7.73 |  nan       |  8.35837e+11 | FY2025   |      0.277792  |   31.62 |   4.67138e+09 |              1 |  157.558   |   6.46498e+12 |
| INFY     | USD          | 2018-07-19     |        7.88 |                 7.98 |         14.56 |   15.9877  |  3.158e+09   | FY2025   |      0.975512  |   11.35 |   4.15205e+09 |              1 |  nan       |   4.59718e+10 |
| HDB      | INR          | 2010-09-30     |        6.22 |                 5.94 |         16.82 |   18.5484  |  6.73508e+11 | FY2025   |      0.671664  |   22.95 |   7.65943e+09 |              1 |   95.9271  |   1.13259e+13 |
| RDY      | INR          | 2018-07-12     |        5.82 |                 5.91 |         17.33 |   41.4722  |  5.6544e+10  | FY2025   |      0.999391  |   12.25 |   8.34179e+08 |              1 |   95.9271  |   9.79653e+11 |
| SE       | USD          | 2018-04-11     |        8.09 |                 8.28 |         36.97 |   24.5087  |  1.57815e+09 | FY2025   |      0.959665  |   95.27 |   6.38227e+08 |              1 |  nan       |   5.83514e+10 |
| CPNG     | USD          | 2022-03-03     |        5.75 |                 6.35 |        118.91 |  nan       |  2.08e+08    | FY2025   |      0.966198  |   13.8  |   1.855e+09   |              1 |  nan       |   2.47337e+10 |
| KB       | KRW          | 2010-07-21     |        6.27 |                 5.45 |         11.32 |    9.34346 |  5.07822e+12 | FY2024   |      0.905517  |  122.08 |   3.83368e+08 |              1 | 1356.84    |   5.75023e+13 |
| CHT      | TWD          | 2018-04-27     |        7.57 |                 7.9  |         30.28 |   28.9713  |  3.7189e+10  | FY2024   |      0.0997742 |   45.55 |   7.775e+09   |              1 |   31.8679  |   1.12606e+12 |
| RY       | CAD          | 2018-11-28     |        6.24 |                 6.58 |         18.91 |   16.4161  |  2.0362e+10  | FY2025   |      0.98076   |  195.36 |   1.41159e+09 |              1 |    1.42357 |   3.85022e+11 |
| SHOP     | USD          | 2016-02-17     |        6.25 |                 7.22 |        155.81 |   83.9632  |  1.231e+09   | FY2025   |      0.985876  |  149.09 |   1.30495e+09 |              1 |  nan       |   1.91808e+11 |
| CNQ      | CAD          | 2018-03-22     |        7.27 |                 7.76 |         12.8  |    9.46263 |  1.082e+10   | FY2025   |      0.970077  |   47.79 |   2.09791e+09 |              1 |    1.42357 |   1.38455e+11 |
| CP       | CAD          | 2011-04-04     |        6.2  |                 6.68 |         25.25 |   29.8654  |  4.141e+09   | FY2025   |      0.948157  |   84.47 |   9.171e+08   |              1 |    1.42357 |   1.04563e+11 |
| NU       | USD          | 2022-04-21     |        5.56 |                 6.83 |         32.61 |   16.2125  |  1.97211e+09 | FY2024   |      0.989694  |   13.29 |   4.88892e+09 |              1 |  nan       |   6.43041e+10 |
