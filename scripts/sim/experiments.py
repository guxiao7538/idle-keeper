#!/usr/bin/env python3
"""实验层: 装备与技能组合对挂机效率的影响.

每个实验输出 exp/s 与 95% CI, 并做显著性判定.
用法: python experiments.py [--n 1000]
"""
from __future__ import annotations

import argparse
import csv
from dataclasses import replace
from pathlib import Path

from builds import GEAR_PRESETS, SKILL_SETS, Gear, SkillSet, make_player
from engine import ATK_TIERS, Config
from stats import Batch, fmt, run_batch

PROJECT = Path(__file__).resolve().parent.parent.parent
RESULTS = PROJECT / "data"


def _row(exp: str, level: int, label: str, b: Batch) -> dict:
    return {
        "experiment": exp, "level": level, "config": label,
        "exp_per_sec": round(b.exp_per_sec, 2), "ci95": round(b.exp_ci95, 2),
        "win_rate": round(b.win_rate, 4), "dead_rate": round(b.dead_rate, 4),
        "stall_rate": round(b.stall_rate, 4), "avg_turns": round(b.avg_turns, 2),
        "hit_rate": round(b.hit_rate, 4),
    }


def exp1_attr_marginal(levels=(30, 50, 70), n=1000, cfg=None) -> list[dict]:
    """属性点边际收益: 投在力/敏上的点数从 0 加到满."""
    cfg = cfg or Config()
    rows = []
    print("\n=== 实验1: 属性点边际收益 (力敏投入, 其余转体力) ===")
    for lv in levels:
        print(f"\n Lv{lv}  [中配装备 / 1K+4功能]")
        avail = (lv - 1) * 5
        grid = sorted({0, avail // 8, avail // 4, avail // 2, avail * 3 // 4, avail})
        prev = None
        for pts in grid:
            p = make_player(lv, GEAR_PRESETS["mid"], SKILL_SETS["1K+4功能"],
                            attr_points=pts, map_level=lv)
            b = run_batch(p, lv, n, cfg)
            delta = "" if prev is None else f" (Δ{b.exp_per_sec - prev:+.1f})"
            print(f"   力敏{pts:3d}点  {fmt(b)}{delta}")
            rows.append(_row("attr_marginal", lv, f"attr={pts}", b))
            prev = b.exp_per_sec
    return rows


def exp2_ias_curve(levels=(50,), n=1000, cfg=None) -> list[dict]:
    """攻速档位曲线: 逐档增加 IAS."""
    cfg = cfg or Config()
    rows = []
    print("\n=== 实验2: 攻速档位 -> 效率曲线 ===")
    for lv in levels:
        print(f"\n Lv{lv}  [中配, 仅改 IAS]")
        prev = None
        for ias in ATK_TIERS:
            gear = replace(GEAR_PRESETS["mid"], ias=ias)
            p = make_player(lv, gear, SKILL_SETS["1K+4功能"], map_level=lv)
            b = run_batch(p, lv, n, cfg)
            delta = "" if prev is None else f" (Δ{b.exp_per_sec - prev:+.1f})"
            print(f"   IAS {ias:5d} 档位{ATK_TIERS.index(ias)}  {fmt(b)}{delta}")
            rows.append(_row("ias_curve", lv, f"ias={ias}", b))
            prev = b.exp_per_sec
    return rows


def exp3_budget(levels=(50,), n=1000, cfg=None) -> list[dict]:
    """增强伤害 vs IAS 的词缀预算取舍.

    预算约定 (ASSUMPTION): 每 10% 增强伤害 或 每 10 点 IAS 各占 1 单位, 共 20 单位.
    """
    cfg = cfg or Config()
    rows = []
    print("\n=== 实验3: 增强伤害 vs IAS 预算分配 (共20单位) ===")
    for lv in levels:
        print(f"\n Lv{lv}")
        combos = [(20, 0), (15, 5), (10, 10), (5, 15), (0, 20)]
        for enh_units, ias_units in combos:
            enh = enh_units * 0.10
            ias = -ias_units * 10
            gear = replace(GEAR_PRESETS["mid"], enhanced_dmg=enh, ias=ias)
            p = make_player(lv, gear, SKILL_SETS["1K+4功能"], map_level=lv)
            b = run_batch(p, lv, n, cfg)
            label = f"enh+{enh*100:.0f}%/ias{ias}"
            print(f"   {label:22s} {fmt(b)}")
            rows.append(_row("budget", lv, label, b))
    return rows


def exp4_skill_sets(levels=(30, 50, 70), n=1000, cfg=None) -> list[dict]:
    """技能组配置对比."""
    cfg = cfg or Config()
    rows = []
    print("\n=== 实验4: 技能组配置对比 ===")
    for lv in levels:
        print(f"\n Lv{lv}  [中配]")
        results = {}
        for name, ss in SKILL_SETS.items():
            p = make_player(lv, GEAR_PRESETS["mid"], ss, map_level=lv)
            b = run_batch(p, lv, n, cfg)
            results[name] = b
            print(f"   {name:10s} {fmt(b)}")
            rows.append(_row("skill_sets", lv, name, b))
        # 显著性判定
        best = max(results.items(), key=lambda kv: kv[1].exp_per_sec)
        for name, b in results.items():
            if name == best[0]:
                continue
            sig = "显著" if best[1].significant_diff(b) else "不显著(噪声)"
            print(f"     {best[0]} vs {name}: {best[1].exp_per_sec - b.exp_per_sec:+.1f} exp/s -> {sig}")
    return rows


def exp5_gear_tiers(levels=(30, 50, 70), n=1000, cfg=None) -> list[dict]:
    """装备档位对比 (裸装/低配/中配/高配)."""
    cfg = cfg or Config()
    rows = []
    print("\n=== 实验5: 装备档位对比 ===")
    for lv in levels:
        print(f"\n Lv{lv}")
        for gname, gear in GEAR_PRESETS.items():
            p = make_player(lv, gear, SKILL_SETS["1K+4功能"], map_level=lv)
            b = run_batch(p, lv, n, cfg)
            print(f"   {gear.name:4s} {fmt(b)}")
            rows.append(_row("gear_tiers", lv, gname, b))
    return rows


def exp7_gear_attr_interaction(level=50, n=1000, cfg=None) -> list[dict]:
    """装备准确率强度 x 属性投入 的交互: 验证"属性只是门票"的前提条件.

    假设: 装备提供的准确率越高, 属性点投入的边际收益越低.
    若高准确率装备下"0 投"与"全投"效率接近, 则"属性只是门票"成立.
    """
    cfg = cfg or Config()
    rows = []
    print("\n=== 实验7: 装备强度 x 属性投入 交互 (属性是否只是门票) ===")
    print(f" Lv{level}")
    avail = (level - 1) * 5
    for acc_bonus in (4, 8, 20):
        gear = replace(GEAR_PRESETS["mid"], accuracy_bonus=acc_bonus)
        line = []
        for pts in (0, avail // 2, avail):
            p = make_player(level, gear, SKILL_SETS["1K+4功能"],
                            attr_points=pts, map_level=level)
            b = run_batch(p, level, n, cfg)
            line.append((pts, b))
            rows.append(_row(f"gear_attr_acc{acc_bonus}", level, f"attr={pts}", b))
        base = line[0][1]
        print(f"   装备准确率+{acc_bonus}/级:")
        for pts, b in line:
            gain = (b.exp_per_sec - base.exp_per_sec) / base.exp_per_sec * 100 if base.exp_per_sec else 0
            print(f"     属性{pts:3d}点 {fmt(b)}  相对0投 {gain:+5.1f}%")
    return rows


def exp6_sensitivity(n=600) -> list[dict]:
    """敏感性: speed_step 取 0.10/0.15/0.20, 攻速排序是否稳定."""
    rows = []
    print("\n=== 实验6: speed_step 敏感性 (攻速档位排序是否稳定) ===")
    lv = 50
    for step in (0.10, 0.15, 0.20):
        cfg = Config(speed_step=step)
        vals = []
        for ias in (0, -50, -120, -200):
            gear = replace(GEAR_PRESETS["mid"], ias=ias)
            p = make_player(lv, gear, SKILL_SETS["1K+4功能"], map_level=lv)
            b = run_batch(p, lv, n, cfg)
            vals.append((ias, b.exp_per_sec))
            rows.append(_row(f"sensitivity_step{step}", lv, f"ias={ias}", b))
        print(f"  speed_step={step}: " + ", ".join(f"ias{k}={v:.0f}" for k, v in vals))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1000)
    args = ap.parse_args()
    RESULTS.mkdir(exist_ok=True)

    all_rows = []
    all_rows += exp1_attr_marginal(n=args.n)
    all_rows += exp2_ias_curve(n=args.n)
    all_rows += exp3_budget(n=args.n)
    all_rows += exp4_skill_sets(n=args.n)
    all_rows += exp5_gear_tiers(n=args.n)
    all_rows += exp7_gear_attr_interaction(n=args.n)
    all_rows += exp6_sensitivity()

    out = RESULTS / "experiments.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        w.writeheader()
        w.writerows(all_rows)
    print(f"\n结果已保存: {out}")


if __name__ == "__main__":
    main()