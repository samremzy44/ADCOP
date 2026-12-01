"""Channel-agnostic conversation logic for the terminal and webhook clients."""
import json
import time

from .assessment import Engine, Graph, load_items
from .database import DB

MAX_Q = 8
G, ITEMS = Graph(), load_items()
ENG = Engine(G, ITEMS)
CONSENT = (
    "Hi! This is a short maths check (about 8 questions). Your answers help us find which "
    "skills to practise. By replying you confirm a parent/guardian agreed to this. [PLACEHOLDER consent text]\n\n"
)


def _load(phone):
    row = DB.execute("SELECT js FROM state WHERE phone=?", (phone,)).fetchone()
    return json.loads(row[0]) if row else None


def _save(phone, state):
    DB.execute("REPLACE INTO state VALUES(?,?)", (phone, json.dumps(state)))
    DB.commit()


def _ask(state, intro=""):
    marg = ENG.marginals(ENG.posterior([tuple(r) for r in state["r"]]))
    item_id = ENG.next_item(marg, {r[0] for r in state["r"]})
    state["pending"] = item_id
    item = ITEMS[item_id]
    options = "\n".join(f"{n}) {option}" for n, option in enumerate(item["options"], 1))
    return f"{intro}Q{len(state['r'])+1}/{MAX_Q}: {item['q']}\n{options}\nReply 1-4."


def _diagnose(state):
    marg = ENG.marginals(ENG.posterior([tuple(r) for r in state["r"]]))
    root_causes = ENG.root_causes(marg)
    if not root_causes:
        return "Done! No clear gaps found. Well done."
    node = G.nodes[root_causes[0]]
    return (
        f"Done! Skill to practise first: {node['title']} (Grade {node['grade']}).\n"
        f"[Prototype: worksheet for {root_causes[0]} goes here.]\nReply START to try again."
    )


def handle_message(phone, text):
    normalized_text, state = text.strip().upper(), _load(phone)
    if state is None or normalized_text == "START":
        state = {"r": [], "pending": None}
        reply = _ask(state, CONSENT)
        _save(phone, state)
        return reply
    if not state["pending"]:
        return "Reply START to begin a new check."
    if normalized_text not in {"1", "2", "3", "4"}:
        return "Please reply with 1, 2, 3 or 4."
    item = ITEMS[state["pending"]]
    correct = int(normalized_text) == item["correct"]
    state["r"].append([item["id"], correct])
    DB.execute(
        "INSERT INTO log VALUES(?,?,?,?,?)",
        (time.time(), phone, item["id"], int(normalized_text), int(correct)),
    )
    if len(state["r"]) >= MAX_Q or len(state["r"]) >= len(ITEMS):
        state["pending"] = None
        reply = _diagnose(state)
    else:
        reply = _ask(state, "✅ " if correct else "❌ ")
    _save(phone, state)
    return reply
