from bugscout.telemetry.aggregate import paired_bootstrap, policy_metrics


def ep(sid, rc, actions=35, policy="p", detectable=None, dup_reports=0):
    return {"scenario_public_id": sid, "policy_name": policy, "actions": actions, "valid_actions": actions,
            "root_causes": rc, "detectable_bugs": detectable or rc, "total_reports": len(rc) + dup_reports,
            "unverified_reports": dup_reports, "unmapped_verified": [], "actions_to_find": {b: 5 for b in rc},
            "workflows_covered": 10, "wall_clock_s": 1.0}


def test_denominators_and_unique_root_causes():
    eps = [ep("a", ["B01"]), ep("b", ["B01", "B02"]), ep("c", [], detectable=["B03"])]
    m = policy_metrics(eps)
    assert m["unique_root_causes"] == 3 and m["total_actions"] == 105
    assert m["verified_unique_defects_per_100_actions"] == round(300 / 105, 3)
    assert m["recall_detectable"] == round(3 / 4, 3)


def test_bootstrap_identical_arms_contains_zero():
    a = [ep(f"s{i}", ["B01"] if i % 2 else []) for i in range(40)]
    res = paired_bootstrap(a, a, resamples=500)
    assert res["diff_defects_per_100"] == 0 and res["ci95"][0] <= 0 <= res["ci95"][1]
    assert res["verdict"] == "inconclusive"


def test_bootstrap_detects_large_difference():
    a = [ep(f"s{i}", ["B01", "B02"]) for i in range(40)]
    b = [ep(f"s{i}", []) for i in range(40)]
    res = paired_bootstrap(a, b, resamples=500)
    assert abs(res["diff_defects_per_100"] - 200 / 35) < 1e-3 and res["ci95"][0] > 0 and res["verdict"] == "A better"


def test_small_samples_labelled_exploratory():
    a = [ep(f"s{i}", ["B01"]) for i in range(10)]
    assert paired_bootstrap(a, a, resamples=100)["label"] == "exploratory"
