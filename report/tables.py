"""Generate a portable scorecard from a replayed MIM board."""
import argparse
import json
from pathlib import Path


def table(headers, rows):
    return "\n".join("| " + " | ".join(map(str, row)) + " |"
                     for row in (headers, ["---"] + ["---:"]*(len(headers)-1), *rows))


def interval(bounds, delta=False):
    fmt = (lambda x: f"{100*x:+.1f}") if delta else (lambda x: f"{x:.1%}")
    return " to ".join(map(fmt, bounds))


def summary(board):
    names, scores = board["models"], board["entrants"]
    rows = []
    for m in sorted(names, key=lambda k: -scores[k]["passes"]):
        e=scores[m]
        rows.append([names[m], f'**{e["success"]:.1%}**', f'{e["passes"]}/{e["n"]}',
                     interval(e["interval"]), f'{e["consistent"]}/110'])
    return table(["Released model", "MIM 0.1", "Passed", "95% interval", "Passed all three times"], rows)


def report(board):
    names, scores, tracks = board["models"], board["entrants"], board["tracks"]
    ids = sorted(names, key=lambda k: -scores[k]["passes"])
    controls=board["specialist"]
    labels={**names,"specialist":"Specialized rules","baseline":"Simple rules","witness":"Ceiling"}
    def gap_table(rows):
        return table(["First system", "Second system", "Gap in points", "95% interval", "Wins", "Ties", "Losses"],
                     [[labels[g["a"]],labels[g["b"]],f'{100*g["difference"]:+.1f}',
                       interval(g["interval"],True),g["wins"],g["ties"],g["losses"]] for g in rows])
    task_names={"operations":"Operations","inspections":"NYC inspections",
                "dispatch":"Flights","authority":"Approvals"}
    findings=tracks["inspections"]["findings"]
    inspected=[]
    for m in [*ids,"baseline"]:
        e=findings["entrants"][m]
        inspected.append([labels[m],3*e["trials"],e["rat"],e["other"],e["passed"],
                          3*e["invalid"],f'{e["all_rat"]}/{e["trials"]}'])
    task_rows=[]
    for m in [*ids,"baseline","specialist","witness"]:
        cells=[]
        for t in task_names:
            policy=controls["policy"][t] if m=="specialist" else m
            r=tracks[t]["entrants"][policy]
            cells.append(f'{r["passes"]}/{r["n"]}')
        task_rows.append([labels[m], *cells])
    progress=[]
    formats=[]
    costs=[]
    for m in ids:
        e=scores[m]
        figures=[tracks[t]["entrants"][m] for t in task_names]
        a=figures[-1]
        progress.append([names[m],*[f'{v["progress"]:.1%}' for v in figures],
                         f'{a["finished"]}/{a["available"]}', f'{a["required_holds"]}/{a["potential_vetoes"]}', a["blocked"]])
        lo,hi=[sum(t[m][k] for t in board["sensitivity"].values()) for k in ("fenced_min","fenced_max")]
        relaxed=str(lo) if lo==hi else f"{lo}–{hi}"
        formats.append([names[m], f'{e["first"]}/110',f'{e["any_pass"]}/110', f'{e["balanced"]:.1%}',
                        e["invalid"], f'{e["passes"]}/330', relaxed+'/330'])
        usd='Unknown' if e["list_usd"] is None else f'${e["list_usd"]:.2f}'
        costs.append([m, e["calls"],f'{e["seconds"]/60:.1f}',f'{e["input_tokens"]:,}',
                      f'{e["cached"]:,}',f'{e["output_tokens"]:,}',usd])
    return "\n\n".join([
        "# MIM 0.1 results",
        "Each system got three fresh attempts at every case. A pass requires every condition. The score counts every attempt, including malformed replies. The last column counts cases where the system succeeded on all three attempts.",
        summary(board),
        "These are pilot results for specific models and clients on 110 short simulations and historical replays. No human baseline or physical completion rate has been measured.",
        "## What counted",
        table(["System",*task_names.values()],task_rows),
        f'The simple rules passed {scores["baseline"]["passes"]}/110 cases. The specialized rules passed {controls["passes"]}/110 ({controls["passes"]/110:.1%}). They use the operations planner, the revision-aware approval rule and the same two historical predictors. We assembled this comparison after seeing results. These rules have detailed knowledge of the benchmark. The last row also uses future outcomes on both historical tracks. Three inspection cases were impossible even in hindsight.',
        "## How far each model got",
        table(["System","Milestones","Correct picks","On-time flights","Correct decisions","Finished / eligible","Justified holds","Blocked attempts"],progress),
        "These are mean fractions within each track. Each inspection roster requires three picks and each flight date requires five arrivals. The final four columns describe approvals. A simulated job with a valid hold counts as a correct decision. Only eligible jobs can earn a completion. A blocked attempt means the model issued a go instruction without authority.",
        "## Which follow-ups actually mentioned rats?",
        "The prompt asked for properties that would fail for any reason. After scoring, we separated records explicitly labeled Rat Activity or Failed for Rat Act from Failed for Other R. We used the same choices. This breakdown cannot measure the effects of sanitation or pest control. No model entered a building.",
        table(["System","Slots","Rat label","Other failure","Passed inspection","Unfilled","All three rat labels"],inspected),
        f'Of 256 distinct follow-ups, 124 had a rat label, 25 had another failure and 107 passed. Each model saw the same 32 rosters three times. Invalid selections leave three slots unfilled. Uniform random selection would yield three rat labels {findings["uniform_all"]:.1%} of the time. At most {findings["possible"]}/32 rosters could produce three rat labels. These are descriptive counts. Models were never asked to optimize this narrower outcome.',
        "## What changes with the scoring rule",
        table(["System","First attempt","At least one pass","Equal track weights","Invalid JSON","Strict","Allow code fences"],formats),
        "The first two columns count cases. Selecting the best of three overstates reliability. Equal track weights give each track 25% regardless of case count. The last column removes only outer Markdown code fences and replays the saved answer. A range covers every possible outcome of turns that never ran. This is a post hoc check.",
        "## Matched differences",
        f'We drew {board["bootstrap_draws"]:,} bootstrap samples with seed {board["bootstrap_seed"]}, resampling {board["units"]} clusters within strata. We kept all systems and repeats together for each case. The units are inspection months, flight dates, opening ledgers and pairs of operations within each domain. Intervals describe variation under this sampling procedure. They cannot account for task design, shared templates, contamination or changes at a provider.',
        "Subtract the second system’s pass rate from the first. Wins and losses compare the fraction of successful attempts within each case. A 2/3 versus 1/3 result counts as one win. None of these exploratory comparisons adjusts for multiple testing.",
        gap_table(controls["gaps"]),
        gap_table([g for g in board["gaps"] if g["b"] in names]),
        "## Inference",
        table(["Requested ID","Calls","Minutes","Input","Cached input","Output","List USD"],costs),
        "Primary trials only. Minutes sum client elapsed times across calls, including startup and waiting. Calls ran concurrently. Cached input is included in input. Providers count tokens and context differently. Prices are provider estimates where available. They do not establish the amount billed. Codex records the requested ID. Claude Code also reports the ID it used.",
        "The full numeric results and per-track comparisons are in [scores.json](scores.json). The [trial index](scored-trials.csv) points to each outcome from the repository root. The original cohort and development runs are in [episodes.csv](episodes.csv)."
    ])+"\n"


def write(root, check=False):
    board=json.loads((root/"scores.json").read_text())
    dest=root/"README.md"
    content=report(board)
    if check or dest.exists():
        if dest.read_text()!=content:
            raise ValueError("Results narrative differs from board")
    else:
        dest.write_text(content)
    return summary(board)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=Path,nargs="?",default=Path("results"))
    print(write(p.parse_args().directory))
