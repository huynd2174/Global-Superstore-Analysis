"""RFM scoring, rule-based segments and K-Means clustering of customers."""

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

SEED = 42
SEGMENT_ORDER = ["Champions", "Loyal", "Promising High-Value", "Need Attention", "At Risk", "Hibernating"]


def rfm_table(df: pd.DataFrame, snapshot: pd.Timestamp | None = None) -> pd.DataFrame:
    """Recency (days since last order), Frequency (orders), Monetary (revenue) per customer."""
    snapshot = snapshot or df["Order Date"].max() + pd.Timedelta(days=1)
    rfm = df.groupby("Customer Key").agg(
        last_order=("Order Date", "max"),
        frequency=("Order ID", "nunique"),
        monetary=("Sales", "sum"),
        profit=("Profit", "sum"),
        market=("Market", "first"),
        segment=("Segment", "first"),
    )
    rfm["recency"] = (snapshot - rfm["last_order"]).dt.days
    return rfm.drop(columns="last_order")


def score_frequency(frequency: pd.Series) -> pd.Series:
    """Fixed bins: most customers order once, so quantiles would be meaningless ties."""
    return pd.cut(frequency, [0, 1, 2, 3, 5, np.inf], labels=[1, 2, 3, 4, 5]).astype(int)


def quintile_score(values: pd.Series, higher_is_better: bool = True) -> pd.Series:
    ranks = values.rank(method="first", ascending=higher_is_better)
    return pd.qcut(ranks, 5, labels=[1, 2, 3, 4, 5]).astype(int)


def add_rfm_scores(rfm: pd.DataFrame) -> pd.DataFrame:
    out = rfm.copy()
    out["R"] = quintile_score(out["recency"], higher_is_better=False)
    out["F"] = score_frequency(out["frequency"])
    out["M"] = quintile_score(out["monetary"])
    out["RFM Score"] = out["R"].astype(str) + out["F"].astype(str) + out["M"].astype(str)
    out["RFM Segment"] = out.apply(rfm_segment, axis=1)
    return out


def rfm_segment(row) -> str:
    r, f, m = row["R"], row["F"], row["M"]
    if r >= 4 and f >= 3 and m >= 4:
        return "Champions"
    if r >= 3 and f >= 3 and m >= 3:
        return "Loyal"
    if r >= 4 and m >= 4:
        return "Promising High-Value"
    if r <= 2 and (f >= 3 or m >= 4):
        return "At Risk"
    if r <= 2:
        return "Hibernating"
    return "Need Attention"


def clustering_features(rfm: pd.DataFrame) -> np.ndarray:
    """Log-transform the skewed F and M, then standardise all three."""
    x = np.column_stack([rfm["recency"], np.log1p(rfm["frequency"]), np.log1p(rfm["monetary"])])
    return StandardScaler().fit_transform(x)


def evaluate_k(x: np.ndarray, k_values=range(2, 9), sample_size: int = 5000) -> pd.DataFrame:
    """Inertia (elbow) and silhouette for each k. Silhouette uses a fixed random sample."""
    rng = np.random.default_rng(SEED)
    idx = rng.choice(len(x), size=min(sample_size, len(x)), replace=False)
    rows = []
    for k in k_values:
        km = KMeans(n_clusters=k, n_init=10, random_state=SEED).fit(x)
        rows.append({"k": k, "inertia": km.inertia_,
                     "silhouette": silhouette_score(x[idx], km.labels_[idx])})
    return pd.DataFrame(rows)


def fit_kmeans(x: np.ndarray, k: int) -> np.ndarray:
    return KMeans(n_clusters=k, n_init=10, random_state=SEED).fit_predict(x)


def pca_2d(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    pca = PCA(n_components=2, random_state=SEED)
    return pca.fit_transform(x), pca.explained_variance_ratio_


def describe_clusters(rfm: pd.DataFrame, labels: np.ndarray) -> pd.DataFrame:
    """Median R/F/M per cluster with a plain-language persona built from relative levels."""
    d = rfm.assign(cluster=labels)
    prof = d.groupby("cluster").agg(
        customers=("recency", "size"),
        median_recency=("recency", "median"),
        mean_frequency=("frequency", "mean"),
        median_monetary=("monetary", "median"),
        total_revenue=("monetary", "sum"),
        total_profit=("profit", "sum"),
    )
    prof["revenue_share"] = prof["total_revenue"] / prof["total_revenue"].sum()
    prof["profit_share"] = prof["total_profit"] / prof["total_profit"].sum()
    prof["persona"] = [persona(r, rfm) for _, r in prof.iterrows()]
    return prof.sort_values("total_revenue", ascending=False)


def persona(row, rfm: pd.DataFrame) -> str:
    """Plain-language label from the cluster's position against all customers."""
    activity = "Active" if row["median_recency"] <= rfm["recency"].median() else "Lapsed"
    habit = "repeat buyers" if row["mean_frequency"] >= 2 else "one-off buyers"
    low, high = rfm["monetary"].quantile([1 / 3, 2 / 3])
    spend = "high-spend" if row["median_monetary"] >= high else ("low-spend" if row["median_monetary"] < low else "mid-spend")
    return f"{activity} {spend} {habit}"


def choose_k(evaluation: pd.DataFrame, k_min: int = 3, k_max: int = 6) -> int:
    """Highest silhouette within a range that is still actionable for marketing
    (k=2 only splits active from lapsed customers)."""
    window = evaluation[(evaluation["k"] >= k_min) & (evaluation["k"] <= k_max)]
    return int(window.loc[window["silhouette"].idxmax(), "k"])


def compare_segmentations(rule_based: pd.Series, clusters: np.ndarray) -> tuple[pd.DataFrame, float]:
    table = pd.crosstab(rule_based, clusters, rownames=["RFM Segment"], colnames=["Cluster"])
    table = table.reindex([s for s in SEGMENT_ORDER if s in table.index])
    return table, float(adjusted_rand_score(rule_based, clusters))
