from conftest import conv

from umb.data import sample_wildchat
from umb.domains import classify
from umb.patterns import Hit
from umb.pipeline import analyze, choose_recommendation, inefficiency_index, summarize


def test_inefficiency_index_bounds():
    assert inefficiency_index(0, 100) == 0
    assert inefficiency_index(50, 100) == 0.5
    assert inefficiency_index(500, 100) == 1.0
    assert inefficiency_index(10, 0) == 0


def test_one_recommendation_highest_waste():
    hits = [Hit("P1", waste_tokens=10), Hit("P8", waste_tokens=90), Hit("P12", quantified=False)]
    assert choose_recommendation(hits) == "P8"
    assert choose_recommendation([Hit("P12", quantified=False)]) == "P12"
    assert choose_recommendation([]) is None


def test_domain_classifier():
    assert classify(conv(("user", "translate this into French: hello"))) == "translation"
    assert classify(conv(("user", "write an email to my manager asking for leave"))) == "communication"
    assert classify(conv(("user", "```python\ndef f(): pass\n``` fix this bug"))) == "coding"
    assert classify(conv(("user", "Complete this LC3 assembly program subroutine; R5 is pointer to character"))) == "coding"


def test_analyze_end_to_end(config):
    convs = [
        conv(("user", "translate 'thanks' to Spanish"), ("assistant", "Gracias"), model="gpt-4", cid="x1", user="u1"),
        conv(("user", "Write a polite 80-word email declining a meeting"), ("assistant", "Hi..."), cid="x2", user="u2"),
    ]
    conv_df, hit_df = analyze(convs, config)
    s = summarize(conv_df, hit_df)
    assert s["conversations"] == 2
    assert conv_df.set_index("id").loc["x1", "recommendation"] == "P7"
    assert 0 <= s["token_waste_share"] <= 1
    assert "bootstrap_ci_95" in s and len(s["bootstrap_ci_95"]["mean_inefficiency_index"]) == 2
    assert 0 <= s["user_level"]["mean_user_inefficiency_index"] <= 1


def test_user_complete_sampling():
    rows = [{"conversation_hash": f"h{i}", "hashed_ip": f"ip{i % 50}", "model": "gpt-3.5-turbo",
             "timestamp": "2024-01-01", "language": "English", "toxic": i % 10 == 0,
             "conversation": [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}]}
            for i in range(1000)]
    out = list(sample_wildchat(rows, user_hash_modulus=5, max_conversations=10_000))
    users = {c["user"] for c in out}
    # every kept user keeps all of their non-toxic conversations
    for u in users:
        expected = sum(1 for r in rows if r["hashed_ip"] == u and not r["toxic"])
        assert sum(1 for c in out if c["user"] == u) == expected
    assert 0 < len(users) < 50
