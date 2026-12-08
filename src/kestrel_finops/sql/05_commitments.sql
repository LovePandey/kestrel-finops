-- Compute Savings Plan: coverage (how much eligible spend the plan covers), utilisation
-- (how much of the commitment is used), and a recommendation for more.
-- Eligible spend is measured at on-demand rates (ListCost) so covered and uncovered compare.
with eligible as (
    select day, month,
        sum(ListCost) filter (where ServiceName in ('Amazon Elastic Compute Cloud', 'Amazon Elastic Kubernetes Service', 'AWS Lambda')
                              and ChargeCategory = 'Usage')                                             as eligible_od_usd,
        sum(ListCost) filter (where CommitmentDiscountStatus = 'Used')                                  as covered_od_usd,
        sum(EffectiveCost) filter (where CommitmentDiscountStatus = 'Used')                             as commitment_used_usd,
        sum(BilledCost) filter (where ChargeCategory = 'Purchase')                                      as commitment_usd
    from cost group by all
)
select month,
    round(sum(eligible_od_usd), 2)                                          as eligible_on_demand_usd,
    round(100 * sum(covered_od_usd) / sum(eligible_od_usd), 1)              as coverage_pct,
    round(100 * sum(commitment_used_usd) / nullif(sum(commitment_usd), 0), 1) as utilisation_pct,
    round(sum(covered_od_usd) - sum(commitment_used_usd), 2)                as savings_usd,
    -- commit to the level eligible spend never fell below on 95% of days, at the plan discount
    round(quantile_cont(eligible_od_usd, 0.05) * (1 - $discount), 2)        as p5_floor_daily_commit_usd
from eligible
group by month
order by month;
