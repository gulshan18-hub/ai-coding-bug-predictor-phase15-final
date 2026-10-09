"""Tests for app.services.analysis_store — pure Python, no external deps."""
import threading

from app.services.analysis_store import AnalysisStatus, AnalysisStore, FileResult


def test_create_and_get():
    store = AnalysisStore()
    record = store.create(source_type="demo", source_ref="/tmp/demo_repo")
    assert record.status == AnalysisStatus.PENDING
    assert store.get(record.id) is record
    assert store.get("nonexistent-id") is None


def test_update_mutates_the_stored_record():
    store = AnalysisStore()
    record = store.create(source_type="demo", source_ref="x")
    store.update(record.id, status=AnalysisStatus.ANALYZING)
    assert store.get(record.id).status == AnalysisStatus.ANALYZING


def test_overall_risk_and_risk_counts_aggregate_correctly():
    store = AnalysisStore()
    record = store.create(source_type="demo", source_ref="x")
    files = [
        FileResult("f1", "a.py", ".py", 100, 0.9, "HIGH", [], {}),
        FileResult("f2", "b.py", ".py", 50, 0.2, "LOW", [], {}),
        FileResult("f3", "c.py", ".py", 80, 0.5, "MEDIUM", [], {}),
    ]
    store.update(record.id, status=AnalysisStatus.DONE, files=files)

    updated = store.get(record.id)
    assert updated.overall_risk == "HIGH"  # any HIGH present -> overall HIGH
    assert updated.risk_counts == {"HIGH": 1, "MEDIUM": 1, "LOW": 1}


def test_get_file_looks_up_across_all_records():
    store = AnalysisStore()
    record = store.create(source_type="demo", source_ref="x")
    store.update(record.id, files=[FileResult("f2", "b.py", ".py", 50, 0.2, "LOW", [], {})])

    found = store.get_file("f2")
    assert found is not None
    assert found[0].id == record.id
    assert found[1].path == "b.py"
    assert store.get_file("nope") is None


def test_concurrent_creates_do_not_collide():
    store = AnalysisStore()
    results = []

    def worker():
        results.append(store.create(source_type="upload", source_ref="x.zip").id)

    threads = [threading.Thread(target=worker) for _ in range(50)]
    [t.start() for t in threads]
    [t.join() for t in threads]

    assert len(set(results)) == 50
    assert all(store.get(rid) is not None for rid in results)
