"""Each detector gets one synthetic positive case and one negative case."""

from conftest import conv, long_text

from umb import patterns as P


def _pats(c, config):
    return {h.pattern for h in P.detect(c, config)}


def test_p1_repasted_context(config):
    doc = long_text(400)
    pos = conv(("user", doc + " summarize"), ("assistant", "ok"), ("user", doc + " now list risks"), ("assistant", "ok"))
    neg = conv(("user", doc), ("assistant", "ok"), ("user", long_text(400, "beta")), ("assistant", "ok"))
    assert "P1" in _pats(pos, config)
    assert "P1" not in _pats(neg, config)


def test_p2_correction_loop(config):
    pos = conv(("user", "write a parser"), ("assistant", "code"),
               ("user", "Traceback: KeyError"), ("assistant", "fix"),
               ("user", "still not working"), ("assistant", "fix2"),
               ("user", "same error again"), ("assistant", "fix3"))
    neg = conv(("user", "write a parser"), ("assistant", "code"), ("user", "thanks, works"), ("assistant", "great"))
    hits = [h for h in P.detect(pos, config) if h.pattern == "P2"]
    assert hits and hits[0].waste_tokens > 0
    assert "P2" not in _pats(neg, config)


def test_p3_vague_first_request(config):
    pos = conv(("user", "write email"), ("assistant", "Dear team, " * 30),
               ("user", "no, I meant a formal email to my landlord about the repair"), ("assistant", "ok"))
    neg = conv(("user", "Write a formal email to my landlord asking for the heater repair by Friday, polite tone"),
               ("assistant", "Dear landlord"), ("user", "thanks"), ("assistant", "welcome"))
    assert "P3" in _pats(pos, config)
    assert "P3" not in _pats(neg, config)


def test_p4_paste_everything(config):
    big = "\n".join(f"Clause {i}: the tenant shall maintain item number {i} in good condition always." for i in range(400))
    pos = conv(("user", big + "\nWhat is the notice period?"), ("assistant", "The notice period is 30 days."))
    neg = conv(("user", "What is the notice period in clause 4?"), ("assistant", "30 days."))
    assert "P4" in _pats(pos, config)
    assert "P4" not in _pats(neg, config)


def test_p5_piecemeal_building(config):
    turns = [("user", "make a landing page"), ("assistant", "v1 " * 50)]
    for ask in ["now add a header", "also add a footer", "make it more colorful", "add a contact form", "next, a pricing table"]:
        turns += [("user", ask), ("assistant", "v " * 50)]
    pos = conv(*turns)
    neg = conv(("user", "make a landing page with header, footer, contact form and pricing"), ("assistant", "done"))
    assert "P5" in _pats(pos, config)
    assert "P5" not in _pats(neg, config)


def test_p6_cross_session(config):
    a = conv(("user", "write a weekly status report for the platform team"), ("assistant", "report"),
             cid="a", ts="2024-01-01T10:00:00")
    b = conv(("user", "write a weekly status report for the platform team"), ("assistant", "report"),
             cid="b", ts="2024-01-05T10:00:00")
    c = conv(("user", "write a weekly status report for the platform team"), ("assistant", "report"),
             cid="c", ts="2024-03-01T10:00:00")
    for x in (a, b, c):
        P.prepare(x)
    out = P.p6_cross_session_repeats([a, b, c], config["patterns"]["P6_cross_session_repeat"])
    assert "b" in out and "c" not in out and "a" not in out


def test_p7_premium_simple_task(config):
    pos = conv(("user", "translate 'good morning' to French"), ("assistant", "Bonjour"), model="gpt-4-0314")
    neg = conv(("user", "translate 'good morning' to French"), ("assistant", "Bonjour"), model="gpt-3.5-turbo")
    hits = [h for h in P.detect(pos, config) if h.pattern == "P7"]
    assert hits and hits[0].waste_usd > 0
    assert "P7" not in _pats(neg, config)


def test_p8_full_regeneration(config):
    code = long_text(300, "code")
    pos = conv(("user", "write the script"), ("assistant", code),
               ("user", "change the port to 8080 and send the full code again"), ("assistant", code + " port 8080"))
    neg = conv(("user", "write the script"), ("assistant", code),
               ("user", "change the port to 8080, just the changed line"), ("assistant", "PORT = 8080"))
    assert "P8" in _pats(pos, config)
    assert "P8" not in _pats(neg, config)


def test_p9_to_p12_flags(config):
    table = "\n".join(f"{i},{i*2},{i*3},north" for i in range(15))
    p9 = conv(("user", "analyze this:\n" + table), ("assistant", "ok"))
    p10 = conv(("user", "What is the population of Lagos?"), ("assistant", "About 15 million"),
               ("user", "are you sure?"), ("assistant", "Estimates vary"))
    p11 = conv(("user", "calculate the total of 12, 45, 78, 90 and 33"), ("assistant", "The total is 258"))
    p12 = conv(*[x for q in ["explain TCP", "what is UDP", "how does DNS work", "explain HTTP"]
                 for x in (("user", q), ("assistant", "answer"))])
    assert "P9" in _pats(p9, config)
    assert "P10" in _pats(p10, config)
    assert "P11" in _pats(p11, config)
    assert "P12" in _pats(p12, config)
    assert not [h for h in P.detect(p9, config) if h.pattern == "P9" and h.quantified]


def test_clean_conversation_has_no_patterns(config):
    clean = conv(("user", "Draft a 100-word thank-you note to my mentor for her career advice; warm tone."),
                 ("assistant", "Dear Priya, thank you..."))
    assert _pats(clean, config) == set()


def test_p9_ignores_prose_and_code(config):
    prose = "\n".join(
        f"In chapter {i}, the hero walks slowly across the bridge, looking at the water, thinking of home."
        for i in range(15)
    )
    asm = "\n".join(f"\t\tADD\t\tR0, R0,\t#{i}\t\t; increment counter" for i in range(15))
    assert "P9" not in _pats(conv(("user", prose), ("assistant", "ok")), config)
    assert "P9" not in _pats(conv(("user", asm), ("assistant", "ok")), config)
