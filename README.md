# Online retail: cohort retention, churn and revenue at risk

An independent portfolio analysis of a public transaction dataset, not client work and not
commissioned by anyone. The data is the UCI Machine Learning Repository's **Online Retail II**
dataset: every invoice line from a UK-based online giftware retailer between 1 December 2009
and 9 December 2011.

![Cohort retention heatmap](charts/01_cohort_retention_heatmap.png)

## The question

The retailer sells giftware, mostly to small wholesalers, and keeps no subscription records.
So the question a retention team would actually have to answer is: **how much of each new
customer group comes back, when, and how much revenue is sitting with customers who have
already gone quiet?**

## Data

| | |
|---|---|
| Source | UCI Machine Learning Repository, dataset 502, Online Retail II |
| Download | https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip |
| Dataset page | https://archive.ics.uci.edu/dataset/502/online+retail+ii |
| Licence | CC BY 4.0 |
| Citation | Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D |
| Coverage | 1 Dec 2009 to 9 Dec 2011, two worksheets, 1,067,371 rows |

The workbook is not committed to this repo. `data/README.md` has the download step, and
`data/sample_transactions.csv` shows the shape of the cleaned table with 20 real invoices.

After cleaning the analysis works on **759,613 invoice lines, 35,818 invoices and 5,824
customers, worth GBP 16,556,340 in product revenue** over 24 complete months (Dec 2009 to
Nov 2011). 83.5% of that revenue is from UK customers, the median invoice is GBP 302.63, and
an invoice carries 21 lines on average.

## Method

Cleaning rules, each with the row count it removed, are in `analysis/01_prepare_data.py`:
duplicate lines (-34,335), rows with no customer ID (-235,151), cancellations (-18,390),
non-positive quantity or price (-70), postage and adjustment codes (-2,848), and the partial
final month of December 2011 (-16,964).

The cohort logic is SQL in `analysis/cohort_queries.sql` and runs on SQLite. Definitions:

- **Cohort**: the calendar month of a customer's first purchase in the window.
- **Retention in month N**: share of the cohort with at least one purchase in the calendar
  month N months after signup. Month 0 is 100% by construction and is excluded from averages.
- **90-day churn**: of the customers who bought in month M, the share who bought nothing in
  M+1, M+2 or M+3. The last three months are censored and flagged in the output table.
- **12-month value per customer**: revenue in months 0 to 11 after signup, averaged by cohort.
- **Revenue at risk**: trailing 12-month revenue, the 12 months from 1 December 2010 to
  30 November 2011, split by days since each customer's last purchase, as of 30 November 2011.

`analysis/02_cohort_analysis.py` runs the queries, writes every result to `tables/` and draws
the charts in `charts/`. Charts are committed as PNG files, so the repo reads without running
anything.

## What the data shows

| Measure | Value |
|---|---|
| Average retention, month 1 | 19.8% |
| Average retention, month 3 | 21.5% |
| Average retention, month 12 | 17.9% |
| Average 90-day churn, monthly | 33.9% |
| 90-day churn range | 25.0% (Aug 2011) to 50.4% (Nov 2010) |
| Bought again within 12 months, weighted | 70.0% |
| Active in month 12 itself, weighted | 18.4% |
| 12-month revenue per customer, mean / median | GBP 1,916 / GBP 646 |
| Share of 12-month revenue from the top 5% of the 4,293 customers with revenue in the 12 months to 30 November 2011 | 49.4% |
| 12-month revenue from customers quiet for 91+ days | GBP 972,659 (11.8%) |

## Three findings

**1. Monthly retention looks flat and mediocre, but year-one repeat purchase is high: 70.0% of
a cohort buys again within 12 months while only 18.4% is active in month 12 itself.** Customers
do come back, they just buy on an annual giftware cycle rather than monthly. Judging this
business on monthly churn would call it a leaky bucket when it is closer to a seasonal one.

**2. Churn moves with the calendar, not with the product: 90-day churn runs from 25.0% for
August 2011 buyers to 50.4% for November 2010 buyers.** The November peak is the Christmas
stock-up: half of those buyers are done for the year. The November 2010 cohort's strongest month
after signup is month 12 itself, 25.2% in November 2011, which is the same customers coming back
on the annual cycle. Any win-back campaign timed on a fixed 30/60/90 schedule will hit them at
the wrong moment.

**3. Revenue is concentrated and quietly leaking: the top 5% of the 4,293 customers who bought
in the trailing 12 months (215 accounts) carry 49.4% of that revenue, and GBP 972,659, or 11.8%
of the last 12 months' revenue, came from 1,436 customers who have now gone 91+ days without
buying.**
A single wholesale account accounted for GBP 267,410 in trailing-year revenue.

### What a product team should do about them

1. **Change the retention metric.** Report 12-month repeat rate and reactivation rate next to
   monthly active customers, and stop using 30-day churn as the headline number for a seasonal
   catalogue. Set the target on the 70% repeat rate, not on the 18% monthly figure.
2. **Time win-back to the cycle.** Build the reactivation calendar around the two moments that
   matter in this data, the pre-Christmas stock-up and the January to March lull, and treat
   November-acquired customers as their own segment with a planned second-order push in Q1. A
   drip sequence spread evenly across the year fights the seasonality instead of using it.
3. **Protect the top of the book and work the quiet list.** A named-account programme covering
   roughly 215 accounts protects half the revenue. A reactivation list of the 1,436 customers
   who have been quiet 91+ days is worth GBP 0.97m of last year's revenue. Whether working
   that list is cheaper than acquiring replacements is not something this data can answer:
   it holds no acquisition or marketing cost, so the case for the list rests on the revenue
   attached to those customers, not on a cost comparison.

## What I would do

With another month I would run the 1,436-name quiet list as a holdout against a fixed drip, so the timing claim is tested rather than argued. The cost is that a 12-month number moves slowly and looks worse than a monthly one in any given month, and a reactivation calendar built around two moments a year means deliberately leaving most of that list alone between them.

## Charts

**Revenue and active customers by month.** Two clear seasonal peaks, November 2010 and November
2011.

![Monthly revenue and active customers](charts/00_monthly_revenue_and_customers.png)

**Average retention curve** for the 11 cohorts with a full 12 months, with each cohort in grey.
The uptick at month 12 is the annual cycle, not a recovery.

![Retention curves](charts/02_retention_curves.png)

**90-day churn** against the number of customers at risk. The November spike and the mid-year
trough are the same seasonality seen from the other side.

![90-day churn](charts/03_churn_90d.png)

**Revenue at risk.** Trailing 12-month revenue by recency. 11.8% sits with customers already
quiet for 91+ days.

![Revenue at risk](charts/04_revenue_at_risk.png)

**Mean 12-month revenue per customer by cohort**, against the median for all customers. Means
are pulled up by wholesale accounts, which is why the median sits so much lower.

![12-month revenue per customer by cohort](charts/05_ltv_by_cohort.png)

**Repeat within 12 months against active in month 12**, by cohort. The gap is the seasonal
pattern, and it widens for cohorts acquired later in 2010.

![Repeat vs month 12](charts/06_repeat_vs_month12.png)

## Limits

Read these before quoting any number above.

- **This is revenue, not profit, and there is no acquisition cost.** The 12-month value figures
  are revenue per customer. With no margin or marketing spend in the dataset there is no LTV
  to CAC ratio, no payback period and no profitability claim to make.
- **22.8% of rows remaining after exact-duplicate removal have no customer ID** and are dropped,
  so the totals here are lower than the retailer's actual revenue and guest checkouts are invisible.
- **Cancellations and returns are removed** (18,390 rows), so revenue is gross of returns.
- **Two years is short.** The December 2009 cohort was already buying when the data opens, so it
  is left-truncated: its month 12 retention is 37.6% against 13.0% to 25.2% for real acquisition
  cohorts, and it is excluded from every average. Cohorts from 2010-12 onward have fewer than 12
  months of observation and appear in the heatmap only where data exists.
- **"Churn" here is behavioural, not contractual.** No purchase in 90 days is a proxy. There is
  no subscription, cancellation or contract status in the data, and for annual buyers a 90-day
  silence is normal.
- **Cohort assignment is the first purchase in the window.** Any customer who first bought before
  December 2009 is dated to December 2009. That affects one cohort only, but it is why that
  cohort is treated separately.
- **Concentration makes some averages fragile.** A single wholesale account, GBP 267,410, is
  3.3% of the GBP 8,224,999.56 of trailing 12-month revenue, the 12 months from 1 December 2010
  to 30 November 2011. Mean values per cohort move with a handful of wholesale accounts, which is
  why medians are shown next to them.
- **Duplicate removal is by exact row match.** A genuinely repeated identical line on the same
  invoice at the same timestamp would also be dropped. That is rare but not zero.
- **Nothing here reflects a live business.** The data ends on 9 December 2011. Every finding is
  about that retailer in that period.

Read [LIMITS.md](LIMITS.md) alongside the limits above: it sets out what is not recorded, which figures this repo can and cannot reproduce, and what a reader should not conclude.

## Repo structure

```
.
├── README.md
├── LIMITS.md                    # what is recorded here, what is not, what the figures can and cannot show
├── requirements.txt
├── analysis/
│   ├── 01_prepare_data.py       # xlsx to one clean transaction table, with row counts per rule
│   ├── 02_cohort_analysis.py    # runs the SQL, writes tables, draws charts
│   └── cohort_queries.sql       # cohort, churn, LTV and revenue-at-risk SQL
├── charts/                      # committed PNG charts used in this README
├── data/
│   ├── README.md                # where to download the dataset
│   └── sample_transactions.csv  # 20 real invoices, for shape only
└── tables/                      # query outputs written by 02_cohort_analysis.py
```

## How to run

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 1. download online_retail_II.xlsx from the link in data/README.md
#    and put it at data/online_retail_II.xlsx

python3 analysis/01_prepare_data.py     # reads the 43.5 MB workbook
python3 analysis/02_cohort_analysis.py  # writes tables/ and charts/
```

Tested on Python 3.10 with pandas 2.3, numpy 2.2, matplotlib 3.10 and openpyxl 3.1.
The SQL runs on SQLite through Python's standard library, so no database server is needed.

Related: [online-retail-holdout-kpi-monitoring](https://github.com/krishaadave/online-retail-holdout-kpi-monitoring) runs a randomised holdout test and weekly KPI monitoring on the same dataset.
