"""The balance store and the numbers read out of it.

Two things worth testing, and only one of them is arithmetic:

* the metrics compute what they say -- win rates, the matrix, the cost-peer correction;
* the store **refuses to pool runs played on different card sets**. That is the guard the whole
  schema exists for, and a guard nobody tests is a comment.
"""

from __future__ import annotations

import pytest

from aedyn_climb.analysis import complexity, metrics, results_db


@pytest.fixture
def db(tmp_path):
    return results_db.connect(tmp_path / "test.db")


def a_match(match_id: int, h0: str, h1: str, winner, *, turns: int = 20, buys=(), seen=()):
    return {
        "setup": {"seed": 100 + match_id, "harvesters": [h0, h1], "starting_player": 0},
        "outcome": "win" if winner is not None else "unfinished",
        "winner": winner, "turns": turns, "match_id": match_id,
        "buys": [{"card_id": c, "player": p, "cross": False, "cost": cost, "turn": 3}
                 for c, p, cost in buys],
        "seen": {card: 1 for card in seen},
    }


def seed_run(db, run_id: str, records, **fields) -> None:
    fields.setdefault("kind", "eval")
    fields.setdefault("policies", ("agent", "greedy"))
    fields.setdefault("bag", "7/3")
    results_db.start_run(db, run_id=run_id, **fields)
    results_db.add_matches(db, run_id, records)


# --- the store ---------------------------------------------------------------------------------


def test_a_rerun_replaces_rather_than_doubling(db) -> None:
    """Re-running an id must not silently double-count. An averaged mixture of two runs is the
    quietest possible way for a balance number to be wrong."""
    records = [a_match(i, "marco", "ricon", 0) for i in range(5)]
    seed_run(db, "r", records)
    seed_run(db, "r", records)
    assert db.execute("SELECT COUNT(*) FROM matches WHERE run_id='r'").fetchone()[0] == 5


def test_card_sets_are_reported_so_two_runs_are_never_pooled_blindly(db) -> None:
    seed_run(db, "now", [a_match(0, "marco", "ricon", 0)])
    seed_run(db, "old", [a_match(0, "marco", "ricon", 1)],
             card_set_hash="legacy-unrecoverable")
    assert len(results_db.card_sets_in(db, ["now", "old"])) == 2
    assert len(results_db.card_sets_in(db, ["now"])) == 1


# --- Q68: the cards are not the whole game -------------------------------------------------------


def test_the_rules_fingerprint_is_stable_across_calls() -> None:
    """It has to be reproducible or it is noise, and a hash used to REFUSE a comparison that
    changes on its own would make every comparison a coin toss."""
    from aedyn_climb.rl import manifest

    manifest.rules_hash.cache_clear()
    first = manifest.rules_hash()
    manifest.rules_hash.cache_clear()
    assert manifest.rules_hash() == first
    assert len(first) == 16


def test_a_rules_change_moves_the_fingerprint_when_the_cards_do_not(monkeypatch) -> None:
    """Q68's whole point, exercised on Q67's own rule.

    `card_set_hash` reads `shared/cards/`, which this test never touches -- so it is constant
    across the two halves by construction. The fingerprint must move anyway, because who a Fruit
    pays is part of the game even though it is not part of a card file.
    """
    from aedyn_climb import effects as effects_pkg
    from aedyn_climb.rl import manifest

    cards_before = manifest.card_set_hash()
    manifest.rules_hash.cache_clear()
    before = manifest.rules_hash()

    def pay_the_other_side(state, atom, targets, answers, context):
        state["players"][1 - context.resolver]["root"] += atom["params"]["amount"]
        return []

    # The registry holds the function itself, so this is the binding that has to move -- patching
    # `cardflow.gain_root` alone would leave `HANDLERS` pointing at the original.
    monkeypatch.setitem(effects_pkg.HANDLERS, "GAIN_ROOT", pay_the_other_side)
    manifest.rules_hash.cache_clear()
    after = manifest.rules_hash()
    manifest.rules_hash.cache_clear()

    assert manifest.card_set_hash() == cards_before, "no card file was touched"
    assert after != before, "the same cards under different rules must not look comparable"


def test_an_unrecorded_rules_hash_is_one_shared_unknown(db) -> None:
    """An absence of evidence, not a fact. One bucket per run would refuse every comparison
    between runs that predate the column -- a guard that fires on everything is one nobody
    reads -- so the report warns on `unknown` and refuses only on two different KNOWN hashes."""
    seed_run(db, "a", [a_match(0, "marco", "ricon", 0)])
    seed_run(db, "b", [a_match(0, "marco", "ricon", 1)])
    db.execute("UPDATE runs SET rules_hash = NULL WHERE run_id IN ('a', 'b')")

    assert results_db.rule_sets_in(db, ["a", "b"]) == {"unknown"}

    db.execute("UPDATE runs SET rules_hash = 'deadbeef' WHERE run_id = 'a'")
    assert results_db.rule_sets_in(db, ["a", "b"]) == {"deadbeef", "unknown"}


def test_the_report_refuses_two_runs_played_under_different_rules(db) -> None:
    import balance_report

    seed_run(db, "now", [a_match(0, "marco", "ricon", 0)])
    seed_run(db, "then", [a_match(0, "marco", "ricon", 1)])
    db.execute("UPDATE runs SET rules_hash = 'aaaaaaaa' WHERE run_id = 'now'")
    db.execute("UPDATE runs SET rules_hash = 'bbbbbbbb' WHERE run_id = 'then'")

    text = "\n".join(balance_report.comparison(db, "now", "then"))
    assert "REFUSED" in text and "DIFFERENT RULES" in text
    assert "delta" not in text, "a refusal must not also print the table it refused"


# --- the matrix --------------------------------------------------------------------------------


def test_the_matrix_is_seat_zeros_win_rate_per_ordered_cell(db) -> None:
    seed_run(db, "r", [
        a_match(0, "marco", "ricon", 0), a_match(1, "marco", "ricon", 0),
        a_match(2, "marco", "ricon", 1), a_match(3, "ricon", "marco", 1),
    ])
    cells = metrics.harvester_matrix(db, "r")
    assert cells[("marco", "ricon")].wins == 2
    assert cells[("marco", "ricon")].total == 3
    assert cells[("ricon", "marco")].wins == 0


def test_overall_counts_a_harvester_in_both_seats(db) -> None:
    """A Harvester measured only as player 0 has first-player advantage baked into its number."""
    seed_run(db, "r", [a_match(0, "marco", "ricon", 0), a_match(1, "ricon", "marco", 1)])
    overall = metrics.harvester_overall(db, "r")
    assert overall["marco"].wins == 2 and overall["marco"].total == 2
    assert overall["ricon"].wins == 0 and overall["ricon"].total == 2


def test_unfinished_games_are_excluded_rather_than_counted_as_half(db) -> None:
    """Phase 4's ruling: half a win from a game nobody was trying to win is a made-up number."""
    seed_run(db, "r", [a_match(0, "marco", "ricon", 0), a_match(1, "marco", "ricon", None)])
    assert metrics.harvester_overall(db, "r")["marco"].total == 1


def test_a_thin_sample_is_marked_rather_than_believed(db) -> None:
    seed_run(db, "r", [a_match(0, "marco", "ricon", 0)])
    assert metrics.harvester_overall(db, "r")["marco"].thin


# --- the cards ---------------------------------------------------------------------------------


def test_a_card_both_players_bought_counts_for_neither(db) -> None:
    """When both sides hold a copy the card cannot be what separated them, so crediting the winner
    would credit it for a game it did not decide."""
    seed_run(db, "r", [
        a_match(0, "marco", "ricon", 0, buys=[("buffo", 0, 2), ("buffo", 1, 2)], seen=["buffo"]),
        a_match(1, "marco", "ricon", 0, buys=[("buffo", 0, 2)], seen=["buffo"]),
    ])
    stats = metrics.card_stats(db, "r")
    assert stats["buffo"]["bought"] == 3
    assert stats["buffo"]["decided"] == 1, "the contested game must not be counted"
    assert stats["buffo"]["wins"] == 1


def test_cost_peers_are_what_a_card_is_judged_against(db) -> None:
    """The correction that makes the Aedyn table readable. Win rate given bought tracks COST, so a
    62% eight-cost among 63% eight-costs is unremarkable and a 62% two-cost is the outlier."""
    # Realistic bucket sizes: a handful of cards per cost, as the real Aedyn has.
    stats = {f"cheap_{i}": {"rate": metrics.Rate(50, 400)} for i in range(4)}
    stats.update({f"dear_{i}": {"rate": metrics.Rate(280, 400)} for i in range(4)})
    costs = {name: (1 if name.startswith("cheap") else 8) for name in stats}

    baselines = metrics.cost_baselines(stats, costs)
    assert baselines[1] == pytest.approx(0.125)
    assert baselines[8] == pytest.approx(0.70)

    # A 70% eight-cost sitting exactly on its peers must NOT be flagged, even though 70% is
    # outside the raw band. This is the whole point of the correction.
    flagged = [card_id for card_id, *_ in metrics.breaches(stats, costs)]
    assert not [name for name in flagged if name.startswith("dear")]

    # The same 70% on a CHEAP card is a real outlier, and the median baseline does not let the
    # outlier hide itself the way a mean would.
    stats["cheap_outlier"] = {"rate": metrics.Rate(280, 400)}
    costs["cheap_outlier"] = 1
    flagged = [card_id for card_id, *_ in metrics.breaches(stats, costs)]
    assert "cheap_outlier" in flagged


def test_a_tiny_cost_bucket_falls_back_to_the_pool_median(db) -> None:
    """A bucket of two cannot supply a baseline: the median IS the midpoint, so one outlier drags
    it halfway and hides itself. Below MIN_PEERS the pool-wide median is used instead."""
    stats = {f"c{i}": {"rate": metrics.Rate(200, 400)} for i in range(6)}
    costs = {name: 3 for name in stats}
    stats["lonely"] = {"rate": metrics.Rate(360, 400)}
    costs["lonely"] = 9
    baselines = metrics.cost_baselines(stats, costs)
    assert baselines[9] == pytest.approx(0.5), "a one-card bucket must not baseline on itself"
    assert "lonely" in [card_id for card_id, *_ in metrics.breaches(stats, costs)]


def test_both_tails_are_flagged(db) -> None:
    """A card nobody ever wins with is dead weight in an eighty-card pool -- a different failure
    from a card that wins on sight, but a failure all the same."""
    stats = {"dud": {"rate": metrics.Rate(5, 200)}, "bomb": {"rate": metrics.Rate(195, 200)}}
    directions = {direction for _, _, direction, _ in metrics.breaches(stats)}
    assert directions == {"above", "below"}


def test_a_rate_inside_the_band_is_never_flagged(db) -> None:
    stats = {"fine": {"rate": metrics.Rate(100, 200)}}
    assert not metrics.breaches(stats)


# --- the ladder --------------------------------------------------------------------------------


def test_every_card_lands_on_exactly_one_rung() -> None:
    survey = complexity.survey()
    counted = sum(len(ids) for ids in survey["by_rung"].values())
    assert counted == survey["cards"]
    seen: set[str] = set()
    for ids in survey["by_rung"].values():
        assert not (seen & set(ids))
        seen |= set(ids)


def test_type_is_not_treated_as_a_synergy_predicate() -> None:
    """"Damage a creature" restricts what may be targeted; it does not make a card's value depend
    on which other cards exist. Counting it put thirty cards on the engine rung and made the
    measurement useless, which is how the distinction was found."""
    assert "type" not in complexity.CLASS_PREDICATES
    assert "tribe" in complexity.CLASS_PREDICATES


def test_the_reactive_rung_is_the_one_being_measured() -> None:
    """The number `design-ladder.md` exists to move. Pinned loosely -- this test should fail when
    the set gets deliberately more interactive, and that failure is the signal to update the doc."""
    survey = complexity.survey()
    reactive = survey["by_rung"][3]
    assert 3 <= len(reactive) <= 20, (
        f"the reactive rung now holds {len(reactive)} cards; if that was deliberate, update the "
        f"numbers quoted in shared/docs/design-ladder.md")
    assert set(survey["quick"]) <= set(reactive)


def test_headroom_only_lists_things_with_a_handler() -> None:
    """The whole value of the list is that a card written from it costs a data edit. A reserved
    keyword has no handler, so it is listed separately and never as free."""
    headroom = complexity.headroom()
    assert "ON_DAMAGED" in headroom["unused_triggers"]
    assert set(headroom["reserved_keywords"]) >= {"AMBUSH", "CHARM", "DOUBLE_STRIKE"}
    assert not set(headroom["reserved_keywords"]) & set(headroom["unused_triggers"])


# --- the page ------------------------------------------------------------------------------


def test_the_html_report_renders_the_same_numbers_as_the_text(db, tmp_path) -> None:
    """The page takes the rendered text as an argument precisely so the two cannot disagree, and
    it must survive a run with thin cells and a card nobody ever bought."""
    from aedyn_climb.analysis import report_html

    seed_run(db, "r", [
        a_match(0, "marco", "ricon", 0, buys=[("buffo", 0, 2)], seen=["buffo"]),
        a_match(1, "ricon", "marco", 1, buys=[("buffo", 1, 2)], seen=["buffo", "root_bat"]),
        a_match(2, "marco", "ricon", None),
    ])
    path = report_html.write_html(tmp_path / "r.html", db, "r", "TEXT-MARKER")
    page = path.read_text(encoding="utf-8")
    assert "TEXT-MARKER" in page, "the text report must be carried on the page"
    assert "<table class='matrix'" in page
    assert "vs cost peers" in page
    assert "marco" in page and "ricon" in page


def test_a_legacy_run_says_so_on_the_page(db, tmp_path) -> None:
    """The loudest thing on the page, because pooling a legacy run with a current one is the
    mistake the whole card_set_hash column exists to prevent."""
    from aedyn_climb.analysis import report_html

    seed_run(db, "old", [a_match(0, "marco", "ricon", 0)],
             card_set_hash="legacy-unrecoverable")
    page = report_html.write_html(tmp_path / "old.html", db, "old", "").read_text(encoding="utf-8")
    assert "Legacy run" in page


def test_an_evals_own_win_rate_is_readable_back_off_the_run(db) -> None:
    """The gap this closes: `eval_agent` printed the agent's record once when the run finished and
    never stored which seat it played, so a finished run could not answer its own question.
    Recovering it meant recomputing the seat schedule from `match_id`.

    Seat 0's rate is NOT the answer -- an eval alternates the subject between seats on purpose, so
    seat 0 averages the two policies. Here the subject wins both its games and seat 0 wins one."""
    records = [a_match(0, "marco", "ricon", 0), a_match(1, "marco", "ricon", 1)]
    records[0]["agent_seat"] = 0
    records[1]["agent_seat"] = 1
    seed_run(db, "eval", records)

    subject = results_db.subject_record(db, "eval")
    assert subject["wins"] == 2 and subject["losses"] == 0
    assert subject["rate"] == 1.0
    assert metrics.harvester_overall(db, "eval")["marco"].rate == 0.5, "seat 0 is a different sum"


def test_a_run_with_no_subject_says_so_rather_than_guessing(db) -> None:
    """A self-play run has no subject -- both seats are -- and a run predating the column has one
    nobody recorded. Both must come back as None rather than as a plausible-looking number."""
    seed_run(db, "selfplay", [a_match(0, "marco", "ricon", 0)])
    assert results_db.subject_record(db, "selfplay") is None
