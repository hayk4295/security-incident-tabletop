#!/usr/bin/env python3
"""Run a defensive tabletop from local JSON files; nothing touches a live system."""

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path


def read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"{path}: cannot read JSON ({exc})") from exc


def require(flag, message):
    if not flag:
        raise ValueError(message)


def label(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[a-z][a-z0-9-]{0,39}", value))


def words(value):
    return isinstance(value, str) and bool(value.strip()) and not any(
        unicodedata.category(ch) in ("Cc", "Cs", "Zl", "Zp") for ch in value
    )


def minute(value):
    return type(value) is int and 0 <= value <= 1440


def scenario(path):
    data = read(path)
    require(isinstance(data, dict), "scenario must be an object")
    for field in ("title", "brief", "roles", "injects"):
        require(field in data, f"scenario missing {field}")
    require(words(data["title"]) and words(data["brief"]), "scenario title and brief must be nonempty single lines")
    roles = data["roles"]
    require(isinstance(roles, list) and roles and all(words(role) for role in roles), "scenario roles must be a nonempty list of names")
    events = data["injects"]
    require(isinstance(events, list) and events, "scenario injects must be a nonempty list")
    ids, previous = set(), -1
    for event in events:
        require(isinstance(event, dict), "inject must be an object")
        eid, at = event.get("id"), event.get("minute")
        require(label(eid) and eid not in ids, "inject IDs must be unique lowercase slugs")
        require(minute(at) and at > previous, f"{eid}: minutes must be strictly increasing")
        ids.add(eid)
        previous = at
        for field in ("signal", "objective", "reasoning_prompt"):
            require(words(event.get(field)), f"{eid}: missing or invalid {field}")
        options = event.get("options")
        require(isinstance(options, dict) and len(options) >= 2, f"{eid}: need at least two options")
        for oid, option in options.items():
            require(label(oid) and isinstance(option, dict), f"{eid}: invalid option")
            require(words(option.get("action")) and words(option.get("feedback")), f"{eid}/{oid}: missing action or feedback")
            points = option.get("points")
            require(type(points) is int and 0 <= points <= 2, f"{eid}/{oid}: points must be 0, 1 or 2")
        require(max(x["points"] for x in options.values()) == 2, f"{eid}: rubric requires a two-point option")
    return data


def decisions(path, events):
    entries = [] if path is None else read(path)
    require(isinstance(entries, list), "decisions must be a JSON array")
    require(len(entries) <= len(events), "more decisions than scenario injects")
    prior_minute = -1
    for idx, (entry, event) in enumerate(zip(entries, events), 1):
        require(isinstance(entry, dict), f"decision {idx}: expected object")
        require(entry.get("inject") == event["id"], f"decision {idx}: expected inject {event['id']} (record once, in order)")
        choice = entry.get("choice")
        require(isinstance(choice, str) and choice in event["options"], f"{event['id']}: unrecognized choice")
        recorded = entry.get("at_minute")
        require(minute(recorded) and recorded >= max(event["minute"], prior_minute), f"{event['id']}: decision time is before its inject or previous decision")
        require(words(entry.get("reason")), f"{event['id']}: record a nonempty single-line reason")
        prior_minute = recorded
    return entries


def next_inject(events, entries, elapsed):
    require(minute(elapsed), "elapsed minutes must be between 0 and 1440")
    require(not entries or entries[-1]["at_minute"] <= elapsed, "elapsed time is before the last recorded decision")
    if len(entries) == len(events):
        return "All injects have decisions. Run report to debrief."
    event = events[len(entries)]
    if elapsed < event["minute"]:
        return "No further inject is due yet."
    lines = [f"T+{event['minute']:02d} [{event['id']}] {event['signal']}",
             f"Consider: {event['reasoning_prompt']}"]
    lines += [f"  {key}: {item['action']}" for key, item in event["options"].items()]
    return "\n".join(lines)


def md(value):
    # Preserve single-line prose as literal text, not Markdown or HTML syntax.
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|<>~])", r"\\\1", value)


def report(data, entries):
    events = data["injects"]
    selected = [(event, entry, event["options"][entry["choice"]]) for event, entry in zip(events, entries)]
    total = sum(option["points"] for _, _, option in selected)
    lines = [
        f"# After-action report: {md(data['title'])}", "",
        f"Decisions recorded: {len(entries)}/{len(events)}.",
        f"Practice rubric: {total}/{2 * len(entries)} points across recorded decisions.",
        "This rates selected actions, not the reasoning. Review the explanations below with a facilitator.", "",
    ]
    for event, entry, option in selected:
        lines.extend([
            f"## T+{event['minute']:02d}: {event['id']}", "",
            f"- Objective: {md(event['objective'])}",
            f"- Decision at T+{entry['at_minute']:02d}: {md(option['action'])}",
            f"- Operator reasoning: {md(entry['reason'])}",
            f"- Facilitator feedback ({option['points']}/2): {md(option['feedback'])}",
            f"- Discuss: {md(event['reasoning_prompt'])}", "",
        ])
    if len(entries) < len(events):
        lines += ["## Incomplete exercise", "", "Continue with the remaining injects before comparing outcomes.", ""]
    lines += ["## Improvement log", "", "Choose one process improvement, name an owner and due date, and define how to verify it in a future exercise."]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for command, description in (
        ("brief", "show the scenario brief and suggested roles"),
        ("next", "show the next due, unanswered inject"),
        ("report", "render a Markdown after-action report"),
    ):
        cmd = sub.add_parser(command, help=description)
        cmd.add_argument("scenario", type=Path)
        if command != "brief":
            cmd.add_argument("--decisions", type=Path)
        if command == "next":
            cmd.add_argument("--elapsed", required=True, type=int, metavar="MINUTES")
    args = parser.parse_args(argv)
    try:
        data = scenario(args.scenario)
        if args.command == "brief":
            print(f"{data['title']}\n\n{data['brief']}\n\nRoles: {', '.join(data['roles'])}")
        else:
            entries = decisions(args.decisions, data["injects"])
            if args.command == "next":
                print(next_inject(data["injects"], entries, args.elapsed))
            else:
                print(report(data, entries))
    except ValueError as exc:
        print(f"tabletop: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
