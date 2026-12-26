"""One static HTML page: the verdict of each study, and what we would have believed without each free tool."""
from html import escape as e

CSS = """
:root{--bg:#fff;--ink:#191919;--ink2:#666;--line:#e4e4e4;--bar:#257de0;--good:#0aac23;--bad:#dc3c3d}
@media(prefers-color-scheme:dark){:root{--bg:#191919;--ink:#efefef;--ink2:#9c9c9c;--line:#383838;--bar:#338ced}}
*{box-sizing:border-box}body{margin:0 auto;max-width:860px;padding:40px 24px;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,sans-serif}
h1{font-size:30px;line-height:1.2;margin:0 0 8px}h2{font-size:21px;margin:0}p{margin:6px 0}.q,.n,li{color:var(--ink2)}section{border-top:1px solid var(--line);padding:28px 0}
.v{font-weight:650;margin:14px 0 4px}.v i{font-style:normal;margin-right:6px}.v .g{color:var(--good)}.v .b{color:var(--bad)}
h3{font-size:14px;margin:22px 0 26px}.c{position:relative;margin-left:270px;margin-right:56px}.r{position:relative;height:30px}.r span{position:absolute;right:calc(100% + 12px);width:258px;text-align:right;font-size:14px;line-height:18px;top:6px;white-space:nowrap}
.r b{position:absolute;left:0;top:6px;height:18px;background:var(--bar);border-radius:0 4px 4px 0;min-width:1px}.r:hover b{filter:brightness(1.12)}.r em{position:absolute;top:6px;font-style:normal;font-size:14px;line-height:18px;padding:0 6px;background:var(--bg)}
.t{position:absolute;top:-4px;bottom:0;border-left:1.5px dashed var(--ink2)}.t u{position:absolute;top:-19px;transform:translateX(-50%);text-decoration:none;font-size:12px;color:var(--ink2);white-space:nowrap}
table{border-collapse:collapse;font-size:14px;margin:10px 0;width:100%}td,th{text-align:left;padding:5px 10px 5px 0;border-bottom:1px solid var(--line)}summary{cursor:pointer;font-size:14px;margin-top:16px}ul{padding-left:18px;font-size:14px}
@media(max-width:620px){.c{margin-left:0}.r{height:48px}.r span{position:static;display:block;text-align:left;width:auto}.r b,.r em{top:22px}}
"""


def num(v, fmt):
    return f"{v:.1%}" if fmt == "%" else f"{v:g}"


def mark(verdict):
    return '<i class="b">&#10005;</i>' if verdict.startswith("NO") else '<i class="g">&#10003;</i>'


def chart(r):
    main = r["checks"][0]; f, need = main["fmt"], main["need"]
    rows = [("all free tools counted", main["value"], r["verdict"])] + [(f"without {x}", q["value"], q["verdict"]) for x, q in r["if_forgotten"].items()]
    top = max([v for _, v, _ in rows] + [need]) * 1.08 or 1
    bars = "".join(f'<div class="r" title="{e(n)}: {num(v, f)}, verdict {x}"><span>{e(n)}</span><b style="width:{100 * v / top:.2f}%"></b><em style="left:{100 * v / top:.2f}%">{num(v, f)}</em></div>' for n, v, x in rows)
    head = f"{main['name'][0].upper()}{main['name'][1:]}, and what we would have seen without each tool"
    return f'<h3>{e(head)}</h3><div class="c">{bars}<div class="t" style="left:{100 * need / top:.2f}%"><u>needs {num(need, f)}</u></div></div>'


def section(r):
    checks = "".join(f"<tr><td>{e(c['name'])}</td><td>{num(c['value'], c['fmt'])}</td><td>{num(c['need'], c['fmt'])}</td><td>{'pass' if c['ok'] else 'fail'}</td></tr>" for c in r["checks"])
    tools = "".join(f"<tr><td>without {e(x)}</td><td>{num(q['value'], r['checks'][0]['fmt'])}</td><td></td><td>{q['verdict']}</td></tr>" for x, q in r["if_forgotten"].items())
    fmt = "n" if r["kind"] == "finish" else "%"
    ctl = "".join(f"<li>Control {e(c)}: " + (f"adds {num(d['extra'], fmt)} over {e(d['base'])} on {d['tasks']} tasks" if d["tasks"] else "not run yet") + ".</li>" for c, d in r["controls"].items())
    failed = "; ".join(f"{c['name']} is {num(c['value'], c['fmt'])}, needs {num(c['need'], c['fmt'])}" for c in r["checks"] if not c["ok"])
    flip = [x for x, q in r["if_forgotten"].items() if not q.get("incomparable") and q["verdict"].startswith("NO") != r["verdict"].startswith("NO")]
    lesson = f"<p>Forget {' or '.join(map(e, flip))} and the verdict flips.</p>" if flip else ""
    if "better" in r:
        lesson += f"<p class=n>Challengers are better on {r['better']} tasks, equal on {r['equal']}, worse on {r['worse']}. Equal and worse count as 0, because a buyer keeps the free result.</p>"
    if r["skipped"]:
        lesson += f"<p class=n>Not counted, because only partly run: {len(r['skipped'])}.</p>"
    if r.get("interval"):
        lesson += f"<p class=n>95 % bootstrap range over tasks: {r['interval'][0]:.1%} to {r['interval'][1]:.1%}.</p>"
    if r.get("no_floor"):
        lesson += f"<p class=n>No free tool finishes {len(r['no_floor'])} tasks; they are left out of the savings.</p>"
    warn = '<p class=v><i class="b">&#9888;</i>The rule was changed after it was locked. This verdict does not count.</p>' if r["lock"].startswith("BROKEN") else ""
    bound = f" At most {r['most_open']} tasks can end up open." if r["kind"] == "finish" and r["tasks"] < r["planned"] else ""
    return (f"<section><h2>{e(r['title'])}</h2><p class=q>{e(r.get('question', ''))}</p>{warn}<p class=v>{mark(r['verdict'])}{r['verdict']}</p><p class=n>{r['tasks']} of {r['planned']} planned tasks run.{bound}{' Not met: ' + e(failed) + '.' if failed else ''}</p>{lesson}"
            f"{chart(r) if r['if_forgotten'] else ''}<details><summary>Rule, numbers and limits</summary><table><tr><th>Check</th><th>Measured</th><th>Needed</th><th>Result</th></tr>{checks}{tools}</table>"
            f"<ul><li>Rule fixed {e(r['rule_fixed'])}. {e(r['lock'][0].upper() + r['lock'][1:])}.</li>{ctl}{''.join(f'<li>{e(n)}</li>' for n in r['notes'])}</ul></details></section>")


def html(results):
    return ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Freefloor report</title>'
            f"<style>{CSS}</style></head><body><h1>Is there room for miners above the free tools?</h1><p class=q>A subnet can only pay for what a free tool does not already give. Each study below compares challengers with every free tool on its list, by a written rule.</p>"
            f"{''.join(map(section, results))}</body></html>\n")
