"""Contract tests for the card set.

Written in 1b against eight hand-made cards chosen to break the schema; since 1d imported the
rest of the First Set, they run over all of it. The tests assert the card data actually honours
the keyword registry, so a
card cannot quietly invent a keyword, a trigger or an effect atom that the engine has no handler
for. Per CLAUDE.md hard rule 5, changing the contract must break a test in the same commit.

This file lands the card -> keyword FOREIGN KEY check that Phase 1a deferred to 1c. It was
deferred because no cards existed; they exist now, so it belongs here.

Both of these landed in 1c, in test_card_schema.py, once the target grammar was settled:
  * params match the registry's declared arity and types
  * an atom carries a target exactly when its keyword declares one

STILL NOT COVERED: every `status: "v1"` keyword has a registered engine effect handler. That one
needs an engine, so it lands in Phase 3.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
CARDS_DIR = REPO_ROOT / "shared" / "cards"
REGISTRY_PATH = REPO_ROOT / "shared" / "protocol" / "keywords.json"
LOCALE_PATH = REPO_ROOT / "shared" / "locales" / "en.json"

# The eight cards written by hand in 1b. They are the ones carrying modelling the importer
# could not do, so losing one to a re-import is the specific accident worth a named test.
HAND_WRITTEN_IDS = {
    "provisions_forest", "chomper", "nobb_apprentice", "nobb_root_induced",
    "adamant_pear", "inferno_phoenix", "thunderstorm_behemoth", "coral_koi_dragon",
}

# The First Set as the sheet prints it: 145 physical copies over 71 distinct cards.
EXPECTED_CARDS = 71
EXPECTED_COPIES = 145

# Where each kind of card lives, relative to shared/cards/. Mirrors importer/build.py FOLDERS --
# duplicated on purpose, so moving a card without moving its rule fails here.
EXPECTED_FOLDERS = {
    ("starter", "harvester"): "harvesters",
    ("starter", "creature"): "starter/creature",
    ("starter", "fruit"): "starter/fruit",
    ("starter", "token"): "tokens",
    ("aedyn", "creature"): "aedyn/creature",
    ("aedyn", "fruit"): "aedyn/fruit",
}


@pytest.fixture(scope="module")
def registry() -> dict[str, Any]:
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def locale() -> dict[str, str]:
    return json.loads(LOCALE_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def cards() -> list[dict[str, Any]]:
    return [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(CARDS_DIR.rglob("*.json"))
    ]


def iter_atoms(card: dict[str, Any]):
    for effect in card["effects"]:
        for atom in effect["atoms"]:
            yield atom


def text_keys(card: dict[str, Any]) -> list[str]:
    """Every locale key a card points at: its name, its subtitle where it has one, one per effect
    row, the Harvester DNA row, and the transitional card-level one where printed text is still
    waiting to be modelled."""
    keys = [card["name_key"]] + [effect["text_key"] for effect in card["effects"]]
    if "subtitle_key" in card:
        keys.append(card["subtitle_key"])
    if card.get("transformation"):
        keys.append(card["transformation"]["text_key"])
    return keys + ([card["text_key"]] if "text_key" in card else [])


def test_the_whole_first_set_is_present(cards: list[dict[str, Any]]) -> None:
    """145 printed rows, 71 distinct cards. A drop in either means the import lost something."""
    assert len(cards) == EXPECTED_CARDS
    assert sum(card["copies"] for card in cards) == EXPECTED_COPIES


def test_the_hand_written_cards_survived_the_import(cards: list[dict[str, Any]]) -> None:
    """1d imports the sheet, but the eight 1b cards carry hand modelling the sheet cannot express
    -- Inferno Phoenix's drain cost, Coral Koi-Dragon's two-context target, Chomper's rebalanced
    2 Root. The importer refuses to overwrite an existing file for exactly this reason; this is
    the check that a future `--force` cannot quietly undo it."""
    assert HAND_WRITTEN_IDS <= {card["id"] for card in cards}


def test_every_transformation_names_a_card_that_exists(cards: list[dict[str, Any]]) -> None:
    """A third foreign key, and the one 1d created: `transformation.into` is DERIVED from the
    printed first name rather than tabulated, so a Harvester whose two forms are named
    inconsistently on the sheet would point at nothing. Twelve pairs, and the transformation is
    the whole second half of a Harvester -- a dangling id is a Harvester that cannot flip."""
    ids = {card["id"] for card in cards}
    dangling = [
        (card["id"], card["transformation"]["into"])
        for card in cards
        if card.get("transformation") and card["transformation"]["into"] not in ids
    ]
    assert not dangling, f"transformations pointing at no card: {dangling}"

    bases = [card for card in cards if card.get("transformation")]
    assert len(bases) == 12, (
        f"expected 12 transforming Harvesters, found {len(bases)} -- the set is six pairs per "
        f"side of the DNA symbol and a change here is a change to the roster"
    )


def test_each_card_sits_in_the_folder_its_kind_dictates(cards: list[dict[str, Any]]) -> None:
    """The tree is navigable by hand only while the layout is a rule rather than a habit."""
    by_id = {card["id"]: card for card in cards}
    wrong = []
    for path in CARDS_DIR.rglob("*.json"):
        card = by_id[path.stem]
        expected = EXPECTED_FOLDERS[(card["source"], card["type"])]
        actual = path.parent.relative_to(CARDS_DIR).as_posix()
        if actual != expected:
            wrong.append((card["id"], actual, expected))
    assert not wrong, f"cards filed under the wrong folder: {wrong}"


def test_id_matches_filename(cards: list[dict[str, Any]]) -> None:
    on_disk = {path.stem for path in CARDS_DIR.rglob("*.json")}
    assert {card["id"] for card in cards} == on_disk


def test_ids_are_unique(cards: list[dict[str, Any]]) -> None:
    ids = [card["id"] for card in cards]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("field,vocab", [
    ("source", "card_source"),
    ("type", "card_type"),
    ("faction", "faction"),
])
def test_enum_fields_use_declared_vocabulary(
    cards: list[dict[str, Any]], registry: dict[str, Any], field: str, vocab: str
) -> None:
    allowed = set(registry["vocabularies"][vocab])
    bad = {c["id"]: c[field] for c in cards if c[field] not in allowed}
    assert not bad, f"{field} outside the declared vocabulary: {bad}"


def test_every_keyword_exists_in_the_registry(
    cards: list[dict[str, Any]], registry: dict[str, Any]
) -> None:
    """The foreign key. A card naming a keyword the registry does not carry is the exact drift
    the registry exists to prevent."""
    known = {entry["id"] for entry in registry["keywords"]}
    bad = {c["id"]: sorted(set(c["keywords"]) - known) for c in cards if set(c["keywords"]) - known}
    assert not bad, f"cards referencing unknown keywords: {bad}"


def test_every_effect_atom_names_a_registry_keyword(
    cards: list[dict[str, Any]], registry: dict[str, Any]
) -> None:
    known = {entry["id"] for entry in registry["keywords"]}
    bad = {
        card["id"]: atom["effect"]
        for card in cards
        for atom in iter_atoms(card)
        if atom["effect"] not in known
    }
    assert not bad, f"effect atoms with no registry entry: {bad}"


def test_keyword_id_params_reference_real_keywords(
    cards: list[dict[str, Any]], registry: dict[str, Any]
) -> None:
    """TRIGGER_EFFECT and MODIFY_EFFECT take a keyword id as a parameter -- a second foreign key,
    and the one most likely to rot, since it is buried inside params."""
    known = {entry["id"] for entry in registry["keywords"]}
    bad = []
    for card in cards:
        for atom in iter_atoms(card):
            named = atom.get("params", {}).get("keyword")
            if named is not None and named not in known:
                bad.append((card["id"], named))
            where = atom.get("target", {}).get("where", {})
            has = where.get("has_keyword")
            if has is not None and has not in known:
                bad.append((card["id"], has))
    assert not bad, f"params naming unknown keywords: {bad}"


def test_every_trigger_uses_the_declared_vocabulary(
    cards: list[dict[str, Any]], registry: dict[str, Any]
) -> None:
    allowed = set(registry["vocabularies"]["trigger"])
    bad = {
        card["id"]: effect["trigger"]
        for card in cards
        for effect in card["effects"]
        if effect["trigger"] not in allowed
    }
    assert not bad, f"triggers outside the declared vocabulary: {bad}"


def test_every_key_resolves_in_the_locale(
    cards: list[dict[str, Any]], locale: dict[str, str]
) -> None:
    missing = [
        key
        for card in cards
        for key in text_keys(card)
        if key not in locale
    ]
    assert not missing, f"card keys absent from en.json: {missing}"


def test_effect_text_keys_match_their_position(cards: list[dict[str, Any]]) -> None:
    """`card.<id>.effect.<n>.text` names the effect's own place in `effects`. Reordering effects
    without renaming the keys would repoint every row's text one row over, silently -- so the
    convention is asserted rather than trusted."""
    bad = [
        (card["id"], index, effect["text_key"])
        for card in cards
        for index, effect in enumerate(card["effects"], start=1)
        if effect["text_key"] != f"card.{card['id']}.effect.{index}.text"
    ]
    assert not bad, f"effect text keys that do not match their position: {bad}"


def test_only_unfinished_cards_carry_a_card_level_text_key(cards: list[dict[str, Any]]) -> None:
    """A finished card's text lives on its effects, one row each. The card-level key holds only
    printed text no modelled effect carries yet, so it belongs exclusively to cards that are
    visibly unfinished -- and clearing a `$todo` without splitting its text fails here."""
    bad = [card["id"] for card in cards if "text_key" in card and "$todo" not in card]
    assert not bad, f"finished cards still carrying a card-level text key: {bad}"


def test_a_subtitle_key_names_its_own_card(cards: list[dict[str, Any]]) -> None:
    """`card.<id>.subtitle`, the same convention `name_key` follows. Only the Harvesters carry
    one -- every other card in the set is a plain noun with nothing to put on a second line."""
    bad = [(card["id"], card["subtitle_key"]) for card in cards
           if "subtitle_key" in card and card["subtitle_key"] != f"card.{card['id']}.subtitle"]
    assert not bad, f"subtitle keys that do not match their card: {bad}"

    without = [card["id"] for card in cards
               if card["type"] == "harvester" and "subtitle_key" not in card]
    assert not without, f"Harvesters with no subtitle: {without}"


def test_no_name_still_carries_its_subtitle(
    cards: list[dict[str, Any]], locale: dict[str, str]
) -> None:
    """The split has to actually happen in the locale, not only in the schema.

    A name string that still reads `Nobb, the Forest's Apprentice` would print the epithet twice
    on the frame -- once on the name line and once under it. The comma is the tell for the ten
    that were punctuated that way; the other epithets (`Dalora the Tactician`) have no punctuation
    at all, which is why the split is a locale key and not a render-time rule.
    """
    bad = [card["id"] for card in cards
           if "subtitle_key" in card and "," in locale[card["name_key"]]]
    assert not bad, f"names that still contain their subtitle: {bad}"


def test_every_transformation_prints_how_it_happens(cards: list[dict[str, Any]]) -> None:
    """The DNA row is a printed row that is not an effect (Phase 5 step 7).

    `frame_row()` files effects into the three effect rows and can never produce this one, so the
    text hangs off `transformation` itself. A Harvester that transforms always prints how -- the
    schema requires the key, and this pins its name to the card the way the effect keys are
    pinned to their position.
    """
    bad = [(card["id"], card["transformation"]["text_key"]) for card in cards
           if card.get("transformation")
           and card["transformation"]["text_key"] != f"card.{card['id']}.transformation.text"]
    assert not bad, f"transformation text keys that do not match their card: {bad}"


def test_only_a_transforming_card_prints_a_dna_row(cards: list[dict[str, Any]]) -> None:
    """A Root-Induced form does not transform again, so it prints no DNA row at all -- the
    schema's `additionalProperties: false` on a null transformation is what enforces it, and this
    says out loud which half of the twenty-four Harvesters is which."""
    with_row = {card["id"] for card in cards if card.get("transformation")}
    assert len(with_row) == 12, f"expected 12 transforming Harvesters, got {sorted(with_row)}"
    assert not any(card_id.endswith("_root_induced") for card_id in with_row)


def test_every_faction_and_tribe_has_a_display_name(
    registry: dict[str, Any], locale: dict[str, str]
) -> None:
    """A faction is a landscape (Q6, revised by Q17) and a tribe is a word in the card's name. Both
    are things rules text says out loud ("your mountain creatures", "your Beetles"), so both need a locale key --
    the i18n rule applies to vocabulary values, not just to cards."""
    missing = [
        f"{kind}.{value}.name"
        for kind in ("faction", "tribe")
        for value in registry["vocabularies"][kind]
        if f"{kind}.{value}.name" not in locale
    ]
    assert not missing, f"vocabulary values with no display name in en.json: {missing}"


def test_tribe_membership_is_derivable_from_the_card_id(
    cards: list[dict[str, Any]], registry: dict[str, Any], locale: dict[str, str]
) -> None:
    """Q6: a card belongs to a tribe when the tribe word appears in its NAME. The engine must
    read that off the stable `id`, never off the localised display string -- `Beetle` is `Kaefer`
    in German, and matching translated text would silently empty the tribe. This test pins the
    id-based reading AND the translation constraint that keeps the printed card honest: wherever
    the id says a tribe, the display name must show the word too."""
    for card in cards:
        for tribe in registry["vocabularies"]["tribe"]:
            if tribe not in card["id"]:
                continue
            shown = locale[card["name_key"]].lower()
            assert tribe in shown, (
                f"{card['id']} is a {tribe} by id but its en name {shown!r} does not say so; "
                f"the rule is unreadable off the card"
            )


def test_card_text_mentions_every_printed_keyword_it_uses(
    cards: list[dict[str, Any]], registry: dict[str, Any], locale: dict[str, str]
) -> None:
    """Q7 keeps effect text hand-authored rather than generated from the atoms, which means text
    and data can drift -- and players trust the text. This is the cheap half of the guard: every
    keyword an effect actually uses must appear in **that effect's own** text.

    Per effect rather than per card since the text split: the frame prints one row per effect, so
    a card whose Strike row silently acquired a Draw is now caught, where a single blob only had
    to mention Draw *somewhere*. Declared card keywords are not checked at all any more -- they
    are rendered from the registry's own `keyword.*.name`, so they cannot drift from it.

    Matching is per WORD, not on the whole name, because cards inflect what they print: the
    GAIN_ROOT atom is named "Gain Root" and Provisions prints "Gain 1 Root". Keywords flagged
    `printed: false` are skipped -- their card-facing form is notation or a phrase, never the
    name, so requiring it would only teach people to disable this test."""
    # `Gain [root]1[/root].` prints as the green Root symbol with the 1 inside it -- the symbol IS
    # the word, so it satisfies this guard exactly as the spelled-out "1 Root" did. Expanded here
    # rather than left to chance: the raw token happens to contain the letters "root", so without
    # this the test would pass on its markup rather than on what a player can read.
    def as_printed(text: str) -> str:
        return re.sub(r"\[root\](.*?)\[/root\]", r"\1 root", text)

    printed = {
        entry["id"]: locale[entry["name_key"]]
        for entry in registry["keywords"]
        if entry["printed"]
    }
    bad = []
    for card in cards:
        for effect in card["effects"]:
            text = as_printed(locale[effect["text_key"]].lower())
            used = {atom["effect"] for atom in effect["atoms"]}
            # A cost is as player-facing as an atom: Inferno Phoenix's wipe is unavailable unless
            # you exhaust three creatures, and a player who cannot read that off the card is
            # misled.
            for kind, kid in (("exhaust", "EXHAUST"), ("drain", "DRAIN"), ("decay", "DECAY")):
                if (effect["cost"] or {}).get(kind):
                    used.add(kid)
            # The keyword an ON_KEYWORD_TRIGGERED effect watches is the whole condition for it
            # firing (Q40), so a player who cannot read it off the row cannot use the card.
            if "trigger_params" in effect:
                used.add(effect["trigger_params"]["keyword"])
            for kid in sorted(used):
                name = printed.get(kid)
                if name is None:
                    continue
                absent = [word for word in name.lower().split() if word not in text]
                if absent:
                    bad.append((card["id"], effect["text_key"], kid, absent))
    assert not bad, f"effect text missing words of a keyword it uses: {bad}"


def test_no_card_hardcodes_a_display_name(cards: list[dict[str, Any]]) -> None:
    """The i18n constraint, enforced rather than trusted."""
    bad = [card["id"] for card in cards if "name" in card or "text" in card]
    assert not bad, f"cards carrying a literal name/text instead of a key: {bad}"


def test_attack_patterns_are_complete_and_non_negative(
    cards: list[dict[str, Any]], registry: dict[str, Any]
) -> None:
    dirs = set(registry["vocabularies"]["direction"])
    for card in cards:
        for field in ("attack_pattern", "summon_pattern"):
            pattern = card[field]
            if pattern is None:
                continue
            assert set(pattern) == dirs, f"{card['id']}.{field}: keys {sorted(pattern)}"
            for key, value in pattern.items():
                assert isinstance(value, int) and value >= 0, f"{card['id']}.{field}.{key}"


def test_only_fruits_lack_combat_stats(cards: list[dict[str, Any]]) -> None:
    """Falls straight out of the source x type split: `type` decides whether stats exist,
    `source` decides whether a cost does. Conflating them would make this untestable."""
    for card in cards:
        if card["type"] == "fruit":
            assert card["stats"] is None, f"{card['id']}: a Fruit should have no stats"
            assert card["attack_pattern"] is None, f"{card['id']}: a Fruit should have no pattern"
        else:
            assert card["stats"] is not None, f"{card['id']}: non-Fruit needs stats"
            assert set(card["stats"]) == {"attack", "hp", "movement"}, card["id"]


def test_only_starters_have_a_null_cost(cards: list[dict[str, Any]]) -> None:
    """Decided in 1b: a starter's cost is null, not 0. The sheet writes 0, but it writes 0 for
    Harvesters too, which are certainly not purchasable -- so the 0 is filler for 'not
    applicable'. null keeps starters out of any effect reading 'cards costing 2 or less'."""
    for card in cards:
        if card["source"] == "starter":
            assert card["cost"] is None, f"{card['id']}: starter cost should be null"
        else:
            assert isinstance(card["cost"], int), f"{card['id']}: aedyn card needs an int cost"


def test_transformation_targets_an_existing_card(cards: list[dict[str, Any]]) -> None:
    ids = {card["id"] for card in cards}
    for card in cards:
        transformation = card.get("transformation")
        if transformation is None:
            continue
        assert transformation["into"] in ids, f"{card['id']} transforms into an unknown card"


def test_transformed_cards_do_not_transform_again(cards: list[dict[str, Any]]) -> None:
    """Transformation is one-way per CLAUDE.md. A cycle would loop the state-based check."""
    by_id = {card["id"]: card for card in cards}
    for card in cards:
        transformation = card.get("transformation")
        if transformation is None:
            continue
        assert by_id[transformation["into"]].get("transformation") is None, (
            f"{card['id']} transforms into a card that transforms again"
        )


def test_dynamic_params_use_the_declared_query_vocabulary(
    cards: list[dict[str, Any]], registry: dict[str, Any]
) -> None:
    """Q4 made dynamic values a general param type: any number on a card may instead be a query
    read off the board at resolution. The vocabulary of query shapes is CLOSED, which is what
    keeps the Phase 6 feature encoding fixed-width -- so an unrecognised shape has to fail here
    rather than at training time."""
    allowed = set(registry["vocabularies"]["query"])
    declared = {entry["id"]: {p["name"]: p["type"] for p in entry["params"]}
                for entry in registry["keywords"]}
    bad = []
    seen = 0
    for card in cards:
        for atom in iter_atoms(card):
            for name, value in atom.get("params", {}).items():
                if not isinstance(value, dict):
                    continue
                # Four param types hold an object and only `int` is ever a query: `location`
                # (Enigma Berries, 1d), `effect` (Dan Root-Induced, Q45) and `target` (Rayguard
                # Beetle's borrowed range, Q47) are the others. Told apart by the registry's
                # declared type rather than by shape-sniffing.
                if declared.get(atom["effect"], {}).get(name) in ("location", "effect", "target"):
                    continue
                seen += 1
                unknown = set(value) - allowed
                if unknown:
                    bad.append((card["id"], name, sorted(unknown)))
                assert len(value) == 1, (
                    f"{card['id']}: param {name} holds {len(value)} query shapes; a dynamic "
                    f"value is exactly one query, not a combination"
                )
    assert not bad, f"params using an undeclared query shape: {bad}"
    assert seen, (
        "no dynamic params found -- Inferno Phoenix is in the eight specifically to exercise "
        "this path, so an empty run means the shape changed and the test went vacuous"
    )


def test_every_effect_declares_a_cost(cards: list[dict[str, Any]]) -> None:
    """`cost` is explicit even when free. An optional field that means something by its absence
    is how a schema rots. Four kinds exist: `root` (Q5 -- no card currently uses one, since
    Nobb's was a misreading), and `exhaust` / `drain` / `decay`, each a target selector whose
    cards are spent to pay. Inferno Phoenix drains 3 nearby Symbiosis creatures; the five cards
    printing `(Decay):` spend themselves, which is what added the fourth kind in 1d. All are
    paid before the atoms run, and a selector cost may name either side's cards -- the Phoenix
    can eat a nearby ENEMY Symbiosis creature to pay."""
    selector_kinds = {"exhaust", "drain", "decay"}
    for card in cards:
        for effect in card["effects"]:
            assert "cost" in effect, f"{card['id']}: effect without an explicit cost"
            cost = effect["cost"]
            if cost is None:
                continue
            assert set(cost) <= {"root"} | selector_kinds, (
                f"{card['id']}: unknown cost kind {sorted(cost)}"
            )
            if "root" in cost:
                assert isinstance(cost["root"], int) and cost["root"] > 0, card["id"]
            for kind in selector_kinds & set(cost):
                assert isinstance(cost[kind], dict), card["id"]
                assert "select" in cost[kind], (
                    f"{card['id']}: {kind} cost is not a target selector"
                )


def test_costs_only_sit_where_a_player_can_choose_to_pay(cards: list[dict[str, Any]]) -> None:
    """A price needs a window in which someone decides to pay it, and that rules out PERMANENT
    and event triggers like ENTER or STRIKE -- nobody is asked. ACTIVATED qualifies obviously.
    ON_EXHAUST qualifies because exhausting for value is a move the controller chooses to make;
    see Q31 for the unsettled case of an OPPONENT exhausting the card."""
    payable = {"ACTIVATED", "ON_EXHAUST"}
    bad = [
        (card["id"], effect["trigger"])
        for card in cards
        for effect in card["effects"]
        if effect["cost"] is not None and effect["trigger"] not in payable
    ]
    assert not bad, f"effects carrying a cost with no window to pay it: {bad}"


def test_every_fruit_states_who_may_eat_it(cards: list[dict[str, Any]]) -> None:
    """Q41: `eaten_by` is a `where` on the Consumer, `null` where anyone may eat the Fruit. It is
    stated either way, so a restriction can never be lost by omission -- and it is stated only by
    Fruits, since nothing else is eaten. One card restricts today; the field exists because the
    legality code cannot read a restriction out of prose."""
    missing = [card["id"] for card in cards
               if card["type"] == "fruit" and "eaten_by" not in card]
    assert not missing, f"Fruits that do not say who may eat them: {missing}"

    elsewhere = [card["id"] for card in cards
                 if card["type"] != "fruit" and "eaten_by" in card]
    assert not elsewhere, f"non-Fruits claiming an eating restriction: {elsewhere}"

    restricted = {card["id"]: card["eaten_by"] for card in cards if card.get("eaten_by")}
    assert restricted == {"abyssal_tempora": {"faction": "water"}}, restricted


def test_putting_a_card_on_top_of_your_deck_is_always_mobilize(
    cards: list[dict[str, Any]], locale: dict[str, str]
) -> None:
    """Q42: no PUT_ON_TOP atom was added, because MOBILIZE already means exactly that and two
    ways to say one thing is what the registry exists to prevent. Every card printing 'put it on
    top of your deck' grants the keyword onto `next_acquired` -- the one selector naming a card
    that does not exist yet, which is what turns 'the next card you acquire' from a pending
    effect into an ordinary grant."""
    granted = {
        card["id"]
        for card in cards
        for atom in iter_atoms(card)
        if atom["effect"] == "GRANT_KEYWORD"
        and atom.get("params", {}).get("keyword") == "MOBILIZE"
        and atom["target"]["select"] == "next_acquired"
    }
    assert granted == {"trunkswinging_prowler", "valorheart_berries", "rayguard_beetle"}, granted

    # And the printed text still says it, so the reuse is not a private shorthand.
    for card in cards:
        for effect in card["effects"]:
            if any(atom["target"]["select"] == "next_acquired" for atom in effect["atoms"]):
                assert "top of your deck" in locale[effect["text_key"]], card["id"]


def test_an_atom_condition_is_only_used_where_the_effect_condition_cannot_reach(
    cards: list[dict[str, Any]]
) -> None:
    """Q43: an effect's `condition` is checked before any of it resolves, so it cannot see what an
    earlier atom chose. The atom-level one exists for exactly that, and it is rare on purpose --
    a condition that does not depend on an earlier atom belongs on the effect, where a reader
    looks for it first."""
    conditioned = {
        (card["id"], atom["effect"])
        for card in cards
        for effect in card["effects"]
        for atom in effect["atoms"]
        if "condition" in atom
    }
    assert conditioned == {("thunderhoove", "DRAW"), ("crowngourd", "DRAW")}, conditioned

    # And never on the first atom, which has nothing before it to read.
    first = [card["id"] for card in cards for effect in card["effects"]
             if "condition" in effect["atoms"][0]]
    assert not first, f"atom conditions on a first atom, where the effect's would do: {first}"


def test_chooser_names_who_picks_not_whose_cards(cards: list[dict[str, Any]]) -> None:
    """Q44: `side` says whose cards are eligible, `chooser` says who points at one. They agree on
    every card but Timid Megalodon, which is the card the field was added for -- your effect,
    their creatures, their choice. Omitting it means the resolving player, so a card that never
    hands the choice over says nothing at all."""
    handed_over = {
        card["id"]
        for card in cards
        for atom in iter_atoms(card)
        if atom["target"].get("chooser") == "opponent"
    }
    assert handed_over == {"timid_megalodon"}, handed_over

    # `resolver` is the default and is never written out -- one way to say a thing.
    spelled_out = [card["id"] for card in cards for atom in iter_atoms(card)
                   if atom["target"].get("chooser") == "resolver"]
    assert not spelled_out, f"cards spelling out the default chooser: {spelled_out}"


def test_a_granted_effect_is_an_effect_without_a_printed_row(
    cards: list[dict[str, Any]], registry: dict[str, Any]
) -> None:
    """Q45: GRANT_EFFECT hands out a whole triggered effect, not a flag. The granted record is an
    `effect_shape` -- the effect record minus `text_key` -- because it is not a row of its own;
    the granting card's row is what prints it. A granted effect claiming a text key would be
    claiming a glyph on a frame that has no room for it."""
    granted = [
        (card["id"], atom["params"]["effect"])
        for card in cards
        for atom in iter_atoms(card)
        if atom["effect"] == "GRANT_EFFECT"
    ]
    assert granted, "no GRANT_EFFECT found -- Dan Root-Induced is its only user"
    triggers = set(registry["vocabularies"]["trigger"])
    for card_id, inner in granted:
        assert "text_key" not in inner, f"{card_id}: a granted effect is not a printed row"
        assert inner["trigger"] in triggers, card_id
        assert inner["atoms"], f"{card_id}: granting an effect with no atoms grants nothing"


def test_absorb_says_how_many_hits_it_stops(cards: list[dict[str, Any]]) -> None:
    """Q55: `amount` caps how much of ONE hit is prevented, `times` how many hits. Both omitted
    means unlimited, so Bulwark Shieldfruit -- which stops exactly one -- has to say `times: 1`
    or it reads as the far stronger card Granite Magora is."""
    absorbs = {
        card["id"]: atom.get("params", {})
        for card in cards
        for atom in iter_atoms(card)
        if atom["effect"] == "ABSORB"
    }
    assert absorbs["bulwark_shieldfruit"]["times"] == 1
    assert "times" not in absorbs["granite_magora"], "Magora stops every hit for the turn"
    for card_id, params in absorbs.items():
        assert params.get("duration"), f"{card_id}: a prevention needs an extent in time"


def test_a_chosen_number_is_bound_once_and_written_alike(cards: list[dict[str, Any]]) -> None:
    """Q49: X on Apex Ibex is the PLAYER'S choice, not a reading off the board -- draw as many as
    you like, decay that many. Q29's rule that a value binds once per resolution was a
    convenience while every X was a board read; with a choice it is load-bearing, because two
    bindings would be two different numbers and the card would not work. The two mentions must
    therefore be the same expression, which is what a resolver keys the binding on."""
    chosen = [
        (card["id"], effect["text_key"], effect)
        for card in cards
        for effect in card["effects"]
        if json.dumps(effect).count('"choose"')
    ]
    assert chosen, "no chosen values found -- Apex Ibex is the only card with one"
    for card_id, _, effect in chosen:
        written = [json.dumps(value, sort_keys=True)
                   for value in re_choose(effect)]
        assert len(set(written)) == 1, (
            f"{card_id}: one resolution mentions {len(set(written))} different chosen values; "
            f"a card that means one X has to write one X"
        )
        assert len(written) > 1, f"{card_id}: a chosen value used once needs no binding rule"


def re_choose(node: Any) -> list[dict[str, Any]]:
    """Every `choose` object anywhere inside an effect, in document order."""
    found: list[dict[str, Any]] = []
    if isinstance(node, dict):
        if "choose" in node:
            found.append(node)
        for value in node.values():
            found += re_choose(value)
    elif isinstance(node, list):
        for value in node:
            found += re_choose(value)
    return found


def test_borrowed_geometry_names_the_cards_it_is_read_off(cards: list[dict[str, Any]]) -> None:
    """Q47: `in_range_of` used to take an anchor -- self, consumer, event -- and two cards have no
    anchor, because their geometry is read off a SET of other cards. Temporal Shifter moves to a
    tile in range of your Forest cards; Rayguard Beetle attacks in range of your Beetles. Both
    now pass a selector, which is the one change that served both."""
    borrowed = []
    for card in cards:
        for atom in iter_atoms(card):
            for value in (atom.get("params") or {}).values():
                anchor = (value.get("where") or {}).get("in_range_of") if isinstance(value, dict) else None
                if isinstance(anchor, dict):
                    borrowed.append((card["id"], anchor))
            lender = (atom.get("params") or {}).get("range_of")
            if lender is not None:
                borrowed.append((card["id"], lender))
    assert {card_id for card_id, _ in borrowed} == {"temporal_shifter", "rayguard_beetle"}
    for card_id, selector in borrowed:
        assert selector["select"] == "all", (
            f"{card_id}: a borrowed range is the UNION of what the lenders project, so the "
            f"selector takes every match rather than one"
        )
        assert selector["side"] == "own", f"{card_id}: only your own cards lend geometry"


def test_only_a_chosen_tile_can_be_narrowed(cards: list[dict[str, Any]]) -> None:
    """`vacated_tile` and `in_front_of` each name one tile, so a `where` on either would be
    filtering a set of one. Q47 gave the narrowing to the only location that has a choice."""
    for card in cards:
        for atom in iter_atoms(card):
            for value in (atom.get("params") or {}).values():
                if isinstance(value, dict) and value.get("select") in {"vacated_tile",
                                                                       "chosen_tile",
                                                                       "in_front_of"}:
                    if "where" in value:
                        assert value["select"] == "chosen_tile", card["id"]


def test_the_two_butches_differ_by_shape_and_not_by_wording(
    cards: list[dict[str, Any]], locale: dict[str, str]
) -> None:
    """Q48: the base form whirls EITHER Butch or a card in range; the Root-Induced form whirls
    Butch AND/OR one. The difference is the whole reason the transformation is worth taking, so
    it has to live in the data rather than only in the printed sentence.

    `exactly: 1` over a union is what makes the base form exclusive. Two `up_to: 1` atoms are
    what make the Root-Induced form inclusive WITHOUT letting it whirl two cards in range, which
    `up_to: 2` over the same union would have allowed."""
    base = next(card for card in cards if card["id"] == "butch")
    grown = next(card for card in cards if card["id"] == "butch_root_induced")

    base_target = base["effects"][0]["atoms"][0]["target"]
    assert base_target["select"] == "exactly" and base_target["count"] == 1
    assert base_target["where"]["any_of"] == [{"is_self": True}, {"in_range_of": "self"}]

    targets = [atom["target"] for atom in grown["effects"][0]["atoms"]]
    assert [t["select"] for t in targets] == ["up_to", "up_to"]
    assert [t["count"] for t in targets] == [1, 1]
    assert targets[0]["where"] == {"is_self": True}, "one slot is Butch himself"
    assert targets[1]["where"] == {"in_range_of": "self"}, "the other is a card in range"

    assert "either" in locale[base["effects"][0]["text_key"]].lower()
    assert "and/or" in locale[grown["effects"][0]["text_key"]].lower()


def test_is_self_and_select_self_are_not_the_same_tool(cards: list[dict[str, Any]]) -> None:
    """They sit close enough that someone will eventually try to collapse them. `select: "self"`
    is always exactly the owning card and cannot be declined; `where: {is_self: true}` narrows a
    candidate set, which is what lets `up_to` make it optional. Only the second can express
    Butch Root-Induced's optional self-whirl, and only the first is worth writing when the target
    is mandatory."""
    # `is_self` appears nested inside `any_of` on the base form, so the search is over the whole
    # `where` rather than its top level.
    filtered_self = sorted({
        card["id"]
        for card in cards
        for atom in iter_atoms(card)
        if '"is_self"' in json.dumps(atom["target"].get("where", {}))
    })
    assert filtered_self == ["butch", "butch_root_induced"], filtered_self

    for card in cards:
        for atom in iter_atoms(card):
            target = atom["target"]
            if target.get("where", {}) == {"is_self": True}:
                assert target["select"] in {"up_to", "exactly"}, (
                    f"{card['id']}: a mandatory self-target is `select: self`, not a filter"
                )


def test_a_side_of_own_is_printed_as_your(
    cards: list[dict[str, Any]], locale: dict[str, str]
) -> None:
    """The printed text decides `side`, and this is the check that keeps the two in step.

    An unqualified "all"/"a card" is `any`; "your opponent's" is `enemy`; and anything narrowed
    to your own cards has to SAY so, because a player reading "double all Symbiosis effects"
    while the data doubles only theirs has been told the wrong thing. That was the one exception
    in the set and it is why Thunderstorm Behemoth's row now reads "your".

    A self-target is exempt: `where: {is_self: true}` is your own card by construction, and
    Butch does not say "your Butch"."""
    bad = []
    for card in cards:
        for effect in card["effects"]:
            text = locale[effect["text_key"]].lower()
            for atom in effect["atoms"]:
                target = atom["target"]
                if target.get("side") != "own" or target.get("where") == {"is_self": True}:
                    continue
                if "your" not in text:
                    bad.append((card["id"], atom["effect"], locale[effect["text_key"]]))
    assert not bad, f"effects narrowed to your own cards without saying so: {bad}"


def test_art_sits_in_its_own_faction_folder(cards: list[dict[str, Any]]) -> None:
    """`card_backgrounds/<faction>/<id>.webp`.

    The faction is on the card AND in the path, which is a fact in two places -- so it is checked
    rather than trusted. Without this, a balance pass that moves a card between factions leaves
    its art in the old folder, which nothing would notice: the renderer just reads the string.

    The id in the path is the ART's id, not the card's. A Root-Induced Harvester reuses its base
    form's illustration, because the transformation is a state and not a different creature.
    """
    bad = []
    for card in cards:
        parts = card["art"].split("/")
        if len(parts) != 3 or parts[0] != "card_backgrounds":
            bad.append((card["id"], card["art"], "not card_backgrounds/<faction>/<file>"))
        elif parts[1] != card["faction"]:
            bad.append((card["id"], card["art"], f"card's faction is {card['faction']}"))
    assert not bad, f"art paths that disagree with their card: {bad}"


def test_a_transformed_harvester_reuses_its_base_form_art(cards: list[dict[str, Any]]) -> None:
    """Both printed Nobb cards carry the same toad. Pinned so a later art pass has to be a
    deliberate choice rather than a file quietly appearing under a transformed card's name."""
    art = {card["id"]: card["art"] for card in cards}
    for card in cards:
        base = card["id"].removesuffix("_root_induced")
        if base == card["id"]:
            continue
        base = "nobb_apprentice" if base == "nobb" else base
        assert art[card["id"]] == art[base], f"{card['id']} does not share {base}'s art"
