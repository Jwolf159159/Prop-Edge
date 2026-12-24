"""Turn Retrosheet play-by-play into batter and pitcher game lines."""
import re
from collections import defaultdict

NON_PA = ("NP", "SB", "CS", "PO", "WP", "PB", "BK", "OA", "DI", "FLE")


def parse_play(ev):
    """Return (kind, runs, outs) for one event string."""
    ev = ev.replace("!", "").replace("#", "").replace("?", "")
    head, _, adv = ev.partition(".")
    basic = head.split("/")[0]
    advs = [a for a in adv.split(";") if a]
    runs = outs = 0
    batter_safe = False
    for a in advs:
        m = re.match(r"([B123])([-X])([123H])(.*)", a)
        if not m:
            continue
        frm, how, to, rest = m.groups()
        safe = how == "-" or bool(re.search(r"\(\d*E\d", rest))
        if frm == "B":
            batter_safe = safe
        if safe and to == "H" and not (frm == "B" and basic.startswith("H") and not basic.startswith("HP")):
            runs += 1
        if not safe:
            outs += 1
    if basic.startswith(NON_PA):
        kind = None
    elif basic.startswith("K"):
        kind = "K"
        if not batter_safe and not any(a.startswith("BX") for a in advs):
            outs += 1
    elif basic.startswith("HP"):
        kind = "HBP"
    elif basic.startswith("H"):
        kind, runs = "HR", runs + 1
    elif basic.startswith(("IW", "I", "W")):
        kind = "BB"
    elif basic.startswith("S"):
        kind = "1B"
    elif basic.startswith("D"):
        kind = "2B"
    elif basic.startswith("T"):
        kind = "3B"
    else:
        kind = "OUT"
        if basic[:1].isdigit() and "E" not in basic:
            outs += len(re.findall(r"\([B123]\)", basic))
            if not basic.endswith(")") and not batter_safe:
                outs += 1
    extra = basic.split("+", 1)[1] if "+" in basic else (basic if kind is None else "")
    for part in re.split(r"[;+]", extra):
        if part.startswith("SBH"):
            runs += 1
        elif part.startswith(("CS", "PO")) and not re.search(r"\(\d*E\d", part):
            # a caught runner may also be listed in the advances
            base = {"2": "1", "3": "2", "H": "3"}.get(part.lstrip("POCS")[:1])
            frm = base if "CS" in part else part[2:3]
            if not any(a.startswith(frm + "X") for a in advs if frm):
                outs += 1
    return kind, runs, outs


def parse_file(text, hands):
    """Yield (game, batter_rows, pitcher_rows). hands: player id -> (bats, throws, name)."""
    blocks = re.split(r"(?m)^id,", text)[1:]
    for b in blocks:
        lines = b.splitlines()
        info, pitcher, starter, names, side_of = {}, {}, {}, {}, {}
        bat = defaultdict(lambda: defaultdict(int))
        pit = defaultdict(lambda: defaultdict(int))
        runs = [0, 0]
        started = set()
        for ln in lines[1:]:
            p = ln.split(",")
            if p[0] == "info":
                info[p[1]] = ",".join(p[2:])
            elif p[0] in ("start", "sub"):
                pid, name, side = p[1], p[2].strip('"'), int(p[3])
                names[pid], side_of[pid] = name, side
                if p[0] == "start" and p[5] != "1":
                    started.add(pid)
                if p[5] == "1":
                    pitcher[side] = pid
                    if p[0] == "start":
                        starter[side] = pid
                        started.add(pid)
            elif p[0] == "play" and len(p) >= 7:
                side, pid = int(p[2]), p[3]
                kind, r, o = parse_play(",".join(p[6:]))
                runs[side] += r
                opp = pitcher.get(1 - side)
                pit[opp]["pit_outs"] += o
                if kind is None:
                    continue
                d, q = bat[pid], pit[opp]
                d["pa"] += 1
                q["bf"] += 1
                if kind in ("1B", "2B", "3B", "HR"):
                    d["hits"] += 1
                    q["pit_hits"] += 1
                    d["total_bases"] += {"1B": 1, "2B": 2, "3B": 3, "HR": 4}[kind]
                    d["home_runs"] += kind == "HR"
                elif kind == "K":
                    d["bat_strikeouts"] += 1
                    q["pit_strikeouts"] += 1
                elif kind == "BB":
                    d["bat_walks"] += 1
                    q["pit_walks"] += 1
        if len(starter) < 2:
            continue
        teams = [info["visteam"], info["hometeam"]]
        gid = lines[0].strip()
        game = dict(game_id=gid, date=info["date"].replace("/", "-"), away=teams[0], home=teams[1],
                    away_pts=runs[0], home_pts=runs[1], away_sp=starter[0], home_sp=starter[1],
                    wp_side=side_of.get(info.get("wp", ""), -1))
        brows, prows = [], []
        for pid, d in bat.items():
            if pid not in started:
                continue
            s = side_of[pid]
            opp_sp = starter[1 - s]
            b = hands.get(pid, ("R", "R"))[0]
            if b == "B":
                b = "L" if hands.get(opp_sp, ("R", "R"))[1] == "R" else "R"
            brows.append(dict(player_id=pid, player=names[pid], pos=b + "HB", team=teams[s], opp=teams[1 - s],
                              home=s, opp_sp=opp_sp, **d))
        for s, pid in starter.items():
            prows.append(dict(player_id=pid, player=names[pid], pos="SP", team=teams[s], opp=teams[1 - s],
                              home=s, opp_sp="", **pit[pid]))
        yield game, brows, prows
