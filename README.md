# stock-trader

**Does picking stocks with an AI analysis skill beat just buying an index fund, once every real cost is paid?**

This repo runs that experiment every weekday with paper money, in two books of three portfolios. Each portfolio starts with 10,000 kr on a simulated Saxo *aktiesparekonto*, the Danish tax-advantaged share account. They pay the same commissions, currency charges and taxes a Danish investor would, and their results are published to a website.

**Dashboard:** https://gustavwrisberg.github.io/stock-trader/ (America) and [world.html](https://gustavwrisberg.github.io/stock-trader/world.html) (Worldwide)

> Paper money only. This is an experiment, not investment advice.

## The contenders

**Live portfolios America** (running since November 2026) only buys American stocks: the companies on the watchlist whose home is in the Americas (US, Canada, Brazil).

| Portfolio | How it picks |
|---|---|
| **Skill-scored** | Scores the American stocks with the [stock-analysis skill](https://github.com/alirezarezvani/claude-skills/tree/main/finance/skills/stock-analysis), which grades each company's fundamentals against its own sector. Ranks them half on that score and half on 12-month price momentum, and holds the top 4. |
| **Momentum only** | The same rules without the skill. If Skill-scored doesn't beat this one, the skill isn't adding anything. |
| **S&P 500 index fund** | Buys Vanguard S&P 500 UCITS ETF once and holds it. This is the "do nothing" alternative every strategy has to beat. |

**Live portfolios Worldwide** (started December 2026) uses the same rules on every stock on the list: the original 113 plus the biggest Saxo-tradable stocks in Europe, Asia and Africa.

| Portfolio | How it picks |
|---|---|
| **Skill-scored worldwide** | Skill score plus momentum, ranked across all regions. |
| **Momentum worldwide** | Momentum alone, across all regions. |
| **World index funds** | Spreads the money over four regional UCITS ETFs on Xetra, roughly by each region's share of world stock-market value: 64% US (Vanguard S&P 500), 15% Europe (iShares Core MSCI Europe), 7% Japan (iShares Core MSCI Japan IMI) and 14% emerging markets (iShares Core MSCI EM IMI). Once a year, in January, a fund that has drifted more than 5 percentage points from its weight is traded back. The funds and weights are in `config/broker.json` under `world_index`. |

**Max return** ([max.html](https://gustavwrisberg.github.io/stock-trader/max.html), started December 2026) is one 10,000 kr portfolio that tries to make as much as possible, whatever the risk, using only what an aktiesparekonto may hold. It puts everything in the single stock on the list with the strongest 12-1 month momentum (in kroner) that is still above its 200-day average, checked on the first trading day of each month. In [`research/max_return.md`](research/max_return.md) that rule made 21.5% a year from 2012 to 2026 on the 2011 S&P 100 list after costs and ASK tax, the most of any rule without leverage, but it fell 62% at its worst and the 6-month version made only 4.4%. The leveraged Nasdaq-100 rules made more but are left out: a fund is only allowed on an aktiesparekonto if it is on SKAT's ABIS list, and that couldn't be confirmed for a leveraged fund. Settings are in `config/strategy.json` under `max_return`.

The two books share prices, fundamentals and costs. Each ranks only the stocks it may buy, so a stock's rank on the America page is its rank among American stocks.

## How it works

Every weekday at 22:40 Danish time, after the US market closes, GitHub Actions runs `run.py`:

1. Downloads prices, dividends, stock splits and the dollar, euro, pound and Swiss franc rates against the krone.
2. Fills yesterday's orders at **today's opening price**, never at the price the decision was made on.
3. Once a week, refreshes each company's financial statements and scores them with the skill's own `score.py`.
4. Once a **quarter**, decides what to buy and sell for the next open. On other days it only sells if a company hits a red flag.
5. Updates the website and sends an email when anything happened.

### Costs and tax included

| | Modelled as |
|---|---|
| Commission | Saxo: 0.08%, with a minimum per trade of $1 in the US, €3 in the euro markets and for the fund, £3 in London and CHF 3 in Switzerland |
| Currency exchange | 0.25% each time kroner become dollars, euros, pounds or francs, or back |
| Spread | 0.05% on every market order |
| Whole shares only | No fractional shares; a stock is skipped if one share costs more than its slot |
| Dividends | Tax kept by the company's home country (US 15%, Germany 26.4%, France 12.8%, Switzerland 35%, UK 0%, and so on), not refundable on an aktiesparekonto |
| Tax | 17% of each year's gain, unsold shares included; losses carry forward |

All of these settings are in [`config/broker.json`](config/broker.json).

### Which stocks it can buy

[`config/universe.json`](config/universe.json) started with 113 companies:

- **63 trading in US dollars:** large US companies, plus Asian and other foreign companies through their US listings (ADRs), such as Alibaba, PDD, Sony, Mitsubishi UFJ, HDFC Bank, TSMC and Shopify.
- **29 in euros:** Xetra, Paris, Amsterdam, Milan, Madrid and Brussels, for example SAP, Siemens, LVMH, Airbus, Inditex and Ferrari.
- **12 in pounds:** London, for example AstraZeneca, HSBC, Unilever and RELX. London prices are in pence.
- **9 in Swiss francs:** for example Nestlé, Novartis, Roche and ABB.

**Europe, Asia and Africa add-on (December 2026).** On top of those, the bot watches the 100 biggest stocks in Europe, the 100 biggest in Asia and every sizeable African stock that a Danish Saxo client can buy (about 300 more). The candidate pools are in [`config/universe_candidates.json`](config/universe_candidates.json); Actions → **Build universe** ranks them by market cap in US dollars and appends the biggest to `config/universe.json` with a `region` tag, never removing what was there. Stocks already on the list count towards a region's 100.

- **Where they trade:** home exchanges Saxo offers (Stockholm, Oslo, Copenhagen, Helsinki, Dublin, Lisbon, Vienna, Tokyo, Hong Kong, Singapore, Johannesburg, and Shanghai/Shenzhen through Stock Connect), or a US listing where the home market isn't offered (Taiwan, Korea, India, most Chinese tech). Samsung, SK Hynix, Reliance and the Nigerian, Egyptian and Moroccan markets have no line a Danish Saxo client can buy, so they are missing.
- **Lot sizes are ignored.** Tokyo, Hong Kong and mainland China trade in lots of usually 100 shares, so a real 10,000 kr account often couldn't buy one lot. The paper model pretends single shares can be bought; the Saxo practice executor would be refused on those markets.
- **Costs:** the minimum commission for each new currency is in `config/broker.json`. The Asian, Nordic and Johannesburg minimums are estimates; check them against Saxo's price list.
- **Momentum handles the mix:** 12-1 month momentum is measured on prices converted to kroner over the same calendar window for every market, so different holidays and currencies line up and a stock is ranked on what it returned to a Danish investor. A stock with no new price for 10 days (suspended or delisted) is not ranked. Company statements are refreshed in batches of 120 a day, oldest first, so a full refresh takes about a week and a new stock gets its skill score within a few days.

The code works out the currency from the Yahoo Finance suffix (`.DE`, `.PA`, `.L`, `.T`, `.HK`, `.JO` and so on). To add a company, add a line with its Yahoo symbol, name and skill sector. Then run Actions → **Check universe**, which confirms Yahoo has its prices, currency and financial statements.

### Why these rules

Before going live, 80 variants of the rules were backtested on 2012–2026 prices with the costs above ([results](research/backtest_results.md), [decision](research/decision.json)). Trading once a quarter kept costs under 1% a year, while monthly trading cost 2.5–4%. Two caveats matter:

- The backtest only uses today's large companies, so every result looks better than it would have in real time. Compare the rules with each other, not with the index fund.
- The skill's score can't be backtested, because there's no free history of what companies reported at each past date. This live run is the real test.

## How to use it

**Check in when you like.** The dashboard's headline tells you who is ahead. "What happened today" lists trades, dividends and the orders waiting for the next open. Most days nothing trades: buying and selling happens once a quarter.

**Read your email.** Add the secrets below and you'll get an email on days with trades, dividends, tax or alerts (a holding falls 3% or more, or hits a red flag).

**Look at the scoreboard.** Every stock the bot watches is there. Open a row to see the skill's scores by category and the numbers behind them, compared with the company's sector.

**Dig into a company with Claude Code.** The skill is included in this repo, so open the repo in Claude Code and ask something like *"analyse NVDA with the stock-analysis skill"*. You'll get a full report built from the company's own filings. Save it to `analyses/`. If it finds a serious problem, such as a qualified audit or restated accounts, add it to [`config/flags.json`](config/flags.json) and the bot will respect it from the next run.

**Change the experiment.** The usual edits:

| To change | Edit |
|---|---|
| The broker's prices (for example to Nordnet) | `config/broker.json` |
| Number of stocks, rebalance frequency, skill weight | `config/strategy.json` |
| Which companies it watches | `config/universe.json` |

Costs apply from the next run. Changing the number of stocks or the starting amount works best with a fresh start; ask Claude to restart the portfolios, and the old history is archived, not deleted.

**Re-test the rules.** Actions → **Backtest** → Run workflow. It takes about 5 minutes and updates `research/backtest_results.md`.

**Run it by hand.** Actions → **Daily paper trade** → Run workflow. Running twice on the same day is safe; it won't trade twice.

**Judge it fairly.** Give it at least a year, ideally longer. A few months of results is mostly luck. The questions that matter: does Skill-scored beat Momentum only (does the skill help?), and does either beat the index fund after costs and tax?

## Trading on a Saxo practice account

`execute_saxo.py` copies the Skill-scored portfolio onto a Saxo account. It runs as the **Saxo practice trading** workflow, on weekdays shortly after the US market opens. The default is Saxo's practice system: a simulated account with fake money.

- **Reconcile, don't replay.** Each run compares what the paper model wants to hold with what Saxo actually holds, and trades only the difference. A missed run is caught up next time; nothing is doubled.
- **Safety checks.** Every order is pre-checked by Saxo, labelled so it can't be sent twice, and must pass the limits in [`config/saxo.json`](config/saxo.json): per order, per run, in total, and a guard against prices that moved more than 5% from the model's. Differences under 500 kr are left alone, so rounding never costs a minimum fee.
- **Off switch.** Set `"enabled": false` in `config/saxo.json`, or `"dry_run": true` to only see the plan.
- **Live money is locked.** It needs `"environment": "live"` and a secret `SAXO_ALLOW_LIVE` containing an exact phrase.
- **Log.** Every order is recorded in `data/saxo/executions.csv`, and `data/saxo/reconcile.json` shows model against Saxo.

**Access key.** Saxo's keys are short-lived. Personal customers can't get a never-expiring key, so a person has to log in now and then. For the practice account, use the 24-hour token:

1. Go to [developer.saxo/openapi/token](https://www.developer.saxo/openapi/token) while logged in and copy the token.
2. In this repo, open Settings → Secrets and variables → Actions → New repository secret. Name it `SAXO_TOKEN` and paste the token.
3. Go to Actions → **Saxo practice trading** → Run workflow. Leave "Only show the plan" ticked the first time.

The strategy trades about once a quarter. When orders are waiting and the token has expired, you get an email asking you to refresh it.

## Setup

1. **Website:** Settings → Pages → Deploy from a branch → `main`, folder `/docs`.
2. **Email (optional):** Settings → Secrets and variables → Actions. Add `EMAIL_FROM` (your Gmail address), `GMAIL_APP_PASSWORD` (a 16-letter app password from myaccount.google.com/apppasswords, needs 2-step verification) and optionally `EMAIL_TO`. Then run the **Test email** workflow from the Actions tab. (The older `GMAIL_CLIENT_ID`/`GMAIL_CLIENT_SECRET`/`GMAIL_REFRESH_TOKEN` OAuth setup still works if no app password is set.)
3. **Offline test:** `pip install -r requirements.txt`, then `python run.py --demo` runs on simulated data and writes to `demo/`.

## What's in the repo

```
run.py                     the daily run
trader/costs.py            Saxo fees, currency charges and aktiesparekonto tax
trader/portfolio.py        next-open fills, whole shares, dividends, splits, tax payments
trader/engine.py           momentum, ranking and order decisions
trader/fundamentals.py     financial statements -> the skill's metrics
trader/scoring.py          runs the skill's score.py
research/backtest.py       backtest of the rules with real costs
execute_saxo.py            mirrors the paper portfolio onto a Saxo account (practice by default)
trader/saxo.py             minimal Saxo OpenAPI client
config/                    companies, strategy, broker costs, manual red flags
data/                      the bot's state and history (written by the bot)
docs/                      the website
.claude/skills/            the stock-analysis skill, unmodified (MIT licence)
```

## Sources for the cost model (November 2026)

- Saxo: [prices](https://www.home.saxo/da-dk/services), [0.25% currency fee](https://financer.dk/review/saxoinvestor/)
- Nordnet: [price list](https://www.nordnet.dk/dk/kundeservice/prisliste/standard-bonus-pro), [currency exchange](https://www.nordnet.dk/marked/valutakurser)
- Aktiesparekonto, 17% tax and 174,200 kr limit: [skat.dk](https://skat.dk/borger/aktier-og-andre-vaerdipapirer/aktiesparekonto), [Nordnet](https://www.nordnet.dk/blog/aktiesparekonto-skat-2026)
- Foreign stocks and dividend tax on an aktiesparekonto: [Nordnet](https://www.nordnet.dk/dk/tjenester/konto-typer/aktiesparekonto), [Nordnet FAQ](https://www.nordnet.dk/faq/aktiesparekonto/skat-aktiesparekonto/hvordan-fungerer-udbytteskat-pa-en-aktiesparekonto)
- Why Danes buy UCITS index funds: [tradedesk.dk](https://tradedesk.dk/etf/usa-sp500), [justETF](https://www.justetf.com/uk/how-to/sp-500-etfs.html)

## Limitations

- Prices and statements come from Yahoo Finance via `yfinance`. The skill treats that as an unverified aggregator: fine for a screen, not for a real decision.
- Automated scores cover only the measurable parts of the skill (no judgement on moat, governance or management), so they are labelled *indicative*.
- Tax is paid at the first run of the year; in reality it is drawn in February. Interest on cash is ignored.
- Costs are researched estimates, not a broker's quote.

## Author

Built and maintained by [Gustav Wrisberg](https://github.com/gustavwrisberg), with help from Claude. Paper money and research only, not investment advice.
