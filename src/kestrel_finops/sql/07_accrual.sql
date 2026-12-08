-- Month-end cloud accrual for an early close: the books close before the AWS invoice
-- arrives, with cost data only up to day $cutoff. Three ways to estimate the month,
-- scored against the invoice (BilledCost) once it lands:
--   last_invoice    book last month's invoice again (common, and lazy)
--   run_rate        month to date + average of the last 7 days x days remaining
--   weekday_profile month to date + each remaining day priced at the average of the same
--                   weekday over the last 3 weeks
with daily as (
    select c.day, c.month, sum(c.BilledCost * fx.eur_per_usd) as eur
    from cost c join fx on c.month = cast(fx.month as date) group by all
),
known as (
    select * from daily where day(day) <= $cutoff
),
final as (
    select month, sum(eur) as invoice_eur from daily group by all
),
mtd as (
    select month, sum(eur) as mtd_eur,
        sum(eur) filter (where day(day) > $cutoff - 7) / 7 as last7_avg
    from known group by all
),
remaining as (
    select d.month, d.day from daily d where day(d.day) > $cutoff
),
weekday_avg as (
    select k.month, dayofweek(k.day) as dow, avg(k.eur) as avg_eur
    from known k where day(k.day) > $cutoff - 21 group by all
),
profile as (
    select r.month, sum(w.avg_eur) as rest_eur
    from remaining r join weekday_avg w on w.month = r.month and w.dow = dayofweek(r.day)
    group by all
)
select
    f.month,
    round(f.invoice_eur, 2)                                                         as invoice_eur,
    round(lag(f.invoice_eur) over (order by f.month), 2)                            as last_invoice,
    round(m.mtd_eur + m.last7_avg * (day(last_day(f.month)) - $cutoff), 2)          as run_rate,
    round(m.mtd_eur + p.rest_eur, 2)                                                as weekday_profile
from final f join mtd m using (month) join profile p using (month)
order by f.month;
