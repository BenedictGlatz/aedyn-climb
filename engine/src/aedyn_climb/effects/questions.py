"""What a link has to ask before it can resolve.

Q23 locks a link's prices and targets when it is added, so every question an effect asks is asked
then, one at a time, and the answers accumulate on the frame as `choices`. The walk below is what
turns an effect record into that sequence of questions -- and it is deterministic in the same way
twice over, which is what lets the flat `choices` list be divided back up between the atoms:

* **the number of questions an atom asks does not depend on the answers.** `up_to 2` asks one
  question whose answer may name nought, one or two cards; it never becomes two questions.
* **a bound value is asked once per walk, by the first atom that mentions it.** Apex Ibex writes
  the same `choose` expression in two atoms and Q29 makes them one number, so the second atom is
  silent. Tracked *within* the walk rather than by looking for the answer in `bindings`: the
  binding survives between walks, so reading it would make the question list shrink on the second
  pass and every later answer would line up against the wrong question.

`SCOUT` is the one atom asking more than one, and it asks them in the order its text reads them:
which revealed card you keep, then which card in your own Observation makes room for it.
"""

from __future__ import annotations

from typing import Any, Iterator

from .. import board, queries, selectors, state as st
from ..context import Context

Question = dict[str, Any]

#: Atoms whose `destination` may be a tile the player picks, or omitted entirely -- Teleport with
#: no destination means "a free tile nearby", which is still a choice.
_PLACING_ATOMS = ("TELEPORT", "MOVE", "SUMMON")


def _choose_queries(atom: dict[str, Any]) -> Iterator[dict[str, Any]]:
    """Every `choose` expression the atom mentions, target included -- `exactly {choose}` puts one
    inside the selector rather than in `params`."""
    seen: list[str] = []
    for value in _walk(atom):
        if isinstance(value, dict) and "choose" in value and len(value) == 1:
            key = queries.binding_key(value)
            if key not in seen:
                seen.append(key)
                yield value


def _walk(value: Any) -> Iterator[Any]:
    yield value
    if isinstance(value, dict):
        for item in value.values():
            yield from _walk(item)
    elif isinstance(value, list):
        for item in value:
            yield from _walk(item)


def atom_questions(state: dict[str, Any], atom: dict[str, Any], context: Context,
                   already_asked: set[str] | None = None) -> list[Question]:
    """The questions this one atom asks, in order.

    `already_asked` carries the `choose` expressions an earlier atom in the same walk has put a
    question for. It is deliberately not `bindings`: a binding outlives the walk that made it, so
    asking against it would give a shorter list on the second pass.
    """
    seen = already_asked if already_asked is not None else set()
    asked: list[Question] = []

    for query in _choose_queries(atom):
        key = queries.binding_key(query)
        if key in seen:
            continue
        seen.add(key)
        spec = query["choose"]
        question: Question = {"kind": "CHOOSE_NUMBER", "player": context.resolver,
                              "min": queries.number(spec["min"], context)}
        if "max" in spec:
            question["max"] = queries.number(spec["max"], context)
        asked.append(question)

    target = atom["target"]
    if selectors.is_choice(target):
        low, high = selectors.choice_bounds(target, context)
        asked.append({"kind": "CHOOSE_TARGETS", "player": selectors.chooser(target, context),
                      "min": low, "max": high})

    asked += _placement_questions(state, atom, context)
    asked += _scout_questions(state, atom, context)
    return asked


def _placement_questions(state: dict[str, Any], atom: dict[str, Any],
                         context: Context) -> list[Question]:
    if atom["effect"] not in _PLACING_ATOMS:
        return []
    destination = (atom.get("params") or {}).get("destination")
    if destination is None:
        # Teleport with no destination is "a free tile nearby" and Summon with none is "within
        # your Harvester's summoning range" -- both a choice, and both spelled by the keyword
        # rather than by the card, which is why they are not `chosen_tile` in the data.
        return [{"kind": "CHOOSE_TILE", "player": context.resolver}]
    if destination["select"] == "chosen_tile":
        return [{"kind": "CHOOSE_TILE", "player": context.resolver}]
    return []


def _scout_questions(state: dict[str, Any], atom: dict[str, Any],
                     context: Context) -> list[Question]:
    if atom["effect"] != "SCOUT":
        return []
    revealed = state["aedyn"][:queries.number(atom["params"]["count"], context)]
    row = [slot for slot in st.pile(state, context.resolver, "observation") if slot]
    asked: list[Question] = []
    if revealed:
        asked.append({"kind": "CHOOSE_TARGETS", "player": context.resolver, "min": 1, "max": 1})
    if row:
        asked.append({"kind": "CHOOSE_TARGETS", "player": context.resolver, "min": 1, "max": 1})
    return asked


def walk(state: dict[str, Any], atoms: list[dict[str, Any]],
         context: Context) -> tuple[Question | None, list[list[dict[str, Any]]]]:
    """Replay the questions against the answers already given.

    Returns the next unanswered question -- `None` when the link is ready to resolve -- and the
    answers grouped by atom, which is what the resolver needs to hand each atom its own.
    """
    answers = (context.frame or {}).get("choices", [])
    index = 0
    grouped: list[list[dict[str, Any]]] = []
    already_asked: set[str] = set()

    for atom in atoms:
        mine: list[dict[str, Any]] = []
        for question in atom_questions(state, atom, context, already_asked):
            question = dict(question)
            if index < len(answers):
                answer = answers[index]
                _bind(question, atom, answer, context)
                mine.append(answer)
                index += 1
                continue
            _label(question, atom)
            return question, grouped
        grouped.append(mine)
    return None, grouped


def _bind(question: Question, atom: dict[str, Any], answer: dict[str, Any],
          context: Context) -> None:
    if question["kind"] != "CHOOSE_NUMBER" or context.frame is None:
        return
    for query in _choose_queries(atom):
        key = queries.binding_key(query)
        if key not in context.frame.get("bindings", {}):
            context.frame.setdefault("bindings", {})[key] = answer["number"]
            return


def _label(question: Question, atom: dict[str, Any]) -> None:
    """The engine needs nothing more than the kind and the bounds, but a client rendering the
    prompt needs to know which atom it belongs to -- and `legal_actions` needs it to enumerate
    the legal answers."""
    question["atom"] = atom


def legal_tiles(state: dict[str, Any], atom: dict[str, Any], context: Context) -> list[board.Tile]:
    """Where a CHOOSE_TILE may land. Free tiles only; a `where` on the location narrows them
    further (Q47), and an omitted destination means the keyword's own default."""
    from .. import predicates

    destination = (atom.get("params") or {}).get("destination")
    free = [tile for tile in board.all_tiles() if st.is_free(state, tile)]
    if destination is None:
        return _default_tiles(state, atom, context, free)
    where = destination.get("where")
    return [tile for tile in free if predicates.tile_matches(tile, where, context)]


def _default_tiles(state: dict[str, Any], atom: dict[str, Any], context: Context,
                   free: list[board.Tile]) -> list[board.Tile]:
    if atom["effect"] == "SUMMON":
        # "With no location given, it enters within your Harvester's summoning range."
        from .. import summoning

        return summoning.summon_tiles(state, context.resolver)
    # Teleport: "with no location, the card moves to a free tile nearby."
    anchor = context.source
    inst = st.find(state, anchor) if anchor else None
    if inst is None or inst["zone"] != "field":
        return free
    return [tile for tile in board.neighbours(inst["tile"]) if st.is_free(state, tile)]
