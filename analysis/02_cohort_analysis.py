"""
Step 2: run the cohort SQL and draw the charts.

Input : data/clean_transactions.csv.gz  (from 01_prepare_data.py)
        analysis/cohort_queries.sql
Output: tables/*.csv   query results
        charts/*.png   chart images used in the README

The SQL does the cohort, churn and revenue logic. Python only loads the results,
trims the censored months, and plots.
"""
import os
import re
import sqlite3

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "clean_transactions.csv.gz")
SQL = os.path.join(ROOT, "analysis", "cohort_queries.sql")
TABLES = os.path.join(ROOT, "tables")
CHARTS = os.path.join(ROOT, "charts")

LAST_MONTH = "2011-11"      # last complete month in the data
CHART_DPI = 160

plt.rcParams.update({
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "axes.edgecolor": "#444444",
    "axes.labelcolor": "#222222",
    "text.color": "#222222",
    "xtick.color": "#444444",
    "ytick.color": "#444444",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "font.size": 9,
})

NAVY = "#1f3a5f"
TEAL = "#2f7d7a"
ORANGE = "#c86a2b"
GREY = "#9aa5b1"


def load_sql(path):
    """Split the .sql file into (name, statement) pairs on '-- name:' markers."""
    text = open(path).read()
    chunks = re.split(r"^-- name:\s*(\S+)\s*$", text, flags=re.M)
    queries = []
    for i in range(1, len(chunks), 2):
        name = chunks[i]
        body = chunks[i + 1]
        body = "\n".join(l for l in body.splitlines() if not l.strip().startswith("--"))
        if body.strip():
            queries.append((name, body.strip().rstrip(";")))
    return queries


def build_db():
    print("loading clean transactions")
    df = pd.read_csv(DATA, parse_dates=["invoice_date"])
    conn = sqlite3.connect(":memory:")
    conn.execute("""
        CREATE TABLE transactions (
            invoice TEXT, stock_code TEXT, description TEXT, quantity INTEGER,
            invoice_date TEXT, unit_price REAL, revenue REAL,
            customer_id INTEGER, country TEXT, invoice_month TEXT
        )
    """)
    df["invoice_date"] = df["invoice_date"].dt.strftime("%Y-%m-%d %H:%M:%S")
    df.to_sql("transactions", conn, if_exists="append", index=False)
    conn.execute("CREATE INDEX idx_cust ON transactions(customer_id)")
    conn.execute("CREATE INDEX idx_month ON transactions(invoice_month)")
    print(f"  rows in db: {len(df):,}")
    return conn, df


def run_queries(conn):
    os.makedirs(TABLES, exist_ok=True)
    out = {}
    for name, sql in load_sql(SQL):
        res = pd.read_sql_query(sql, conn)
        if name == "churn_90d":
            # The final three months have no full 90 days of data ahead of them, so
            # their churn figure is not comparable. Flag them rather than hide them.
            res["is_censored"] = res["invoice_month"] > "2011-08"
        out[name] = res
        res.to_csv(os.path.join(TABLES, name + ".csv"), index=False)
        print(f"  {name}: {len(res):,} rows")
    return out


def month_index(m):
    return int(m[:4]) * 12 + int(m[5:7])


def plot_monthly_context(monthly, path):
    fig, ax = plt.subplots(figsize=(10, 4.2))
    x = pd.to_datetime(monthly["invoice_month"] + "-01")
    ax.bar(x, monthly["revenue"] / 1e6, width=22, color=GREY, label="Revenue, GBP m")
    ax.set_ylabel("Revenue (GBP million)")
    ax.set_title("Monthly revenue and active customers, Dec 2009 to Nov 2011", loc="left", fontsize=11)
    ax2 = ax.twinx()
    ax2.plot(x, monthly["active_customers"], color=NAVY, linewidth=2, marker="o", markersize=3,
             label="Active customers")
    ax2.set_ylabel("Active customers")
    ax2.spines["top"].set_visible(False)
    ax.grid(axis="y", color="#e6e6e6", linewidth=0.7)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(path, dpi=CHART_DPI)
    plt.close(fig)


def plot_heatmap(matrix, cohort_sizes, path):
    piv = matrix.pivot(index="cohort_month", columns="month_index", values="active_customers")
    sizes = cohort_sizes.set_index("cohort_month")["customers"]
    piv = piv.reindex(sizes.index)
    rate = piv.div(sizes, axis=0) * 100

    fig, ax = plt.subplots(figsize=(11.5, 7.2))
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list(
        "retention", ["#fbfcfd", "#dbe8e8", "#8fb9b5", "#3d8a85", "#1f3a5f"])
    # Month 0 is 100% by construction, so it is left out of the colour scale and
    # drawn as a solid block. The scale tops out at 50 because almost every other
    # cell sits between 5% and 40%.
    values = rate.values.copy()
    values[:, 0] = np.nan
    masked = np.ma.masked_invalid(values)
    im = ax.imshow(masked, aspect="auto", cmap=cmap, vmin=0, vmax=50)
    ax.add_patch(matplotlib.patches.Rectangle((-0.5, -0.5), 1, rate.shape[0],
                                              facecolor="#12263a", edgecolor="none", zorder=1))

    ax.set_xticks(range(rate.shape[1]))
    ax.set_xticklabels(rate.columns, fontsize=8)
    ax.set_yticks(range(rate.shape[0]))
    ax.set_yticklabels([f"{c}  (n={int(sizes[c])})" for c in rate.index], fontsize=8)
    ax.set_xlabel("Months since first purchase")
    ax.set_ylabel("Signup cohort")
    ax.set_title("Cohort retention: share of each signup cohort buying again in month N",
                 loc="left", fontsize=11, pad=12)

    for i in range(rate.shape[0]):
        for j in range(rate.shape[1]):
            v = rate.values[i, j]
            if not np.isnan(v):
                ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=6.6,
                        color="white" if (j == 0 or v > 34) else "#22323c")
    ax.set_xticks(np.arange(-0.5, rate.shape[1], 1), minor=True)
    ax.set_yticks(np.arange(-0.5, rate.shape[0], 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=0.8)
    ax.tick_params(which="minor", length=0)
    cb = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.02)
    cb.set_label("Retention (%)")
    ax.set_xlabel("Months since first purchase")
    fig.text(0.01, 0.012,
             "Cells are the share of the cohort that bought at least once in that month. "
             "The 2009-12 row is left-truncated: those customers were already buying when the data starts.",
             fontsize=7.5, color="#555555")
    fig.tight_layout(rect=(0, 0.035, 1, 1))
    fig.savefig(path, dpi=CHART_DPI)
    plt.close(fig)


def plot_curves(matrix, cohort_sizes, path):
    rate = matrix.merge(cohort_sizes, on="cohort_month")
    rate["retention"] = rate["active_customers"] / rate["cohort_size"] * 100

    # Only true acquisition cohorts (2010-01 onwards) with at least 12 observed
    # months enter the average curve, so every point rests on the same cohorts.
    full = [c for c in cohort_sizes["cohort_month"]
            if month_index(LAST_MONTH) - month_index(c) >= 12 and c >= "2010-01"]
    sub = rate[rate["cohort_month"].isin(full) & (rate["month_index"].between(1, 12))]
    avg = sub.groupby("month_index")["retention"].mean()

    fig, ax = plt.subplots(figsize=(9, 5))
    for c in full:
        line = rate[(rate["cohort_month"] == c) & (rate["month_index"].between(1, 12))]
        ax.plot(line["month_index"], line["retention"], color=GREY, linewidth=0.8, alpha=0.55)
    ax.plot(avg.index, avg.values, color=TEAL, linewidth=2.6, marker="o", markersize=4,
            label="Average of the 11 cohorts that have 12 full months")
    ax.annotate(f"M1 {avg.get(1, float('nan')):.0f}%", (1, avg.get(1, 0)), textcoords="offset points",
                xytext=(8, -14), color=TEAL, fontsize=9)
    ax.annotate(f"M12 {avg.get(12, float('nan')):.0f}%", (12, avg.get(12, 0)), textcoords="offset points",
                xytext=(-38, 12), color=TEAL, fontsize=9)
    ax.set_xlabel("Months since first purchase")
    ax.set_ylabel("Customers active in that month (%)")
    ax.set_ylim(0, 40)
    ax.set_xlim(1, 12)
    ax.grid(axis="y", color="#e6e6e6", linewidth=0.7)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper right", fontsize=8.5)
    ax.set_title("Average retention curve, with each qualifying cohort in grey",
                 loc="left", fontsize=11)
    fig.tight_layout()
    fig.savefig(path, dpi=CHART_DPI)
    plt.close(fig)


def plot_churn(churn, path):
    trimmed = churn[churn["invoice_month"] <= "2011-08"].copy()
    x = pd.to_datetime(trimmed["invoice_month"] + "-01")
    fig, ax = plt.subplots(figsize=(10, 4.4))
    ax.bar(x, trimmed["customers_at_risk"], width=22, color="#e3e8ee", label="Customers who bought that month")
    ax.set_ylabel("Customers at risk")
    ax.set_ylim(0, trimmed["customers_at_risk"].max() * 1.35)
    ax2 = ax.twinx()
    ax2.plot(x, trimmed["churn_rate_90d"] * 100, color=ORANGE, linewidth=2.2, marker="o", markersize=3.5,
             label="90-day churn rate")
    ax2.set_ylabel("90-day churn rate (%)")
    ax2.set_ylim(0, 100)
    ax2.spines["top"].set_visible(False)
    mean_rate = trimmed["churn_rate_90d"].mean() * 100
    ax2.axhline(mean_rate, color=ORANGE, linestyle=":", linewidth=1)
    ax2.annotate(f"period average {mean_rate:.0f}%", (x.iloc[-1], mean_rate), textcoords="offset points",
                 xytext=(-96, 7), color=ORANGE, fontsize=8.5)
    ax.grid(axis="y", color="#eeeeee", linewidth=0.7)
    ax.set_axisbelow(True)
    ax.set_title("90-day churn: share of the month's buyers who buy nothing in the next three months",
                 loc="left", fontsize=10.5)
    fig.tight_layout()
    fig.savefig(path, dpi=CHART_DPI)
    plt.close(fig)


def bucket_recency(cust):
    # Left edge is -1 so a customer who bought on the last day of the data (0 days
    # since last purchase) lands in the first bucket instead of falling outside it.
    bins = [-1, 30, 90, 180, 10_000]
    labels = ["0-30 days", "31-90 days", "91-180 days", "181+ days"]
    cust = cust.copy()
    cust["bucket"] = pd.cut(cust["days_since_last_purchase"], bins=bins, labels=labels, right=True)
    g = cust.groupby("bucket", observed=False).agg(
        customers=("customer_id", "count"),
        revenue_12m=("revenue_12m", "sum"),
    ).reset_index()
    g["revenue_share"] = g["revenue_12m"] / g["revenue_12m"].sum()
    g.to_csv(os.path.join(TABLES, "recency_buckets.csv"), index=False)
    return g


def plot_recency(g, path):
    fig, ax = plt.subplots(figsize=(9.5, 4.2))
    colors = [NAVY, "#4a7a9b", ORANGE, "#8c3b1f"]
    y = np.arange(len(g))
    ax.barh(y, g["revenue_12m"] / 1e6, color=colors, height=0.6)
    for i, row in g.iterrows():
        ax.text(row["revenue_12m"] / 1e6 + 0.04, i,
                f"GBP {row['revenue_12m']/1e6:.2f}m  |  {row['revenue_share']*100:.0f}% of revenue  |  "
                f"{int(row['customers']):,} customers",
                va="center", fontsize=8.5)
    ax.set_yticks(y)
    ax.set_yticklabels(g["bucket"])
    ax.invert_yaxis()
    ax.set_xlim(0, g["revenue_12m"].max() / 1e6 * 2.15)
    ax.set_xlabel("Revenue in the 12 months to 30 Nov 2011 (GBP million)")
    ax.grid(axis="x", color="#e6e6e6", linewidth=0.7)
    ax.set_axisbelow(True)
    ax.set_title("Where the last 12 months of revenue sits, by how long since each customer last bought",
                 loc="left", fontsize=10.5)
    fig.tight_layout()
    fig.savefig(path, dpi=CHART_DPI)
    plt.close(fig)


def plot_ltv(ltv, cust, path):
    ok = ltv[(ltv["cohort_month"] >= "2010-01") & (ltv["cohort_month"] <= "2010-11")].copy()
    overall_median = cust["revenue_12m"].median()
    fig, ax = plt.subplots(figsize=(10, 4.4))
    x = np.arange(len(ok))
    ax.bar(x, ok["arpc_12m_mean"], color=TEAL, width=0.62, label="Mean 12-month revenue per customer")
    ax.axhline(overall_median, color=ORANGE, linestyle="--", linewidth=1.4,
               label=f"Median 12-month revenue per customer, all customers (GBP {overall_median:,.0f})")
    for xi, v in zip(x, ok["arpc_12m_mean"]):
        ax.text(xi, v + 30, f"{v:,.0f}", ha="center", fontsize=7.5, color="#22323c")
    ax.set_xticks(x)
    ax.set_xticklabels(ok["cohort_month"], rotation=45, ha="right", fontsize=8)
    ax.set_ylabel("GBP per customer, first 12 months")
    ax.set_ylim(0, ok["arpc_12m_mean"].max() * 1.25)
    ax.legend(frameon=False, fontsize=8.5, loc="upper right")
    ax.grid(axis="y", color="#e6e6e6", linewidth=0.7)
    ax.set_axisbelow(True)
    ax.set_title("12-month revenue per customer by signup cohort (cohorts with a full 12 months)",
                 loc="left", fontsize=10.5)
    fig.tight_layout()
    fig.savefig(path, dpi=CHART_DPI)
    plt.close(fig)


def plot_repeat_vs_retention(repeat, path):
    ok = repeat[(repeat["cohort_month"] >= "2010-01") & (repeat["cohort_month"] <= "2010-11")].copy()
    fig, ax = plt.subplots(figsize=(10, 4.4))
    x = np.arange(len(ok))
    w = 0.38
    ax.bar(x - w / 2, ok["repeat_rate_12m_pct"], width=w, color=TEAL,
           label="Bought again at any point in months 1 to 12")
    ax.bar(x + w / 2, ok["active_in_month_12_pct"], width=w, color=GREY,
           label="Bought in month 12 itself")
    for xi, a, b in zip(x, ok["repeat_rate_12m_pct"], ok["active_in_month_12_pct"]):
        ax.text(xi - w / 2, a + 1.2, f"{a:.0f}", ha="center", fontsize=7.5, color="#22323c")
        ax.text(xi + w / 2, b + 1.2, f"{b:.0f}", ha="center", fontsize=7.5, color="#22323c")
    ax.set_xticks(x)
    ax.set_xticklabels(ok["cohort_month"], rotation=45, ha="right", fontsize=8)
    ax.set_ylabel("Share of cohort (%)")
    ax.set_ylim(0, 100)
    ax.legend(frameon=False, fontsize=8.5, loc="upper right")
    ax.grid(axis="y", color="#e6e6e6", linewidth=0.7)
    ax.set_axisbelow(True)
    ax.set_title("Repeat purchase in year one is far more common than being active in month 12",
                 loc="left", fontsize=10.5)
    fig.tight_layout()
    fig.savefig(path, dpi=CHART_DPI)
    plt.close(fig)


def main():
    os.makedirs(CHARTS, exist_ok=True)
    conn, df = build_db()
    print("running sql")
    res = run_queries(conn)

    cohorts = res["cohort_sizes"]
    matrix = res["retention_matrix"]
    monthly = res["monthly_summary"]
    churn = res["churn_90d"]
    ltv = res["ltv_by_cohort"]
    cust = res["customer_value"]
    repeat = res["repeat_within_12m"]

    print("drawing charts")
    plot_monthly_context(monthly, os.path.join(CHARTS, "00_monthly_revenue_and_customers.png"))
    plot_heatmap(matrix, cohorts, os.path.join(CHARTS, "01_cohort_retention_heatmap.png"))
    plot_curves(matrix, cohorts, os.path.join(CHARTS, "02_retention_curves.png"))
    plot_churn(churn, os.path.join(CHARTS, "03_churn_90d.png"))
    buckets = bucket_recency(cust)
    assert abs(buckets["revenue_12m"].sum() - cust["revenue_12m"].sum()) < 1, "recency buckets lost revenue"
    assert buckets["customers"].sum() == len(cust), "recency buckets lost customers"
    plot_recency(buckets, os.path.join(CHARTS, "04_revenue_at_risk.png"))
    plot_ltv(ltv, cust, os.path.join(CHARTS, "05_ltv_by_cohort.png"))
    plot_repeat_vs_retention(repeat, os.path.join(CHARTS, "06_repeat_vs_month12.png"))

    # ---- headline numbers for the readout ----
    print("\n=== dataset ===")
    invoices = df.groupby("invoice")["revenue"].sum()
    uk = df[df["country"] == "United Kingdom"]
    print(f"lines {len(df):,} | invoices {df['invoice'].nunique():,} | customers {df['customer_id'].nunique():,}")
    print(f"revenue GBP {df['revenue'].sum():,.2f} | UK revenue share {uk['revenue'].sum()/df['revenue'].sum()*100:.1f}%")
    print(f"invoice value: mean GBP {invoices.mean():,.2f}, median GBP {invoices.median():,.2f}")
    print(f"lines per invoice: {len(df)/df['invoice'].nunique():.1f}")
    print(f"revenue per customer: mean GBP {df.groupby('customer_id')['revenue'].sum().mean():,.0f}, "
          f"median GBP {df.groupby('customer_id')['revenue'].sum().median():,.0f}")

    print("\n=== headline numbers ===")
    full = [c for c in cohorts["cohort_month"]
            if month_index(LAST_MONTH) - month_index(c) >= 12 and c >= "2010-01"]
    rate = matrix.merge(cohorts, on="cohort_month")
    rate["retention"] = rate["active_customers"] / rate["cohort_size"] * 100
    sub = rate[rate["cohort_month"].isin(full) & (rate["month_index"] <= 12)]
    avg = sub.groupby("month_index")["retention"].mean()
    print("avg retention M1..M12:", {int(k): round(v, 1) for k, v in avg.items()})

    ch = churn[churn["invoice_month"] <= "2011-08"]
    print("churn 90d mean %.1f%% min %.1f%% max %.1f%%" % (
        ch["churn_rate_90d"].mean() * 100, ch["churn_rate_90d"].min() * 100, ch["churn_rate_90d"].max() * 100))
    print(ch.sort_values("churn_rate_90d").head(3)[["invoice_month", "churn_rate_90d"]].to_string(index=False))
    print(ch.sort_values("churn_rate_90d").tail(3)[["invoice_month", "churn_rate_90d"]].to_string(index=False))

    print("\ncohort 12m retention:")
    for c in full:
        r12 = rate[(rate["cohort_month"] == c) & (rate["month_index"] == 12)]
        if len(r12):
            print(f"  {c} n={int(r12['cohort_size'].iloc[0]):4d} M12={r12['retention'].iloc[0]:5.1f}%")

    print("\nltv by cohort (12m, cohorts <= 2010-11):")
    print(ltv[ltv["cohort_month"] <= "2010-11"].to_string(index=False))

    print("\nrecency buckets:")
    print(buckets.to_string(index=False))
    dormant = cust[cust["days_since_last_purchase"] > 90]
    print(f"customers 91+ days quiet: {len(dormant):,} ({len(dormant)/len(cust)*100:.1f}% of active)"
          f" holding GBP {dormant['revenue_12m'].sum():,.0f} ({dormant['revenue_12m'].sum()/cust['revenue_12m'].sum()*100:.1f}% of trailing 12m revenue)")

    print("\ncustomer value distribution (12m revenue):")
    print(cust["revenue_12m"].describe().round(2).to_string())
    print("median 12m revenue:", round(cust["revenue_12m"].median(), 2))
    top = cust.sort_values("revenue_12m", ascending=False)
    for pct in (0.01, 0.05, 0.10, 0.20):
        n = max(1, int(round(len(top) * pct)))
        print(f"  top {pct*100:.0f}% ({n} customers) share of 12m revenue: "
              f"{top.head(n)['revenue_12m'].sum()/cust['revenue_12m'].sum()*100:.1f}%")

    print("\nrepeat behaviour:")
    print("customers with 1 invoice:", int((cust["invoices"] == 1).sum()),
          f"({(cust['invoices']==1).mean()*100:.1f}%)")
    print("customers with >=2 invoices:", int((cust["invoices"] >= 2).sum()),
          f"({(cust['invoices']>=2).mean()*100:.1f}%)")
    print("median invoices per customer:", cust["invoices"].median())

    print("\nrepeat within 12 months vs active in month 12:")
    print(repeat[(repeat["cohort_month"] >= "2010-01") & (repeat["cohort_month"] <= "2010-11")].to_string(index=False))
    ok = repeat[(repeat["cohort_month"] >= "2010-01") & (repeat["cohort_month"] <= "2010-11")]
    print("weighted repeat rate 12m: %.1f%%" % (
        (ok["repeat_rate_12m_pct"] * ok["customers"]).sum() / ok["customers"].sum()))
    print("weighted active in month 12: %.1f%%" % (
        (ok["active_in_month_12_pct"] * ok["customers"]).sum() / ok["customers"].sum()))

    print("\nmonthly summary head/tail:")
    print(monthly.head(3).to_string(index=False))
    print(monthly.tail(3).to_string(index=False))
    print("total revenue", round(monthly["revenue"].sum(), 2))
    print("customers total", cust.shape[0])


if __name__ == "__main__":
    main()
