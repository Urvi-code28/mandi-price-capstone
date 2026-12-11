with daily as (
    select
        price_record_id,
        state_name,
        district_name,
        market_name,
        commodity_name,
        variety_name,
        grade_name,
        arrival_date,
        date_trunc('week', arrival_date)::date as price_week,
        min_price,
        max_price,
        modal_price,
        round(max_price - min_price, 2) as intraday_spread
    from {{ ref('stg_mandi_prices') }}
),

weekly_agg as (
    select
        state_name,
        district_name,
        market_name,
        commodity_name,
        price_week,
        count(*) as market_days_reported,
        round(avg(modal_price), 2) as avg_weekly_modal_price,
        round(min(min_price), 2) as weekly_min_price,
        round(max(max_price), 2) as weekly_max_price
    from daily
    group by 1, 2, 3, 4, 5
),

with_lag as (
    select
        *,
        lag(avg_weekly_modal_price) over (
            partition by state_name, district_name, market_name, commodity_name
            order by price_week
        ) as prev_week_modal_price
    from weekly_agg
)

select
    md5(concat_ws('|', state_name, district_name, market_name, commodity_name, cast(price_week as varchar))) as weekly_price_id,
    state_name,
    district_name,
    market_name,
    commodity_name,
    price_week,
    market_days_reported,
    avg_weekly_modal_price,
    prev_week_modal_price,
    round(avg_weekly_modal_price - prev_week_modal_price, 2) as weekly_price_change_inr,
    case
        when prev_week_modal_price is not null and prev_week_modal_price > 0
            then round(((avg_weekly_modal_price - prev_week_modal_price) / prev_week_modal_price) * 100.0, 2)
        else null
    end as weekly_pct_change,
    weekly_min_price,
    weekly_max_price
from with_lag
