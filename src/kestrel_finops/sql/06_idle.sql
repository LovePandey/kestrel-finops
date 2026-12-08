-- Non-production compute running when nobody works. Daily data can't see nights, so the
-- estimate assumes dev and staging could run 08:00-20:00 on weekdays: weekend cost all
-- saveable, half of weekday cost saveable. Days inside incidents found by 03_anomalies are
-- excluded, so a one-off doesn't inflate a recurring saving.
with nonprod as (
    select c.month, c.day, dayofweek(c.day) in (0, 6) as weekend, sum(c.EffectiveCost * fx.eur_per_usd) as eur
    from cost c join fx on c.month = cast(fx.month as date)
    where env in ('dev', 'staging') and ServiceCategory = 'Compute'
      and not exists (select 1 from incidents i
                      where i.account = c.SubAccountName and i.service = c.ServiceName
                        and c.day between i.first_day and i.last_day)
    group by all
)
select month,
    round(sum(eur), 2)                                                          as nonprod_compute_eur,
    round(sum(eur) filter (where weekend) + 0.5 * sum(eur) filter (where not weekend), 2) as schedulable_eur,
    round(100 * (sum(eur) filter (where weekend) + 0.5 * sum(eur) filter (where not weekend)) / sum(eur), 1) as schedulable_pct
from nonprod
group by month
order by month;
