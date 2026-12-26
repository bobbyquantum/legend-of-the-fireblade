#!/usr/bin/env python3
"""How the boss fights play: the planning bot (duel.c) fights every boss at three skills, then only dodges.

    tools/testing/boss_report.py [--bot PATH] [--seeds N] [--stages 5,11] [--detail]

First table: fights won, won at the first try, how long, hearts lost, and what the blows that told found him doing
(a boss whose trick matters is "stunned" for a good part of it). Second: hits a minute on a bot that never strikes and
only stays out of the way. Near 0 is fair; an attack that shows up there often has no way out, or too short a tell.
Third: a player who only stands and strikes (in Standard), with the sword as it is and sharpened once and twice by the
trader: how often she outlasts him. The less the better.
Fails if a boss is not beaten, or hits the dodging bot more than MAX_DODGE_HITS times a minute.
"""
import argparse
import collections
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FINDS = [0, 1, 2, 2, 3, 4, 4]           # hearts found: about what a player who finds some of the hidden ones brings to each boss
SKILLS = {"expert": {"BOT_REACT": "12"},
          "player": {"BOT_REACT": "18", "BOT_SLOP": "15", "BOT_PLANS": "60"},
          "novice": {"BOT_REACT": "24", "BOT_SLOP": "30", "BOT_PLANS": "16"}}
MAX_DODGE_HITS = 8


def build():
    """the bot, as check_bot.sh has it"""
    r = subprocess.run(["bash", "-ec", '. "$0"; work_dir bot; build_levels; build_check bot bot.c duel.c; echo "$OUT/bot"',
                        f"{ROOT}/tools/testing/lib.sh"], check=True, stdout=subprocess.PIPE, text=True)
    return r.stdout.strip()


def fight(job):
    bot, stage, env = job
    return subprocess.run([bot, str(stage)], env={**os.environ, "BOT_HITS": "1", **env}, capture_output=True, text=True).stdout


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bot")
    ap.add_argument("--seeds", type=int, default=8)
    ap.add_argument("--stages")
    ap.add_argument("--detail", action="store_true", help="what each hit was")
    a = ap.parse_args()
    bot = a.bot or build()
    camp = json.load(open(f"{ROOT}/levels/campaign.json"))
    arenas = [i for i, s in enumerate(camp["stages"]) if s["kind"] == "level" and camp["levels"][s["level"]].startswith("arena")]
    names = [t.lower() for t in camp["boss_titles"]]
    todo = [int(s) for s in a.stages.split(",")] if a.stages else arenas
    failed = False
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        print(f"{'':18}{'':8}{'won':>7}{'1st try':>9}{'time':>8}{'hits':>6}   blows told while he was")
        for st in todo:
            k = arenas.index(st)
            for skill, env in SKILLS.items():
                outs = list(pool.map(fight, [(bot, st, {**env, "BOT_FINDS": str(FINDS[k]), "BOT_SEED": str(s)}) for s in range(1, a.seeds + 1)]))
                runs = [re.search(r"(cleared|STUCK)\s+([\d.]+) s, (\d+) deaths", o) for o in outs]
                hits, dealt = collections.Counter(), collections.Counter()
                for o in outs:
                    for n, what in re.findall(r"hit (\d+)x \(\d+ forced\) in (.*)", o):
                        hits[what] += int(n)
                    for n, what in re.findall(r"dealt (\d+) while ([a-z ]+),", o):
                        dealt[what] += int(n)
                won = sum(r[1] == "cleared" for r in runs)
                failed |= won < a.seeds
                told = ", ".join(f"{w} {100 * n // sum(dealt.values())}%" for w, n in dealt.most_common(4))
                print(f"{names[k]:18}{skill:8}{won:>4}/{a.seeds}{sum(r[1] == 'cleared' and r[3] == '0' for r in runs):>7}/{a.seeds}"
                      f"{sorted(float(r[2]) for r in runs)[a.seeds // 2]:>7.1f}s{sum(hits.values()) / a.seeds:>6.1f}   {told}")
                if a.detail:
                    for what, n in hits.most_common(6):
                        print(f"{'':22}{n / a.seeds:5.1f} in {what}")
        print("\nonly dodging, hits a minute:")
        for st in todo:
            k = arenas.index(st)
            for phase in (1, 2):
                env = {"BOT_DODGE": "1", "BOT_HP": "90", **({"BOT_PHASE2": "1"} if phase == 2 else {})}
                hits = collections.Counter()
                for o in pool.map(fight, [(bot, st, {**env, "BOT_SEED": str(s)}) for s in range(a.seeds)]):
                    for n, what in re.findall(r"hit (\d+)x \(\d+ forced\) in (.*)", o):
                        hits[what] += int(n)
                rate = sum(hits.values()) / a.seeds
                failed |= rate > MAX_DODGE_HITS
                worst = f"   (most: {hits.most_common(1)[0][0]})" if rate >= 1 else ""
                print(f"{names[k]:18}phase {phase}{rate:6.1f}{'  UNFAIR' if rate > MAX_DODGE_HITS else ''}{worst}")
        print("\nonly striking, fights won with the sword sharpened 0, 1, 2 times:")
        for st in todo:
            k, won = arenas.index(st), []
            for blade in "012":
                outs = pool.map(fight, [(bot, st, {"BOT_TANK": "1", "BOT_SLOP": "20", "BOT_BLADE": blade, "BOT_FINDS": str(FINDS[k]),
                                                   "BOT_SEED": str(s)}) for s in range(a.seeds * 3)])
                won.append(sum(" 0 deaths" in o for o in outs) * 100 // (a.seeds * 3))
            print(f"{names[k]:18}" + "".join(f"{w:6}%" for w in won))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
