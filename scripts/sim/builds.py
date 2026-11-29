#!/usr/bin/env python3
"""配置层: 加点 / 装备 / 技能组.

设计原则:
  - 属性点只决定"面板基数与命中", 不追求堆伤害 (用户核心判断)
  - 装备词缀是主乘算, 参数取自官网词缀范围, 标注 ASSUMPTION 者可扫描
  - 技能组用"有效 DPS 倍率"衡量, 含施放概率与 buff 乘算

官网依据:
  equip.txt L197 装备使用等级需求 = 掉落等级 * 0.75
  equip.txt L405 套装 +75 增强伤害(2件) / 攻速+30%(3件)
  equip.txt L562 萨德符文 +100% 增强伤害
  equip.txt L542 夏符文 攻击速度+20%
  equip.txt L714 完美钻石 +34% 增强伤害 / +100 准确率 / 元素抗性+19%
  chartype.txt L184 装备+技能等级算入互相加成
  chartype.txt L247 技能上限20, 装备可突破
  chartype.txt L258 技能组5主动位, 空位变普攻
  chartype.txt L260 技能平均概率选中, K技能1.5倍优先
"""
from __future__ import annotations

from dataclasses import dataclass

from engine import Config, Player, player_resist_penalty

HERO_BASE = {"str": 25, "dex": 20, "vit": 20, "eng": 15}


@dataclass
class Gear:
    """装备档位. 词缀量级取自官网范围, 组合方式为 ASSUMPTION."""
    name: str
    enhanced_dmg: float     # 增强伤害 % (0.5 = +50%)
    ias: int                # 攻击速度修正 (负数为加速)
    all_res: float          # 装备提供的全抗 (%)
    skill_bonus: int        # +技能等级
    crit: float             # 暴击率
    weapon_ratio: float     # 武器伤害 = 等级 * ratio
    life_per_level: float   # 装备提供生命/级
    accuracy_bonus: float   # 装备提供准确率/级


# 三档装备: 词缀范围参考官网, 具体组合为 ASSUMPTION
GEAR_PRESETS = {
    "bare": Gear("裸装", 0.00, 0, 0, 0, 0.00, 1.0, 0, 0),
    "low":  Gear("低配", 0.50, -25, 30, 2, 0.05, 1.5, 6, 6),
    "mid":  Gear("中配", 1.50, -60, 60, 5, 0.10, 2.0, 10, 8),
    "high": Gear("高配", 3.00, -120, 85, 8, 0.20, 2.5, 14, 10),
}


@dataclass
class SkillSet:
    """技能组: 用有效 DPS 倍率表示.

    k_mult      K 技能伤害倍率
    fill_mult   其余位(功能技能/普攻)的等效倍率
    buff_mult   功能技能提供的全局增伤乘数
    mana_cost   每次技能的平均法力消耗
    """
    name: str
    k_mult: float
    fill_mult: float
    buff_mult: float
    mana_cost: float


# 施放概率: K 技能 1.5 倍优先, 其余等权 (chartype.txt L260)
K_SHARE = 1.5 / (1.5 + 4 * 1.0)   # = 27.3%

SKILL_SETS = {
    # 1 个 K 主输出 + 4 个功能(光环/召唤/控制), 靠 buff 乘算
    "1K+4功能": SkillSet("1K+4功能", k_mult=2.5, fill_mult=0.8, buff_mult=1.6, mana_cost=8),
    # 1 个 K 主输出 + 4 个普攻位(不填技能)
    "1K+4普攻": SkillSet("1K+4普攻", k_mult=2.5, fill_mult=1.0, buff_mult=1.0, mana_cost=4),
    # 5 个输出技能互相稀释, 无 buff
    "5输出":    SkillSet("5输出", k_mult=1.8, fill_mult=1.8, buff_mult=1.0, mana_cost=12),
}


def effective_skill_mult(ss: SkillSet) -> float:
    """技能组 -> 有效 DPS 倍率 (含出手概率与 buff 乘算)."""
    base = K_SHARE * ss.k_mult + (1 - K_SHARE) * ss.fill_mult
    return base * ss.buff_mult


def make_player(level: int, gear: Gear, skill: SkillSet,
                attr_points: int | None = None,
                str_ratio: float = 0.6, map_level: int | None = None) -> Player:
    """构造玩家面板.

    attr_points: 主动投在力/敏上的点数; None 表示"全部可用点数都投".
                 str_ratio: 其中投力量的比例 (其余投敏捷).
    map_level:   所在地图等级, 决定抗性惩罚.
    """
    avail = (level - 1) * 5
    if attr_points is None:
        attr_points = avail
    attr_points = min(attr_points, avail)

    s = HERO_BASE["str"] + int(attr_points * str_ratio)
    d = HERO_BASE["dex"] + int(attr_points * (1 - str_ratio))
    # 剩余点数投入体力(生存), 不投精力
    leftover = avail - attr_points
    v = HERO_BASE["vit"] + leftover
    e = HERO_BASE["eng"]

    life = 50 + 3 * level + 3 * v + gear.life_per_level * level
    mana = 20 + 2 * level + 2 * e
    base_dmg = s / 20 + d / 20
    accuracy = d * 5 + gear.accuracy_bonus * level
    defense = d / 4 + level * 5 * 0.5  # ASSUMPTION: 装备防御按等级半线性

    # 抗性: 装备全抗 + 地图惩罚 (base.txt L387)
    net_res = (gear.all_res + player_resist_penalty(map_level or level)) / 100.0
    net_res = max(-1.0, min(0.75, net_res))

    wmin = int(level * gear.weapon_ratio)
    wmax = int(level * gear.weapon_ratio * 1.5)

    return Player(
        level=level, strength=s, dexterity=d, vitality=v, energy=e,
        life=life, mana=mana, base_dmg=base_dmg, accuracy=accuracy,
        defense=defense, block=0.20,  # ASSUMPTION: 盾牌基础格挡 20%
        weapon_min=wmin, weapon_max=wmax,
        enhanced_dmg=gear.enhanced_dmg, ias=gear.ias,
        all_res=net_res, crit=gear.crit,
        skill_mult=effective_skill_mult(skill),
        k_share=K_SHARE,
    )


def selftest() -> None:
    print("=== 配置层自检 ===")
    p = make_player(50, GEAR_PRESETS["mid"], SKILL_SETS["1K+4功能"], map_level=50)
    print(f"Lv50 中配: 力{p.strength} 敏{p.dexterity} 体{p.vitality} "
          f"生命{p.life:.0f} 伤害{p.weapon_min}-{p.weapon_max} "
          f"命中{p.hit_rate(50, 500)*100:.0f}% 净抗{p.all_res*100:.0f}%")
    assert p.life > 0 and p.accuracy > 0
    # 属性投入越少, 伤害基数越低, 但生命越高(点数转体力)
    p_low = make_player(50, GEAR_PRESETS["mid"], SKILL_SETS["1K+4功能"], attr_points=50, map_level=50)
    p_full = make_player(50, GEAR_PRESETS["mid"], SKILL_SETS["1K+4功能"], attr_points=None, map_level=50)
    print(f"属性投50点: 基础伤害{p_low.base_dmg:.2f} 生命{p_low.life:.0f}")
    print(f"属性全投:   基础伤害{p_full.base_dmg:.2f} 生命{p_full.life:.0f}")
    assert p_low.base_dmg < p_full.base_dmg
    assert p_low.life > p_full.life
    # 技能组有效倍率
    for k, ss in SKILL_SETS.items():
        print(f"  {k}: 有效DPS倍率 {effective_skill_mult(ss):.2f}")
    print("自检通过\n")


if __name__ == "__main__":
    selftest()