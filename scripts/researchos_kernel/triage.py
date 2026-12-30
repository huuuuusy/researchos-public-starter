"""Decision triage: Today and To decide, derived from the research portfolio alone.

There is no second schedule. Triage reads the portfolio fields and the open requirements and writes
nothing (HJ-4, CR-11):

today    : every lead item in mainline, plus any item not closed whose external ``deadline`` is today or
           already past (a real event). A lead item that is also under decision keeps its line here with the
           number of items waiting; the items themselves are listed once, there. Sorted by priority, then deadline, then target_date (only a
           YYYY-MM-DD one counts); never truncated. A deadline within DEADLINE_SOON_DAYS shows its day count.
decision : a lead item in mainline with no next step, or whose ``last_verified`` is older than its
           ``stale_after_days``; and any item not closed that holds an open judgment item (a changed
           basis, an unconfirmed judgment block or judgment-class field, a set-aside option whose
           watched record changed), whatever its state: setting an item aside does not hide that its
           judgment needs the researcher. An item whose deadline has come stays in today. A written date that has
           come (``written_date``) is listed here even when its card or judgment belongs to no item, or to a closed one.
support  : support items in mainline. They are not listed in today; ``ros today`` folds them into
           one line and ``--all`` expands them.
Closed items are otherwise in neither. Only the ``deadline`` field is an external date. ``target_date`` orders, and a
waiting item's full target_date (a public result day) keeps it from going stale before that day.
"""

from __future__ import annotations

import re
from datetime import date

from .judgments import iso_date
from .ledger import CONFIRMABLE
from .messages import t
from .rules import awaiting_result, relayed_only, verified_age

INVESTED = "mainline"
DEADLINE_SOON_DAYS = 7  # a deadline this close shows its day count on the Today line
# Items about a judgment: they surface under decision whatever the item's state.
JUDGMENT_RULES = ("basis_recheck", "confirm_judgment_change", "field_confirmation", "revisit_when")
OPENED = ("access_confirmation", "rule_confirmation")
WRITTEN_DATE = "written_date"  # a day somebody wrote to look again: it surfaces under decision wherever it belongs


def _visible(state: dict, today: date) -> bool:
    if state["status"] == "open":
        return True
    if state["status"] == "deferred":
        # Hidden only while boundary.completion exempts it: deferred by the researcher at the terminal, to a
        # date still ahead. A deferral an agent relayed stays listed, or today would count work it does not show.
        until = state.get("deferred_until", "")
        decision = state.get("decision", {})
        detail = decision.get("detail", {})
        by_researcher = (decision.get("permission_state") == "researcher_decision" and decision.get("operation") == "defer"
                         and detail.get("decision_evidence") == "terminal_confirmation" and detail.get("until") == until)
        return not (by_researcher and until and until > today.isoformat())
    return False


def _row(issue_id: str, state: dict, today: date, commitment, **fields) -> dict:
    due = commitment.due_date() if commitment else None
    due_days = fields.pop("due_days", None)
    if due_days is None and due:
        due_days = (due - today).days
    return {"issue_id": issue_id, "short_id": issue_id[:10], "generation": state["generation"],
            "due_days": due_days, "due_date": due.isoformat() if due else "", **fields}


def _items(result, config: dict, today: date, only_commitment: str) -> dict:
    """Open requirements grouped by the commitment they belong to ("" = the research network)."""
    lang = config.get("language", "zh-CN")
    snapshot = result.snapshot
    grouped: dict = {}
    for issue_id, finding in result.findings.items():
        state = result.states["issues"].get(issue_id)
        if not state or not _visible(state, today):
            continue
        if only_commitment and finding.commitment_id != only_commitment:
            continue
        commitment = snapshot.commitments.get(finding.commitment_id)
        grouped.setdefault(finding.commitment_id, []).append(_row(
            issue_id, state, today, commitment, due_days=finding.due_days, rule_id=finding.rule_id,
            summary=finding.summary, details=finding.details, options=finding.options,
            consequence=finding.consequence, only_you=finding.only_you, judgment_id=finding.judgment_id))
    # A requirement whose finding is gone but whose declared check did not hold stays open
    # (Soul §3); it stays visible in its item rather than vanishing with its finding.
    for issue_id, state in sorted(result.states["issues"].items()):
        if issue_id in result.findings or not _visible(state, today):
            continue
        registration = result.requirements.get(issue_id, {})
        if str(registration.get("binding", "")).startswith("coverage:"):
            continue  # coverage unknown is reported with the scope line, not as a decision
        cid = registration.get("commitment_id", "")
        if only_commitment and cid != only_commitment:
            continue
        commitment = snapshot.commitments.get(cid)
        # HJ-12: a judgment-class field written directly is waiting for the researcher's confirmation,
        # not for a check that stopped holding. Confirming is the first action offered; cancelling it
        # is possible but is a decision to leave the write unconfirmed, and says so.
        # A rule file changed without admission waits for the same two answers.
        subject = str(registration.get("binding", ""))
        field = subject.startswith(CONFIRMABLE)
        options = [{"label": t(lang, "field.opt.confirm"), "action": f"ros decide {issue_id[:10]} confirm"}] if field else []
        options += [{"label": t(lang, "field.opt.cancel") if field else t(lang, "held.opt.cancel"),
                     "action": f"ros decide {issue_id[:10]} cancel --reason {t(lang, 'ph.reason')}"},
                    {"label": t(lang, "opt.defer.short"),
                     "action": f"ros decide {issue_id[:10]} defer --until {t(lang, 'ph.date')}"}]
        grouped.setdefault(cid, []).append(_row(
            issue_id, state, today, commitment, rule_id=registration.get("rule_id", ""),
            summary=state.get("summary", "") or registration.get("binding", ""),
            details=[t(lang, subject.partition(":")[0] + ".detail" if subject.startswith(("rule:", "access:")) else "field.detail" if field else "held.detail")],
            options=options, consequence=0, only_you=True))
    for rows in grouped.values():
        rows.sort(key=lambda r: (r["due_days"] if r["due_days"] is not None else 10**6, -r["consequence"],
                                 r["issue_id"]))
    return grouped


def _split_dated(items: list) -> tuple:
    """(items whose written date has come, the others)."""
    return [row for row in items if row["rule_id"] == WRITTEN_DATE], [row for row in items if row["rule_id"] != WRITTEN_DATE]


def priority_rank(commitment) -> int:
    """P0 < P1 < …; a priority without a P-number sorts last."""
    found = re.match(r"P(\d+)", commitment.get("priority"), re.IGNORECASE)
    return int(found.group(1)) if found else 10**3


def is_stale(commitment, today: date) -> bool:
    """last_verified older than stale_after_days, unless a waiting item's target_date has not come; an
    unreadable field is a portfolio problem, reported there."""
    parsed = verified_age(commitment, today)
    return bool(parsed) and parsed[1] > parsed[2] and not awaiting_result(commitment, today)


def triage(result, config: dict, today: date | None = None, only_commitment: str = "") -> dict:
    """Today, To decide and the folded support items, read off the research portfolio alone."""
    today = today or date.today()
    snapshot = result.snapshot
    grouped = _items(result, config, today, only_commitment)

    today_rows, decision_rows, support_rows, elsewhere = [], [], [], []
    for cid, commitment in sorted(snapshot.commitments.items()):
        if only_commitment and cid != only_commitment:
            continue
        items = grouped.get(cid, [])
        state = commitment.state
        if state == "closed":
            due, items = _split_dated(items)
            if due:
                decision_rows.append({"commitment_id": cid, "commitment_title": commitment.title, "state": state, "reasons": ["date"],
                                      "items": due, "deadline": "", "target_date": "", "_rank": priority_rank(commitment)})
            if items:
                elsewhere.append({"commitment_id": cid, "commitment_title": commitment.title, "state": state, "items": items,
                                  "deadline": "", "target_date": "", "_rank": priority_rank(commitment)})
            continue
        deadline, target = iso_date(commitment.get("deadline")), iso_date(commitment.get("target_date"))
        responsibility = commitment.get("responsibility").lower()
        lead_mainline = state == INVESTED and responsibility == "lead"
        reasons = []
        if lead_mainline and not commitment.get("next_step"):
            reasons.append("no_next_step")
        if lead_mainline and is_stale(commitment, today):
            reasons.append("stale")
        if any(row["rule_id"] in JUDGMENT_RULES for row in items):
            reasons.append("judgment")
        if any(row["rule_id"] == WRITTEN_DATE for row in items):
            reasons.append("date")
        group = {"commitment_id": cid, "commitment_title": commitment.title, "state": state,
                 "responsibility": responsibility, "priority": commitment.get("priority"),
                 "deadline": deadline.isoformat() if deadline else "",
                 "deadline_days": (deadline - today).days if deadline else None,
                 "target_date": target.isoformat() if target else "", "next_step": commitment.get("next_step"),
                 "reasons": reasons, "items": items, "_rank": priority_rank(commitment)}
        if deadline and deadline <= today:  # a real event: it is in Today whatever else holds
            today_rows.append(group)
        elif reasons:
            decision_rows.append(group)
            if lead_mainline:  # what the researcher leads stays in Today; its items are listed once, under decision
                today_rows.append({**group, "items": [], "pending": len(items)})
        elif lead_mainline:
            today_rows.append(group)
        elif state == INVESTED and responsibility == "support":
            support_rows.append(group)
        elif items:
            elsewhere.append(group)
    due, network = _split_dated(grouped.get("", []))
    opened = [row for row in network if row["rule_id"] in OPENED]  # what may leave, or a rule, changed without her
    if opened:
        network = [row for row in network if row not in opened]
        decision_rows.append({"commitment_id": "", "commitment_title": t(config.get("language", "zh-CN"), "access.title"),
                              "reasons": [], "items": opened, "deadline": "", "target_date": "", "_rank": -1})
    for cid in sorted(set(grouped) - set(snapshot.commitments) - {""}):  # named on the card, gone from the portfolio
        due += _split_dated(grouped[cid])[0]
    if due:
        decision_rows.append({"commitment_id": "", "commitment_title": t(config.get("language", "zh-CN"), "today.no_commitment"),
                              "reasons": ["date"], "items": due, "deadline": "", "target_date": "", "_rank": 10**3})
    order = lambda g: (g["_rank"], g["deadline"] or "9999", g["target_date"] or "9999", g["commitment_id"])
    for rows in (today_rows, decision_rows, support_rows, elsewhere):
        rows.sort(key=order)
        for group in rows:
            group.pop("_rank", None)
    return {"today": today_rows, "decision": decision_rows, "support": support_rows, "needs_review": elsewhere,
            "network": network, "total_open": sum(len(rows) for rows in grouped.values())}


def waiting_on_triggers(result, only_commitment: str = "") -> list:
    """Report D4: every held or waiting requirement is listed with its trigger, never hidden."""
    rows = []
    for issue_id, state in sorted(result.states["issues"].items()):
        trigger = state.get("reopen_trigger", "")
        if state["status"] != "waiting" or not trigger or trigger.startswith("answer:"):
            continue
        if only_commitment and result.requirements.get(issue_id, {}).get("commitment_id", "") != only_commitment:
            continue
        rows.append({"issue_id": issue_id, "short_id": issue_id[:10], "summary": state.get("summary", ""),
                     "trigger": trigger})
    return rows


def replaced_still_live(snapshot, ledger_state) -> list:
    """Judgments another one, accepted by the researcher, says it replaces whole, and that still read as current.
    Listed, never changed: turning one into history is the researcher's decision (``ros admit --history``)."""
    judgments = snapshot.judgments
    accepted = lambda j: not relayed_only(j, ledger_state) and any(
        j.block_hash in ledger_state.get(key, {}).get(j.id, set()) for key in ("admitted_judgments", "confirmed_judgments"))
    return [{"id": old, "by": j.id} for j in sorted(judgments.values(), key=lambda j: j.id) if not j.historical
            and j.changes[1] and accepted(j) for old in j.changes[0] if old in judgments and not judgments[old].historical]
