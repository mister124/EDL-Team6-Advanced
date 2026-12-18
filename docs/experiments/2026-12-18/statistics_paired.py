"""Fixed holdout summary. The statistical unit is one complete matched scenario."""
import csv
import json
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

ROOT = Path(__file__).resolve().parent
REPS = 100_000
SEED = 19061218
MEASURES = ("early", "early_command", "early_measured", "early_measured_short_x",
            "any_command", "any_measured", "stable", "lift8", "reached", "is_success",
            "rejected", "stalls", "air_release", "clean_success")


def flag(r,tag,key):
    if key=="clean_success":
        return int(all(flag(r,tag,k) for k in ("is_success","stable","lift8","transition")) and
                   not flag(r,tag,"rejected") and not flag(r,tag,"early"))
    if key=="stalls":
        return int(int(r[tag+"_stalls"])>0)
    v=r[tag+"_"+key]
    if v not in ("True","False","1","0"):
        raise ValueError((key,v))
    return int(v in ("True","1"))


def matched(rows,metric):
    # Cells in each offset / severity group: neither, new only, old only, both.
    strata = {}
    for r in rows:
        key=(r["registered"],r["severity"])
        i=2*flag(r,"old",metric)+flag(r,"new",metric)
        strata.setdefault(key,np.zeros(4,dtype=int))[i]+=1
    table = np.stack(list(strata.values()))
    neither, new_only, old_only, both = map(int, table.sum(0))
    n=len(rows)
    old, new = old_only+both, new_only+both
    def wilson(x):
        a,b=binomtest(x,n).proportion_ci(confidence_level=.95,method="wilson")
        return [float(a),float(b)]
    # Resampling joint cells is equivalent to drawing whole pairs with replacement.
    rng=np.random.default_rng(SEED)
    effects=np.zeros(REPS,dtype=int)
    for cells in table:
        draw=rng.multinomial(int(cells.sum()),cells/cells.sum(),size=REPS)
        effects+=draw[:,1]-draw[:,2]
    ci=(np.quantile(effects,[.025,.975])/n).tolist()
    p=binomtest(new_only,old_only+new_only,.5).pvalue if (new_only+old_only) else 1.
    return dict(n=n,old=old,new=new,rate_old=old/n,rate_new=new/n,old_ci=wilson(old),
                new_ci=wilson(new),new_minus_old=(new-old)/n,paired_ci=ci,old_only=old_only,
                new_only=new_only,both=both,neither=neither,mcnemar_two_sided_exact=p)


def main():
    protocol=json.loads((ROOT/"protocol.json").read_text())
    rows=list(csv.DictReader((ROOT/"paired.csv").open(encoding="utf-8")))
    assert [int(r["seed"]) for r in rows] == list(range(protocol["first"],protocol["first"]+protocol["pairs"]))
    assert not set(int(r["seed"]) for r in rows).intersection(protocol["development_replay_excluded"])
    for i,r in enumerate(rows):
        assert int(r["registered"])==i%2 and float(r["severity"])==(.5,.5,1.,1.)[i%4]
        for tag in ("old","new"):
            assert flag(r,tag,"early")==int(flag(r,tag,"early_command") or flag(r,tag,"early_measured"))
            assert flag(r,tag,"is_success")==int(r[tag+"_termination_reason"]=="success")
    groups={"all":rows, "moderate":[r for r in rows if float(r["severity"])==.5],
            "high":[r for r in rows if float(r["severity"])==1.],
            "registered":[r for r in rows if int(r["registered"])],
            "unregistered":[r for r in rows if not int(r["registered"])]}
    results={}
    for g,subset in groups.items():
        results[g]={m:matched(subset,m) for m in (MEASURES if g=="all" else ("early","early_command","early_measured","is_success"))}
        for k,t in results[g].items():
            print(g,k,t["old"],t["new"],"change %.2f pp"%(100*t["new_minus_old"]),
                  np.round(100*np.array(t["paired_ci"]),2),"p=%.5g"%t["mcnemar_two_sided_exact"],
                  "old-only, new-only, both, neither",*(t[c] for c in ("old_only","new_only","both","neither")))
    summary={"n":len(rows),"primary":"early","direction":"new minus old, rates are proportions",
             "marginal_intervals":"95% Wilson","method":"95% paired stratified percentile bootstrap",
             "strata":"severity x registration", "replications":REPS, "bootstrap_seed":SEED,
             "test":"exact two-sided McNemar, secondary comparisons exploratory", "groups":results}
    with (ROOT/"statistics.json").open("x",encoding="utf-8") as f:
        json.dump(summary,f,indent=2,allow_nan=False)
    print("Primary",results["all"]["early"])


if __name__=="__main__":
    main()
