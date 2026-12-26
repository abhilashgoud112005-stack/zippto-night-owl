import hashlib
import pandas as pd
import pytest
from src.reporting import ROOT, read, money


def test_inputs_and_report():
    for line in (ROOT/"docs/raw.sha256").read_text().splitlines():
        digest, name = line.split("  ")
        assert hashlib.sha256((ROOT/"data/raw"/name).read_bytes()).hexdigest() == digest
    report = (ROOT/"reports/final_report.md").read_text("utf8")
    assert money(-123456.78) == "-₹1,23,456.78"
    answers = read("business_answers")
    assert len(answers) == 12
    for row in answers.itertuples():
        assert row.computed_answer in report
        assert (ROOT/row.sql_file).is_file()


def test_independent_reconciliation():
    raw = ROOT/"data/raw"
    orders = pd.read_parquet(ROOT/"data/processed/delivered_orders.parquet")
    assert orders.is_night.equals(orders.order_hour_ist.lt(4))
    assert (orders.is_post_launch == orders.created_at_ist.astype(str).str[:10].ge("2026-09-28")).all()
    refunds = pd.read_csv(raw/"orders.csv",usecols=["order_id","status","gmv"]).query("status=='REFUNDED'").drop_duplicates("order_id")
    amounts = refunds.set_index(refunds.order_id.str.removesuffix("-R")).gmv
    assert orders.order_id.is_unique and amounts.index.isin(orders.order_id).all()
    assert (orders.order_id.map(amounts).fillna(0)+orders.refund_amount_inr).abs().max()<0.001
    post = orders.query("is_post_launch")
    night = post.query("is_night")
    fixed = pd.read_csv(raw/"stores.csv").night_enabled.sum()*56*2300
    rates = pd.read_csv(raw/"cost_rider_by_hour.csv").set_index("hour").rider_cost_per_order
    cm = (.22*(post.gmv-post.discount)+post.delivery_fee-7-post.order_hour_ist.map(rates))
    total = read("unit_economics")
    for frame, charge, index in [(post,fixed,0),(post.query("not is_night"),0,1),(night,fixed,2)]:
        result = cm.loc[frame.index].sum()-charge
        assert result == pytest.approx(total.iloc[index].contribution_margin_inr,abs=.01)
        if index:
            assert money(result/len(frame)) in read("business_answers").iloc[5].computed_answer
    cities = read("city_performance")
    assert cities[cities.is_night.notna()].contribution_margin_inr.sum()==pytest.approx(cm.sum()-fixed,abs=.01)
    assigned = pd.read_csv(raw/"experiment_assignment.csv")
    assert assigned.customer_id.is_unique
    rates = assigned.assign(n=assigned.customer_id.map(night.customer_id.value_counts()).fillna(0)).groupby("experiment_group").n.mean()
    metric = read("experiment_summary").iloc[2]
    assert 100*(rates.free_delivery/rates.control-1)==pytest.approx(metric.lift_pct,abs=.0001)


def test_midnight_launch_and_four_am():
    from src.cleaning import add_ist_time_features
    timestamps = pd.Series(pd.to_datetime([
        "2026-09-27 18:29:59", "2026-09-27 18:30:00",
        "2026-09-27 22:29:59", "2026-09-27 22:30:00"
    ], utc=True)).dt.tz_convert("Asia/Kolkata")
    result = add_ist_time_features(pd.DataFrame(index=timestamps.index), timestamps)
    assert result.is_night.tolist() == [False, True, True, False]
    assert result.is_post_launch.tolist() == [False, True, True, True]
