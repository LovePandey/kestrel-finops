-- Shared views over the raw FOCUS table. Everything downstream reads these.
create or replace view cost as
select
    *,
    cast(ChargePeriodStart as date)                         as day,
    cast(date_trunc('month', ChargePeriodStart) as date)    as month,
    json_extract_string(Tags, '$.team')                     as team,
    json_extract_string(Tags, '$.env')                      as env
from focus;

create or replace view cost_eur as
select c.*, c.EffectiveCost * fx.eur_per_usd as effective_eur, c.BilledCost * fx.eur_per_usd as billed_eur
from cost c join fx on c.month = cast(fx.month as date);
