"""Load a study, compare challengers with the floor of all free tools, and judge it by the rule written in study.toml."""
import fractions, hashlib, json, math, pathlib, random, statistics, tomllib

ROOM, NO_ROOM, ROOM_SO_FAR, NO_ROOM_SO_FAR = "ROOM", "NO ROOM", "ROOM SO FAR", "NO ROOM SO FAR"


class StudyError(ValueError):
    pass


def _need(cond, msg):
    if not cond:
        raise StudyError(msg)


def _num(v, low, high):
    """A real number in [low, high]; no bool, NaN, infinity or huge integer."""
    return type(v) in (int, float) and low <= v <= high


TINY, HUGE = 1e-100, 1e100   # results outside this range are refused, so no division can overflow


def _keys(d, allowed, where):
    """Refuse unknown names, so a typing error can never fall back to a default in silence."""
    _need(isinstance(d, dict), f"{where} must be a table of named values")
    odd = sorted(set(map(str, d)) - set(allowed.split()))
    _need(not odd, f"{where}: unknown name '{odd[0] if odd else ''}'; known here: {', '.join(allowed.split())}")


def _names(v):
    return isinstance(v, list) and all(isinstance(x, str) and x for x in v)


def load(path):
    path = pathlib.Path(path)
    _need((path / "study.toml").is_file(), f"{path}: no study.toml")
    try:
        cfg = tomllib.loads((path / "study.toml").read_text(encoding="utf-8-sig"))
    except tomllib.TOMLDecodeError as e:
        raise StudyError(f"{path}/study.toml: {e}")
    for key in ("title", "kind", "planned", "solvers", "rule"):
        _need(key in cfg, f"{path}/study.toml: missing '{key}'")
    _need(cfg["kind"] in ("finish", "score"), "kind must be 'finish' or 'score'")
    _keys(cfg, "title question kind better unit planned notes solvers rule", "study.toml, top level")
    _keys(cfg["solvers"], "free challengers optional families controls", "study.toml, [solvers]")
    _keys(cfg["rule"], "fixed " + ("min_open min_open_share min_solved_share" if cfg["kind"] == "finish" else "min_gain min_share"), "study.toml, [rule]")
    _need(all(isinstance(x, str) for x in (cfg["title"], cfg.get("question", ""), cfg.get("unit", ""), cfg["rule"].get("fixed", ""))), "title, question, unit and rule.fixed must be text in quotes")
    _need(_names(cfg.get("notes", [])), "notes must be a list of texts")
    _need(type(cfg["planned"]) is int and 0 < cfg["planned"] <= 10**9, "planned must be a positive number of tasks")
    s = cfg["solvers"]
    s.setdefault("challengers", []); s.setdefault("optional", []); s.setdefault("controls", {})
    s.setdefault("families", {})
    _need(all(_names(s.get(k, [])) for k in ("free", "challengers", "optional")), "solvers.free, challengers and optional must be lists of names")
    _need(isinstance(s["controls"], dict) and all(isinstance(c, str) and c and isinstance(b, str) and b for c, b in s["controls"].items()), "solvers.controls must look like { \"control\" = \"solver\" }")
    _need(isinstance(s["families"], dict) and all(isinstance(k, str) and k and _names(f) and f and len(set(f)) == len(f) for k, f in s["families"].items()), "solvers.families must look like { \"tool\" = [\"setting-1\", \"setting-2\"] }")
    named = s.get("free", []) + s["challengers"]
    _need(s.get("free") and len(set(named)) == len(named), "solvers.free must name at least one free tool, and no solver may be listed twice")
    _need(not (set(s["controls"]) & set(named)), "solvers.controls must not reuse a name from free or challengers")
    known = set(named) | set(s["controls"])
    _need(set(s["optional"]) <= known, "solvers.optional names a solver that is not listed")
    _need(set(s["free"]) - set(s["optional"]), "at least one free tool must be required, not optional")
    _need(not s["challengers"] or (set(s["challengers"]) - set(s["optional"])), "at least one challenger must be required, not optional")
    for c, b in s["controls"].items():
        _need(b in known and b != c, f"control '{c}' is compared with '{b}', which is not listed")
    _need(all(set(f) < set(s["free"]) and f"{k} (every setting)" not in set(s["free"]) for k, f in s["families"].items()), "each family must be a part of solvers.free")
    _need(cfg.get("better", "lower") in ("lower", "higher"), "better must be 'lower' or 'higher'")
    rule = cfg["rule"]
    if cfg["kind"] == "finish":
        rule.setdefault("min_open_share", 0.0)
        _need(type(rule.get("min_open")) is int and 0 < rule["min_open"] <= cfg["planned"], "a 'finish' study needs rule.min_open, a whole number from 1 to planned")
        _need(("min_solved_share" in rule) == bool(s["challengers"]), "a 'finish' study with challengers needs rule.min_solved_share, the share of the open tasks that they must finish; without challengers leave it out")
        shares = [k for k in ("min_open_share", "min_solved_share") if k in rule]
    else:
        _need(s["challengers"], "a 'score' study needs solvers.challengers")
        _need(cfg["planned"] > 1, "a 'score' study needs at least 2 planned tasks")
        g = rule.get("min_gain")
        _need(_num(g, 1e-9, 1 if lower(cfg) else HUGE) and (not lower(cfg) or g < 1), "rule.min_gain must be a share above 0: write 0.1 for 10 %")
        shares = ["min_share"]
    for key in shares:
        _need(_num(rule.get(key), 0, 1), f"rule.{key} must be a share from 0 to 1: write 0.1 for 10 %")
    rows, file = {}, path / "results.jsonl"
    _need(file.is_file(), f"{path}: no results.jsonl")
    for i, line in enumerate(file.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        try:
            r = json.loads(line); task, solver, ok = r["task"], r["solver"], r["ok"]
        except (ValueError, KeyError, TypeError) as e:
            raise StudyError(f"{file}:{i}: bad row ({e!r})")
        _need(isinstance(task, str) and task and isinstance(solver, str), f"{file}:{i}: 'task' and 'solver' must be names in quotes")
        _need(isinstance(ok, bool), f"{file}:{i}: 'ok' must be true or false")
        _need(solver in known, f"{file}:{i}: solver '{solver}' is not listed in study.toml")
        _need((task, solver) not in rows, f"{file}:{i}: second row for {task} / {solver}")
        v = r.get("value")
        if cfg["kind"] == "score" and ok:
            _need(_num(v, TINY, HUGE), f"{file}:{i}: a valid result needs a positive 'value'")
        rows[task, solver] = r
    cfg["path"], cfg["rows"] = path, rows
    return cfg


def rule_hash(cfg):
    """Fingerprint of everything that decides the verdict, except the results."""
    part = {k: cfg[k] for k in ("kind", "planned", "solvers", "rule")} | {"better": cfg.get("better", "lower")}
    return hashlib.sha256(json.dumps(part, sort_keys=True).encode()).hexdigest()


def done_tasks(cfg):
    """Tasks where every required solver has a row. Partly run tasks never count, for or against."""
    s = cfg["solvers"]; need = [x for x in s["free"] + s["challengers"] if x not in s["optional"]]
    return sorted(t for t in {t for t, _ in cfg["rows"]} if all((t, x) in cfg["rows"] for x in need))


def _best(cfg, task, solvers):
    """Best valid value, or None."""
    v = [r["value"] for x in solvers if (r := cfg["rows"].get((task, x))) and r["ok"]]
    return (min(v) if lower(cfg) else max(v)) if v else None


def lower(d):
    return d.get("better", "lower") == "lower"


def _gain(ratio, low):
    """0.1 means 10 % less than the free value, or 10 % more when higher is better."""
    return 1 - ratio if low else ratio - 1


def _solved(cfg, task, solvers):
    return any((r := cfg["rows"].get((task, x))) and r["ok"] for x in solvers)


def _mean(cfg, ratios):
    """Gain at the geometric mean of the ratios to the floor."""
    return _gain(math.exp(statistics.mean(map(math.log, ratios))), lower(cfg)) if ratios else 0.0


def ratios(cfg, tasks, free):
    """Best challenger value over the best free value, per task that a free tool finishes; None if every challenger failed."""
    out = {}
    for t in tasks:
        f, c = _best(cfg, t, free), _best(cfg, t, cfg["solvers"]["challengers"])
        if f is not None:
            out[t] = c / f if c is not None else None
    return out


def interval(cfg, values, seed=0, n=2000):
    """95 % bootstrap range of the mean gain over tasks."""
    if len(values) < 2:
        return None
    rng = random.Random(seed); m = sorted(_mean(cfg, rng.choices(values, k=len(values))) for _ in range(n))
    return m[int(.025 * n)], m[int(.975 * n) - 1]


def _finish(cfg, tasks):
    s, rule, plan = cfg["solvers"], cfg["rule"], cfg["planned"]; left = plan - len(tasks)
    opened = [t for t in tasks if not _solved(cfg, t, s["free"])]
    n, k = len(tasks), len(opened)
    checks = [dict(name="tasks left open by every free tool", value=k, need=rule["min_open"], ok=k >= rule["min_open"], fmt="n"),
              dict(name="share of tasks left open", value=k / n if n else 0, need=rule["min_open_share"], ok=bool(n) and k / n >= rule["min_open_share"] - 1e-12, fmt="%")]
    if not rule["min_open_share"]:
        checks.pop()
    can = k + left >= rule["min_open"] and (k + left) / plan >= rule["min_open_share"] - 1e-12
    must = k >= rule["min_open"] and k / plan >= rule["min_open_share"] - 1e-12
    solved = [t for t in opened if _solved(cfg, t, s["challengers"])]
    if "min_solved_share" in rule:
        q = rule["min_solved_share"]
        checks.append(dict(name="share of the open tasks that a challenger finishes", value=len(solved) / k if k else 0, need=q, ok=bool(k) and len(solved) / k >= q - 1e-12, fmt="%"))
        can = can and (len(solved) + left) / max(k + left, 1) >= q - 1e-12
        must = must and len(solved) / (k + left) >= q - 1e-12 if k else False
    controls = {c: dict(base=b, tasks=sum((t, c) in cfg["rows"] and (t, b) in cfg["rows"] for t in tasks), extra=sum((t, b) in cfg["rows"] and _solved(cfg, t, [c]) and not _solved(cfg, t, [b]) for t in tasks)) for c, b in s["controls"].items()}
    return checks, can, must, dict(open=opened, solved=solved, most_open=k + left, controls=controls,
                                   finished={x: sum(_solved(cfg, t, [x]) for t in tasks) for x in s["free"] + s["challengers"]})


def _score(cfg, tasks):
    s, rule, plan, low = cfg["solvers"], cfg["rule"], cfg["planned"], lower(cfg); left = plan - len(tasks)
    raw = ratios(cfg, tasks, s["free"]); win = [q for q in raw.values() if q is not None and _gain(q, low) > 1e-12]
    even = sum(q is not None and abs(_gain(q, low)) <= 1e-12 for q in raw.values())
    v = win + [1.0] * (len(raw) - len(win))   # a buyer keeps the free result when it is as good or better
    gains = [_gain(q, low) for q in v]; mean = _mean(cfg, v); big = sum(x >= rule["min_gain"] - 1e-12 for x in gains)
    worst = _mean(cfg, sorted(v, reverse=low)[:-1]) if len(v) > 1 else 0.0
    word = "mean saving below" if low else "mean gain over"
    checks = [dict(name=f"{word} the best free result", value=mean, need=rule["min_gain"], ok=mean >= rule["min_gain"] - 1e-12, fmt="%"),
              dict(name="the same without the best task", value=worst, need=rule["min_gain"], ok=worst >= rule["min_gain"] - 1e-12, fmt="%"),
              dict(name=f"share of tasks that {'save' if low else 'gain'} {rule['min_gain'] * 100:g}% or more", value=big / len(v) if v else 0, need=rule["min_share"], ok=bool(v) and big / len(v) >= rule["min_share"] - 1e-12, fmt="%")]
    can = left > 0 and (big + left) / max(len(v) + left, 1) >= rule["min_share"] - 1e-12 or all(c["ok"] for c in checks)
    controls = {}
    for c, b in s["controls"].items():
        d = [(_best(cfg, t, [c, b]) / _best(cfg, t, [b])) if _best(cfg, t, [c]) else 1.0 for t in tasks if _best(cfg, t, [b]) and (t, c) in cfg["rows"]]
        controls[c] = dict(base=b, tasks=len(d), extra=_mean(cfg, d))
    return checks, can, left == 0, dict(ratios=raw, better=len(win), equal=even, worse=len(raw) - len(win) - even, interval=interval(cfg, v), controls=controls, no_floor=[t for t in tasks if t not in raw])


def judge(cfg):
    r = _judge(cfg, done_tasks(cfg)); s = cfg["solvers"]; r["if_forgotten"] = {}
    r["skipped"] = sorted({t for t, _ in cfg["rows"]} - set(r["task_list"]))
    _need(r["verdict"].startswith("NO") or 2 * len(r.get("no_floor", [])) <= r["tasks"],
          f"the free tools finish only {r['tasks'] - len(r.get('no_floor', []))} of {r['tasks']} tasks, too few to compare values; use kind = \"finish\"")
    groups = {x: [x] for x in s["free"]} | {f"{k} (every setting)": v for k, v in s["families"].items()}
    for x, gone in groups.items() if len(s["free"]) > 1 else []:   # what would we have believed without this free tool?
        less = dict(cfg, solvers=dict(s, free=[y for y in s["free"] if y not in gone], optional=[y for y in s["optional"] if y not in gone]))
        q = _judge(less, r["task_list"])
        if cfg["kind"] == "score" and 2 * len(q.get("no_floor", [])) > q["tasks"]:
            r["if_forgotten"][x] = dict(verdict="UNDECIDED (too few tasks with a floor)", value=q["checks"][0]["value"], incomparable=True)
        else:
            r["if_forgotten"][x] = dict(verdict=q["verdict"], value=q["checks"][0]["value"])
    return r


def _judge(cfg, tasks):
    _need(tasks, f"{cfg['path']}: no task has a row from every required solver")
    _need(len(tasks) <= cfg["planned"], f"{len(tasks)} tasks were run but only {cfg['planned']} were planned")
    checks, can, must, extra = (_finish if cfg["kind"] == "finish" else _score)(cfg, tasks)
    ok = all(c["ok"] for c in checks); left = cfg["planned"] - len(tasks)
    if left and any((t, x) not in cfg["rows"] for t in tasks for x in cfg["solvers"]["optional"] if x not in cfg["solvers"]["controls"]):
        can, must = True, False   # a late row of an optional solver could still change a counted task
    verdict = (ROOM if must or not left else ROOM_SO_FAR) if ok else (NO_ROOM if not can or not left else NO_ROOM_SO_FAR)
    return dict(title=cfg["title"], kind=cfg["kind"], verdict=verdict, tasks=len(tasks), task_list=tasks, planned=cfg["planned"], checks=checks, question=cfg.get("question", ""),
                rule_fixed=cfg["rule"].get("fixed", "not stated"), rule_hash=rule_hash(cfg), lock=lock_state(cfg), notes=cfg.get("notes", []), **extra)


def lock(cfg, now):
    file = cfg["path"] / "rule.lock.json"
    _need(not file.exists(), f"{file} exists already; a changed rule needs a new study")
    data = dict(rule_sha256=rule_hash(cfg), rows_at_lock=len(cfg["rows"]), utc=now)
    file.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    return data


def lock_state(cfg):
    file = cfg["path"] / "rule.lock.json"
    if not file.exists():
        return "no lock file"
    try:
        d = json.loads(file.read_text(encoding="utf-8"))
        if not (isinstance(d, dict) and isinstance(d.get("rule_sha256"), str) and isinstance(d.get("utc"), str) and type(d.get("rows_at_lock")) is int and d["rows_at_lock"] >= 0):
            return "BROKEN: invalid lock file"
    except (OSError, ValueError):
        return "BROKEN: invalid lock file"
    if d["rule_sha256"] != rule_hash(cfg):
        return "BROKEN: the rule changed after it was locked"
    return f"locked {d['utc']} with {d['rows_at_lock']} results on file"


def _check_round(rnd):
    uid = lambda u: type(u) is int and 0 <= u <= 65535
    pos = lambda v: _num(v, TINY, HUGE)
    _keys(rnd, "owner_uid better min_gain tasks", "round")
    _need(uid(rnd.get("owner_uid")), "a round needs 'owner_uid', a whole number from 0")
    _need(rnd.get("better", "lower") in ("lower", "higher"), "'better' must be \"lower\" or \"higher\"")
    g = rnd.get("min_gain", 0.0)
    _need(_num(g, 0, 1 if lower(rnd) else HUGE) and (not lower(rnd) or g < 1), "'min_gain' must be from 0 up to 1" if lower(rnd) else "'min_gain' must be 0 or above")
    _need(isinstance(rnd.get("tasks"), list) and rnd["tasks"], "a round needs a list of 'tasks'")
    seen = set()
    for t in rnd["tasks"]:
        _need(isinstance(t, dict) and isinstance(t.get("task"), str) and t["task"] and t["task"] not in seen, "each task needs its own name in 'task'")
        seen.add(t["task"]); n = t["task"]; _keys(t, "task size floor entries", n)
        _need(type(t.get("size")) is int and t["size"] > 0, f"{n}: 'size' must be a whole number above 0")
        _need("floor" in t and (t["floor"] is None or pos(t["floor"])), f"{n}: 'floor' must be a number above 0, or null if no free tool finishes the task")
        _need(isinstance(t.get("entries"), list), f"{n}: 'entries' must be a list")
        for e in t["entries"]:
            _keys(e, "uid ok value", f"{n}, entry")
            _need(uid(e.get("uid")) and type(e.get("ok")) is bool, f"{n}: each entry needs a 'uid' and 'ok' true or false")
            _need(e["uid"] != rnd["owner_uid"], f"{n}: the owner UID cannot be a miner")
            _need(not e["ok"] or pos(e.get("value")), f"{n}: a valid entry needs a 'value' above 0")


def _beats(val, floor, need, low):
    """Exact comparison in decimal-string rationals so 90/100 meets 0.1 without granting slack below min_gain."""
    ve, vf, vn = fractions.Fraction(str(val)), fractions.Fraction(str(floor)), fractions.Fraction(str(need))
    if not vn:
        return ve < vf if low else ve > vf
    return ve <= vf * (1 - vn) if low else ve >= vf * (1 + vn)


def pay(rnd):
    """Turn the same floor into validator weights: a task pays its best valid entry only if that beats the floor; the rest goes to the owner UID.

    A tie goes to the entry listed first, so list entries in the order they were sealed: a copy then earns nothing."""
    _check_round(rnd)
    low, need, W = lower(rnd), rnd.get("min_gain", 0.0), 65535
    owner, tasks = rnd["owner_uid"], rnd["tasks"]
    total, won, why = sum(t["size"] for t in tasks), {}, []
    for t in tasks:
        good = [(e["value"] if low else -e["value"], i, e) for i, e in enumerate(t["entries"]) if e["ok"]]
        if not good:
            why.append((t["task"], None, "no valid entry")); continue
        e, f = min(good)[2], t["floor"]
        if f is not None and not _beats(e["value"], f, need, low):
            why.append((t["task"], None, "does not beat the free floor")); continue
        won[e["uid"]] = won.get(e["uid"], 0) + t["size"]; why.append((t["task"], e["uid"], "paid"))
    w = {u: W * x // total for u, x in sorted(won.items())}
    why = [(t, u, x if u is None or w[u] else "won, but the share rounds to zero") for t, u, x in why]
    w = {u: x for u, x in w.items() if x}
    rem = W - sum(w.values())
    if rem:
        w[owner] = rem
    return dict(uids=list(w), weights=list(w.values()), why=why)
