-- Showback by team. Shared-services and untagged cost are spread in proportion to direct cost.
with direct as (
    select month, team, sum(effective_eur) as direct_eur
    from cost_eur
    where team is not null and SubAccountName <> 'kestrel-shared-services'
    group by all
),
pool as (
    select month,
           sum(effective_eur) filter (where team is null)                                    as untagged_eur,
           sum(effective_eur) filter (where team is not null and SubAccountName = 'kestrel-shared-services') as shared_eur,
           sum(effective_eur)                                                                as total_eur
    from cost_eur group by all
)
select
    d.month, d.team,
    round(d.direct_eur, 2)                                                                       as direct_eur,
    round((p.untagged_eur + p.shared_eur) * d.direct_eur / sum(d.direct_eur) over (partition by d.month), 2) as allocated_shared_eur,
    round(d.direct_eur + (p.untagged_eur + p.shared_eur) * d.direct_eur / sum(d.direct_eur) over (partition by d.month), 2) as total_eur,
    round(100 * p.untagged_eur / p.total_eur, 1)                                                 as untagged_pct_of_month
from direct d join pool p using (month)
order by d.month, total_eur desc;
