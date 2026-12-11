with source as (
    select * from {{ source('raw', 'mandi_prices') }}
),

cleaned as (
    select
        trim(state) as state_name,
        trim(district) as district_name,
        trim(market) as market_name,
        trim(commodity) as commodity_name,
        coalesce(nullif(trim(variety), ''), 'Standard') as variety_name,
        coalesce(nullif(trim(grade), ''), 'FAQ') as grade_name,
        coalesce(
            try_strptime(trim(arrival_date), '%d/%m/%Y')::date,
            try_strptime(trim(arrival_date), '%Y-%m-%d')::date
        ) as arrival_date,
        try_cast(min_price as double) as min_price,
        try_cast(max_price as double) as max_price,
        try_cast(modal_price as double) as modal_price,
        row_number() over (
            partition by
                trim(state),
                trim(district),
                trim(market),
                trim(commodity),
                coalesce(nullif(trim(variety), ''), 'Standard'),
                coalesce(nullif(trim(grade), ''), 'FAQ'),
                trim(arrival_date)
            order by try_cast(modal_price as double) desc nulls last
        ) as rn
    from source
)

select
    md5(
        concat_ws(
            '|',
            state_name,
            district_name,
            market_name,
            commodity_name,
            variety_name,
            grade_name,
            cast(arrival_date as varchar)
        )
    ) as price_record_id,
    state_name,
    district_name,
    market_name,
    commodity_name,
    variety_name,
    grade_name,
    arrival_date,
    min_price,
    max_price,
    modal_price
from cleaned
where rn = 1
  and arrival_date is not null
  and modal_price is not null
  and modal_price > 0
