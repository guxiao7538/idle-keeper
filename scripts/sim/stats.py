#!/usr/bin/env python3
"""统计层: 蒙特卡洛批量模拟 + 置信区间.

修复审查报告 D9: 输出必须带 95% CI, 方案比较需判定显著性.
修复 D7: 时间成本按 (战斗回合 + 寻怪回合) * ms_per_turn 计算.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

from engine import Config, Player, pick_monster, simulate

Z95 = 1.959964


@dataclass
class Batch:
    n: int
    exp_per_sec: float
    exp_ci95: float
    win_rate: float
    dead_rate: float
    stall_rate: float
    avg_turns: float
    hit_rate: float

    def significant_diff(self, other: "Batch") -> bool:
        """两组 exp/s 的差异是否在 95% 水平上显著 (CI 不重叠)."""
        return abs(self.exp_per_sec - other.exp_per_sec) > (self.exp_ci95 + other.exp_ci95)

    def better_than(self, other: "Batch") -> bool:
        return self.exp_per_sec > other.exp_per_sec and self.significant_diff(other)


def run_batch(player: Player, level: int, n: int, cfg: Config, seed: int = 42) -> Batch:
    """跑 n 场, 统计经验/秒与胜负分布."""
    rng = random.Random(seed)
    samples: list[float] = []
    wins = deads = stalls = 0
    total_turns = 0
    hit_sum = 0.0

    for _ in range(n):
        mon, mtype = pick_monster(level, cfg, rng)
        r = simulate(player, mon, mtype, cfg, rng)
        secs = r["turns"] * cfg.ms_per_turn / 1000.0
        eps = r["exp"] / secs if secs > 0 else 0.0
        samples.append(eps)
        total_turns += r["turns"]
        hit_sum += r["hit_rate"]
        if r["outcome"] == "win":
            wins += 1
        elif r["outcome"] == "dead":
            deads += 1
        else:
            stalls += 1

    mean = sum(samples) / n
    var = sum((x - mean) ** 2 for x in samples) / max(1, n - 1)
    se = math.sqrt(var / n)
    return Batch(
        n=n, exp_per_sec=mean, exp_ci95=Z95 * se,
        win_rate=wins / n, dead_rate=deads / n, stall_rate=stalls / n,
        avg_turns=total_turns / n, hit_rate=hit_sum / n,
    )


def fmt(b: Batch) -> str:
    return (f"{b.exp_per_sec:7.1f} ±{b.exp_ci95:4.1f} exp/s  "
            f"胜{b.win_rate*100:4.1f}% 死{b.dead_rate*100:4.1f}% "
            f"僵{b.stall_rate*100:4.1f}% 回合{b.avg_turns:5.1f} 命中{b.hit_rate*100:4.1f}%")


def selftest() -> None:
    print("=== 统计层自检 ===")
    from builds import GEAR_PRESETS, SKILL_SETS, make_player
    p = make_player(50, GEAR_PRESETS["mid"], SKILL_SETS["1K+4功能"], map_level=50)
    b1 = run_batch(p, 50, 300, Config(), seed=1)
    b2 = run_batch(p, 50, 300, Config(), seed=1)
    print(f"  同种子两次: {b1.exp_per_sec:.2f} vs {b2.exp_per_sec:.2f}")
    assert abs(b1.exp_per_sec - b2.exp_per_sec) < 1e-9, "同种子结果应可复现"
    print(f"  {fmt(b1)}")
    print("自检通过\n")


if __name__ == "__main__":
    selftest()