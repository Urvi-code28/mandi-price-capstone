-- Custom singular test: fails if any row has non-positive prices or min_price > max_price
select
    price_record_id,
    commodity_name,
    market_name,
    min_price,
    max_price,
    modal_price
from {{ ref('stg_mandi_prices') }}
where modal_price <= 0
   or min_price < 0
   or max_price <= 0
   or min_price > max_price
