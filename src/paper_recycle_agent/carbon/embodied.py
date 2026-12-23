"""隐含碳（产品碳足迹）核算：从摇篮到大门，LCA 过程法简化演示。

定位
----
「造纸工业隐含碳核算助手」的核心模块。国标企业级核算（accounting.py）
覆盖范围 1+2 的工厂直接排放；本模块在此基础上向**上游与价值链延伸**，
按 ISO 14067 / T/GDLC 007—2023 等标准通用的「从摇篮到大门」系统边界
核算产品隐含碳：

    CFP_从摇篮到大门 = E_原材料获取 + E_原材料运输 + E_产品生产

其中原材料获取阶段包含**回收纸原料收集与预处理**，
因此废纸回收子 Agent 的回收量天然成为本模块的原料输入。

公式口径：遵循 LCA 通识的简化演示式，非标准条款逐条照抄；
标准原文未纳入本仓库，正式核算须以标准原文及适用口径为准，故不标条款号。

口径纪律
--------
1. 排放因子默认 None（待配置），不内置过期或臆造值；只有显式调用
   ``demo_input(use_demo_factors=True)`` 才填入标注来源的演示因子。
2. 任一因子缺失即 incomplete=True，绝不假装算出「完整」碳足迹。
3. 每项明细带 formula 与 source，可手算复核。
4. 废纸替代原生浆的减排量**单列**，不并入国标企业级核算总量。
5. 供应链层面的行业隐含碳另走 EEIOA 方法骨架（见 recycle_agent.py），
   无真实投入产出表与排放系数时不推算。

Python 3.7 兼容：只用标准库与 dataclasses。
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .accounting import LineItem

PROVENANCE_DEMO = "示例（仿真输入，非真实工厂）"
STD_TG_DLC = "T/GDLC 007—2023《造纸及纸制品产品碳足迹评价技术规范》（广东省低碳发展促进会团标，2024-01-12 实施）"

# 演示用排放因子，显式标注为演示值，仅用于打通计算链，不作正式核算依据
DEMO_MATERIAL_EF = {
    "recovered_paper": (0.15, "tCO2e/t 回收纸（演示值，收集与预处理量级）"),
    "virgin_pulp": (0.90, "tCO2e/t 原生木浆（演示值，含上游营造与制浆）"),
    "chemicals": (1.20, "tCO2e/t 化学品（演示值）"),
}
DEMO_TRANSPORT_EF = {
    "road": (0.00006, "tCO2e/(t·km) 公路运输（演示值）"),
    "water": (0.000015, "tCO2e/(t·km) 水路运输（演示值）"),
}
DEMO_FEEDSTOCK_AVOID = (0.75, "tCO2e/t 废纸替代原生浆（演示系数，正式核算须按浆种实测确定）")

FORMULA_MATERIAL = "E_原材料生产 = Σ(M_i × EF_i)"
FORMULA_TRANSPORT = "E_原材料运输 = Σ(M × 距离 × EF_l)"
FORMULA_PRODUCTION = "E_产品生产 = 国标范围1+2排放（由 accounting.py 提供）"
FORMULA_CFP = "CFP_从摇篮到大门 = E_原材料生产 + E_原材料运输 + E_产品生产"


@dataclass
class MaterialInput:
    """一种原材料的消耗量与生产阶段排放因子。"""

    key: str
    name: str
    mass_ton: float
    ef: Optional[float] = None  # tCO2e/t，None 表示待配置
    ef_source: str = "待配置（请用 LCA 或官方次级数据）"
    provenance: str = PROVENANCE_DEMO

    def public(self) -> Dict[str, object]:
        return {
            "key": self.key, "name": self.name, "mass_ton": self.mass_ton,
            "ef": self.ef, "ef_source": self.ef_source, "provenance": self.provenance,
        }


@dataclass
class TransportInput:
    """一批原材料的运输活动。"""

    key: str
    name: str
    mass_ton: float
    distance_km: float
    ef: Optional[float] = None  # tCO2e/(t·km)
    ef_source: str = "待配置（请用官方运输排放因子）"
    provenance: str = PROVENANCE_DEMO

    def public(self) -> Dict[str, object]:
        return {
            "key": self.key, "name": self.name, "mass_ton": self.mass_ton,
            "distance_km": self.distance_km, "ef": self.ef,
            "ef_source": self.ef_source, "provenance": self.provenance,
        }


@dataclass
class EmbodiedInput:
    """一个产品（或批次）的从摇篮到大门隐含碳核算输入。"""

    product_name: str = "示例再生纸（仿真）"
    materials: List[MaterialInput] = field(default_factory=list)
    transports: List[TransportInput] = field(default_factory=list)
    # 产品生产阶段排放 tCO2e（等于国标范围1+2核算结果，由 accounting.py 传入）
    production_emission: Optional[float] = None
    production_source: str = "待配置（请先用国标核算得到范围1+2排放）"
    # 声明单位对应的产量（吨），用于算单位产品碳足迹 kgCO2e/t
    output_ton: float = 0.0
    provenance: str = PROVENANCE_DEMO

    def public(self) -> Dict[str, object]:
        return {
            "product_name": self.product_name,
            "materials": [m.public() for m in self.materials],
            "transports": [t.public() for t in self.transports],
            "production_emission": self.production_emission,
            "production_source": self.production_source,
            "output_ton": self.output_ton,
            "provenance": self.provenance,
        }


class EmbodiedAccounting:
    """隐含碳（产品碳足迹）核算器。"""

    def __init__(self, data: Optional[EmbodiedInput] = None) -> None:
        self.data = data or demo_input()

    def material_items(self) -> List[LineItem]:
        """原材料获取/生产阶段（LCA 通识简化式，非标准条款逐条照抄）。"""
        items: List[LineItem] = []
        for m in self.data.materials:
            emission = None if m.ef is None else m.mass_ton * m.ef
            items.append(LineItem(
                key="material_" + m.key,
                name=m.name + "生产",
                activity=m.mass_ton,
                activity_unit="t",
                ef=m.ef,
                ef_unit="tCO2e/t",
                emission=emission,
                formula=FORMULA_MATERIAL,
                source=m.ef_source,
                detail="LCA 原材料获取阶段（简化演示式）",
            ))
        return items

    def transport_items(self) -> List[LineItem]:
        """原材料运输阶段（LCA 通识简化式）。"""
        items: List[LineItem] = []
        for t in self.data.transports:
            emission = None if t.ef is None else t.mass_ton * t.distance_km * t.ef
            items.append(LineItem(
                key="transport_" + t.key,
                name=t.name + "运输",
                activity=t.mass_ton * t.distance_km,
                activity_unit="t·km",
                ef=t.ef,
                ef_unit="tCO2e/(t·km)",
                emission=emission,
                formula=FORMULA_TRANSPORT,
                source=t.ef_source,
                detail="LCA 运输阶段（简化演示式）",
            ))
        return items

    def production_item(self) -> LineItem:
        """产品生产阶段（由国标范围1+2核算提供）。"""
        return LineItem(
            key="production",
            name="产品生产阶段（范围1+2）",
            activity=1.0,
            activity_unit="套",
            ef=self.data.production_emission,
            ef_unit="tCO2e",
            emission=self.data.production_emission,
            formula=FORMULA_PRODUCTION,
            source=self.data.production_source,
            detail="LCA 生产阶段，由国标核算提供",
        )

    def calculate(self) -> Dict[str, object]:
        """汇总从摇篮到大门碳足迹；任一因子缺失则 incomplete=True。"""
        items = self.material_items() + self.transport_items() + [self.production_item()]
        incomplete = any(it.emission is None for it in items)
        total = None if incomplete else round(
            sum(float(it.emission) for it in items), 3
        )
        unit_footprint = None
        if total is not None and self.data.output_ton > 0:
            # tCO2e → kgCO2e，除以产量吨数
            unit_footprint = round(total * 1000.0 / self.data.output_ton, 3)
        return {
            "product_name": self.data.product_name,
            "boundary": "从摇篮到大门（cradle-to-gate）",
            "standard": STD_TG_DLC,
            "formula": FORMULA_CFP,
            "items": [it.public() for it in items],
            "total_tco2e": total,
            "unit_footprint_kg_per_ton": unit_footprint,
            "unit_footprint_unit": "kgCO2e/t 产品",
            "incomplete": incomplete,
            "provenance": self.data.provenance,
            "note": "任一因子未配置时返回待配置，不做无数据推算" if incomplete else "公式与因子可逐项手算复核",
        }


def feedstock_comparison(ton_paper: float = 1.0,
                         use_demo_factors: bool = False) -> Dict[str, object]:
    """废纸浆路线 vs 原生浆路线的隐含碳对比（方法演示，单列不计入国标边界）。

    对比基于「同样产出 ton_paper 吨纸」的上游原料隐含排放差异；
    默认不启用演示系数，返回「待配置」，避免把演示量级当正式结论。
    """
    if not use_demo_factors:
        return {
            "ok": False,
            "status": "待配置（需提供回收纸与原生浆的实测/数据库排放因子）",
            "ton_paper": ton_paper,
            "note": "不做无数据推算；演示系数须显式启用并标注来源",
        }
    coef, source = DEMO_FEEDSTOCK_AVOID
    avoided = round(ton_paper * coef, 3)
    return {
        "ok": True,
        "ton_paper": ton_paper,
        "avoided_tco2e": avoided,
        "coef": coef,
        "coef_unit": "tCO2e/t 废纸替代原生浆",
        "source": source,
        "boundary": "范围三单列（不并入国标企业级核算边界）",
        "note": "演示系数，仅用于展示方法，正式核算须按浆种/工艺/数据源确定",
    }


def demo_input(use_demo_factors: bool = False) -> EmbodiedInput:
    """一套示例产品的隐含碳核算输入。

    默认因子全为 None（incomplete=True，显示「待配置」）；
    传 use_demo_factors=True 才填入标注来源的演示因子，便于演示完整计算链。
    量级：年产 28 万吨纸，按 1 万吨批次演示；纤维原料以废纸为主。
    """
    def mat(key, name, mass, unit_key):
        ef, src = DEMO_MATERIAL_EF[unit_key] if use_demo_factors else (None, "待配置")
        return MaterialInput(key, name, mass, ef, src)

    def trans(key, name, mass, dist, unit_key):
        ef, src = DEMO_TRANSPORT_EF[unit_key] if use_demo_factors else (None, "待配置")
        return TransportInput(key, name, mass, dist, ef, src)

    return EmbodiedInput(
        product_name="示例再生纸（仿真）",
        materials=[
            mat("recovered_paper", "回收纸原料", 9200.0, "recovered_paper"),
            mat("virgin_pulp", "原生木浆", 800.0, "virgin_pulp"),
            mat("chemicals", "化学品与填料", 600.0, "chemicals"),
        ],
        transports=[
            trans("road", "公路运输", 3000.0, 120.0, "road"),
            trans("water", "水路运输", 7800.0, 400.0, "water"),
        ],
        production_emission=11800.0 if use_demo_factors else None,
        production_source="演示值（示例厂范围1+2排放，正式核算请用 accounting.py）" if use_demo_factors else "待配置",
        output_ton=10000.0,
    )
