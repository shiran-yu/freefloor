"""Command line: freefloor init | lock | check | report | pay"""
import argparse, datetime, json, pathlib, sys
from . import __version__, core, page

EXIT = {core.ROOM: 0, core.ROOM_SO_FAR: 3, core.NO_ROOM_SO_FAR: 3, core.NO_ROOM: 1}
HEAD = '''title = "My commodity"
question = "{question}"
kind = "{kind}"
{extra}planned = 20          # how many tasks you will run; the verdict stays open until then or until it cannot change

[solvers]
free = ["free-tool-a", "free-tool-b"]     # every free tool a miner could simply resell, with fair settings
'''
TEMPLATE = {"score": HEAD.format(kind="score", question="Do challengers beat the best free tool?", extra='better = "lower"      # or "higher"\nunit = "cost"\n') + '''challengers = ["my-miner"]                # honest solvers that are not public
# controls = { "free-tool-a-10x-time" = "free-tool-a" }   # is the gain only more compute?

[rule]
fixed = "say when, for example: before any result"
min_gain = 0.10       # mean saving below the free floor, also without the best task
min_share = 0.5       # share of tasks that save min_gain or more
''', "finish": HEAD.format(kind="finish", question="How many tasks can no free tool finish?", extra="") + '''challengers = ["my-miner"]                # leave out, with min_solved_share, to count only the open tasks

[rule]
fixed = "say when, for example: before any result"
min_open = 10             # tasks that every free tool fails
min_open_share = 0.3333   # share of all tasks that is
min_solved_share = 0.3333 # share of those open tasks that a challenger must finish
'''}


def num(v, fmt):
    return f"{v:.1%}" if fmt == "%" else f"{v:g}"


def text(r):
    out = [f"{r['title']}"] + ["  WARNING  the rule was changed after it was locked"] * broken(r) + [f"  VERDICT  {r['verdict']}   ({r['tasks']} of {r['planned']} planned tasks)"]
    for c in r["checks"]:
        out.append(f"  {'pass' if c['ok'] else 'FAIL'}  {c['name']}: {num(c['value'], c['fmt'])}  (needs {num(c['need'], c['fmt'])})")
    if r["kind"] == "finish" and r["tasks"] < r["planned"]:
        out.append(f"  bound    at most {r['most_open']} tasks can end up open")
    if "better" in r:
        out.append(f"  tasks    better {r['better']}, equal {r['equal']}, worse {r['worse']}; equal and worse count as 0, because a buyer keeps the free result")
    if r.get("no_floor"):
        out.append(f"  note     no free tool finishes {len(r['no_floor'])} tasks; they are left out of the savings (use kind = \"finish\" to judge them)")
    if r.get("interval"):
        out.append(f"  range    {r['interval'][0]:.1%} to {r['interval'][1]:.1%} (95 % bootstrap over tasks)")
    for x, q in r["if_forgotten"].items():
        v = num(q["value"], r["checks"][0]["fmt"])
        out.append(f"  without  {x}: {v} -> {q['verdict']}{'   <- would flip the verdict' if flips(r, q) else ''}")
    for c, d in r["controls"].items():
        out.append(f"  control  {c}: not run yet" if not d["tasks"] else f"  control  {c} adds {num(d['extra'], 'n' if r['kind'] == 'finish' else '%')} over {d['base']} on {d['tasks']} tasks")
    if r["skipped"]:
        out.append(f"  skipped  {len(r['skipped'])} partly run: {', '.join(r['skipped'][:5])}{' ...' * (len(r['skipped']) > 5)} (a required solver has no line)")
    return "\n".join(out + [f"  rule     fixed {r['rule_fixed']}; {r['lock']}"])


def lines(d):
    """JSON with one key per line."""
    return "{" + ",\n ".join(f"{json.dumps(k)}: {json.dumps(v)}" for k, v in d.items()) + "}"


def broken(r):
    return r["lock"].startswith("BROKEN")


def flips(r, q):
    return not q.get("incomparable") and r["verdict"].startswith("NO") != q["verdict"].startswith("NO")


def main(argv=None):
    a = argparse.ArgumentParser(prog="freefloor", description="Is there room for miners above the best free tools?")
    a.add_argument("--version", action="version", version=__version__); sub = a.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init", help="write a study template"); p.add_argument("study"); p.add_argument("--kind", choices=["score", "finish"], default="score")
    p = sub.add_parser("lock", help="fingerprint the rule before you have results"); p.add_argument("study")
    p = sub.add_parser("check", help="judge studies; exit 0 room, 1 no room, 3 not decided, 2 error"); p.add_argument("study", nargs="+"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("report", help="write one static HTML page"); p.add_argument("study", nargs="+"); p.add_argument("-o", default="report.html")
    p = sub.add_parser("pay", help="turn a round into validator weights that pay only above the free floor"); p.add_argument("round")
    o = a.parse_args(argv)
    try:
        if o.cmd == "init":
            d = pathlib.Path(o.study)
            if (d / "study.toml").exists():
                raise core.StudyError(f"{d}/study.toml exists already")
            d.mkdir(parents=True, exist_ok=True); (d / "study.toml").write_text(TEMPLATE[o.kind], encoding="utf-8"); (d / "results.jsonl").touch()
            print(f"Wrote {d}/study.toml. Edit the rule, then: freefloor lock {d}"); return 0
        if o.cmd == "lock":
            cfg = core.load(o.study)
            d = core.lock(cfg, datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
            print(lines(d))
            if d["rows_at_lock"]:
                print(f"note: {d['rows_at_lock']} results were on file already, and every check will say so", file=sys.stderr)
            return 0
        if o.cmd == "pay":
            print(lines(core.pay(json.loads(pathlib.Path(o.round).read_text(encoding="utf-8"))))); return 0
        res = [core.judge(core.load(s)) for s in o.study]
        if o.cmd == "report":
            pathlib.Path(o.o).write_text(page.html(res), encoding="utf-8"); print(f"Wrote {o.o}")
            if any(map(broken, res)):
                print("error: a rule was changed after it was locked, so its verdict does not count", file=sys.stderr); return 2
            return 0
        print(json.dumps(res, indent=1) if o.json else "\n\n".join(map(text, res)))
        if any(broken(r) for r in res):
            raise core.StudyError("a rule was changed after it was locked, so its verdict does not count")
        return max((EXIT[r["verdict"]] for r in res), key=[0, 3, 1].index)
    except Exception as e:   # exit code 1 must always mean NO ROOM
        print(f"error: {e}" if isinstance(e, (OSError, ValueError)) and str(e) else f"error: bad input: {e!r}", file=sys.stderr); return 2
