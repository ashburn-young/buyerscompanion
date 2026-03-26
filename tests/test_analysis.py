"""Tests for the Buyer Companion Agent analysis pipeline."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pandas as pd
import pytest

from analysis.ranker import rank_top_bottom
from analysis.chase import calculate_chase_orders
from analysis.rtv_markdown import recommend_rtv_markdown
from analysis.rollup import build_rollup
from analysis.action_sheets import generate_action_sheets
from config import AnalysisConfig


@pytest.fixture
def sample_data() -> pd.DataFrame:
    """Create a small realistic dataset for testing."""
    rows = []
    subcategories = ["Men's Tops", "Women's Footwear"]

    for i, subcat in enumerate(subcategories):
        for j in range(12):
            idx = i * 12 + j
            rows.append({
                "SKU": f"TEST-{idx:04d}",
                "Item Name": f"Test Item {idx}",
                "Category": "Apparel" if "Tops" in subcat else "Footwear",
                "Subcategory": subcat,
                "Color": "Blue",
                "Cost": 20 + idx,
                "Retail Price": 50 + idx * 2,
                "Avg Sales Price": 45 + idx * 2,
                "LW Units Sold": 5 + (idx % 10),
                "Units Sold": 50 + idx * 20,
                "LW $ Sold": (5 + idx % 10) * (45 + idx * 2),
                "Total $ Sold": (50 + idx * 20) * (45 + idx * 2),
                "Units OH": 30 + idx * 5,
                "Units In Transit": 10 + idx * 2,
                "Total Units": 40 + idx * 7,
                "WOS": 10 + idx * 1.5,  # deliberately pushes some into RTV territory
                "Gross Margin %": 0.45 + (idx % 5) * 0.05,
                "Net Margin %": 0.35 + (idx % 5) * 0.04,
                "Sell-Through Rate %": 0.60 + (idx % 4) * 0.05,
                "Return Rate %": 0.03 + (idx % 3) * 0.01,
            })

    return pd.DataFrame(rows)


class TestRanker:
    def test_produces_top_and_bottom(self, sample_data):
        result = rank_top_bottom(sample_data)
        assert len(result) > 0
        assert set(result["Rank Type"].unique()) == {"Top", "Bottom"}

    def test_respects_top_n_config(self, sample_data):
        cfg = AnalysisConfig(top_n=3, bottom_n=3)
        result = rank_top_bottom(sample_data, cfg)
        for subcat in result["Subcategory"].unique():
            tops = result[(result["Subcategory"] == subcat) & (result["Rank Type"] == "Top")]
            assert len(tops) <= 3

    def test_all_subcategories_present(self, sample_data):
        result = rank_top_bottom(sample_data)
        assert set(result["Subcategory"].unique()) == set(sample_data["Subcategory"].unique())


class TestChase:
    def test_chase_quantities_non_negative(self, sample_data):
        ranked = rank_top_bottom(sample_data)
        ranked["LW Units Sold"] = 10  # add required column
        chase = calculate_chase_orders(ranked)
        assert (chase["4-Week Chase Qty"] >= 0).all()

    def test_priority_values(self, sample_data):
        ranked = rank_top_bottom(sample_data)
        ranked["LW Units Sold"] = 10
        chase = calculate_chase_orders(ranked)
        assert set(chase["Priority"].unique()).issubset({"A", "B", "C"})


class TestRtvMarkdown:
    def test_actions_are_valid(self, sample_data):
        ranked = rank_top_bottom(sample_data)
        ranked["LW Units Sold"] = 5
        rtv_md = recommend_rtv_markdown(ranked, sample_data)
        for action in rtv_md["Action"]:
            assert "RTV" in action or "Markdown" in action


class TestRollup:
    def test_rollup_covers_subcategories(self, sample_data):
        ranked = rank_top_bottom(sample_data)
        ranked["LW Units Sold"] = 10
        chase = calculate_chase_orders(ranked)
        rtv_md = recommend_rtv_markdown(ranked, sample_data)
        rollup = build_rollup(chase, rtv_md)
        assert len(rollup) == sample_data["Subcategory"].nunique()


class TestActionSheets:
    def test_generates_excel_file(self, sample_data, tmp_path):
        ranked = rank_top_bottom(sample_data)
        ranked["LW Units Sold"] = 10
        chase = calculate_chase_orders(ranked)
        rtv_md = recommend_rtv_markdown(ranked, sample_data)
        rollup = build_rollup(chase, rtv_md)

        output = tmp_path / "test_actions.xlsx"
        result = generate_action_sheets(chase, rtv_md, rollup, output)
        assert result.exists()
        assert result.suffix == ".xlsx"
