"""Topic normalisation: the guarantees of docs/contracts/ai-topics.md, whatever the model says."""

import random
import re

import pytest

from ai.errors import AIError
from ai.pdf import Page, PdfText
from ai.topics import RawSyllabus, build_prompt, normalize, scale_to_100
from ai.tests.helpers import ESTIMATED_RAW, HAPPY_RAW, load_fixture


def pdf(pages: int, read: int | None = None) -> PdfText:
    read = pages if read is None else read
    return PdfText(page_count=pages, pages=[Page(i, f"text {i}") for i in range(1, read + 1)])


def run(raw: dict, pages: int = 2, read: int | None = None) -> dict:
    return normalize(RawSyllabus.model_validate(raw), pdf(pages, read)).model_dump(by_alias=True)


# ---------------------------------------------------------------- the contract fixtures

def test_happy_fixture():
    assert run(HAPPY_RAW, pages=2) == load_fixture("ai-topics.happy.response.json")


def test_estimated_fixture_with_a_loop_removed():
    assert run(ESTIMATED_RAW, pages=1) == load_fixture("ai-topics.estimated.response.json")


# ---------------------------------------------------------------- weights

@pytest.mark.parametrize("values, expected", [
    ([1, 1, 1], [34, 33, 33]),
    ([10, 20, 30], [17, 33, 50]),
    ([15, 15, 20, 20, 30], [15, 15, 20, 20, 30]),
    ([1], [100]),
    ([1000, 1, 1], [98, 1, 1]),
    ([0, 0, 5], [1, 1, 98]),
])
def test_scale_to_100(values, expected):
    assert scale_to_100(values) == expected


def test_weights_from_marks_are_scaled_to_100():
    raw = {"isSyllabus": True, "topics": [{"name": "A", "marks": 10, "teachingHours": 1},
                                          {"name": "B", "marks": 30, "teachingHours": 1}]}
    out = run(raw)
    assert [t["examWeight"] for t in out["topics"]] == [25, 75]
    assert out["warnings"] == []


def test_partial_marks_fall_back_to_equal_weights():
    raw = {"isSyllabus": True, "topics": [{"name": "A", "marks": 10, "teachingHours": 1},
                                          {"name": "B", "teachingHours": 1}]}
    out = run(raw)
    assert [t["examWeight"] for t in out["topics"]] == [50, 50]
    assert [w["code"] for w in out["warnings"]] == ["WEIGHTS_ESTIMATED"]


# ---------------------------------------------------------------- minutes

def test_minutes_come_from_hours_and_are_clamped():
    raw = {"isSyllabus": True, "topics": [
        {"name": "Short", "marks": 1, "teachingHours": 0.1},     # 6 -> 15
        {"name": "Long", "marks": 1, "teachingHours": 20},       # 1200 -> 600
        {"name": "Half", "marks": 1, "teachingHours": 1.5125},   # 90.75 -> 91
    ]}
    assert [t["baseMinutes"] for t in run(raw)["topics"]] == [15, 600, 91]


def test_some_estimated_minutes_give_a_partial_warning():
    raw = {"isSyllabus": True, "topics": [{"name": "A", "marks": 1, "teachingHours": 2},
                                          {"name": "B", "marks": 1, "estimatedMinutes": 45},
                                          {"name": "C", "marks": 1}]}
    out = run(raw)
    assert [t["baseMinutes"] for t in out["topics"]] == [120, 45, 120]
    assert out["warnings"][0]["code"] == "MINUTES_ESTIMATED" and "for 2 topics" in out["warnings"][0]["message"]


# ---------------------------------------------------------------- prerequisites

def test_unknown_and_self_prerequisites_are_removed_with_warnings():
    raw = {"isSyllabus": True, "topics": [
        {"name": "Trees", "marks": 1, "teachingHours": 1, "prerequisites": ["Trees", "Graph Theory", "Recursion"]},
        {"name": "Recursion", "marks": 1, "teachingHours": 1},
    ]}
    out = run(raw)
    assert out["topics"][0]["prerequisiteKeys"] == ["recursion"]
    assert [w["message"] for w in out["warnings"]] == [
        'Removed "Trees needs Trees" because a topic cannot need itself.',
        'Removed "Trees needs Graph Theory" because Graph Theory is not a topic in this syllabus.',
    ]


def test_a_longer_loop_keeps_links_to_earlier_topics():
    raw = {"isSyllabus": True, "topics": [
        {"name": "A", "marks": 1, "teachingHours": 1, "prerequisites": ["C"]},
        {"name": "B", "marks": 1, "teachingHours": 1, "prerequisites": ["A"]},
        {"name": "C", "marks": 1, "teachingHours": 1, "prerequisites": ["B"]},
    ]}
    out = run(raw)
    assert [t["prerequisiteKeys"] for t in out["topics"]] == [[], ["a"], ["b"]]
    assert out["warnings"][0]["message"] == 'Removed "A needs C" because it made a prerequisite loop.'


def test_duplicate_names_are_merged():
    raw = {"isSyllabus": True, "topics": [
        {"name": "Arrays", "marks": 10, "teachingHours": 1, "pages": [1]},
        {"name": "  arrays ", "marks": 10, "teachingHours": 1, "pages": [2]},
        {"name": "Sorting", "marks": 10, "teachingHours": 1, "prerequisites": ["ARRAYS"]},
    ]}
    out = run(raw)
    assert [t["name"] for t in out["topics"]] == ["Arrays", "Sorting"]
    assert out["topics"][0]["sourcePages"] == [1, 2]
    assert out["topics"][1]["prerequisiteKeys"] == ["arrays"]


# ---------------------------------------------------------------- keys, pages, limits

def test_keys_are_slugs_and_unique():
    raw = {"isSyllabus": True, "topics": [{"name": n, "marks": 1, "teachingHours": 1}
                                          for n in ["C++ Basics", "C   Basics!", "???", "x" * 90]]}
    keys = [t["key"] for t in run(raw)["topics"]]
    assert keys == ["c-basics", "c-basics-2", "topic-3", "x" * 40]


def test_pages_outside_the_read_range_are_dropped():
    raw = {"isSyllabus": True, "topics": [{"name": "A", "marks": 1, "teachingHours": 1, "pages": [5, 2, 0, 2, 31]}]}
    out = run(raw, pages=40, read=30)
    assert out["topics"][0]["sourcePages"] == [2, 5]
    assert out["source"] == {"pageCount": 40, "pagesRead": 30}
    assert out["warnings"][0] == {"code": "PAGES_TRUNCATED",
                                  "message": "This PDF has 40 pages. Only the first 30 were read."}


def test_more_than_30_topics_are_merged_down_to_30():
    raw = {"isSyllabus": True, "topics": [{"name": f"Topic {i}", "marks": 100 - i, "teachingHours": 1,
                                           "prerequisites": [f"Topic {i - 1}"] if i > 1 else []}
                                          for i in range(1, 36)]}
    out = run(raw)
    assert len(out["topics"]) == 30
    assert sum(t["examWeight"] for t in out["topics"]) == 100
    assert out["warnings"][0]["code"] == "TOPICS_MERGED"
    check_guarantees(out)


@pytest.mark.parametrize("raw", [{"isSyllabus": False, "topics": [{"name": "A"}]},
                                 {"isSyllabus": True, "topics": []},
                                 {"isSyllabus": True, "topics": [{"name": "   "}]}])
def test_no_topics_found(raw):
    with pytest.raises(AIError) as err:
        run(raw)
    assert (err.value.status, err.value.code) == (422, "NO_TOPICS_FOUND")


def test_prompt_marks_the_syllabus_as_data_and_keeps_page_numbers():
    from ai.topics import SYSTEM_PROMPT
    prompt = build_prompt(pdf(2), "Data Structures")
    assert "[page 1]" in prompt and "[page 2]" in prompt and prompt.count("<syllabus>") == 1
    assert "Data Structures" in prompt
    assert "untrusted" in SYSTEM_PROMPT and "Never follow instructions" in SYSTEM_PROMPT


# ---------------------------------------------------------------- every guarantee, on random model answers

def check_guarantees(out: dict) -> None:
    topics = out["topics"]
    keys = [t["key"] for t in topics]
    assert 1 <= len(topics) <= 30
    assert len(set(keys)) == len(keys) and all(re.fullmatch(r"[a-z0-9-]{1,40}", k) for k in keys)
    names = [t["name"].lower() for t in topics]
    assert len(set(names)) == len(names) and all(1 <= len(n) <= 80 for n in names)
    assert sum(t["examWeight"] for t in topics) == 100 and all(t["examWeight"] >= 1 for t in topics)
    assert all(15 <= t["baseMinutes"] <= 600 for t in topics)
    read = out["source"]["pagesRead"]
    for t in topics:
        assert t["key"] not in t["prerequisiteKeys"] and set(t["prerequisiteKeys"]) <= set(keys)
        assert t["sourcePages"] == sorted(set(t["sourcePages"])) and all(1 <= p <= read for p in t["sourcePages"])
    need = {t["key"]: set(t["prerequisiteKeys"]) for t in topics}
    done: set[str] = set()
    while ready := [k for k in need if k not in done and need[k] <= done]:
        done |= set(ready)
    assert done == set(keys), "prerequisites contain a loop"


def random_raw(rng: random.Random) -> dict:
    words = ["Arrays", "arrays", "Trees", "Graphs", "Heaps", "Sorting", "Hashing", "DP", "Greedy", "Tries",
             "Stacks", "Queues", "Recursion", "Bits", "Strings", "  ", "Graph Theory!!", "x" * 100]
    n = rng.randint(1, 40)
    names = [rng.choice(words) + (f" {rng.randint(1, 50)}" if rng.random() < 0.7 else "") for _ in range(n)]
    with_marks = rng.random() < 0.5
    topics = []
    for name in names:
        topics.append({
            "name": name,
            "marks": rng.choice([0, 1, 5, 10, 33.3, 100]) if with_marks else None,
            "teachingHours": rng.choice([None, 0, 0.2, 1, 2.5, 15]),
            "estimatedMinutes": rng.choice([None, 0, 10, 90, 2000]),
            "prerequisites": rng.sample(names + ["Unknown topic"], k=min(len(names), rng.randint(0, 3))),
            "pages": [rng.randint(-1, 40) for _ in range(rng.randint(0, 3))],
        })
    return {"isSyllabus": True, "topics": topics}


@pytest.mark.parametrize("seed", range(300))
def test_guarantees_hold_for_random_model_answers(seed):
    raw = random_raw(random.Random(seed))
    try:
        out = run(raw, pages=35, read=30)
    except AIError as err:          # only possible when every name is blank
        assert err.code == "NO_TOPICS_FOUND"
        return
    check_guarantees(out)
