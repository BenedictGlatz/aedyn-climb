## Protocol constants for Aedyn Climb.
##
## GENERATED FILE -- DO NOT EDIT. Produced by engine/tools/gen_protocol_gd.py from
## shared/protocol/keywords.json and shared/protocol/state.json. Edit those and regenerate;
## engine/tests/test_protocol.py fails if this file is out of date.
##
## Every enum here is paired with a *_NAMES constant holding the wire strings in the same order,
## so ZONE_NAMES[Zone.FIELD] is the string the engine actually sends. The client should never
## write one of these strings as a literal -- that is the drift this file exists to prevent.
##
## This is vocabulary, not behaviour. No rule, legality check or resolution lives in the client
## (CLAUDE.md hard rule 1); the words below are what it needs to render a state and name an
## action, and nothing more.
class_name Protocol
extends RefCounted

## The contract version. The engine sends it on every state and expects it on every action; a
## mismatch must fail loudly rather than half-decode.
const PROTOCOL_VERSION := "2.10"

## The playing field, from rules_overview.md. Written here so the client never invents its own.
const BOARD_WIDTH := 5
const BOARD_HEIGHT := 6

enum Phase { PREPARATION, ACTION, END }
const PHASE_NAMES: PackedStringArray = ["PREPARATION", "ACTION", "END"]

enum TurnStep { MOVEMENT, SUMMON, STRIKE }
const TURN_STEP_NAMES: PackedStringArray = ["movement", "summon", "strike"]

enum Zone { FIELD, HAND, DECK, DRAINED, DECAY, OBSERVATION, OBSERVATION_DECAY, AEDYN }
const ZONE_NAMES: PackedStringArray = ["field", "hand", "deck", "drained", "decay", "observation", "observation_decay", "aedyn"]

enum Facing { N, S }
const FACING_NAMES: PackedStringArray = ["N", "S"]

enum ActionType { MOVE, SUMMON, STRIKE, EAT_FRUIT, ACTIVATE, BUY, REFRESH, BEGIN_STEP, END_TURN, PASS, CHOOSE }
const ACTION_TYPE_NAMES: PackedStringArray = ["MOVE", "SUMMON", "STRIKE", "EAT_FRUIT", "ACTIVATE", "BUY", "REFRESH", "BEGIN_STEP", "END_TURN", "PASS", "CHOOSE"]

enum DecisionKind { RESPOND, ORDER_TRIGGERS, CHOOSE_TARGETS, CHOOSE_TILE, CHOOSE_NUMBER, CHOOSE_CONSUMER }
const DECISION_KIND_NAMES: PackedStringArray = ["RESPOND", "ORDER_TRIGGERS", "CHOOSE_TARGETS", "CHOOSE_TILE", "CHOOSE_NUMBER", "CHOOSE_CONSUMER"]

enum FrameKind { EFFECT, MOVE, SUMMON, STRIKE }
const FRAME_KIND_NAMES: PackedStringArray = ["EFFECT", "MOVE", "SUMMON", "STRIKE"]

enum MessageType { JOIN, STATE, ACT, SET_LOADOUT, NEW_GAME, SERVER_INFO, SEATS, ERROR }
const MESSAGE_TYPE_NAMES: PackedStringArray = ["JOIN", "STATE", "ACT", "SET_LOADOUT", "NEW_GAME", "SERVER_INFO", "SEATS", "ERROR"]

enum SeatOccupant { EMPTY, PLAYER, BOT }
const SEAT_OCCUPANT_NAMES: PackedStringArray = ["empty", "player", "bot"]
