"""Prepared LIBERO policy. The caller retains the episode and handles model fallback."""

from pathlib import Path

from .. import repair
from . import drawer, mugs, options, packing, rim, selector

DATA = Path(__file__).with_name("data")
MIN_UTILITY = 0.15


def _skill(text):
    names = packing.parse(text)
    if names and (len(names) > 1 or names[0] in (packing.SAUCE, packing.CHEESE)):
        return "pack", packing
    if mugs.parse(text):
        return "mug", mugs
    cabinet = drawer.parse(text)
    if cabinet and cabinet[1] != "on":
        return "drawer", drawer
    if rim.parse(text):
        return "rim", rim
    return "decline", None


def run(robot, session, note, data_dir=None, *, trace=None):
    """Attempt a skill, then consider a transfer only if the arm has not moved.

    Pass a trace dictionary to keep routing details if the simulator raises
    Stop on the action that completes the episode.
    """
    data = DATA if data_dir is None else Path(data_dir)
    text = session.instruction.lower().strip(" .")
    route, skill = _skill(text)
    if trace is None:
        trace = {}
    trace.update(route=route, decision="no evidence", meta={})
    if skill:
        trace["decision"] = skill.act(robot, session.host, note, text)
    if session.step:
        return trace

    choices = options.proposals(robot, session.host, session.first["agentview"], text, data)
    if not choices:
        return trace
    label, scores = selector.choice(choices, data / "value.json")
    trace["meta"].update(available=len(choices), scores=scores, label=label, precheck=route)
    if scores[label] <= MIN_UTILITY:
        trace["decision"] = "weak visual evidence"
        return trace

    program, goals, features = choices[label]
    trace["route"] = label
    trace["meta"].update(anchors=program["anchors"], points=goals, features=features)
    trace["decision"] = repair.execute(robot, program, goals, text, note)
    return trace
