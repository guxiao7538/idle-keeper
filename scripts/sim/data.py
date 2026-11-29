#!/usr/bin/env python3
"""数据层: 解析官网怪物文档 -> 干净普通怪池 + 类型倍率参数.

修复审查报告 D2: 旧解析器把 BOSS/召唤物/陷阱/幕怪物混入普通怪池.
依据: monsters.txt 的章节结构
  "1 - 10 级怪物" ... "91 - 100 级怪物"  -> 普通怪图鉴 (L252-L7197)
  "BOSS级怪物" (L7198)                  -> BOSS
  "召唤物" (L8181) / "陷阱" (L9118)      -> 排除
  "第1幕怪物" (L9626) 起                 -> 剧情重复组织, 排除
实测: 拉卡尼休(L12147)/骨灰(L12691)/召唤者(L15126) 全在"幕"章节,
      等级章节本身干净, 因此只切等级章节即可.

数据来源: data/monsters.txt（官网帮助文档原文，随仓库分发）
输出: data/monsters_clean.json（生成产物，可随时重跑本脚本重建）
"""
from __future__ import annotations

import json
import re
import statistics
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent.parent
DATA = PROJECT / "data"
SRC = DATA / "monsters.txt"
OUT = DATA / "monsters_clean.json"

LEVEL_SECTION_START = re.compile(r"^\d+ - \d+ 级怪物$")
SECTION_END = "BOSS级怪物"
HEADER_RE = re.compile(r"^Lv(\d+)\s+(.+)$")

# 怪物类型倍率 (monsters.txt L22-24, base.txt L154-155, L431-433)
TYPE_MULTIPLIERS = {
    "normal": {"hp": 1.0, "exp": 1.0, "weight": 0.85},
    "rare":   {"hp": 2.0, "exp": 2.0, "weight": 0.10},
    "elite":  {"hp": 3.0, "exp": 3.0, "weight": 0.05},
}


def parse_int(s: str, default: int = 0) -> int:
    m = re.search(r"-?\d+", s)
    return int(m.group(0)) if m else default


def parse_range(s: str) -> tuple[int, int]:
    nums = re.findall(r"\d+", s)
    if len(nums) >= 2:
        return int(nums[0]), int(nums[1])
    if len(nums) == 1:
        return int(nums[0]), int(nums[0])
    return 0, 0


def parse_resist(s: str) -> list[int]:
    nums = re.findall(r"(\d+)", s)
    return [int(nums[0]), int(nums[1])] if len(nums) >= 2 else [0, 0]


def is_monster_header(lines: list[str], i: int, match) -> bool:
    """真怪物头: 名字合法, 且下方几行内出现独立 '基础' 段.

    技能行 'Lv1 啃咬 K' / 'Lv0 空缺' 也符合 LvN 格式, 但下面没有 '基础'.
    """
    name = match.group(2).strip()
    if not name or name == "空缺":
        return False
    if any(k in name for k in ("怪物", "介绍", "基础", "攻击", "防御", "技能")):
        return False
    for line in lines[i + 1:i + 5]:
        s = line.strip()
        if s == "基础":
            return True
        if s and not s.startswith("Lv"):
            break
    return False


def parse_block(lines: list[str], level: int, name: str) -> dict:
    m = {
        "level": level, "name": name.strip(),
        "hp": 0, "mana": 0, "exp": 0,
        "dmg_min": 0, "dmg_max": 0,
        "accuracy": 0, "crit": 0, "open_wounds": 0, "crushing": 0,
        "attack_speed": 0, "cast_speed": 0,
        "defense": 0, "block": 0,
        "res_fire": [0, 0], "res_cold": [0, 0], "res_light": [0, 0],
        "res_poison": [0, 0], "res_phys": [0, 0], "res_magic": [0, 0],
        "reflect": 0, "skills": [],
    }
    section = None
    for line in lines:
        s = line.strip()
        if not s:
            continue
        if s == "基础":
            section = "base"
        elif s == "攻击":
            section = "attack"
        elif s == "主动技能":
            section = "skills"
        elif s == "防御":
            section = "defense"
        elif s == "被动技能":
            section = None
            continue

        if section == "base":
            if s.startswith("生命："):
                m["hp"] = parse_int(s)
            elif s.startswith("法力："):
                m["mana"] = parse_int(s)
            elif s.startswith("经验值："):
                m["exp"] = parse_int(s)
        elif section == "attack":
            if s.startswith("伤害："):
                m["dmg_min"], m["dmg_max"] = parse_range(s)
            elif s.startswith("准确率："):
                m["accuracy"] = parse_int(s)
            elif s.startswith("暴击率："):
                m["crit"] = parse_int(s)
            elif s.startswith("撕开伤口："):
                m["open_wounds"] = parse_int(s)
            elif s.startswith("压碎打击："):
                m["crushing"] = parse_int(s)
            elif s.startswith("攻击速度："):
                m["attack_speed"] = parse_int(s)
            elif s.startswith("施法速度："):
                m["cast_speed"] = parse_int(s)
        elif section == "skills":
            if re.match(r"^Lv\d+\s", s):
                m["skills"].append(s)
        elif section == "defense":
            if s.startswith("防御值："):
                m["defense"] = parse_int(s)
            elif s.startswith("格挡率："):
                m["block"] = parse_int(s)
            elif s.startswith("反弹伤害："):
                m["reflect"] = parse_int(s)
            elif s.startswith("抗火："):
                m["res_fire"] = parse_resist(s)
            elif s.startswith("抗寒："):
                m["res_cold"] = parse_resist(s)
            elif s.startswith("抗闪电："):
                m["res_light"] = parse_resist(s)
            elif s.startswith("抗毒："):
                m["res_poison"] = parse_resist(s)
            elif s.startswith("抗物理："):
                m["res_phys"] = parse_resist(s)
            elif s.startswith("抗魔法："):
                m["res_magic"] = parse_resist(s)
    return m


def extract_regions(lines: list[str]) -> list[list[str]]:
    """提取普通怪区域.

    区域1: '1 - 10 级怪物' ~ 'BOSS级怪物' 前 (每级代表怪)
    区域2: '第1幕怪物' ~ 文件末尾 (真实地图怪物池, 需过滤其中的BOSS/陷阱)
    排除: BOSS / 召唤物 / 陷阱 / 召唤物陷阱成长 章节
    """
    def index_of(pred, start=0):
        for i in range(start, len(lines)):
            if pred(lines[i].strip()):
                return i
        return None

    i0 = index_of(lambda s: bool(LEVEL_SECTION_START.match(s)))
    i1 = index_of(lambda s: s == SECTION_END)
    if i0 is None or i1 is None:
        raise ValueError("找不到等级章节边界")

    j0 = index_of(lambda s: s == "第1幕怪物")
    if j0 is None:
        raise ValueError("找不到幕章节起点")

    return [lines[i0:i1], lines[j0:]]


def dedupe_and_validate(monsters: list[dict]) -> tuple[list[dict], dict]:
    """按 (level, name) 去重; 用同等级 HP 中位数剔除异常值."""
    seen = {}
    for m in monsters:
        key = (m["level"], m["name"])
        if key not in seen:
            seen[key] = m
    unique = list(seen.values())

    # HP 合理性: 偏离同等级中位数 3 倍以上视为异常
    by_level: dict[int, list[dict]] = {}
    for m in unique:
        by_level.setdefault(m["level"], []).append(m)

    clean, dropped = [], []
    for lv, group in by_level.items():
        hps = [m["hp"] for m in group if m["hp"] > 0]
        if not hps:
            continue
        median = statistics.median(hps)
        for m in group:
            if m["hp"] <= 0:
                dropped.append((m["level"], m["name"], m["hp"], "hp<=0"))
            elif m["hp"] > median * 3 or m["hp"] < median / 3:
                dropped.append((m["level"], m["name"], m["hp"], f"偏离中位数{median:.0f}"))
            else:
                clean.append(m)

    stats = {
        "parsed": len(monsters),
        "after_dedupe": len(unique),
        "clean": len(clean),
        "dropped": dropped,
        "levels": sorted(by_level),
    }
    return clean, stats


def main():
    lines = SRC.read_text(encoding="utf-8").splitlines()
    regions = extract_regions(lines)

    monsters = []
    for region in regions:
        i = 0
        while i < len(region):
            match = HEADER_RE.match(region[i].strip())
            if match and is_monster_header(region, i, match):
                level, name = int(match.group(1)), match.group(2)
                j = i + 1
                while j < len(region):
                    nxt = HEADER_RE.match(region[j].strip())
                    if nxt and is_monster_header(region, j, nxt):
                        break
                    j += 1
                monsters.append(parse_block(region[i:j], level, name))
                i = j
            else:
                i += 1

    clean, stats = dedupe_and_validate(monsters)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "source": "data/monsters.txt (等级章节 + 幕章节, 已剔除BOSS/召唤物/陷阱)",
        "type_multipliers": TYPE_MULTIPLIERS,
        "stats": {k: v for k, v in stats.items() if k != "dropped"},
        "monsters": clean,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"解析 {stats['parsed']} -> 去重 {stats['after_dedupe']} -> 清洗后 {stats['clean']}")
    print(f"覆盖等级: {len(stats['levels'])} 个 ({min(stats['levels'])}~{max(stats['levels'])})")
    if stats["dropped"]:
        print(f"剔除 {len(stats['dropped'])} 条异常 (前10):")
        for d in stats["dropped"][:10]:
            print(f"  Lv{d[0]} {d[1]} hp={d[2]} ({d[3]})")
    for lv in (1, 10, 30, 50, 70, 90):
        group = [m for m in clean if m["level"] == lv]
        if group:
            hps = sorted(m["hp"] for m in group)
            print(f"  Lv{lv}: {len(group)}只, HP {hps[0]}~{hps[-1]}")


if __name__ == "__main__":
    main()