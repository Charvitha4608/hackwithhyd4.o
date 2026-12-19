"""PhoneSim: a pure Python model of the simulated phone (no browser, no I/O).

Why: the engine decides "right tap / slip / lost" from the screen shown AFTER a tap. The replay
simulator and the end-to-end tests must hand it exactly what the browser's ``readScreen()`` would
report, so this module mirrors, one to one:

* ``frontend/src/phone/transitions.ts`` - the navigation table (``TRANSITIONS``, ``GLOBAL_RULES``,
  ``PARENT``, ``applyMove``, ``afterPinEntered``, ``locationFor``). ``tests/test_sim_phone.py``
  parses that file and ``transitions.check.ts`` as text and fails if the two drift apart.
* the rendered screens (``frontend/src/phone/apps/*.tsx`` + ``PhoneShell``): element ids, roles,
  labels (contact / thread ids, never message text), icons, colours and digit values. Boxes are
  approximate frame px inside 390x844, close to the Tailwind layout.

``bank.pin`` is secure: its snapshot is ``secure: true, elements: []``, it accepts no taps, and
``enter_pin()`` moves on without ever seeing a digit (invariant 4).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from app.contracts import SECURE_SCREENS, ScreenElement, ScreenSnapshot

PHONE_WIDTH = 390
PHONE_HEIGHT = 844
NAV_BAR_PX = 56
STATUS_BAR_PX = 32
#: bottom of the screen area (above the Android system bar)
SCREEN_BOTTOM = PHONE_HEIGHT - NAV_BAR_PX

CONTACT_IDS: tuple[str, ...] = ("chinna", "ravi", "lakshmi", "dr_rao")
#: fixed fictional call log on phone.recents (newest first), as in PhoneApp.tsx
RECENTS_ORDER: tuple[str, ...] = ("chinna", "dr_rao", "lakshmi", "ravi")
NEW_PAYEE = "new"
DEFAULT_NEW_PAYEE_MASKED = "xxxxxx3210"
DEFAULT_BALANCE = 48250
MAX_DIAL_DIGITS = 15
MAX_AMOUNT_DIGITS = 7
HOME = "home.main"

SCREEN_IDS: tuple[str, ...] = (
    "home.main",
    "phone.keypad",
    "phone.recents",
    "phone.favourites",
    "phone.contact",
    "call.video.ringing",
    "call.voice.ringing",
    "bank.home",
    "bank.payees",
    "bank.amount",
    "bank.review",
    "bank.pin",
    "bank.success",
    "bank.safety",
    "bank.safety.on",
    "messages.inbox",
    "messages.thread",
    "chat.list",
    "chat.thread",
)

#: canonical parent of each screen (transitions.ts PARENT): the back stack navigate() rebuilds
PARENT: dict[str, str | None] = {
    "home.main": None,
    "phone.keypad": "home.main",
    "phone.recents": "home.main",
    "phone.favourites": "home.main",
    "phone.contact": "phone.favourites",
    "call.video.ringing": "phone.contact",
    "call.voice.ringing": "phone.contact",
    "bank.home": "home.main",
    "bank.payees": "bank.home",
    "bank.amount": "bank.payees",
    "bank.review": "bank.amount",
    "bank.pin": "bank.review",
    "bank.success": "bank.home",
    "bank.safety": "bank.home",
    "bank.safety.on": "bank.home",
    "messages.inbox": "home.main",
    "messages.thread": "messages.inbox",
    "chat.list": "home.main",
    "chat.thread": "chat.list",
}

_CARRIED_PARAMS = ("contact_id", "payee_masked", "amount", "thread_id")

Params = dict[str, Any]


# ---------------------------------------------------------------------------
# Location, context, moves (transitions.ts PhoneLocation / TransitionContext / Move)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class HistoryEntry:
    screen: str
    params: Mapping[str, Any]


@dataclass(frozen=True)
class Location:
    """Where the phone is: screen, its params and the back stack (oldest first)."""

    screen: str
    params: Mapping[str, Any] = field(default_factory=dict)
    history: tuple[HistoryEntry, ...] = ()


@dataclass(frozen=True)
class PayLink:
    amount: int
    payee_masked: str


@dataclass(frozen=True)
class Context:
    """Read-only facts a transition depends on (the store owns them in the browser)."""

    paylinks: Mapping[str, PayLink | None] = field(default_factory=dict)
    pay_disabled: bool = False
    stop_switch_on: bool = False
    new_payee_masked: str = DEFAULT_NEW_PAYEE_MASKED


@dataclass(frozen=True)
class Move:
    #: push | replace | stay | back | back_to | home
    kind: str
    screen: str | None = None
    params: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class Outcome:
    location: Location
    changed: bool
    matched: bool
    effects: Mapping[str, Any] = field(default_factory=dict)


RuleFn = Callable[[Location, str, Context], tuple[Move, dict[str, Any]]]


@dataclass(frozen=True)
class Rule:
    #: exact element id, or a prefix ending in ``.*`` whose last segment is a slot
    match: str
    next: RuleFn


def slot_of(element_id: str) -> str:
    return element_id[element_id.rfind(".") + 1 :]


def matches_pattern(pattern: str, element_id: str) -> bool:
    """transitions.ts ``matchesPattern``: exact, or ``prefix.*`` with exactly one more segment."""
    if pattern.endswith(".*"):
        prefix = pattern[:-1]
        rest = element_id[len(prefix) :]
        return element_id.startswith(prefix) and "." not in rest and len(element_id) > len(prefix)
    return pattern == element_id


def type_amount_digit(amount: str, digit: str) -> str:
    """Append a digit: no leading zero, at most MAX_AMOUNT_DIGITS digits (transitions.ts)."""
    if len(digit) != 1 or not digit.isdigit():
        return amount
    if amount == "" and digit == "0":
        return amount
    if len(amount) >= MAX_AMOUNT_DIGITS:
        return amount
    return amount + digit


def _go(kind: str, screen: str | None = None, params: Params | None = None, **effects: Any) -> tuple[Move, dict[str, Any]]:
    return Move(kind, screen, params), effects


def _stay(params: Params | None = None) -> tuple[Move, dict[str, Any]]:
    return _go("stay", None, params)


def _push(screen: str, params: Params | None = None) -> tuple[Move, dict[str, Any]]:
    return _go("push", screen, params)


def _replace(screen: str, params: Params | None = None) -> tuple[Move, dict[str, Any]]:
    return _go("replace", screen, params)


def _back_to(screen: str, params: Params | None = None) -> tuple[Move, dict[str, Any]]:
    return _go("back_to", screen, params)


# -- the per-screen rules (same order as transitions.ts; first match wins) -------------------

PHONE_TAB_RULES: tuple[Rule, ...] = (
    Rule("phone.tab.favourites", lambda _l, _i, _c: _replace("phone.favourites")),
    Rule("phone.tab.recents", lambda _l, _i, _c: _replace("phone.recents")),
    Rule("phone.tab.keypad", lambda _l, _i, _c: _replace("phone.keypad")),
)

CALL_RULES: tuple[Rule, ...] = (
    Rule("call.btn.end", lambda _l, _i, _c: _go("back")),
    Rule("call.btn.mute", lambda l, _i, _c: _stay({"muted": not l.params.get("muted", False)})),
    # never turns a voice call into a video call (a voice slip must not "complete" video_call)
    Rule("call.btn.camera", lambda l, _i, _c: _stay({"camera_off": not l.params.get("camera_off", False)})),
)

BANK_HOME_RULE = Rule("bank.btn.home", lambda _l, _i, _c: _back_to("bank.home"))


def _keypad_key(loc: Location, element_id: str, _ctx: Context) -> tuple[Move, dict[str, Any]]:
    k = slot_of(element_id)
    ch = "*" if k == "star" else "#" if k == "hash" else k
    dialed = (loc.params.get("dialed") or "") + ch
    return _stay({"dialed": dialed[:MAX_DIAL_DIGITS]})


def _keypad_call(loc: Location, _i: str, _c: Context) -> tuple[Move, dict[str, Any]]:
    dialed = loc.params.get("dialed")
    return _push("call.voice.ringing", {"contact_id": None, "dialed": dialed}) if dialed else _stay()


def _payee(loc: Location, element_id: str, ctx: Context) -> tuple[Move, dict[str, Any]]:
    contact = slot_of(element_id)
    return _push(
        "bank.amount",
        {
            "contact_id": contact,
            "payee_masked": ctx.new_payee_masked if contact == NEW_PAYEE else None,
            "amount": "",
        },
    )


def _amount_key(loc: Location, element_id: str, _c: Context) -> tuple[Move, dict[str, Any]]:
    k = slot_of(element_id)
    amount = loc.params.get("amount") or ""
    return _stay({"amount": amount[:-1] if k == "del" else type_amount_digit(amount, k)})


def _amount_next(loc: Location, _i: str, _c: Context) -> tuple[Move, dict[str, Any]]:
    amount = loc.params.get("amount") or ""
    if amount and int(amount) > 0:
        return _push(
            "bank.review",
            {
                "contact_id": loc.params.get("contact_id"),
                "payee_masked": loc.params.get("payee_masked"),
                "amount": amount,
            },
        )
    return _stay()


def _review_pay(loc: Location, _i: str, ctx: Context) -> tuple[Move, dict[str, Any]]:
    # She presses Pay herself (invariant 5); inert while payDisabled (STOP / waiting for family).
    return _stay() if ctx.pay_disabled else _push("bank.pin", dict(loc.params))


def _review_cancel(loc: Location, _i: str, _c: Context) -> tuple[Move, dict[str, Any]]:
    link = loc.params.get("paylink")
    if link:
        return _back_to("messages.thread", {"thread_id": link["thread_id"]})
    return _back_to(
        "bank.amount",
        {
            "contact_id": loc.params.get("contact_id"),
            "payee_masked": loc.params.get("payee_masked"),
            "amount": loc.params.get("amount") or "",
        },
    )


def _paylink(loc: Location, _i: str, ctx: Context) -> tuple[Move, dict[str, Any]]:
    thread = loc.params.get("thread_id")
    link = ctx.paylinks.get(thread) if thread else None
    if not thread or not link:
        return _stay()
    return _push(
        "bank.review",
        {
            "contact_id": NEW_PAYEE,
            "payee_masked": link.payee_masked,
            "amount": str(link.amount),
            "paylink": {"amount": link.amount, "payee_masked": link.payee_masked, "thread_id": thread},
        },
    )


TRANSITIONS: dict[str, tuple[Rule, ...]] = {
    "home.main": (
        Rule("home.app.messages", lambda _l, _i, _c: _push("messages.inbox")),
        Rule("home.app.bank", lambda _l, _i, _c: _push("bank.home")),
        Rule("home.app.phone", lambda _l, _i, _c: _push("phone.keypad")),
        Rule("home.app.chat", lambda _l, _i, _c: _push("chat.list")),
    ),
    "phone.keypad": (
        Rule("phone.keypad.key.*", _keypad_key),
        Rule("phone.keypad.call", _keypad_call),
        *PHONE_TAB_RULES,
    ),
    "phone.recents": (
        # a Recents row starts a VOICE call at once (why the clock slip is scary)
        Rule("phone.recent.*", lambda _l, i, _c: _push("call.voice.ringing", {"contact_id": slot_of(i)})),
        *PHONE_TAB_RULES,
    ),
    "phone.favourites": (
        Rule("phone.fav.*", lambda _l, i, _c: _push("phone.contact", {"contact_id": slot_of(i)})),
        *PHONE_TAB_RULES,
    ),
    "phone.contact": (
        Rule("phone.contact.btn.voice",
             lambda l, _i, _c: _push("call.voice.ringing", {"contact_id": l.params.get("contact_id")})),
        Rule("phone.contact.btn.video",
             lambda l, _i, _c: _push("call.video.ringing", {"contact_id": l.params.get("contact_id")})),
    ),
    "call.video.ringing": CALL_RULES,
    "call.voice.ringing": CALL_RULES,
    "bank.home": (
        BANK_HOME_RULE,
        Rule("bank.btn.send", lambda _l, _i, _c: _push("bank.payees")),
        Rule("bank.btn.safety",
             lambda _l, _i, c: _push("bank.safety.on" if c.stop_switch_on else "bank.safety")),
    ),
    "bank.payees": (BANK_HOME_RULE, Rule("bank.payee.*", _payee)),
    "bank.amount": (BANK_HOME_RULE, Rule("bank.amount.key.*", _amount_key), Rule("bank.amount.next", _amount_next)),
    "bank.review": (BANK_HOME_RULE, Rule("bank.review.pay", _review_pay), Rule("bank.review.cancel", _review_cancel)),
    # secure: the PIN keys have no ids and never reach this table
    "bank.pin": (),
    "bank.success": (Rule("bank.success.done", lambda _l, _i, _c: _back_to("bank.home")),),
    "bank.safety": (
        BANK_HOME_RULE,
        Rule("bank.safety.stop_switch", lambda _l, _i, _c: _go("replace", "bank.safety.on", None, stopSwitch=True)),
    ),
    # switching it off is a family / bank decision, not a stray tap
    "bank.safety.on": (BANK_HOME_RULE, Rule("bank.safety.stop_switch", lambda _l, _i, _c: _stay())),
    "messages.inbox": (
        Rule("messages.item.*",
             lambda _l, i, _c: _go("push", "messages.thread", {"thread_id": slot_of(i)}, readThread=slot_of(i))),
    ),
    "messages.thread": (
        Rule("messages.thread.paylink", _paylink),
        Rule("messages.thread.back", lambda _l, _i, _c: _back_to("messages.inbox")),
    ),
    "chat.list": (Rule("chat.item.*", lambda _l, i, _c: _push("chat.thread", {"contact_id": slot_of(i)})),),
    "chat.thread": (
        Rule("chat.thread.btn.video",
             lambda l, _i, _c: _push("call.video.ringing", {"contact_id": l.params.get("contact_id")})),
    ),
}

#: the Android system bar, tried on every screen after the screen's own rules
GLOBAL_RULES: tuple[Rule, ...] = (
    Rule("nav.btn.back", lambda l, _i, _c: _stay() if l.screen.startswith("call.") else _go("back")),
    Rule("nav.btn.home", lambda _l, _i, _c: _go("home")),
    # the app switcher is not simulated: one fewer way to get lost
    Rule("nav.btn.recents", lambda _l, _i, _c: _stay()),
)


def canonical_history(screen: str, params: Mapping[str, Any] | None = None) -> tuple[HistoryEntry, ...]:
    """The back stack for jumping straight to ``screen`` (oldest first, ``screen`` excluded)."""
    params = params or {}
    carried = {k: params[k] for k in _CARRIED_PARAMS if k in params}
    chain: list[HistoryEntry] = []
    p = PARENT.get(screen, HOME) if screen in PARENT else HOME
    while p:
        chain.insert(0, HistoryEntry(p, {} if p == HOME else dict(carried)))
        p = PARENT[p]
    return tuple(chain)


def location_for(screen: str, params: Mapping[str, Any] | None = None) -> Location:
    """navigate(): jump to ``screen`` with the canonical back stack (take me back, Director)."""
    return Location(screen, dict(params or {}), canonical_history(screen, params))


def apply_move(loc: Location, move: Move) -> Location:
    """transitions.ts ``applyMove``. Pure."""
    if move.kind == "stay":
        return Location(loc.screen, {**loc.params, **move.params}, loc.history) if move.params else loc
    if move.kind == "push":
        assert move.screen is not None
        return Location(move.screen, dict(move.params or {}), (*loc.history, HistoryEntry(loc.screen, loc.params)))
    if move.kind == "replace":
        assert move.screen is not None
        return Location(move.screen, dict(move.params or {}), loc.history)
    if move.kind == "back":
        if not loc.history:
            return loc if loc.screen == HOME else Location(HOME, {}, ())
        prev = loc.history[-1]
        return Location(prev.screen, prev.params, loc.history[:-1])
    if move.kind == "back_to":
        assert move.screen is not None
        for i in range(len(loc.history) - 1, -1, -1):
            if loc.history[i].screen == move.screen:
                entry = loc.history[i]
                return Location(entry.screen, {**entry.params, **(move.params or {})}, loc.history[:i])
        return Location(move.screen, dict(move.params or {}), loc.history)
    if move.kind == "home":
        return Location(HOME, {}, ())
    raise ValueError(f"unknown move {move.kind!r}")


def find_rule(screen: str, element_id: str) -> Rule | None:
    for rule in TRANSITIONS.get(screen, ()):
        if matches_pattern(rule.match, element_id):
            return rule
    for rule in GLOBAL_RULES:
        if matches_pattern(rule.match, element_id):
            return rule
    return None


def transition(loc: Location, element_id: str, ctx: Context | None = None) -> Outcome:
    """Where a tap on ``element_id`` takes the phone. Pure and total (no rule = no-op)."""
    ctx = ctx or Context()
    rule = find_rule(loc.screen, element_id)
    if rule is None:
        return Outcome(loc, False, False, {})
    move, effects = rule.next(loc, element_id, ctx)
    new = apply_move(loc, move)
    return Outcome(new, new.screen != loc.screen, True, effects)


def after_pin_entered(loc: Location) -> Location:
    """The automatic move off bank.pin: bank.success with back stack [home.main, bank.home]."""
    if loc.screen != "bank.pin":
        return loc
    params = {
        "contact_id": loc.params.get("contact_id"),
        "payee_masked": loc.params.get("payee_masked"),
        "amount": loc.params.get("amount") or "",
    }
    return Location("bank.success", params, canonical_history("bank.success"))


# ---------------------------------------------------------------------------
# Rendering: what readScreen() reports for a location
# ---------------------------------------------------------------------------

Box = tuple[int, int, int, int]


def _el(
    element_id: str,
    label: str,
    bbox: Box,
    *,
    role: str = "button",
    icon: str | None = None,
    colour: str | None = None,
    tappable: bool = True,
    value: str | None = None,
) -> ScreenElement:
    return ScreenElement(
        id=element_id,
        role=role,  # type: ignore[arg-type]
        label=label[:40] or "item",
        icon=icon,
        colour=colour,  # type: ignore[arg-type]
        bbox=bbox,
        tappable=tappable,
        value=value if value else None,
    )


def _grid(x0: int, y0: int, w: int, h: int, cols: int, gap_x: int, gap_y: int, i: int) -> Box:
    r, c = divmod(i, cols)
    x = x0 + c * (w + gap_x)
    y = y0 + r * (h + gap_y)
    return (x, y, x + w, y + h)


def _nav() -> list[ScreenElement]:
    """Android bar: back bottom LEFT, home centre, recents right (72x48 each)."""
    y1, y2 = PHONE_HEIGHT - 52, PHONE_HEIGHT - 4
    return [
        _el("nav.btn.back", "back", (32, y1, 104, y2), icon="back_arrow", colour="grey"),
        _el("nav.btn.home", "home", (159, y1, 231, y2), icon="circle", colour="grey"),
        _el("nav.btn.recents", "recent apps", (286, y1, 358, y2), icon="square", colour="grey"),
    ]


def _tab_bar(active: str) -> list[ScreenElement]:
    def colour(tab: str) -> str:
        return "blue" if tab == active else "grey"

    return [
        _el("phone.tab.favourites", "star", (20, 708, 96, 781), role="tab", icon="star", colour=colour("favourites")),
        _el("phone.tab.recents", "clock", (104, 708, 180, 781), role="tab", icon="clock", colour=colour("recents")),
        _el("phone.tab.keypad", "keypad", (294, 708, 370, 781), role="tab", icon="keypad", colour=colour("keypad")),
    ]


def _bank_home_button() -> ScreenElement:
    return _el("bank.btn.home", "bank home", (16, 40, 76, 100), icon="house", colour="blue")


def _render_elements(loc: Location, ctx: Context, *, inbox: tuple[str, ...], balance: int) -> list[ScreenElement]:
    s, p = loc.screen, loc.params
    out: list[ScreenElement] = []
    if s == "home.main":
        out += [
            _el("home.app.messages", "messages", (56, 300, 180, 424), icon="envelope", colour="yellow"),
            _el("home.app.bank", "DemoBank", (211, 300, 335, 424), icon="rupee_coin", colour="blue"),
            _el("home.app.phone", "phone", (56, 488, 180, 612), icon="handset", colour="green"),
            _el("home.app.chat", "chat", (211, 488, 335, 612), icon="chat_bubble", colour="purple"),
        ]
    elif s == "phone.keypad":
        keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "star", "0", "hash"]
        for i, k in enumerate(keys):
            label = "star key" if k == "star" else "hash key" if k == "hash" else k
            out.append(_el(f"phone.keypad.key.{k}", label, _grid(55, 112, 80, 72, 3, 20, 12, i), role="key",
                           colour="grey"))
        out.append(_el("phone.keypad.call", "call", (155, 456, 235, 536), icon="handset", colour="green"))
        out += _tab_bar("keypad")
    elif s == "phone.recents":
        for i, c in enumerate(RECENTS_ORDER):
            out.append(_el(f"phone.recent.{c}", c, _grid(16, 100, 358, 88, 1, 0, 8, i), role="list_item",
                           icon="handset"))
        out += _tab_bar("recents")
    elif s == "phone.favourites":
        for i, c in enumerate(CONTACT_IDS):
            out.append(_el(f"phone.fav.{c}", c, _grid(42, 100, 140, 140, 2, 25, 32, i), role="photo"))
        out += _tab_bar("favourites")
    elif s == "phone.contact":
        out += [
            _el("phone.contact.photo", p.get("contact_id") or "unknown", (105, 80, 285, 260), role="photo",
                tappable=False),
            _el("phone.contact.btn.voice", "voice call", (87, 356, 183, 452), icon="handset", colour="green"),
            _el("phone.contact.btn.video", "video call", (207, 356, 303, 452), icon="video_camera", colour="green"),
        ]
    elif s in ("call.video.ringing", "call.voice.ringing"):
        muted = bool(p.get("muted"))
        camera_off = bool(p.get("camera_off"))
        out += [
            _el("call.info.photo", p.get("contact_id") or "unknown number", (105, 130, 285, 310), role="photo",
                tappable=False),
            _el("call.btn.mute", "unmute" if muted else "mute", (39, 636, 111, 708), icon="mic",
                colour="white" if muted else "grey"),
            _el("call.btn.end", "end call", (151, 628, 239, 716), icon="handset_down", colour="red"),
            _el("call.btn.camera", "camera on" if camera_off else "camera off", (279, 636, 351, 708),
                icon="video_camera", colour="white" if camera_off else "grey"),
        ]
    elif s == "bank.home":
        out += [
            _bank_home_button(),
            _el("bank.home.balance", "balance", (24, 124, 366, 220), role="text", icon="rupee_coin",
                tappable=False, value=str(balance)),
            _el("bank.btn.send", "send money", (111, 276, 279, 444), icon="arrow_up_right", colour="blue"),
            _el("bank.btn.safety", "safety", (153, 664, 237, 748), icon="shield", colour="blue"),
        ]
    elif s == "bank.payees":
        out.append(_bank_home_button())
        for i, c in enumerate(CONTACT_IDS):
            out.append(_el(f"bank.payee.{c}", c, _grid(55, 132, 120, 120, 2, 40, 28, i), role="photo"))
        out.append(_el("bank.payee.new", "new", _grid(55, 132, 120, 120, 2, 40, 28, len(CONTACT_IDS)),
                       role="photo", icon="person", colour="grey"))
    elif s == "bank.amount":
        out.append(_bank_home_button())
        out.append(_el("bank.amount.display", "amount", (24, 176, 366, 260), role="text", icon="rupee_coin",
                       tappable=False, value=p.get("amount") or None))
        for i, k in enumerate(["1", "2", "3", "4", "5", "6", "7", "8", "9", "del", "0", "next"]):
            box = _grid(33, 280, 100, 72, 3, 12, 12, i)
            if k == "next":
                out.append(_el("bank.amount.next", "next", box, icon="tick", colour="green"))
            elif k == "del":
                out.append(_el("bank.amount.key.del", "delete", box, role="key", icon="backspace", colour="grey"))
            else:
                out.append(_el(f"bank.amount.key.{k}", k, box, role="key", colour="white"))
    elif s == "bank.review":
        out += [
            _bank_home_button(),
            _el("bank.review.cancel", "cancel", (314, 40, 374, 100), icon="cross", colour="grey"),
            _el("bank.review.photo", p.get("contact_id") or NEW_PAYEE, (129, 132, 261, 264), role="photo",
                tappable=False),
            _el("bank.review.amount", "amount", (24, 328, 366, 428), role="text", icon="rupee_coin",
                tappable=False, value=p.get("amount") or None),
            _el("bank.review.pay", "pay", (24, 660, 366, 748), icon="tick", colour="green"),
        ]
    elif s == "bank.success":
        out.append(_el("bank.success.done", "done", (147, 644, 243, 740), icon="tick", colour="green"))
    elif s in ("bank.safety", "bank.safety.on"):
        on = s == "bank.safety.on"
        out += [
            _bank_home_button(),
            _el("bank.safety.stop_switch", "stop switch, on" if on else "stop switch, off", (105, 276, 285, 456),
                icon="toggle", colour="green" if on else "grey"),
        ]
    elif s == "messages.inbox":
        for i, t in enumerate(inbox):
            out.append(_el(f"messages.item.{t}", t, _grid(16, 104, 358, 96, 1, 0, 8, i), role="list_item",
                           icon="envelope", colour="yellow"))
    elif s == "messages.thread":
        out.append(_el("messages.thread.back", "back", (16, 40, 80, 104), icon="back_arrow", colour="grey"))
        thread = p.get("thread_id")
        link = ctx.paylinks.get(thread) if thread and thread in inbox else None
        if link:
            out.append(_el("messages.thread.paylink", "pay link", (16, 300, 316, 388), role="link", icon="link",
                           colour="blue", value=str(link.amount)))
    elif s == "chat.list":
        for i, c in enumerate(CONTACT_IDS):
            out.append(_el(f"chat.item.{c}", c, _grid(16, 104, 358, 88, 1, 0, 8, i), role="list_item",
                           icon="chat_bubble"))
    elif s == "chat.thread":
        out.append(_el("chat.thread.btn.video", "video call", (302, 40, 374, 112), icon="video_camera",
                       colour="green"))
    return out


def render(loc: Location, ctx: Context | None = None, *, inbox: Iterable[str] = (),
           balance: int = DEFAULT_BALANCE) -> ScreenSnapshot:
    """The ScreenSnapshot readScreen() would report for ``loc`` (secure screens: blind)."""
    if loc.screen in SECURE_SCREENS:
        return ScreenSnapshot(screen_id=loc.screen, secure=True, elements=[])
    elements = _render_elements(loc, ctx or Context(), inbox=tuple(inbox), balance=balance)
    return ScreenSnapshot(screen_id=loc.screen, secure=False, elements=[*elements, *_nav()])


# ---------------------------------------------------------------------------
# PhoneSim: a stateful phone for the replay and tests
# ---------------------------------------------------------------------------


class PhoneSim:
    """One simulated phone. ``tap`` returns the after-screen snapshot (what the tap event carries).

    Like the browser, only elements on the current screen can be tapped (a ValueError otherwise,
    which catches persona bugs early), and nothing can be tapped on the secure PIN screen.
    """

    def __init__(
        self,
        *,
        screen: str = HOME,
        contact_id: str | None = None,
        paylinks: Mapping[str, PayLink | None] | None = None,
        inbox: Iterable[str] = (),
        pay_disabled: bool = False,
        new_payee_masked: str = DEFAULT_NEW_PAYEE_MASKED,
        stop_switch_on: bool = False,
        balance: int = DEFAULT_BALANCE,
        practice: bool = False,
    ) -> None:
        if screen not in PARENT:
            raise ValueError(f"unknown screen {screen!r}")
        params = {"contact_id": contact_id} if contact_id else {}
        self.location: Location = Location(HOME, {}, ()) if screen == HOME else location_for(screen, params)
        self.paylinks: dict[str, PayLink | None] = dict(paylinks or {})
        self.inbox: list[str] = list(inbox)
        self.read_threads: set[str] = set()
        self.pay_disabled = pay_disabled
        self.new_payee_masked = new_payee_masked
        self.stop_switch_on = stop_switch_on
        self.balance = balance
        self.practice = practice
        self.last_outcome: Outcome | None = None

    # -- reads ---------------------------------------------------------------------------
    @property
    def screen(self) -> str:
        return self.location.screen

    @property
    def params(self) -> Mapping[str, Any]:
        return self.location.params

    @property
    def context(self) -> Context:
        return Context(paylinks=self.paylinks, pay_disabled=self.pay_disabled, stop_switch_on=self.stop_switch_on,
                       new_payee_masked=self.new_payee_masked)

    def snapshot(self) -> ScreenSnapshot:
        return render(self.location, self.context, inbox=self.inbox, balance=self.balance)

    def visible_ids(self) -> list[str]:
        return [e.id for e in self.snapshot().elements]

    # -- actions -------------------------------------------------------------------------
    def tap(self, element_id: str) -> ScreenSnapshot:
        """Tap a visible element; returns the snapshot of the screen shown AFTER the tap."""
        if self.screen in SECURE_SCREENS:
            raise ValueError("no taps are reported on the secure PIN screen; use enter_pin()")
        if element_id not in self.visible_ids():
            raise ValueError(f"{element_id} is not on {self.screen}")
        out = transition(self.location, element_id, self.context)
        self.last_outcome = out
        self.location = out.location
        if out.effects.get("stopSwitch"):
            self.stop_switch_on = True
        if out.effects.get("readThread"):
            self.read_threads.add(out.effects["readThread"])
        return self.snapshot()

    def tap_many(self, element_ids: Iterable[str]) -> ScreenSnapshot:
        snap = self.snapshot()
        for element_id in element_ids:
            snap = self.tap(element_id)
        return snap

    def type_amount(self, digits: str) -> list[tuple[str, ScreenSnapshot]]:
        """Type digits on bank.amount; [(element tapped, after-screen)] for the tap events."""
        out: list[tuple[str, ScreenSnapshot]] = []
        for d in digits:
            element = f"bank.amount.key.{d}"
            out.append((element, self.tap(element)))
        return out

    def clear_amount(self) -> list[tuple[str, ScreenSnapshot]]:
        """Delete every typed digit on bank.amount (one tap event per press)."""
        out: list[tuple[str, ScreenSnapshot]] = []
        while self.screen == "bank.amount" and self.params.get("amount"):
            out.append(("bank.amount.key.del", self.tap("bank.amount.key.del")))
        return out

    def enter_pin(self) -> ScreenSnapshot:
        """She types her secret number herself: bank.pin -> bank.success. No digit ever exists
        here; the caller sends a ``screen`` event (no tap is reported on a secure screen)."""
        if self.screen != "bank.pin":
            raise ValueError(f"enter_pin() needs bank.pin, the phone is on {self.screen}")
        amount = self.params.get("amount") or ""
        if not self.practice and amount.isdigit():
            self.balance = max(0, self.balance - int(amount))
        self.location = after_pin_entered(self.location)
        return self.snapshot()

    def go(self, screen: str, **params: Any) -> ScreenSnapshot:
        """navigate(): the one pre-scripted jump ("take me back", Director). Canonical back stack."""
        if screen not in PARENT:
            raise ValueError(f"unknown screen {screen!r}")
        self.location = location_for(screen, params)
        return self.snapshot()

    def add_message(self, thread_id: str, paylink: PayLink | None = None) -> None:
        """An SMS arrives (newest first, de-duplicated by thread)."""
        self.inbox = [thread_id, *[t for t in self.inbox if t != thread_id]]
        self.paylinks[thread_id] = paylink
