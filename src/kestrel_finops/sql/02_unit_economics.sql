-- Unit economics: cloud cost per 1,000 transactions and as a share of revenue.
-- Revenue and the hosting P&L line come from the Kestrel gold layer, so this is the
-- bridge between the AWS bill and the group P&L.
with cloud as (
    select month, sum(effective_eur) as cloud_eur from cost_eur group by all
),
txn as (
    select cast(date_trunc('month', day) as date) as month, sum(transactions) as transactions
    from volumes group by all
),
pnl_m as (
    select cast(period as date) as month,
           sum(actual) filter (where pl_line = 'Revenue')  as revenue_eur,
           sum(actual) filter (where account = '5000')     as hosting_line_eur
    from pnl where year(period) = 2025 group by all
)
select
    c.month,
    round(c.cloud_eur, 2)                                   as cloud_eur,
    round(t.transactions)                                   as transactions,
    round(1000 * c.cloud_eur / t.transactions, 4)           as eur_per_1k_transactions,
    round(100 * c.cloud_eur / p.revenue_eur, 2)             as cloud_pct_of_revenue,
    round(100 * c.cloud_eur / p.hosting_line_eur, 1)        as cloud_pct_of_hosting_line
from cloud c join txn t using (month) join pnl_m p using (month)
order by c.month;
