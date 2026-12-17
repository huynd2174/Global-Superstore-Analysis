import numpy as np
import pandas as pd
import pytest

from superstore import segmentation as seg


def test_rfm_table_values():
    df = pd.DataFrame({
        "Customer Key": ["a", "a", "b"], "Order ID": ["o1", "o2", "o3"],
        "Order Date": pd.to_datetime(["2015-01-01", "2015-12-01", "2014-12-31"]),
        "Sales": [100.0, 50.0, 30.0], "Profit": [10.0, 5.0, -3.0], "Market": ["USCA"] * 3, "Segment": ["Consumer"] * 3,
    })
    rfm = seg.rfm_table(df)
    assert rfm.loc["a", "recency"] == 1           # snapshot = last date + 1 day
    assert rfm.loc["b", "recency"] == 336
    assert rfm.loc["a", "frequency"] == 2
    assert rfm.loc["a", "monetary"] == 150


def test_scores_in_range(clean_small):
    rfm = seg.add_rfm_scores(seg.rfm_table(clean_small))
    for col in ("R", "F", "M"):
        assert rfm[col].between(1, 5).all()
    assert set(rfm["RFM Segment"]) <= set(seg.SEGMENT_ORDER)


def test_frequency_bins():
    assert seg.score_frequency(pd.Series([1, 2, 3, 4, 5, 6, 20])).tolist() == [1, 2, 3, 4, 4, 5, 5]


@pytest.mark.parametrize("r,f,m,expected", [(5, 5, 5, "Champions"), (3, 3, 3, "Loyal"), (5, 1, 5, "Promising High-Value"),
                                            (1, 4, 2, "At Risk"), (1, 1, 1, "Hibernating"), (3, 1, 2, "Need Attention")])
def test_segment_rules(r, f, m, expected):
    assert seg.rfm_segment({"R": r, "F": f, "M": m}) == expected


def test_kmeans_is_reproducible_and_choose_k(clean_small):
    rfm = seg.rfm_table(clean_small)
    x = seg.clustering_features(rfm)
    assert np.allclose(x.mean(axis=0), 0, atol=1e-9)
    a, b = seg.fit_kmeans(x, 3), seg.fit_kmeans(x, 3)
    assert (a == b).all()
    ev = pd.DataFrame({"k": [2, 3, 4, 5, 6], "silhouette": [0.9, 0.3, 0.5, 0.4, 0.2]})
    assert seg.choose_k(ev) == 4


def test_compare_segmentations_identical_labels_give_ari_one():
    labels = pd.Series(["Champions", "Hibernating", "Champions", "At Risk"])
    _, ari = seg.compare_segmentations(labels, np.array([0, 1, 0, 2]))
    assert ari == pytest.approx(1.0)
