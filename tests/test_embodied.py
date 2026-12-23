"""隐含碳（产品碳足迹）核算测试：口径纪律 + 手算可复核。"""

from paper_recycle_agent.carbon import embodied


def test_default_incomplete_no_guess():
    """默认演示输入因子全空，必须返回待配置，不臆造结果。"""
    r = embodied.EmbodiedAccounting(embodied.demo_input()).calculate()
    assert r["incomplete"] is True
    assert r["total_tco2e"] is None
    assert r["unit_footprint_kg_per_ton"] is None
    assert "待配置" in r["note"]


def test_demo_factors_complete():
    """显式启用演示因子后，结果完整且可手算。"""
    r = embodied.EmbodiedAccounting(
        embodied.demo_input(use_demo_factors=True)
    ).calculate()
    assert r["incomplete"] is False
    assert r["total_tco2e"] is not None
    assert r["boundary"] == "从摇篮到大门（cradle-to-gate）"
    assert "T/GDLC 007—2024" in r["standard"]


def test_material_formula_hand_check():
    """原材料生产按 Σ(M×EF) 手算核对。"""
    data = embodied.EmbodiedInput(
        materials=[embodied.MaterialInput("recovered_paper", "回收纸", 1000.0, ef=0.15)],
        production_emission=0.0,
        output_ton=1000.0,
    )
    r = embodied.EmbodiedAccounting(data).calculate()
    assert abs(r["total_tco2e"] - 150.0) < 1e-9
    assert abs(r["unit_footprint_kg_per_ton"] - 150.0) < 1e-9


def test_transport_formula_hand_check():
    """原材料运输按 Σ(M×距离×EF) 手算核对。"""
    data = embodied.EmbodiedInput(
        transports=[embodied.TransportInput("road", "公路", 100.0, 200.0, ef=0.00006)],
        production_emission=0.0,
        output_ton=1.0,
    )
    r = embodied.EmbodiedAccounting(data).calculate()
    expected = 100.0 * 200.0 * 0.00006  # 1.2 tCO2e
    assert abs(r["total_tco2e"] - expected) < 1e-9
    assert abs(r["unit_footprint_kg_per_ton"] - 1200.0) < 1e-9


def test_production_stage_pass_through():
    """产品生产阶段排放直接透传（来自国标范围1+2）。"""
    data = embodied.EmbodiedInput(production_emission=500.0, output_ton=100.0)
    r = embodied.EmbodiedAccounting(data).calculate()
    assert abs(r["total_tco2e"] - 500.0) < 1e-9
    assert abs(r["unit_footprint_kg_per_ton"] - 5000.0) < 1e-9


def test_partial_missing_factor_incomplete():
    """只要有一项因子缺失，整体就待配置。"""
    data = embodied.EmbodiedInput(
        materials=[
            embodied.MaterialInput("recovered_paper", "回收纸", 1000.0, ef=0.15),
            embodied.MaterialInput("chemicals", "化学品", 10.0, ef=None),
        ],
        production_emission=100.0,
        output_ton=100.0,
    )
    r = embodied.EmbodiedAccounting(data).calculate()
    assert r["incomplete"] is True
    assert r["total_tco2e"] is None


def test_line_items_have_formula_and_source():
    """每条明细都带公式与出处，可审计。"""
    r = embodied.EmbodiedAccounting(
        embodied.demo_input(use_demo_factors=True)
    ).calculate()
    assert len(r["items"]) == 6  # 3 材料 + 2 运输 + 1 生产
    for it in r["items"]:
        assert it["formula"]
        assert it["source"]


def test_feedstock_comparison_requires_explicit_demo():
    """废纸替代对比默认不推算，显式启用才给演示值且单列范围三。"""
    off = embodied.feedstock_comparison()
    assert off["ok"] is False
    assert "待配置" in off["status"]
    on = embodied.feedstock_comparison(ton_paper=2.0, use_demo_factors=True)
    assert on["ok"] is True
    assert abs(on["avoided_tco2e"] - 1.5) < 1e-9
    assert "范围三单列" in on["boundary"]
    assert "演示" in on["source"]


def test_public_serialization():
    """public() 结构可 JSON 序列化。"""
    import json
    data = embodied.demo_input(use_demo_factors=True)
    r = embodied.EmbodiedAccounting(data).calculate()
    assert json.dumps(data.public(), ensure_ascii=False)
    assert json.dumps(r, ensure_ascii=False)
