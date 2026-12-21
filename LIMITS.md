# Limits: what is recorded here, and what is not

The README makes the claims, and its Limits section says what they do not prove. This file says what is and is not in the repo, and which figures can be reproduced from it.

## What is real

- **The dataset.** UCI Machine Learning Repository, Online Retail II, public and CC BY 4.0, cited in the README. The analysis works on 759,613 invoice lines, 35,818 invoices and 5,824 customers over 24 complete months.
- **The cleaning rules** and the row count each one removes, in `analysis/01_prepare_data.py`.
- **Every table** in `tables/`, written by `analysis/02_cohort_analysis.py`.
- **Every number in the README**, which comes from those tables.

## What is not here

- **The workbook.** It is 43.5 MB and is not committed. `data/README.md` gives the download step, and nothing in `tables/` can be rebuilt without it.
- **Any acquisition cost, margin or profit.** The dataset holds revenue only, so there is no LTV to CAC ratio, no payback period and no profitability claim to make.
- **Customer identity.** No names, no contact details, no marketing history. This is invoice data.
- **Guest checkouts.** 22.8% of the rows remaining after duplicate removal have no customer ID and are dropped, so the totals are lower than the retailer's actual revenue.
- **Returns.** Cancellations and returns are removed, so revenue is gross of returns.

## What the code reproduces

Download the workbook, run `analysis/01_prepare_data.py` and then `analysis/02_cohort_analysis.py`, and every table and chart in this repo is regenerated. The analysis is deterministic. What cannot be checked from the repo alone is the workbook itself, which is a public download rather than something I can commit.

## What a reader should not conclude

- That this is client work. It is an independent analysis of a public dataset.
- That the findings generalise. One retailer, one country, two years, giftware.
- That 90-day churn is a product problem here. For annual buyers it is the cycle.
- That any figure here is a forecast for a live business. The data ends on 9 December 2011.
