from eval.citations import check_citations
from eval.eval_retrieval import calibrate, evaluate
from kb.indexer import index_vault

OBS = ['<fragment source="[[Кешування#Як працює патерн cache-aside]]" path="x">t</fragment>',
       '<note source="[[Теорема CAP]]" path="y">t</note>']


def test_citations_valid_and_invalid():
    ok = check_citations("Кеш [[Кешування#Як працює патерн cache-aside]], CAP [[Теорема CAP]].", OBS)
    assert ok == {"cited": 2, "valid": 2, "invalid": [], "grounded": True}
    bad = check_citations("Вигадка [[Kubernetes#Ingress]] і [[Кешування]].", OBS)
    assert bad["invalid"] == ["Kubernetes#Ingress"] and not bad["grounded"]
    assert not check_citations("Без посилань.", OBS)["grounded"]


def test_evaluate_counts_hits_mrr_and_false_accepts(vault, store):
    index_vault(vault, store)
    cases = [
        {"query": "стани Closed Open Half-Open запобіжника",
         "expected": ["Тактики доступності/Circuit Breaker.md"]},
        {"query": "неіснуюча нотатка про квантові комп'ютери",
         "expected": ["Немає/Такої.md"]},
        {"query": "рецепт борщу", "expected": []},
    ]
    report = evaluate(store, cases, k=3, max_distance=2.0)
    assert report["hit_at_k"] == 0.5 and report["mrr"] == 0.5
    assert report["out_of_scope_accepted"] == 1          # поріг 2.0 приймає все
    assert report["rows"][0]["rank"] == 1


def test_calibrate_finds_gap():
    rows = [{"expected": ["a"], "correct_distance": 0.30, "best_distance": 0.30},
            {"expected": ["b"], "correct_distance": 0.40, "best_distance": 0.38},
            {"expected": [], "correct_distance": None, "best_distance": 0.50}]
    cal = calibrate(rows)
    assert cal["separable"] and cal["suggested_threshold"] == 0.45
    rows[2]["best_distance"] = 0.35
    assert not calibrate(rows)["separable"]
