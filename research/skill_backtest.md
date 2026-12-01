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
- The universe is today's companies (survivorship bias). It flatters both strategies alike, so the difference
  between them is the meaningful number, not the level.

Period 2012-01-03 to 2026-11-30. 61 stocks covered.

## 10,000 kr

| name                                             |   cagr_pct |   cagr_2012_2018_pct |   cagr_2019_now_pct |   sharpe |   max_drawdown_pct |   worst_year_pct |   costs_pct_per_year |   value_of_80k_after_10y_real_kr |
|:-------------------------------------------------|-----------:|---------------------:|--------------------:|---------:|-------------------:|-----------------:|---------------------:|---------------------------------:|
| Skill score + momentum (the live rules)          |      16.96 |                15.97 |               17.8  |     0.72 |              -37.8 |            -21.8 |                 0.73 |                           263453 |
| Momentum only, same scored stocks (fair control) |      31.29 |                27.77 |               34.58 |     1    |              -38.4 |             -8.6 |                 1.12 |                          1018591 |
| Momentum only, all covered stocks                |      31.32 |                27.94 |               34.41 |     0.99 |              -38.5 |             -8.5 |                 1.11 |                           982544 |
| Skill score only (no momentum)                   |      17.07 |                18.16 |               16.27 |     0.79 |              -35.4 |            -28.5 |                 0.47 |                           239538 |
| Same 61 stocks, equal weight, held               |      21.67 |                12.55 |               30.42 |     0.88 |              -49   |            -43.3 |                 0.05 |                           633662 |

## 100,000 kr

| name                                             |   cagr_pct |   cagr_2012_2018_pct |   cagr_2019_now_pct |   sharpe |   max_drawdown_pct |   worst_year_pct |   costs_pct_per_year |   value_of_80k_after_10y_real_kr |
|:-------------------------------------------------|-----------:|---------------------:|--------------------:|---------:|-------------------:|-----------------:|---------------------:|---------------------------------:|
| Skill score + momentum (the live rules)          |      17.26 |                16.46 |               17.93 |     0.72 |              -38.3 |            -22.6 |                 0.71 |                           264627 |
| Momentum only, same scored stocks (fair control) |      31.22 |                27.1  |               34.86 |     0.99 |              -39.8 |             -9   |                 1.11 |                           981877 |
| Momentum only, all covered stocks                |      31.36 |                28    |               34.48 |     0.99 |              -38.5 |             -9   |                 1.11 |                           981972 |
| Skill score only (no momentum)                   |      17.73 |                18.29 |               17.4  |     0.79 |              -34.7 |            -27.8 |                 0.46 |                           254363 |
| Same 61 stocks, equal weight, held               |      20.57 |                16.31 |               24.54 |     0.95 |              -33.1 |            -28.5 |                 0.02 |                           442143 |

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

| ticker   | reports_in   | first_filing   |   score_now |   pe_backtest |   pe_yahoo |
|:---------|:-------------|:---------------|------------:|--------------:|-----------:|
| AAPL     | USD          | 2009-10-27     |        7.6  |         43.68 |   38.9011  |
| MSFT     | USD          | 2010-07-30     |        8.27 |         28.47 |   25.428   |
| GOOGL    | USD          | 2016-02-11     |        8.24 |         31.46 |   15.4131  |
| META     | USD          | 2013-02-01     |        8.79 |         30.69 |   20.8997  |
| ORCL     | USD          | 2010-07-01     |        6.67 |         25.35 |   17.3103  |
| CRM      | USD          | 2010-03-11     |        7.75 |         26.12 |   17.7091  |
| ADBE     | USD          | 2010-01-22     |        9.35 |         13.17 |   12.6427  |
| NVDA     | USD          | 2010-03-18     |        7.96 |         46.43 |   16.6176  |
| AVGO     | USD          | 2018-12-21     |        6.96 |         70.93 |   41.4176  |
| TSM      | TWD          | 2018-04-19     |        8.19 |         65.52 |   23.6792  |
| ASML     | EUR          | 2010-02-26     |        8.01 |         64.04 |   31.829   |
| AMZN     | USD          | 2010-01-29     |        7.03 |         34.56 |   20.9167  |
| COST     | USD          | 2010-10-18     |        7.08 |         50.1  |   52.0101  |
| WMT      | USD          | 2010-03-30     |        7.18 |         37.9  |   47.1123  |
| NVO      | DKK          | 2022-02-02     |        9.42 |         10.62 |   10.3889  |
| LLY      | USD          | 2010-02-22     |        7.95 |         49.62 |   45.2554  |
| JNJ      | USD          | 2010-03-01     |        7.77 |         23.23 |   41.1168  |
| ABBV     | USD          | 2014-02-21     |        5.61 |        109.76 |   50.0172  |
| JPM      | USD          | 2010-02-24     |        6.87 |         15.89 |   13.5197  |
| V        | USD          | 2009-11-20     |        8.17 |        nan    |   34.8011  |
| MA       | USD          | 2010-02-18     |        8.73 |         32.01 |   34.7342  |
| BRK-B    | USD          | 2010-03-01     |        4    |         15.88 |   16.0683  |
| BN       | USD          | 2018-04-19     |        1.6  |         62.23 |   40.5437  |
| SHEL     | USD          | 2018-03-15     |        6.37 |         15.1  |    8.31597 |
| KO       | USD          | 2010-02-26     |        6.71 |         28.26 |   28.3009  |
| PG       | USD          | 2010-08-13     |        7.62 |         21.18 |   26.0875  |
| MCD      | USD          | 2010-02-26     |        7.27 |         19.11 |   22.0269  |
| GE       | USD          | 2010-02-19     |        7.66 |         37.09 |   37.9086  |
| CAT      | USD          | 2010-02-19     |        7.43 |         42.56 |   22.46    |
| NEE      | USD          | 2010-02-26     |        4.92 |         23.43 |   15.3153  |
| TM       | JPY          | 2010-07-22     |        7.14 |          7.11 |    9.69038 |
| TSLA     | USD          | 2012-02-27     |        5.31 |        368.93 |  454.648   |
| UNP      | USD          | 2010-02-05     |        7.36 |         22.68 |   23.3276  |
| WM       | USD          | 2010-02-16     |        7.02 |         29.65 |   32.1654  |
| LIN      | USD          | 2018-03-23     |        7.2  |         31.24 |   34.6854  |
| BHP      | USD          | 2018-09-18     |        7.98 |         23.85 |   18.2164  |
| ACN      | USD          | 2010-10-26     |        7.75 |         16.73 |   17.4743  |
| BABA     | CNY          | 2015-06-25     |        6.94 |         16.92 |   13.0802  |
| PDD      | CNY          | 2019-04-24     |        8.38 |          7.46 |    9.71996 |
| JD       | CNY          | 2015-04-17     |        6.44 |         12.16 |   15.7396  |
| BIDU     | CNY          | 2010-03-26     |        2.75 |         41.84 |   20.1059  |
| NTES     | CNY          | 2011-06-22     |        8.15 |         15.34 |   14.3687  |
| TCOM     | CNY          | 2011-03-31     |        8.28 |          4.91 |    8.31452 |
| YUMC     | USD          | 2017-03-08     |        7.78 |         14.76 |   17.9792  |
| SONY     | JPY          | 2010-06-28     |        5.46 |         18.9  |   20.7537  |
| MUFG     | JPY          | 2010-08-16     |        5.18 |         23.2  |   12.9613  |
| SMFG     | JPY          | 2018-06-28     |        1.93 |         52.63 |   14.0364  |
| MFG      | JPY          | 2010-08-25     |        5.46 |         17.67 |   12.325   |
| HMC      | JPY          | 2010-06-24     |        6.51 |          7.73 |  nan       |
| INFY     | USD          | 2018-07-19     |        7.88 |         14.56 |   15.9877  |
| HDB      | INR          | 2010-09-30     |        6.22 |         16.82 |   18.5484  |
| RDY      | INR          | 2018-07-12     |        5.82 |         17.33 |   41.4722  |
| SE       | USD          | 2018-04-11     |        8.09 |         36.97 |   24.5087  |
| CPNG     | USD          | 2022-03-03     |        5.75 |        118.91 |  nan       |
| KB       | KRW          | 2010-07-21     |        6.27 |         11.32 |    9.34346 |
| CHT      | TWD          | 2018-04-27     |        7.57 |         30.28 |   28.9713  |
| RY       | CAD          | 2018-11-28     |        6.24 |         18.91 |   16.4161  |
| SHOP     | USD          | 2016-02-17     |        6.25 |        155.81 |   83.9632  |
| CNQ      | CAD          | 2018-03-22     |        7.27 |         12.8  |    9.46263 |
| CP       | CAD          | 2011-04-04     |        6.2  |         25.25 |   29.8654  |
| NU       | USD          | 2022-04-21     |        5.56 |         32.61 |   16.2125  |
