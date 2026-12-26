import contextlib, io, json, pathlib, random, tempfile, unittest
from freefloor import core, cli

ROOT = pathlib.Path(__file__).resolve().parents[1]
FINISH = 'title="t"\nkind="finish"\nplanned={planned}\n[solvers]\nfree=["a","b"]\nchallengers=["c"]\n[rule]\nmin_open={open}\nmin_open_share={share}\n'
SCORE = 'title="t"\nkind="score"\nbetter="{better}"\nplanned={planned}\n[solvers]\nfree=["a","b"]\nchallengers=["c"]\n[rule]\nmin_gain=0.1\nmin_share=0.5\n'


def study(toml, rows):
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "study.toml").write_text(toml)
    (d / "results.jsonl").write_text("".join(json.dumps(dict(task=t, solver=s, ok=ok, value=v)) + "\n" for t, s, ok, v in rows))
    return d


def finish(pattern, planned, opened, share=0.0):
    """pattern: per task a string of the solvers that finish it."""
    rows = [(f"t{i}", s, s in p, None) for i, p in enumerate(pattern) for s in "abc"]
    return core.judge(core.load(study(FINISH.format(planned=planned, open=opened, share=share), rows)))


def score(table, planned=None, better="lower"):
    rows = [(f"t{i}", s, v is not None, v) for i, r in enumerate(table) for s, v in zip("abc", r)]
    return core.judge(core.load(study(SCORE.format(planned=planned or len(table), better=better), rows)))


class Finish(unittest.TestCase):
    def test_room(self):
        self.assertEqual(finish(["", "", "c", "a"], 4, 3)["verdict"], core.ROOM)

    def test_stops_early_only_when_the_rule_cannot_be_met(self):
        self.assertEqual(finish(["a", "b", ""], 6, 5)["verdict"], core.NO_ROOM)       # 1 open + 3 left < 5
        self.assertEqual(finish(["a", "b", ""], 7, 5)["verdict"], core.NO_ROOM_SO_FAR)  # 1 open + 4 left = 5

    def test_early_verdict_never_contradicts_the_full_run(self):
        rng = random.Random(1)
        for _ in range(300):
            n = rng.randint(2, 9); p = ["".join(s for s in "abc" if rng.random() < .4) for _ in range(n)]
            o, share = rng.randint(1, n), rng.choice([0.0, .25, .5]); full = finish(p, n, o, share)["verdict"]
            for k in range(1, n):
                early = finish(p[:k], n, o, share)["verdict"]
                if early in (core.ROOM, core.NO_ROOM):
                    self.assertEqual(early, full, (p, k, o, share))

    def test_forgotten_tool_is_reported(self):
        r = finish(["a", "a", "a", "b"], 4, 3)
        self.assertEqual(r["verdict"], core.NO_ROOM)
        self.assertEqual(r["if_forgotten"]["a"], {"verdict": core.ROOM, "value": 3})


class Score(unittest.TestCase):
    def test_floor_is_the_best_of_all_free_tools(self):
        r = score([(100, 80, 80)] * 4)
        self.assertEqual((r["verdict"], round(r["checks"][0]["value"], 9)), (core.NO_ROOM, 0))
        self.assertAlmostEqual(r["if_forgotten"]["b"]["value"], .2)

    def test_one_lucky_task_is_not_room(self):
        self.assertEqual(score([(100, 100, 1)] + [(100, 100, 100)] * 5)["verdict"], core.NO_ROOM)

    def test_higher_is_better(self):
        self.assertEqual(score([(50, 80, 100)] * 4, better="higher")["verdict"], core.ROOM)

    def test_failed_challenger_counts_as_no_gain(self):
        self.assertEqual(score([(100, 100, None)] * 3 + [(100, 100, 50)])["checks"][2]["value"], .25)

    def test_partly_run_tasks_do_not_count(self):
        d = study(SCORE.format(planned=2, better="lower"), [("t0", s, True, 10) for s in "abc"] + [("t1", "c", True, 1)])
        self.assertEqual(core.judge(core.load(d))["tasks"], 1)


class Input(unittest.TestCase):
    def bad(self, rows, toml=SCORE.format(planned=1, better="lower")):
        with self.assertRaises(core.StudyError):
            core.judge(core.load(study(toml, rows)))

    def test_bad_rows_are_refused(self):
        self.bad([("t", "unknown", True, 1)]); self.bad([("t", "a", True, 1)] * 2); self.bad([("t", "a", True, -1)])
        self.bad([("t", "a", True, float("nan"))]); self.bad([("t", "a", "yes", 1)]); self.bad([])

    def test_bad_rules_are_refused(self):
        good = SCORE.format(planned=1, better="lower"); rows = [("t", s, True, 1) for s in "abc"]
        for old, new in (("0.1", "10"), ('"lower"', '"low"'), ("[rule]", 'controls={x="nope"}\n[rule]'), ("min_share", "min_shares"), ('["c"]', '["a"]'), ('"score"', '"scor"')):
            self.assertIn(old, good); self.bad(rows, good.replace(old, new))

    def test_more_tasks_than_planned_is_refused(self):
        self.bad([(f"t{i}", s, True, 1) for i in range(2) for s in "abc"])


class Lock(unittest.TestCase):
    def test_changed_rule_is_flagged(self):
        d = study(SCORE.format(planned=1, better="lower"), [("t", s, True, 1) for s in "abc"]); cfg = core.load(d); core.lock(cfg, "now")
        self.assertIn("locked now", core.judge(core.load(d))["lock"])
        (d / "study.toml").write_text(SCORE.format(planned=1, better="lower").replace("0.1", "0.05"))
        self.assertIn("BROKEN", core.judge(core.load(d))["lock"])
        with self.assertRaises(core.StudyError):
            core.lock(core.load(d), "later")


class Pay(unittest.TestCase):
    def rnd(self, tasks, **k): return core.pay(dict(owner_uid=0, tasks=tasks, **k))
    def task(self, floor, *e, size=1): return dict(task=f"t{size}", size=size, floor=floor, entries=[dict(uid=u, ok=ok, value=v) for u, ok, v in e])

    def test_reseller_earns_nothing(self):
        self.assertEqual(self.rnd([self.task(100, (5, True, 100))]) | {"why": 0}, {"uids": [0], "weights": [65535], "why": 0})

    def test_invalid_entry_never_wins_and_rest_goes_to_owner(self):
        r = self.rnd([self.task(100, (5, False, 1), (6, True, 80)), self.task(None, size=3)], min_gain=.1)
        self.assertEqual(dict(zip(r["uids"], r["weights"])), {6: 65535 // 4, 0: 65535 - 65535 // 4})

    def test_splitting_into_more_uids_never_pays_more(self):
        rng = random.Random(2)
        for _ in range(200):
            f, v = rng.randint(50, 100), [rng.randint(40, 100) for _ in range(4)]
            one = self.rnd([self.task(f, (1, True, min(v)))]); many = self.rnd([self.task(f, *[(i + 1, True, x) for i, x in enumerate(v)])])
            self.assertEqual(sum(one["weights"][:-1]), sum(many["weights"][:-1])); self.assertEqual(sum(many["weights"]), 65535)


    def test_bad_rounds_are_refused(self):
        t = self.task(100, (1, True, 50)); ok = dict(owner_uid=0, tasks=[t]); e = t["entries"][0]
        self.assertEqual(core.pay(ok)["uids"], [1, 0])
        for bad in ([], {}, dict(ok, better="Lower"), dict(ok, min_gain=2), dict(ok, tasks=[]), dict(ok, tasks=[t, t]), dict(ok, tasks=[dict(t, floor=0)]), dict(ok, tasks=[dict(t, size=1.5)]),
                    *(dict(ok, tasks=[dict(t, entries=[dict(e, **x)])]) for x in (dict(ok="false"), dict(value=float("nan")), dict(value="50"), dict(value=-1), dict(uid=-1), dict(uid=70000)))):
            with self.assertRaises(core.StudyError, msg=bad):
                core.pay(bad)


class Shipped(unittest.TestCase):
    """The numbers in the README come from these files."""
    def test_studies(self):
        want = {"boards-as-routed": (core.NO_ROOM_SO_FAR, 26), "boards-with-clean-up": (core.NO_ROOM_SO_FAR, 26), "boards-ground-cap": (core.NO_ROOM, 17), "quantum-first-try": (core.NO_ROOM, 26), "quantum-fair": (core.NO_ROOM, 26)}
        for name, (v, n) in want.items():
            r = core.judge(core.load(ROOT / "studies" / name)); self.assertEqual((r["verdict"], r["tasks"]), (v, n), name)

    def test_command_line(self):
        d = tempfile.mkdtemp(); out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            self.assertEqual(cli.main(["check", str(ROOT / "studies/quantum-fair")]), 1)
            self.assertEqual(cli.main(["check", d]), 2)
            self.assertEqual(cli.main(["init", d + "/new"]), 0); self.assertEqual(cli.main(["lock", d + "/new"]), 0)
            self.assertEqual(cli.main(["check", d + "/new"]), 2)
            self.assertEqual(cli.main(["report", str(ROOT / "studies/boards-ground-cap"), "-o", d + "/r.html"]), 0)
        with contextlib.redirect_stdout(io.StringIO()) as pay:
            self.assertEqual(cli.main(["pay", str(ROOT / "examples/round.json")]), 0)
        self.assertEqual(json.loads(pay.getvalue())["weights"], [20479, 10922, 34134])
        self.assertNotIn("Traceback", out.getvalue())


if __name__ == "__main__":
    unittest.main()
