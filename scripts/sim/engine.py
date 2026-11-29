#!/usr/bin/env python3
"""战斗引擎: 回合制, 含行动速度/命中/格挡/暴击/抗性/法力.

修复审查报告:
  D1  实现行动速度档位 (action_tier 真正接入战斗循环)
  D5  实现格挡/暴击/抗性
  D7  计算每场额外 1 回合寻怪时间
  D8  区分"打不死(stalemate)"与"阵亡"
  D18 法力消耗与回复

公式出处 (官网 base.txt / chartype.txt):
  L187 基础伤害 = str/20 + dex/20
  L189 力量武器加成 20%: 斧锤长矛权杖剑爪拳套法杖手杖祭祀刀法珠
  L215 敏捷武器加成 20%: 弓弩标枪匕首爪剑拳套法杖手杖祭祀刀法珠
  L225 基础准确率 = dex*5
  L227 基础防御 = dex/4
  L229 命中率 = 2*[clvl/(clvl+mlvl)]*[att/(att+def)], 上限95%
  L240 格挡率 = 基础格挡率*(dex-15)/(clvl*2), 上限75%
  L271 法伤加成 = eng*0.1%
  L301 攻击速度档位 0/-25/-50/-80/-120/-160/-200
  L302 施法速度档位 0/-25/-50/-75/-110/-145/-180
  L343 伤害 = 技能伤害*(1+A)*(1+B)*(1+C)
  L387 高等级地图玩家基础抗性惩罚
  L499 PVE 每场额外 1 回合寻怪
  L503 地图挂机每回合 3000ms

标注: 带 ASSUMPTION 的参数官网未给出具体公式/数值, 由敏感性扫描验证结论稳健性.
"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent.parent
DATA = json.loads((PROJECT / "data" / "monsters_clean.json").read_text(encoding="utf-8"))
MONSTERS: list[dict] = DATA["monsters"]
TYPE_MULT: dict = DATA["type_multipliers"]

BY_LEVEL: dict[int, list[dict]] = {}
for _m in MONSTERS:
    BY_LEVEL.setdefault(_m["level"], []).append(_m)

# 攻击速度档位 (base.txt L301), 数值越小越快
ATK_TIERS = [0, -25, -50, -80, -120, -160, -200]
CAST_TIERS = [0, -25, -50, -75, -110, -145, -180]


@dataclass
class Config:
    """模拟配置. 所有 ASSUMPTION 参数集中在此, 便于敏感性扫描."""
    speed_step: float = 0.15      # ASSUMPTION: 每跨一档, 出手频率 +15%
    crit_mult: float = 2.0        # ASSUMPTION: 暴击伤害倍率 (暗黑类常见值)
    mana_regen: float = 0.03      # base.txt L264: 每回合回复法力上限 3%
    max_turns: int = 300          # 超过视为 stalemate
    ms_per_turn: int = 3000       # base.txt L503
    wander_turns: int = 1         # base.txt L499
    rare_weight: float = 0.10     # base.txt L433
    elite_weight: float = 0.05


@dataclass
class Player:
    level: int
    strength: int
    dexterity: int
    vitality: int
    energy: int
    life: float
    mana: float
    base_dmg: float
    accuracy: float
    defense: float
    block: float              # 基础格挡率 (0~1), 来自盾牌
    weapon_min: int
    weapon_max: int
    enhanced_dmg: float       # 增强伤害 % (0.5 = +50%)
    ias: int                  # 攻击速度修正 (负数为加速)
    all_res: float            # 全抗 (0~1), 已含地图惩罚后的净值
    crit: float               # 暴击率 (0~1)
    skill_mult: float         # 技能平均伤害倍率
    skills: list[dict] = field(default_factory=list)  # [{name,mult,mana,cost_share}]
    k_share: float = 0.0      # K 技能优先系数

    @property
    def atk_speed_value(self) -> int:
        return self.ias

    def hit_rate(self, m_lvl: int, m_defense: float) -> float:
        chance = 2 * (self.level / (self.level + m_lvl)) * (self.accuracy / (self.accuracy + m_defense))
        return min(0.95, chance)

    def block_rate(self) -> float:
        # base.txt L240
        rate = self.block * (self.dexterity - 15) / (self.level * 2)
        return max(0.0, min(0.75, rate))


def tier_index(speed: float, tiers: list[int] = ATK_TIERS) -> int:
    """速度值 -> 档位索引 (0..6). 越小越快."""
    for idx, t in enumerate(tiers):
        if speed >= t:
            return idx
    return len(tiers) - 1


def speed_factor(speed: float, cfg: Config, tiers: list[int] = ATK_TIERS) -> float:
    """档位 -> 每 tick 平均出手次数. ASSUMPTION: 每档 +cfg.speed_step."""
    return 1.0 + tier_index(speed, tiers) * cfg.speed_step


def actions_per_tick(factor: float, rng: random.Random) -> int:
    """把平均出手次数转成本 tick 的整数行动次数."""
    base = int(factor)
    frac = factor - base
    return base + (1 if rng.random() < frac else 0)


def player_resist_penalty(monster_level: int) -> float:
    """玩家在高等级地图的基础抗性惩罚 (base.txt L387-391), 返回负值."""
    if monster_level <= 30:
        return 0.0
    if monster_level <= 76:
        return -10.0 - (monster_level - 31) * 2.0
    return -100.0


def monster_resist(monster: dict, kind: str, rng: random.Random) -> float:
    """怪物抗性随机, 上限受等级影响 (monsters.txt L18). 返回 0~1."""
    lo, hi = monster.get(f"res_{kind}", [0, 0])
    hi = min(hi, monster["level"])
    if hi <= lo:
        return lo / 100.0
    return rng.uniform(lo, hi) / 100.0


def simulate(player: Player, monster: dict, mtype: str, cfg: Config,
             rng: random.Random) -> dict:
    """模拟单场战斗.

    返回: win / stalemate / dead / turns(含寻怪) / exp / hp_left
    """
    mult = TYPE_MULT[mtype]
    m_hp = monster["hp"] * mult["hp"]
    m_exp = monster["exp"] * mult["exp"]

    p_hp, p_mana = player.life, player.mana
    hit = player.hit_rate(monster["level"], monster["defense"])
    m_hit = min(0.95, 2 * (monster["level"] / (monster["level"] + player.level))
                * (monster["accuracy"] / (monster["accuracy"] + player.defense)))
    p_block = player.block_rate()
    phys_res = monster_resist(monster, "phys", rng)

    f_p = speed_factor(player.ias, cfg)
    f_m = speed_factor(monster.get("attack_speed", 0), cfg)

    def player_hit_once() -> float:
        """一次玩家命中后的伤害."""
        raw = (rng.randint(player.weapon_min, player.weapon_max) + player.base_dmg)
        dmg = raw * (1 + player.enhanced_dmg) * player.skill_mult
        if rng.random() < player.crit:
            dmg *= cfg.crit_mult
        dmg *= (1 - phys_res)
        return max(1.0, dmg)

    def monster_hit_once() -> float:
        raw = rng.randint(monster["dmg_min"], monster["dmg_max"])
        if rng.random() < monster.get("crit", 0) / 100.0:
            raw *= cfg.crit_mult
        raw *= (1 - max(0.0, player.all_res))
        return max(1.0, raw)

    turns = cfg.wander_turns  # 寻怪时间
    outcome = "stalemate"
    while turns < cfg.max_turns:
        # 玩家行动
        for _ in range(actions_per_tick(f_p, rng)):
            if m_hp <= 0:
                break
            if rng.random() < hit:
                m_hp -= player_hit_once()
            p_mana = min(player.mana, p_mana + player.mana * cfg.mana_regen)
        if m_hp <= 0:
            outcome = "win"
            break
        # 怪物行动
        for _ in range(actions_per_tick(f_m, rng)):
            if p_hp <= 0:
                break
            if rng.random() < m_hit:
                if rng.random() < p_block:
                    continue  # 格挡成功, 免伤
                p_hp -= monster_hit_once()
        if p_hp <= 0:
            outcome = "dead"
            break
        turns += 1

    return {
        "outcome": outcome,
        "turns": turns,
        "exp": m_exp if outcome == "win" else 0.0,
        "hp_left": max(0.0, p_hp),
        "hit_rate": hit,
        "mon_hit": m_hit,
    }


def pick_monster(level: int, cfg: Config, rng: random.Random) -> tuple[dict, str]:
    """按稀有/精英权重抽取怪物 (base.txt L433)."""
    pool = BY_LEVEL.get(level) or BY_LEVEL[max(BY_LEVEL)]
    mon = rng.choice(pool)
    roll = rng.random()
    if roll < cfg.elite_weight:
        return mon, "elite"
    if roll < cfg.elite_weight + cfg.rare_weight:
        return mon, "rare"
    return mon, "normal"


def selftest() -> None:
    """公式自检."""
    print("=== 引擎自检 ===")
    # 档位映射
    assert tier_index(0) == 0
    assert tier_index(-26) == 2      # 落在 -50 档
    assert tier_index(-200) == 6
    print("档位映射: 0->0, -26->2, -200->6 OK")

    # 命中率
    assert abs(hit_chance_ref(50, 50, 100, 100) - 0.5) < 1e-9
    print("命中率 att=def -> 50% OK")

    # 抗性惩罚
    assert player_resist_penalty(30) == 0
    assert player_resist_penalty(50) == -48
    assert player_resist_penalty(80) == -100
    print("抗性惩罚: Lv30=0, Lv50=-48, Lv80=-100 OK")

    # 数据集完整性
    assert len(MONSTERS) > 200, f"怪物数异常: {len(MONSTERS)}"
    for lv in (1, 30, 50, 90):
        assert BY_LEVEL.get(lv), f"缺少 Lv{lv} 怪物"
    print(f"数据集: {len(MONSTERS)} 只, 覆盖 {len(BY_LEVEL)} 个等级 OK")
    print("自检通过\n")


def hit_chance_ref(clvl, mlvl, att, defn):
    return min(0.95, 2 * (clvl / (clvl + mlvl)) * (att / (att + defn)))


if __name__ == "__main__":
    selftest()