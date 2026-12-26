import contextlib, io, json, pathlib, random, tempfile, unittest
from freefloor import core, cli, page

TMP, COUNT = tempfile.TemporaryDirectory(), 0
ROOT = pathlib.Path(__file__).resolve().parents[1]
FINISH = 'title="t"\nkind="finish"\nplanned={planned}\n[solvers]\nfree=["a","b"]\nchallengers=["c"]\n[rule]\nmin_open={open}\nmin_open_share={share}\nmin_solved_share={solved}\n'
SCORE = 'title="t"\nkind="score"\nbetter="{better}"\nplanned={planned}\n[solvers]\nfree=["a","b"]\nchallengers=["c"]\n[rule]\nmin_gain=0.1\nmin_share=0.5\n'


def study(toml, rows):
    global COUNT
    COUNT += 1; d = pathlib.Path(TMP.name) / str(COUNT); d.mkdir()
    (d / "study.toml").write_text(toml)
    (d / "results.jsonl").write_text("".join(json.dumps(dict(task=t, solver=s, ok=ok, value=v)) + "\n" for t, s, ok, v in rows))
    return d


def finish(pattern, planned, opened, share=0.0, solved=0.0):
    """pattern: per task a string of the solvers that finish it."""
    rows = [(f"t{i}", s, s in p, None) for i, p in enumerate(pattern) for s in "abc"]
    return core.judge(core.load(study(FINISH.format(planned=planned, open=opened, share=share, solved=solved), rows)))


def score(table, planned=None, better="lower"):
    rows = [(f"t{i}", s, v is not None, v) for i, r in enumerate(table) for s, v in zip("abc", r)]
    return core.judge(core.load(study(SCORE.format(planned=planned or len(table), better=better), rows)))


class Finish(unittest.TestCase):
    def test_room(self):
        self.assertEqual(finish(["", "", "c", "a"], 4, 3)["verdict"], core.ROOM)

    def test_stops_early_only_when_the_rule_cannot_be_met(self):
        self.assertEqual(finish(["a", "b", ""], 6, 5)["verdict"], core.NO_ROOM)       # 1 open + 3 left < 5
        self.assertEqual(finish(["a", "b", ""], 7, 5)["verdict"], core.NO_ROOM_SO_FAR)  # 1 open + 4 left = 5

    def test_challengers_must_finish_open_tasks(self):
        self.assertEqual(finish(["", "", "c"], 3, 3, solved=.5)["verdict"], core.NO_ROOM)
        self.assertEqual(finish(["", "c", "c"], 3, 3, solved=.5)["verdict"], core.ROOM)

    def test_early_verdict_never_contradicts_the_full_run(self):
        rng = random.Random(1)
        for _ in range(300):
            n = rng.randint(2, 9); p = ["".join(s for s in "abc" if rng.random() < .4) for _ in range(n)]
            o, share, q = rng.randint(1, n), rng.choice([0.0, .25, .5]), rng.choice([0.0, .34, .5]); full = finish(p, n, o, share, q)["verdict"]
            for k in range(1, n):
                early = finish(p[:k], n, o, share, q)["verdict"]
                if early in (core.ROOM, core.NO_ROOM):
                    self.assertEqual(early, full, (p, k, o, share, q))

    def test_forgotten_tool_is_reported(self):
        r = finish(["a", "a", "a", "b"], 4, 3)
        self.assertEqual(r["verdict"], core.NO_ROOM)
        self.assertEqual(r["if_forgotten"]["a"], {"verdict": core.ROOM, "value": 3})
        d = study('title="opt"\nkind="finish"\nplanned=2\n[solvers]\nfree=["a","b"]\noptional=["b"]\n[rule]\nmin_open=1\n', [("t0", "a", False, None)])
        self.assertEqual(core.judge(core.load(d))["if_forgotten"]["b"], {"verdict": core.ROOM, "value": 1})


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


    def test_ten_percent_more_is_ten_percent_when_higher_is_better(self):
        r = score([(100, 90, 110)] * 6, better="higher"); self.assertEqual(r["verdict"], core.ROOM)
        self.assertAlmostEqual(r["checks"][0]["value"], .1)

    def test_losses_count_as_zero_and_are_shown(self):
        r = score([(100, 100, 50), (100, 100, 100), (100, 100, 400), (100, 100, None)])
        self.assertEqual((r["better"], r["equal"], r["worse"]), (1, 1, 2)); self.assertAlmostEqual(r["checks"][0]["value"], 1 - .5 ** .25)

    def test_room_needs_a_free_result_on_most_tasks(self):
        with self.assertRaisesRegex(core.StudyError, "only 2 of 8"):
            score([(100, 100, 80)] * 2 + [(None, None, None)] * 6)
        r = score([(100, None, 50)] * 4)
        self.assertEqual(r["verdict"], core.ROOM)
        self.assertTrue(r["if_forgotten"]["a"].get("incomparable"))
        self.assertFalse(cli.flips(r, r["if_forgotten"]["a"]))

    def test_partly_run_tasks_are_named(self):
        d = study(SCORE.format(planned=3, better="lower"), [(t, s, True, 10) for t in "xy" for s in "abc"] + [("z", "a", True, 1)])
        self.assertEqual(core.judge(core.load(d))["skipped"], ["z"]); self.assertIn("1 partly run: z", cli.text(core.judge(core.load(d))))


class Early(unittest.TestCase):
    def test_final_verdict_survives_any_completion(self):
        """Random studies of both kinds: tasks arrive in order, one free tool may be optional and late."""
        rng = random.Random(3); early = 0
        for _ in range(500):
            n, kind = rng.randint(2, 6), rng.choice(["finish", "score"]); better = rng.choice(["lower", "higher"])
            toml = FINISH.format(planned=n, open=rng.randint(1, n), share=rng.choice([0.0, .3, .5]), solved=rng.choice([0.0, .34, .5])) if kind == "finish" else SCORE.format(planned=n, better=better)
            if rng.random() < .4:
                toml = toml.replace("[rule]", 'optional=["b"]\n[rule]')
            rows = [(f"t{i}", s, rng.random() < (.4 if kind == "finish" else .9), rng.choice([80, 90, 100, 110])) for i in range(n) for s in "abc"]
            late = lambda i, row: i // 3 + rng.choice([0, 0, 2, n]) * ("optional" in toml and row[1] == "b")
            rows = [x for _, _, x in sorted((late(i, x), i, x) for i, x in enumerate(rows))]; cut = rng.randint(1, len(rows) - 1)
            try:
                first = core.judge(core.load(study(toml, rows[:cut])))["verdict"]
            except core.StudyError:
                continue
            if first in (core.ROOM, core.NO_ROOM) and len({t for t, *_ in rows[:cut]}) < n:
                early += 1
                self.assertEqual(first, core.judge(core.load(study(toml, rows)))["verdict"], (toml, rows, cut))
        self.assertGreater(early, 50)


class Input(unittest.TestCase):
    def bad(self, rows, toml=SCORE.format(planned=2, better="lower")):
        with self.assertRaises(core.StudyError):
            core.judge(core.load(study(toml, rows)))

    def test_bad_rows_are_refused(self):
        self.bad([("t", "unknown", True, 1)]); self.bad([("t", "a", True, 1)] * 2); self.bad([("t", "a", True, -1)]); self.bad([("t", "a", True, 10 ** 400)]); self.bad([("t", "a", True, 1e-320)])
        self.bad([("t", "a", True, float("nan"))]); self.bad([("t", "a", "yes", 1)]); self.bad([(None, "a", True, 1)]); self.bad([(1, "a", True, 1)]); self.bad([])

    def test_bad_rules_are_refused(self):
        good = SCORE.format(planned=2, better="lower"); rows = [("t", s, True, 1) for s in "abc"]
        for old, new in (("0.1", "10"), ('"lower"', '"low"'), ("[rule]", 'controls={x="nope"}\n[rule]'), ("[rule]", 'controls={b="a"}\n[rule]'), ("[rule]", 'controls={x="x"}\n[rule]'), ("[rule]", 'families={e=[]}\n[rule]'), ("[rule]", 'optional=["c"]\n[rule]'), ("min_share", "min_shares"), ('["c"]', '["a"]'), ('"score"', '"scor"'), ("0.1", "0"), ("0.1", "1.0"), ("0.1", "nan"), ("0.1", "true"), ("planned=2", "planned=true"), ("planned=2", f"planned={10**12}"), ('better="lower"', 'beter="lower"'), ('better="lower"', 'better="lower"\nunit=123'), ("[solvers]", 'tasks=["t"]\n[solvers]'), ("min_share=0.5", 'min_share=0.5\nbetter="higher"'), ("min_share=0.5", "min_share=0.5\nfixed=2026-12-25"), ('free=["a","b"]', 'free="a"'), ('title="t"', 'title="t"\nnotes="hello"'), ('["a","b"]', '["a","a"]'), ("[rule]", 'optional=["a","b"]\n[rule]')):
            self.assertIn(old, good); self.bad(rows, good.replace(old, new))
        # higher-is-better allows min_gain >= 1.0 and fractional labels do not truncate
        d = study(SCORE.format(planned=2, better="higher").replace("0.1", "1.5"), [(f"t{i}", s, True, v) for i in range(2) for s, v in zip("abc", (10, 10, 30))])
        self.assertEqual(core.judge(core.load(d))["verdict"], core.ROOM)
        d2 = study(SCORE.format(planned=2, better="lower").replace("0.1", "0.025"), [(f"t{i}", s, True, v) for i in range(2) for s, v in zip("abc", (100, 100, 90))])
        self.assertIn("2.5%", core.judge(core.load(d2))["checks"][2]["name"])

    def test_bad_finish_rules_are_refused(self):
        good = FINISH.format(planned=2, open=1, share=0.0, solved=0.3); rows = [("t", s, True, None) for s in "abc"]
        for old, new in (("min_solved_share=0.3", ""), ("=0.3", "=33.3"), ("=0.3", '="0.3"'), ("min_open=1", "min_open=0"), ("min_open=1", "min_open=3"), ('challengers=["c"]', 'controls={c="a"}')):
            self.assertIn(old, good); self.bad(rows, good.replace(old, new))

    def test_more_tasks_than_planned_is_refused(self):
        self.bad([(f"t{i}", s, True, 1) for i in range(3) for s in "abc"])


class Lock(unittest.TestCase):
    def test_changed_rule_is_flagged(self):
        toml = SCORE.format(planned=2, better="lower")
        d = study(toml, [(t, s, True, 1) for t in "xy" for s in "abc"]); core.lock(core.load(d), "now")
        self.assertIn("locked now", core.judge(core.load(d))["lock"])
        (d / "study.toml").write_text(toml.replace("0.1", "0.05"))
        self.assertIn("BROKEN", core.judge(core.load(d))["lock"])
        self.assertIn("does not count", page.html([core.judge(core.load(d))]))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(cli.main(["check", str(d)]), 2); self.assertEqual(cli.main(["report", str(d), "-o", str(d / "r.html")]), 2)
        self.assertIn("changed after it was locked", err.getvalue())
        (d / "rule.lock.json").write_text("[]")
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

    def test_exact_gain_is_paid(self):
        for need, value in ((.1, 90), (.2, 80), (.3, 70)):
            self.assertEqual(self.rnd([self.task(100, (1, True, value))], min_gain=need)["uids"], [1], value)
        self.assertEqual(self.rnd([self.task(100, (1, True, 90.00000000008))], min_gain=.1)["uids"], [0])
        self.assertEqual(self.rnd([self.task(1.0, (1, True, 1.0 - 8e-13))], min_gain=5e-13)["uids"], [1])
        self.assertEqual(self.rnd([self.task(10, (1, True, 25))], better="higher", min_gain=1.0)["uids"], [1])

    def test_copy_of_a_sealed_entry_earns_nothing(self):
        self.assertEqual(self.rnd([self.task(100, (4, True, 80), (3, True, 80))])["uids"], [4])

    def test_share_that_rounds_to_zero_is_not_called_paid(self):
        r = self.rnd([self.task(None, (7, True, 1)), self.task(None, size=100000)])
        self.assertEqual((r["uids"], r["why"][0][2]), ([0], "won, but the share rounds to zero"))

    def test_splitting_into_more_uids_never_pays_more(self):
        rng = random.Random(2)
        for _ in range(200):
            f, v = rng.randint(50, 100), [rng.randint(40, 100) for _ in range(4)]
            one = self.rnd([self.task(f, (1, True, min(v)))]); many = self.rnd([self.task(f, *[(i + 1, True, x) for i, x in enumerate(v)])])
            m = lambda r: sum(w for u, w in zip(r["uids"], r["weights"]) if u != 0)
            self.assertEqual(m(one), m(many)); self.assertEqual(sum(many["weights"]), 65535)


    def test_bad_rounds_are_refused(self):
        t = self.task(100, (1, True, 50)); ok = dict(owner_uid=0, tasks=[t]); e = t["entries"][0]
        self.assertEqual(core.pay(ok)["uids"], [1])
        for bad in ([], {}, dict(ok, better="Lower"), dict(ok, beter="higher"), dict(ok, min_gian=.1), dict(ok, tasks=[dict(t, flor=1)]), dict(ok, min_gain=2), dict(ok, min_gain=1.0), dict(ok, tasks=[]), dict(ok, tasks=[t, t]), dict(ok, tasks=[dict(t, task="")]), dict(ok, tasks=[dict(t, floor=0)]), dict(ok, tasks=[dict(t, size=1.5)]),
                    *(dict(ok, tasks=[dict(t, entries=[dict(e, **x)])]) for x in (dict(ok="false"), dict(value=float("nan")), dict(value="50"), dict(value=-1), dict(uid=-1), dict(uid=70000), dict(uid=0), dict(value=10 ** 400)))):
            with self.assertRaises(core.StudyError, msg=bad):
                core.pay(bad)


class Shipped(unittest.TestCase):
    """The numbers in the README come from these files."""
    def test_studies(self):
        want = {"boards-as-routed": (core.NO_ROOM_SO_FAR, 26), "boards-with-clean-up": (core.NO_ROOM_SO_FAR, 26), "boards-ground-cap": (core.NO_ROOM, 17), "quantum-first-try": (core.NO_ROOM, 26), "quantum-fair": (core.NO_ROOM, 26)}
        for name, (v, n) in want.items():
            r = core.judge(core.load(ROOT / "studies" / name)); self.assertEqual((r["verdict"], r["tasks"]), (v, n), name)

    def test_command_line(self):
        d = tempfile.mkdtemp(dir=TMP.name); out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            self.assertEqual(cli.main(["check", str(ROOT / "studies/quantum-fair")]), 1)
            self.assertEqual(cli.main(["check", d]), 2)
            deep = study(SCORE.format(planned=2, better="lower"), []); (deep / "results.jsonl").write_text("[" * 200000)
            self.assertEqual(cli.main(["check", str(deep)]), 2)
            self.assertEqual(cli.main(["init", d + "/open", "--kind", "finish"]), 0); self.assertEqual(cli.main(["lock", d + "/open"]), 0)
            self.assertEqual(cli.main(["init", d + "/new"]), 0); self.assertEqual(cli.main(["lock", d + "/new"]), 0)
            self.assertEqual(cli.main(["check", d + "/new"]), 2)
            self.assertEqual(cli.main(["report", str(ROOT / "studies/boards-ground-cap"), "-o", d + "/r.html"]), 0)
        with contextlib.redirect_stdout(io.StringIO()) as pay:
            self.assertEqual(cli.main(["pay", str(ROOT / "examples/round.json")]), 0)
        self.assertEqual(json.loads(pay.getvalue())["weights"], [20479, 10922, 34134])
        self.assertNotIn("Traceback", out.getvalue())


if __name__ == "__main__":
    unittest.main()
