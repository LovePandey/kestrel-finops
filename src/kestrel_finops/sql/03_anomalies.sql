-- Daily spend anomalies per account and service, on list (on-demand equivalent) cost so a
-- Savings Plan or price change isn't mistaken for a usage change.
-- Expected = median of the same weekday over the previous four weeks. Scale = median
-- absolute residual over days 8 to 35 back, so a running incident doesn't inflate its own
-- yardstick. Flagged days are grouped into incidents with their excess cost.
with daily as (
    select SubAccountName as account, ServiceName as service, day, sum(ListCost) as cost
    from cost where ChargeCategory = 'Usage' group by all
),
expected as (
    select *,
        list_aggregate([lag(cost, 7)  over w, lag(cost, 14) over w,
                        lag(cost, 21) over w, lag(cost, 28) over w], 'median') as expected
    from daily
    window w as (partition by account, service order by day)
),
scored as (
    select *, cost - expected as residual,
        median(abs(cost - expected)) over (partition by account, service order by day
                                            rows between 35 preceding and 8 preceding) as mad
    from expected
),
flagged as (
    select *, residual / nullif(1.4826 * mad, 0) as z
    from scored
    where expected is not null and residual > 250 and residual / nullif(1.4826 * mad, 0) > 4
),
islands as (
    select *, day - cast(row_number() over (partition by account, service order by day) as integer) as grp
    from flagged
)
select
    account, service,
    min(day)                    as first_day,
    max(day)                    as last_day,
    count(*)                    as days_flagged,
    round(sum(residual), 2)     as excess_usd,
    round(max(z), 1)            as peak_z
from islands
group by account, service, grp
having sum(residual) > 1000
order by excess_usd desc;
