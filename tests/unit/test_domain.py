import pytest

from app.backend.domain_rules import TaskService, TestClock
from app.backend.models import STATUSES, ValidationError
from app.backend.repositories import Repository
from app.backend.seed import seed_database


def svc(knobs=(), sid="s", seed=1):
    repo = Repository(":memory:")
    seed_database(repo, sid, seed)
    return TaskService(repo, TestClock(), knobs)


def test_title_trimmed_and_validated():
    s = svc()
    t = s.create("web", {"title": "  Hello  "})
    assert t.title == "Hello"
    for bad in ["", "   ", "\t "]:
        with pytest.raises(ValidationError):
            s.create("web", {"title": bad})
    s.create("web", {"title": "x" * 200})
    with pytest.raises(ValidationError):
        s.create("web", {"title": "x" * 201})
    with pytest.raises(ValidationError):
        s.update(t.id, {"title": "   "})


def test_enums_and_dates():
    s = svc()
    with pytest.raises(ValidationError):
        s.create("web", {"title": "a", "priority": "URGENT"})
    with pytest.raises(ValidationError):
        s.create("web", {"title": "a", "due_date": "2026-13-01"})
    t = s.create("web", {"title": "a", "due_date": "2026-03-04"})
    assert t.due_date == "2026-03-04"


def test_status_priority_transitions_persist():
    s = svc()
    t = s.list_tasks("web")[0]
    for st in STATUSES:
        s.update(t.id, {"status": st})
        assert s.get(t.id).status == st
    s.update(t.id, {"priority": "HIGH"})
    assert s.get(t.id).priority == "HIGH"
    assert s.list_tasks("web")[0].id == t.id  # HIGH sorts first


def test_delete_undo_duplicate_bulk_roundtrip():
    s = svc()
    t = s.list_tasks("web")[0]
    before = s.get(t.id).public()
    s.delete(t.id)
    assert t.id not in [x.id for x in s.list_tasks("web")]
    restored = s.undo()
    assert restored.public() == before
    d = s.duplicate(t.id)
    assert {k: v for k, v in d.public().items() if k != "id"} == {k: v for k, v in before.items() if k != "id"}
    ids = [x.id for x in s.list_tasks("web")][:3]
    s.bulk_status(ids, "DONE")
    assert all(s.get(i).status == "DONE" for i in ids)


def test_search_filter_sort_contract():
    s = svc()
    t = s.list_tasks("web")[0]
    word = t.title.split()[0]
    assert t.id in [x.id for x in s.list_tasks("web", q=f"  {word.swapcase()}  ")]
    assert len(s.list_tasks("web", status="ALL")) == len(s.list_tasks("web"))
    for st in STATUSES:
        assert all(x.status == st for x in s.list_tasks("web", status=st))


def test_seed_determinism_and_invariants():
    a = [t.public() for t in svc(sid="x", seed=5).repo.all_tasks()]
    b = [t.public() for t in svc(sid="x", seed=5).repo.all_tasks()]
    c = [t.public() for t in svc(sid="x", seed=6).repo.all_tasks()]
    assert a == b and a != c
    web = [t for t in a if t["project_id"] == "web"]
    assert {t["status"] for t in web} == set(STATUSES)
    assert all(t["priority"] != "HIGH" for t in web)
    assert all("," not in t["title"] and '"' not in t["title"] for t in web)


def test_csv_export_roundtrips_special_characters():
    import csv
    import io

    s = svc()
    s.create("web", {"title": 'Fix login, then "deploy" 🚀', "tags": ["a", "b"]})
    rows = list(csv.reader(io.StringIO(s.export_csv("web"))))
    assert ['Fix login, then "deploy" 🚀'] == [r[1] for r in rows if "deploy" in r[1]]
