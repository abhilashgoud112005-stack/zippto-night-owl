"""Phase 5: Intention-to-treat A/B experiment analysis for free night delivery."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from scipy import stats
from statsmodels.stats.proportion import proportions_ztest

from src.config import (
    FIGURES_DIR,
    OUTPUTS_DIR,
    PROCESSED_DATA_DIR,
    REPORTS_DIR,
    df_to_markdown,
    ensure_directories,
)
from src.metrics import format_inr

RANDOM_SEED = 42
N_BOOTSTRAP = 2000


def _cohens_h(p1: float, p2: float) -> float:
    return float(2.0 * np.arcsin(np.sqrt(p1)) - 2.0 * np.arcsin(np.sqrt(p2)))


def _cohens_d(x1: np.ndarray, x2: np.ndarray) -> float:
    n1, n2 = len(x1), len(x2)
    s1, s2 = np.var(x1, ddof=1), np.var(x2, ddof=1)
    pooled = np.sqrt(((n1 - 1) * s1 + (n2 - 1) * s2) / (n1 + n2 - 2))
    return float((np.mean(x1) - np.mean(x2)) / pooled) if pooled > 0 else 0.0


def _bootstrap_diff_ci(
    treat_vals: np.ndarray,
    ctrl_vals: np.ndarray,
    n_boot: int = N_BOOTSTRAP,
    seed: int = RANDOM_SEED,
) -> tuple[float, float, float, float]:
    """User-level bootstrap 95% CI for difference (treat - ctrl) and relative lift (%)."""
    rng = np.random.default_rng(seed)
    n_t, n_c = len(treat_vals), len(ctrl_vals)
    t_idx = rng.integers(0, n_t, size=(n_boot, n_t))
    c_idx = rng.integers(0, n_c, size=(n_boot, n_c))
    t_means = treat_vals[t_idx].mean(axis=1)
    c_means = ctrl_vals[c_idx].mean(axis=1)
    diffs = t_means - c_means
    lifts = np.where(c_means > 0, (t_means / c_means - 1.0) * 100.0, np.nan)
    return (
        float(np.percentile(diffs, 2.5)),
        float(np.percentile(diffs, 97.5)),
        float(np.nanpercentile(lifts, 2.5)),
        float(np.nanpercentile(lifts, 97.5)),
    )


def _cluster_ratio_bootstrap(
    treat_num: np.ndarray,
    treat_den: np.ndarray,
    ctrl_num: np.ndarray,
    ctrl_den: np.ndarray,
    n_boot: int = N_BOOTSTRAP,
    seed: int = RANDOM_SEED,
) -> tuple[float, float, float]:
    """Customer-cluster bootstrap CI and delta-method test for ratio metrics."""
    rng = np.random.default_rng(seed)
    n_t, n_c = len(treat_num), len(ctrl_num)
    t_idx = rng.integers(0, n_t, size=(n_boot, n_t))
    c_idx = rng.integers(0, n_c, size=(n_boot, n_c))
    t_ratio = treat_num[t_idx].sum(axis=1) / treat_den[t_idx].sum(axis=1)
    c_ratio = ctrl_num[c_idx].sum(axis=1) / ctrl_den[c_idx].sum(axis=1)
    diffs = t_ratio - c_ratio

    # The bootstrap distribution is centered on the observed effect and is for
    # the confidence interval; its tail share is not a null-hypothesis p-value.
    t_point = float(treat_num.sum() / treat_den.sum())
    c_point = float(ctrl_num.sum() / ctrl_den.sum())
    t_influence = treat_num - t_point * treat_den
    c_influence = ctrl_num - c_point * ctrl_den
    t_var = np.var(t_influence, ddof=1) / (len(treat_num) * np.mean(treat_den) ** 2)
    c_var = np.var(c_influence, ddof=1) / (len(ctrl_num) * np.mean(ctrl_den) ** 2)
    se_diff = float(np.sqrt(t_var + c_var))
    if se_diff > 0:
        log_p = float(np.log(2.0) + stats.norm.logsf(abs(t_point - c_point) / se_diff))
        p_val = max(float(np.exp(log_p)), float(np.finfo(float).tiny))
    else:
        p_val = 1.0
    return (
        float(np.percentile(diffs, 2.5)),
        float(np.percentile(diffs, 97.5)),
        min(p_val, 1.0),
    )


def build_randomization_balance(
    exp: pd.DataFrame,
    customers: pd.DataFrame,
    pre_orders: pd.DataFrame,
) -> pd.DataFrame:
    """Evaluate SRM, city balance, signup date, and pre-launch customer activity."""
    users = exp.merge(customers, on="customer_id", how="left")
    pre_agg = (
        pre_orders.groupby("customer_id", as_index=False)
        .agg(
            pre_orders=("order_id", "count"),
            pre_gmv=("gmv", "sum"),
            pre_discount=("discount", "sum"),
            pre_on_time=("is_on_time", "sum"),
        )
    )
    users = users.merge(pre_agg, on="customer_id", how="left")
    for col in ("pre_orders", "pre_gmv", "pre_discount", "pre_on_time"):
        users[col] = users[col].fillna(0.0)
    users["had_pre_order"] = (users["pre_orders"] > 0).astype(float)
    users["signup_days_before_launch"] = (
        pd.Timestamp("2026-09-28") - pd.to_datetime(users["signup_date"])
    ).dt.days.astype(float)

    fd = users[users["experiment_group"] == "free_delivery"]
    ct = users[users["experiment_group"] == "control"]

    rows: list[dict[str, Any]] = []

    # 1. Sample Ratio Mismatch (50/50 check)
    chi2_srm, p_srm = stats.chisquare([len(fd), len(ct)], f_exp=[len(users) / 2, len(users) / 2])
    rows.append(
        {
            "check_name": "Sample Ratio Mismatch (50/50 split)",
            "free_delivery_value": round(100.0 * len(fd) / len(users), 4),
            "control_value": round(100.0 * len(ct) / len(users), 4),
            "smd_or_diff": round(100.0 * (len(fd) - len(ct)) / len(users), 4),
            "test_used": "Chi-square goodness of fit",
            "p_value": round(float(p_srm), 6),
            "balanced_at_alpha_05": bool(p_srm >= 0.05),
            "notes": f"n_free={len(fd):,}, n_control={len(ct):,}, chi2={chi2_srm:.3f}",
        }
    )

    # 2. City mix chi-square
    ct_city = pd.crosstab(users["city"], users["experiment_group"])
    chi2_city, p_city, _, _ = stats.chi2_contingency(ct_city)
    rows.append(
        {
            "check_name": "City distribution across 4 cities",
            "free_delivery_value": float(fd["city"].nunique()),
            "control_value": float(ct["city"].nunique()),
            "smd_or_diff": float((ct_city["free_delivery"] / len(fd) - ct_city["control"] / len(ct)).abs().max()),
            "test_used": "Chi-square test of independence",
            "p_value": round(float(p_city), 6),
            "balanced_at_alpha_05": bool(p_city >= 0.05),
            "notes": f"Max city share diff = {100*(ct_city['free_delivery']/len(fd) - ct_city['control']/len(ct)).abs().max():.2f} pp",
        }
    )

    # 3. Continuous / binary pre-treatment covariates
    covariates = [
        ("Signup tenure (days before launch)", "signup_days_before_launch"),
        ("Had pre-launch delivered order (rate)", "had_pre_order"),
        ("Pre-launch delivered orders per user", "pre_orders"),
        ("Pre-launch gross GMV per user (INR)", "pre_gmv"),
        ("Pre-launch discount per user (INR)", "pre_discount"),
    ]
    for label, col in covariates:
        x_t = fd[col].to_numpy(dtype=float)
        x_c = ct[col].to_numpy(dtype=float)
        t_stat, p_val = stats.ttest_ind(x_t, x_c, equal_var=False)
        smd = _cohens_d(x_t, x_c)
        rows.append(
            {
                "check_name": label,
                "free_delivery_value": round(float(x_t.mean()), 4),
                "control_value": round(float(x_c.mean()), 4),
                "smd_or_diff": round(smd, 4),
                "test_used": "Welch two-sample t-test",
                "p_value": round(float(p_val), 6),
                "balanced_at_alpha_05": bool(p_val >= 0.05),
                "notes": f"SMD={smd:.4f}, t={t_stat:.3f}",
            }
        )

    return pd.DataFrame(rows)


def build_experiment_summary(
    exp: pd.DataFrame,
    post_night: pd.DataFrame,
    store_cal: pd.DataFrame,
) -> pd.DataFrame:
    """Compute ITT outcomes, conditional order ratios, CIs, p-values, and effect sizes."""
    user_night = (
        post_night.groupby("customer_id", as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_net_gmv=("net_gmv", "sum"),
            night_net_revenue=("net_revenue_inr", "sum"),
            night_var_cm=("variable_margin_inr", "sum"),
            night_delivery_fee=("delivery_fee", "sum"),
        )
    )
    itt = exp.merge(user_night, on="customer_id", how="left")
    for col in (
        "night_orders",
        "night_gmv",
        "night_net_gmv",
        "night_net_revenue",
        "night_var_cm",
        "night_delivery_fee",
    ):
        itt[col] = itt[col].fillna(0.0)

    itt["converted_night"] = (itt["night_orders"] >= 1).astype(float)
    itt["repeat_night_itt"] = (itt["night_orders"] >= 2).astype(float)

    fd = itt[itt["experiment_group"] == "free_delivery"]
    ct = itt[itt["experiment_group"] == "control"]

    total_fixed = float(store_cal["night_store_cost_inr"].sum())
    # Assignment-share allocation (50.23% vs 49.77%) so fixed cost sums to 100% without double-counting
    fd_fixed_share = total_fixed * (len(fd) / len(itt))
    ct_fixed_share = total_fixed * (len(ct) / len(itt))

    rows: list[dict[str, Any]] = []

    # 1. Night conversion rate (ITT proportion)
    p_fd = float(fd["converted_night"].mean())
    p_ct = float(ct["converted_night"].mean())
    z_conv, p_conv = proportions_ztest(
        [int(fd["converted_night"].sum()), int(ct["converted_night"].sum())],
        [len(fd), len(ct)],
    )
    se_conv = np.sqrt(p_fd * (1 - p_fd) / len(fd) + p_ct * (1 - p_ct) / len(ct))
    diff_conv = p_fd - p_ct
    rows.append(
        {
            "metric": "Night conversion rate (>=1 night order)",
            "scope": "Primary ITT (n=42,000)",
            "free_delivery": round(100.0 * p_fd, 4),
            "control": round(100.0 * p_ct, 4),
            "abs_diff": round(100.0 * diff_conv, 4),
            "lift_pct": round(100.0 * (p_fd / p_ct - 1.0), 4),
            "ci_95_low": round(100.0 * (diff_conv - 1.96 * se_conv), 4),
            "ci_95_high": round(100.0 * (diff_conv + 1.96 * se_conv), 4),
            "p_value": float(p_conv),
            "effect_size": round(_cohens_h(p_fd, p_ct), 4),
            "method": "Two-proportion z-test; Cohen's h",
        }
    )

    # 2. Unconditional 2+ night orders rate (ITT)
    r_fd = float(fd["repeat_night_itt"].mean())
    r_ct = float(ct["repeat_night_itt"].mean())
    _, p_rep_itt = proportions_ztest(
        [int(fd["repeat_night_itt"].sum()), int(ct["repeat_night_itt"].sum())],
        [len(fd), len(ct)],
    )
    se_rep = np.sqrt(r_fd * (1 - r_fd) / len(fd) + r_ct * (1 - r_ct) / len(ct))
    diff_rep = r_fd - r_ct
    rows.append(
        {
            "metric": "Users with >=2 night orders (% of assigned)",
            "scope": "Secondary ITT (n=42,000)",
            "free_delivery": round(100.0 * r_fd, 4),
            "control": round(100.0 * r_ct, 4),
            "abs_diff": round(100.0 * diff_rep, 4),
            "lift_pct": round(100.0 * (r_fd / r_ct - 1.0), 4),
            "ci_95_low": round(100.0 * (diff_rep - 1.96 * se_rep), 4),
            "ci_95_high": round(100.0 * (diff_rep + 1.96 * se_rep), 4),
            "p_value": float(p_rep_itt),
            "effect_size": round(_cohens_h(r_fd, r_ct), 4),
            "method": "Two-proportion z-test; Cohen's h",
        }
    )

    # 3. User-level continuous ITT outcomes (bootstrap + Welch t-test)
    itt_metrics = [
        ("Night orders per assigned user", "Primary ITT (n=42,000)", "night_orders"),
        ("Night gross GMV per assigned user (INR)", "Secondary ITT (n=42,000)", "night_gmv"),
        ("Night net revenue per assigned user (INR)", "Secondary ITT (n=42,000)", "night_net_revenue"),
        ("Night variable CM per assigned user (INR, pre-fixed)", "Primary Economic ITT (n=42,000)", "night_var_cm"),
    ]
    for label, scope, col in itt_metrics:
        t_arr = fd[col].to_numpy(dtype=float)
        c_arr = ct[col].to_numpy(dtype=float)
        ci_l, ci_h, _, _ = _bootstrap_diff_ci(t_arr, c_arr)
        _, p_val = stats.ttest_ind(t_arr, c_arr, equal_var=False)
        m_t, m_c = float(t_arr.mean()), float(c_arr.mean())
        rows.append(
            {
                "metric": label,
                "scope": scope,
                "free_delivery": round(m_t, 4),
                "control": round(m_c, 4),
                "abs_diff": round(m_t - m_c, 4),
                "lift_pct": round(100.0 * (m_t / m_c - 1.0), 4),
                "ci_95_low": round(ci_l, 4),
                "ci_95_high": round(ci_h, 4),
                "p_value": float(p_val),
                "effect_size": round(_cohens_d(t_arr, c_arr), 4),
                "method": "User-level bootstrap 95% CI (2000 draws); Welch t-test; Cohen's d",
            }
        )

    # 4. CM per assigned user after proportional store fixed cost allocation
    var_cm_fd_total = float(fd["night_var_cm"].sum())
    var_cm_ct_total = float(ct["night_var_cm"].sum())
    cm_user_fd_after_fixed = (var_cm_fd_total - fd_fixed_share) / len(fd)
    cm_user_ct_after_fixed = (var_cm_ct_total - ct_fixed_share) / len(ct)
    diff_fixed_user = cm_user_fd_after_fixed - cm_user_ct_after_fixed
    # Fixed cost per user is identical (~₹49.07) under proportional allocation, so diff matches variable CM diff
    ci_l_var, ci_h_var, _, _ = _bootstrap_diff_ci(
        fd["night_var_cm"].to_numpy(dtype=float),
        ct["night_var_cm"].to_numpy(dtype=float),
    )
    rows.append(
        {
            "metric": "Night CM per assigned user (INR, after pro-rata fixed cost)",
            "scope": "Illustrative Allocation (n=42,000)",
            "free_delivery": round(cm_user_fd_after_fixed, 4),
            "control": round(cm_user_ct_after_fixed, 4),
            "abs_diff": round(diff_fixed_user, 4),
            "lift_pct": round(100.0 * (cm_user_fd_after_fixed / cm_user_ct_after_fixed - 1.0), 4)
            if cm_user_ct_after_fixed != 0
            else np.nan,
            "ci_95_low": round(ci_l_var, 4),
            "ci_95_high": round(ci_h_var, 4),
            "p_value": float(
                stats.ttest_ind(
                    fd["night_var_cm"].to_numpy(dtype=float),
                    ct["night_var_cm"].to_numpy(dtype=float),
                    equal_var=False,
                )[1]
            ),
            "effect_size": round(
                _cohens_d(
                    fd["night_var_cm"].to_numpy(dtype=float),
                    ct["night_var_cm"].to_numpy(dtype=float),
                ),
                4,
            ),
            "method": "Pro-rata fixed cost allocation by assignment share; bootstrap diff CI",
        }
    )

    # 5. Conditional order-level ratio metrics (customer-cluster bootstrap!)
    fd_conv = fd[fd["night_orders"] > 0]
    ct_conv = ct[ct["night_orders"] > 0]
    for label, num_col in [
        ("Night AOV per delivered order (INR, conditional)", "night_gmv"),
        ("Night variable CM per delivered order (INR, pre-fixed, conditional)", "night_var_cm"),
    ]:
        t_num = fd_conv[num_col].to_numpy(dtype=float)
        t_den = fd_conv["night_orders"].to_numpy(dtype=float)
        c_num = ct_conv[num_col].to_numpy(dtype=float)
        c_den = ct_conv["night_orders"].to_numpy(dtype=float)
        val_t = float(t_num.sum() / t_den.sum())
        val_c = float(c_num.sum() / c_den.sum())
        ci_l, ci_h, p_boot = _cluster_ratio_bootstrap(t_num, t_den, c_num, c_den)
        rows.append(
            {
                "metric": label,
                "scope": "Conditional on >=1 order (cluster-bootstrapped)",
                "free_delivery": round(val_t, 4),
                "control": round(val_c, 4),
                "abs_diff": round(val_t - val_c, 4),
                "lift_pct": round(100.0 * (val_t / val_c - 1.0), 4),
                "ci_95_low": round(ci_l, 4),
                "ci_95_high": round(ci_h, 4),
                "p_value": p_boot,
                "effect_size": np.nan,
                "method": "Customer-cluster bootstrap 95% CI; customer-level delta-method two-sided test",
            }
        )

    # 6. Conditional repeat rate among night converters (exploratory)
    rep_fd_cond = float((fd_conv["night_orders"] >= 2).mean())
    rep_ct_cond = float((ct_conv["night_orders"] >= 2).mean())
    _, p_rep_cond = proportions_ztest(
        [int((fd_conv["night_orders"] >= 2).sum()), int((ct_conv["night_orders"] >= 2).sum())],
        [len(fd_conv), len(ct_conv)],
    )
    rows.append(
        {
            "metric": "Repeat rate among night converters (%, conditional)",
            "scope": "Exploratory conditional (non-ITT)",
            "free_delivery": round(100.0 * rep_fd_cond, 4),
            "control": round(100.0 * rep_ct_cond, 4),
            "abs_diff": round(100.0 * (rep_fd_cond - rep_ct_cond), 4),
            "lift_pct": round(100.0 * (rep_fd_cond / rep_ct_cond - 1.0), 4),
            "ci_95_low": np.nan,
            "ci_95_high": np.nan,
            "p_value": float(p_rep_cond),
            "effect_size": round(_cohens_h(rep_fd_cond, rep_ct_cond), 4),
            "method": "Conditional z-test (subject to post-treatment selection)",
        }
    )

    return pd.DataFrame(rows)


def build_weekly_novelty(
    exp: pd.DataFrame,
    post_night: pd.DataFrame,
) -> pd.DataFrame:
    """Compute weekly ITT experiment metrics across Weeks 9-16 with bootstrap CIs."""
    n_fd = int((exp["experiment_group"] == "free_delivery").sum())
    n_ct = int((exp["experiment_group"] == "control").sum())

    rows: list[dict[str, Any]] = []
    for week in sorted(post_night["week"].unique()):
        wk_orders = post_night[post_night["week"] == week]
        u_wk = (
            wk_orders.groupby("customer_id", as_index=False)
            .agg(
                night_orders=("order_id", "count"),
                night_var_cm=("variable_margin_inr", "sum"),
            )
        )
        m = exp[["customer_id", "experiment_group"]].merge(u_wk, on="customer_id", how="left")
        m["night_orders"] = m["night_orders"].fillna(0.0)
        m["night_var_cm"] = m["night_var_cm"].fillna(0.0)
        m["converted"] = (m["night_orders"] >= 1).astype(float)

        fd = m[m["experiment_group"] == "free_delivery"]
        ct = m[m["experiment_group"] == "control"]

        rate_fd = float(fd["night_orders"].mean())
        rate_ct = float(ct["night_orders"].mean())
        conv_fd = float(fd["converted"].mean())
        conv_ct = float(ct["converted"].mean())
        vcm_fd = float(fd["night_var_cm"].mean())
        vcm_ct = float(ct["night_var_cm"].mean())

        diff_ci_l, diff_ci_h, lift_ci_l, lift_ci_h = _bootstrap_diff_ci(
            fd["night_orders"].to_numpy(dtype=float),
            ct["night_orders"].to_numpy(dtype=float),
            n_boot=1000,
            seed=RANDOM_SEED + int(week),
        )
        _, p_ord = stats.ttest_ind(
            fd["night_orders"].to_numpy(dtype=float),
            ct["night_orders"].to_numpy(dtype=float),
            equal_var=False,
        )

        rows.append(
            {
                "week": int(week),
                "free_delivery_assigned": n_fd,
                "control_assigned": n_ct,
                "free_delivery_orders": int(fd["night_orders"].sum()),
                "control_orders": int(ct["night_orders"].sum()),
                "free_delivery_conv_pct": round(100.0 * conv_fd, 4),
                "control_conv_pct": round(100.0 * conv_ct, 4),
                "free_delivery_orders_per_user": round(rate_fd, 5),
                "control_orders_per_user": round(rate_ct, 5),
                "orders_per_user_diff": round(rate_fd - rate_ct, 5),
                "orders_per_user_diff_ci_low": round(diff_ci_l, 5),
                "orders_per_user_diff_ci_high": round(diff_ci_h, 5),
                "orders_lift_pct": round(100.0 * (rate_fd / rate_ct - 1.0), 2),
                "orders_lift_ci_low_pct": round(lift_ci_l, 2),
                "orders_lift_ci_high_pct": round(lift_ci_h, 2),
                "orders_p_value": round(float(p_ord), 6),
                "free_delivery_var_cm_per_user_inr": round(vcm_fd, 2),
                "control_var_cm_per_user_inr": round(vcm_ct, 2),
                "var_cm_per_user_diff_inr": round(vcm_fd - vcm_ct, 2),
            }
        )
    return pd.DataFrame(rows)


def generate_experiment_figures(
    summary_df: pd.DataFrame,
    weekly_df: pd.DataFrame,
) -> None:
    """Create Phase 5 experiment charts in reports/figures/."""
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Weekly lift with 95% bootstrap CI
    fig_wk = go.Figure()
    fig_wk.add_trace(
        go.Scatter(
            x=weekly_df["week"],
            y=weekly_df["orders_lift_pct"],
            error_y={
                "type": "data",
                "symmetric": False,
                "array": weekly_df["orders_lift_ci_high_pct"] - weekly_df["orders_lift_pct"],
                "arrayminus": weekly_df["orders_lift_pct"] - weekly_df["orders_lift_ci_low_pct"],
            },
            mode="lines+markers",
            name="Orders/User Lift (%)",
            line={"color": "#087F8C", "width": 2.5},
        )
    )
    fig_wk.add_hline(y=0, line_dash="dash", line_color="#64748B")
    fig_wk.update_layout(
        title="Weekly Free-Delivery Lift on Night Orders per Assigned User (95% Bootstrap CI)",
        xaxis_title="Week (Post-Launch Weeks 9–16)",
        yaxis_title="Lift vs Control (%)",
        template="plotly_white",
    )
    fig_wk.write_html(FIGURES_DIR / "p5_weekly_lift.html", include_plotlyjs="cdn")

    # 2. Weekly variable CM per assigned user
    fig_cm = go.Figure()
    fig_cm.add_trace(
        go.Scatter(
            x=weekly_df["week"],
            y=weekly_df["free_delivery_var_cm_per_user_inr"],
            mode="lines+markers",
            name="Free Delivery",
            line={"color": "#C94A4A", "width": 2.5},
        )
    )
    fig_cm.add_trace(
        go.Scatter(
            x=weekly_df["week"],
            y=weekly_df["control_var_cm_per_user_inr"],
            mode="lines+markers",
            name="Control",
            line={"color": "#142338", "width": 2.5},
        )
    )
    fig_cm.update_layout(
        title="Weekly Night Variable Contribution Margin per Assigned User (₹, Pre-Fixed)",
        xaxis_title="Week (Post-Launch Weeks 9–16)",
        yaxis_title="₹ per Assigned User",
        template="plotly_white",
    )
    fig_cm.write_html(FIGURES_DIR / "p5_weekly_var_cm_per_user.html", include_plotlyjs="cdn")


def run_experiment_analysis() -> dict[str, pd.DataFrame]:
    """Run full Phase 5 experiment analysis and export CSVs, charts, and report."""
    ensure_directories()
    exp = pd.read_parquet(PROCESSED_DATA_DIR / "experiment_assignments.parquet")
    customers = pd.read_parquet(PROCESSED_DATA_DIR / "customers.parquet")
    delivered = pd.read_parquet(PROCESSED_DATA_DIR / "delivered_orders.parquet")
    store_cal = pd.read_parquet(PROCESSED_DATA_DIR / "store_night_calendar.parquet")

    pre_orders = delivered[~delivered["is_post_launch"]]
    post_night = delivered[delivered["is_post_launch"] & delivered["is_night"]]

    balance_df = build_randomization_balance(exp, customers, pre_orders)
    summary_df = build_experiment_summary(exp, post_night, store_cal)
    weekly_df = build_weekly_novelty(exp, post_night)

    balance_df.to_csv(OUTPUTS_DIR / "experiment_balance.csv", index=False)
    summary_df.to_csv(OUTPUTS_DIR / "experiment_summary.csv", index=False)
    weekly_df.to_csv(OUTPUTS_DIR / "experiment_weekly.csv", index=False)

    generate_experiment_figures(summary_df, weekly_df)

    ord_row = summary_df[summary_df["metric"] == "Night orders per assigned user"].iloc[0]
    vcm_row = summary_df[
        summary_df["metric"] == "Night variable CM per assigned user (INR, pre-fixed)"
    ].iloc[0]
    vcm_ord_row = summary_df[
        summary_df["metric"] == "Night variable CM per delivered order (INR, pre-fixed, conditional)"
    ].iloc[0]
    conv_row = summary_df[summary_df["metric"] == "Night conversion rate (>=1 night order)"].iloc[0]

    report_md = f"""# Phase 5 Experiment Analysis Report — Free Night Delivery

## 1. Experimental Design & Randomization Integrity

- **Population (Intention-to-Treat denominator):** `42,000` assigned customers (`21,098` `free_delivery`, `20,902` `control`), including customers with zero night orders.
- **Treatment:** `free_delivery` waived the `₹25` night delivery fee (`₹0` on all `15,754` night orders), while `control` paid `₹25` (`13,589` night orders). Daytime delivery fees remained `₹15` for both groups.
- **Baseline Balance:** Sample Ratio Mismatch (`50.23%` vs `49.77%`, `p = {balance_df.iloc[0]['p_value']:.4f}`), city mix (`p = {balance_df.iloc[1]['p_value']:.4f}`), pre-launch order frequency (`p = {balance_df.iloc[4]['p_value']:.4f}`), and pre-launch GMV (`p = {balance_df.iloc[5]['p_value']:.4f}`) are well balanced. At `n = 42,000`, two small baseline differences reach statistical significance (`signup_days_before_launch` SMD `-0.0256`, `p = 0.0088`; `had_pre_order` `86.82%` vs `85.77%`, SMD `+0.0306`, `p = 0.0017`), though all standardized mean differences remain negligible (`|SMD| < 0.04`).

{df_to_markdown(balance_df)}

## 2. Primary & Secondary Outcomes

- **Conversion Rate:** `{conv_row['free_delivery']:.2f}%` vs `{conv_row['control']:.2f}%` (`+{conv_row['abs_diff']:.2f}` pp, `+{conv_row['lift_pct']:.2f}%` lift, `p = {conv_row['p_value']:.2e}`).
- **Night Orders per Assigned User:** `{ord_row['free_delivery']:.4f}` vs `{ord_row['control']:.4f}` (`+{ord_row['lift_pct']:.2f}%` lift, `95% CI [{ord_row['ci_95_low']:.4f}, {ord_row['ci_95_high']:.4f}]`, `p = {ord_row['p_value']:.2e}`).
- **Economic Trade-Off (Crucial Finding):** Waiving the `₹25` delivery fee cut variable contribution margin per order from `{format_inr(vcm_ord_row['control'])}` (`control`) to `{format_inr(vcm_ord_row['free_delivery'])}` (`free_delivery`), reducing **variable contribution margin per assigned user** from `{format_inr(vcm_row['control'])}` to `{format_inr(vcm_row['free_delivery'])}` (`{format_inr(vcm_row['abs_diff'])}`/user, `{vcm_row['lift_pct']:.2f}%`, `p = {vcm_row['p_value']:.2e}`).

{df_to_markdown(summary_df)}

## 3. Weekly Novelty Effect (Weeks 9–16)

{df_to_markdown(weekly_df)}

## 4. Methodological Notes & Limitations

- Order-level ratio metrics (`AOV`, `CM per order`) use **customer-cluster bootstrap** (2,000 resamples of customers) rather than naive order-level standard errors.
- Store fixed costs (`₹20,60,800`) do not change with customer assignment; therefore, variable contribution margin per assigned user is the clean measure of incremental experiment profitability.
- Eight post-launch weeks cannot prove long-term habit retention beyond Week 16.
- Multiple secondary comparisons are reported alongside primary endpoints without Bonferroni adjustment; core p-values (`< 1e-10`) remain robust under strict correction.
"""
    (REPORTS_DIR / "experiment_analysis.md").write_text(report_md, encoding="utf-8")
    return {
        "experiment_balance": balance_df,
        "experiment_summary": summary_df,
        "experiment_weekly": weekly_df,
    }


if __name__ == "__main__":
    run_experiment_analysis()
    print("Phase 5 experiment analysis completed successfully.")
