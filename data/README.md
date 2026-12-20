# Data

The analysis runs on the **Online Retail II** dataset published by the UCI Machine Learning
Repository. It is a real transaction log from a UK-based online giftware retailer, covering
1 December 2009 to 9 December 2011. It is not synthetic and nothing in this repo adds rows to it.

- Dataset page: https://archive.ics.uci.edu/dataset/502/online+retail+ii
- Direct download: https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip
- File inside the zip: `online_retail_II.xlsx` (43.5 MB, two worksheets)
- Licence: Creative Commons Attribution 4.0 International (CC BY 4.0)
- DOI: https://doi.org/10.24432/C5CG6D
- Citation: Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository.
  https://doi.org/10.24432/C5CG6D

## Getting the data

```bash
curl -L -o data/online_retail_II.zip \
  "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
cd data && unzip online_retail_II.zip
```

Then run:

```bash
python3 analysis/01_prepare_data.py     # writes data/clean_transactions.csv.gz
python3 analysis/02_cohort_analysis.py  # writes tables/ and charts/
```

## Why the raw file is not committed

The workbook is 43.5 MB. The cleaned table generated in this audit run is 12.1 MB compressed. Both are excluded by
`.gitignore`. In this audit run, the prep step took 83 seconds and the analysis step took 44 seconds;
timings vary by computer. The download URL and licence are above so anyone can reproduce every number in the README.

## `sample_transactions.csv`

The first 20 invoices from the cleaned table, 297 transaction rows, are kept in the repo so the column layout is
visible without downloading anything. It is a sample for shape only. No analysis in this repo
uses it.
