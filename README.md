# Security Incident Tabletop

A reusable, offline exercise about triage, containment, communication, and recovery.
Northbank Housing is fictional. The tool does not contact services, run incident
actions, or read real security records. No packages or accounts are required.

## Run it

Use Python 3.9 or later. In this directory:

    python tabletop.py brief exercise.example.json
    python tabletop.py next exercise.example.json --elapsed 0
    python tabletop.py report exercise.example.json --decisions decisions.example.json

The last command renders a worked debrief: **four decisions, seven of eight
points**. No files are written unless you redirect output to a file yourself.

## Do a practice run

1. Create a local file named `my-decisions.json` containing `[]`. Pick an incident
   lead and a scribe (or play both roles). Run `brief` to learn the setting.
2. Run `next` with `--decisions my-decisions.json --elapsed 0`. Discuss which
   facts you have, what is missing, and what you would authorize or escalate.
3. Add an entry like the one below inside your array. Record the actual
   simulated decision minute and your own reason, not a verbatim scenario line.
4. Run `next` again at minute 12, then 28 and 45, appending each decision
   in order. Before those minute marks, the next prompt is withheld; wall-clock
   time does not matter. If taking a slow decision, set both the recorded minute
   and subsequent `--elapsed` to reflect when it happened.
5. Run `report` on your choices. Discuss the reasoning questions with another
   person and assign one specific improvement with an owner and due date.
   Try a second run with a different staff update at minute 28. Compare
   usefulness and uncertainty, not only the score.

Example decision object:

    {"inject": "intake", "choice": "record-and-assign", "at_minute": 1,
     "reason": "The alert is verified, disclosure is not. Operations checks the scheduled-jobs list."}

## How scoring works

Each action in the scenario rubric is marked 2 (meets that objective),
1 (helps, but leaves an important gap), or 0 (misses the objective).
The report quotes your reason and gives the rubric's feedback. It does **not**
grade free-text reasoning, legal compliance, or real incident readiness.
Partial reports score only the decisions actually recorded and say they are
incomplete. The scenario JSON holds the full script and rubric: a facilitator
can keep it separate if participants should not see later injects. Choices
do not branch the scenario and the tool does not publish notifications.

A bad scenario, out-of-order choice, or inconsistent simulated time exits 2
with an error on stderr. Run tests with `python -m unittest discover -v`.
