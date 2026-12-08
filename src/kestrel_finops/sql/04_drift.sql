-- Slow leaks anomaly detection misses: spend growing month after month faster than the
-- business. Flags account x service lines whose list cost grew more than 8 points faster
-- than transaction volume for three months running.
with monthly as (
    select SubAccountName as account, ServiceName as service, month, sum(ListCost) as cost
    from cost where ChargeCategory = 'Usage' group by all
),
vol as (
    select cast(date_trunc('month', day) as date) as month, sum(transactions) as txn from volumes group by all
),
growth as (
    select m.account, m.service, m.month,
        100 * (m.cost / lag(m.cost) over w - 1)  as cost_growth_pct,
        100 * (v.txn / lag(v.txn) over w - 1)    as volume_growth_pct
    from monthly m join vol v using (month)
    window w as (partition by m.account, m.service order by m.month)
),
gap as (
    select *, cost_growth_pct - volume_growth_pct as excess_pp,
        (cost_growth_pct - volume_growth_pct > 8)::int as hot
    from growth
),
streaks as (
    select *, sum(hot) over (partition by account, service order by month rows between 2 preceding and current row) as hot_3m
    from gap
)
select account, service,
    min(month) filter (where hot_3m = 3)                          as flagged_from,
    round(avg(cost_growth_pct) filter (where hot_3m = 3), 1)      as avg_cost_growth_pct,
    round(avg(volume_growth_pct) filter (where hot_3m = 3), 1)    as avg_volume_growth_pct
from streaks
group by account, service
having count(*) filter (where hot_3m = 3) > 0
order by flagged_from;
