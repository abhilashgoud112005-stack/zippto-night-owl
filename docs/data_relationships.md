# Data Relationships & Entity Relationship Diagram

## Entity Relationship Diagram

```mermaid
erDiagram
    CUSTOMERS ||--|| EXPERIMENT_ASSIGNMENT : "assigned_to (1:1)"
    CUSTOMERS ||--o{ DELIVERED_ORDERS : "places (1:N)"
    STORES ||--o{ DELIVERED_ORDERS : "fulfills (1:N)"
    STORES ||--o{ STORE_NIGHT_CALENDAR : "operates_nights (1:N)"
    RIDERS ||--o{ DELIVERED_ORDERS : "delivers (1:N)"
    COST_RIDER_BY_HOUR ||--o{ DELIVERED_ORDERS : "costs_by_ist_hour (1:N)"
    DELIVERED_ORDERS ||--o| REFUNDS : "refunded_by (1:0..1 via orig_order_id)"

    CUSTOMERS {
        string customer_id PK
        string city
        date signup_date
    }

    EXPERIMENT_ASSIGNMENT {
        string customer_id PK, FK
        string experiment_group
        date assigned_at
    }

    STORES {
        string store_id PK
        string city
        boolean night_enabled
    }

    RIDERS {
        string rider_id PK
        string city
    }

    COST_RIDER_BY_HOUR {
        int hour PK
        float rider_cost_per_order
    }

    STORE_NIGHT_CALENDAR {
        string store_id PK, FK
        date order_date_ist PK
        string city
        float night_store_cost_inr
    }

    DELIVERED_ORDERS {
        string order_id PK
        string customer_id FK
        string store_id FK
        string rider_id FK
        string city
        timestamp created_at_ist
        int order_hour_ist
        boolean is_night
        boolean is_post_launch
        float gmv
        float discount
        float delivery_fee
        int promised_minutes
        float delivered_minutes
    }

    REFUNDS {
        string refund_order_id PK
        string orig_order_id FK
        timestamp refunded_at_ist
        float refund_gmv_negative
        float refund_amount_inr
    }
```

## Join Cardinality & Multiplication Risks

1. **Raw `orders.csv` duplicate `order_id` risk**: Raw `orders.csv` contains 3,702 duplicate `order_id` entries (`3,461` non-test delivered, `16` test delivered, `101` non-test cancelled, `1` test cancelled, `123` refunds). Joining raw `orders` to itself for refund matching without deduplication first would cause 2x–4x row multiplication.
2. **Refund linkage key**: `REFUNDED` rows store `<order_id>-R` as `order_id`. Stripping `-R` produces `orig_order_id`, which maps `1:1` to `DELIVERED` orders after deduplication.
3. **Store-night zero-order protection**: Joining `DELIVERED_ORDERS` to `STORES` alone loses fixed operating costs (`₹2,300/night`) for any store-night with zero orders in a given slice. `STORE_NIGHT_CALENDAR` preserves the full `16 stores × 56 nights = 896` store-nights ledger independently of order rows.
4. **Test customer isolation**: `C_TEST_QA` appears on all `917` `is_test=True` rows and intentionally does not exist in `customers.csv` or `experiment_assignment.csv`.
