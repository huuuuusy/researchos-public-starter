"""Access that was opened without the researcher's confirmation.

Every boundary compares what may leave now with what the ledger last accepted: each card's label and recipients, the
portfolio's declared fields, the runtime scope and the providers. Tightening is accepted at once and asks nothing.
Opening something leaves one confirmation, as a changed rule file does, and until it is confirmed at the researcher's
terminal every controlled reader keeps the stricter setting; replaced recipients or fields leave what both have. What was accepted lives in the ledger, not in the cache;
the first boundary takes what it finds as the starting point, so an older ledger needs no new confirmation.
A file read directly, or a ledger edited by hand, is outside this check.
"""

from __future__ import annotations

import hashlib

from .ledger import digest

ACCESS_CONFIRMATION = "access_confirmation"
ORDER = {"public": 0, "internal": 1, "sensitive": 2, "private": 3,
         # Older labels, as cards and earlier ledgers still have them: stricter than private, whose declared fields may go out.
         "local_only": 4, "local-only": 4, "not_exportable": 4, "no-export": 4, "no_export": 4}
SCOPES = ("public_starter", "personal_vault", "private")  # from the narrowest to the widest
FIELDS, SCOPE, PROVIDERS = "portfolio-fields", "runtime-scope", "providers"


def mark(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def card_row(label: str, to: list | None, card_id: str, title: str, body: str, judgments) -> dict:
    """What is remembered of a card: its label, who it may go to (None: no limit written), and what tells it again under
    another path. The names are digests, so the ledger holds no title."""
    common = {"", "readme", "index"}
    # The snapshot supplies a digest even for an empty body. Empty templates do not identify copies.
    body = "" if body == mark("") else body
    keys = [mark(name) for name in (card_id, title) if name.strip().lower() not in common] + [mark(body)] * bool(body.strip())
    return {"level": label, "to": to, "body": mark(body) if body.strip() else "", "keys": sorted(set(keys)), "j": sorted(judgments)}


def scope_of(config: dict) -> str:
    return next((scope for scope in SCOPES if scope == config.get("runtime_scope")), SCOPES[0])


def providers_of(config: dict) -> list:
    return sorted(name for name, row in (config.get("providers") or {}).items() if isinstance(row, dict) and row.get("dispatchable") is True)


def declared(config: dict) -> dict:
    """The runtime scope and providers as config/ros.json has them, also when ``within`` narrowed what is in force."""
    return config.get("declared_access") or {SCOPE: scope_of(config), PROVIDERS: providers_of(config)}


def _stricter(rows: list) -> tuple:
    """(the strictest label, the recipients every one of ``rows`` allows)."""
    level = max((row["level"] for row in rows), key=lambda label: ORDER.get(label, -1))
    limits = [set(row["to"]) for row in rows if row["to"] is not None]
    return level, sorted(set.intersection(*limits)) if limits else None


def _earlier(path: str, row: dict, known: dict, gone: dict, hosts: dict) -> dict:
    """The remembered rows that speak for this card: its own, one that disappeared and reads like it (a rename), and
    the restricted card a judgment block of it was in before."""
    found = {path: known[path]} if path in known else {}
    if path not in known:
        found.update({old: each for old, each in gone.items() if set(each["keys"]) & set(row["keys"])})
    # A new body can also arrive at an existing path. Older ledgers store its digest among keys.
    body = row.get("body")
    if body and body not in known.get(path, {}).get("keys", []):
        found.update({old: each for old, each in known.items() if body in each["keys"]})
    found.update({hosts[jid]: known[hosts[jid]] for jid in row["j"] if hosts.get(jid, path) != path})
    return found


def settle(accepted: dict | None, now: dict) -> tuple:
    """(held, next): what was opened and is not confirmed, by subject, and what the ledger remembers from here."""
    if not accepted:
        return {}, now
    held, known = {}, accepted["cards"]
    cards = dict(known)
    gone = {path: row for path, row in known.items() if path not in now["cards"]}
    hosts = {jid: path for path, row in known.items() if ORDER.get(row["level"], 0) > 1 or row["to"] is not None for jid in row["j"]}
    for path, row in sorted(now["cards"].items()):
        rows = _earlier(path, row, known, gone, hosts)
        if not rows:
            cards[path] = row
            continue
        level, to = _stricter(list(rows.values()))
        before, after = ORDER.get(level, -1), ORDER.get(row["level"], -1)
        wider = to is not None and (row["to"] is None or not set(row["to"]) <= set(to))
        # A card that loses its label is delivered to no one; what it was before is still remembered.
        keep = level if before > after else row["level"]
        # Taken away holds at once and added waits: until it is confirmed, only who is named both before and now.
        _, both = _stricter([{"level": level, "to": to}, row])
        cards[path] = dict(row, level=keep, to=both, j=sorted({*row["j"], *known.get(path, {}).get("j", [])}),
                           was=max(level, *(each.get("was", "") for each in rows.values()), key=lambda label: ORDER.get(label, -1)))
        if before > after >= 0 or wider:
            held[path] = {"was": [level, to], "now": [row["level"], row["to"]], "level": keep, "to": both, "from": sorted(rows)}
    following = {"cards": cards}
    for name in (FIELDS, PROVIDERS):
        added = sorted(set(now[name]) - set(accepted[name]))
        following[name] = [each for each in now[name] if each not in added]
        if added:
            held[name] = {"was": accepted[name], "now": now[name]}
    following[SCOPE] = min(accepted[SCOPE], now[SCOPE], key=SCOPES.index)
    if following[SCOPE] != now[SCOPE]:
        held[SCOPE] = {"was": accepted[SCOPE], "now": now[SCOPE]}
    return held, following


def accept(accepted: dict, now: dict, subject: str, held: dict) -> dict:
    """``accepted`` after the researcher confirmed one opened subject. What the card was before stays on record: text
    kept from then is still that text."""
    if subject in (FIELDS, PROVIDERS, SCOPE):
        return {**accepted, subject: now[subject]}
    # A judgment may have been in several restricted cards; one confirmation settles it for all of them.
    moved, gone = set(now["cards"][subject]["j"]), {path for path in held["from"] if path not in now["cards"]}
    cards = {path: row if path == subject else dict(row, j=[jid for jid in row["j"] if jid not in moved])
             for path, row in accepted["cards"].items() if path not in gone}
    return {**accepted, "cards": {**cards, subject: dict(now["cards"][subject], was=held["was"][0])}}


def subjects(held: dict) -> dict:
    """binding -> the version of the change a confirmation is bound to: what it opens to, not what is in force meanwhile,
    which may narrow further without a new question."""
    return {f"access:{name}": digest(row["now"]) for name, row in held.items()}


def within(config: dict, accepted: dict | None) -> dict:
    """``config`` with the runtime scope and the providers no wider than what was accepted."""
    if not accepted:
        return config
    allowed = set(accepted[PROVIDERS])
    kept = {name: row for name, row in (config.get("providers") or {}).items() if name in allowed or name not in providers_of(config)}
    return {**config, "declared_access": declared(config), "runtime_scope": min(accepted[SCOPE], scope_of(config), key=SCOPES.index), **({"providers": kept} if "providers" in config else {})}


def in_force(snapshot, files: dict, config: dict, declared_fields: str, accepted: dict | None) -> None:
    """Every reader of ``snapshot`` sees the label, recipients and declared fields that are in force: what was opened by
    hand stays as it was until it is confirmed."""
    inside = {}
    for judgment in snapshot.judgments.values():
        inside.setdefault(judgment.path, []).append(judgment.id)
    fields = [name.strip() for name in declared_fields.split(" #", 1)[0].split(",") if name.strip()]
    snapshot.access = {"cards": {path: card_row(entry["sensitivity"], entry["to"], entry["id"], entry["title"], entry["body"], inside.get(path, []))
                                 for path, entry in files.items()}, FIELDS: fields, **declared(config)}
    snapshot.held, snapshot.remembered = settle(accepted, snapshot.access)
    for path, row in snapshot.held.items():
        if path in snapshot.nodes:
            snapshot.nodes[path].sensitivity, snapshot.nodes[path].to = row["level"], row["to"]
    own = files.get(snapshot.portfolio_path)
    if own:
        row = snapshot.held.get(snapshot.portfolio_path, {"level": own["sensitivity"], "to": own["to"]})
        snapshot.portfolio = (row["level"], snapshot.remembered[FIELDS], row["to"])
