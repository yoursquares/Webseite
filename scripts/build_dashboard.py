#!/usr/bin/env python3
"""
Lead-Qualitaets-Dashboard – Build-Skript

Liest die Roh-Leads (data/leads.raw.json), leitet pro Lead transparente
Qualitaetssignale + einen Lead-Quality-Score (0-100) ab und rendert ein
eigenstaendiges, abhaengigkeitsfreies HTML-Dashboard (lead-qualitaets-dashboard.html).

Aufruf:  python3 scripts/build_dashboard.py
"""
import json
import re
import os
from collections import Counter, defaultdict
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "data", "leads.raw.json")
OUT = os.path.join(ROOT, "lead-qualitaets-dashboard.html")

# ---------------------------------------------------------------- Helpers ----

def funnel(lead, *titles):
    """Ersten Funnel-Wert zu einem der Titel zurueckgeben."""
    for f in lead.get("rawFunnelData", []):
        if f.get("title") in titles:
            return f.get("value")
    return None


def is_test_lead(lead):
    blob = json.dumps(lead, ensure_ascii=False).lower()
    name = (lead.get("name") or "").strip().lower()
    return ("<test lead" in blob or "dummy data" in blob
            or name in ("test", "test test") or name.startswith("test "))


BUDGET_Q = ("Das Investitionsvolumen für das Reitanwesen liegt bei ca. 20 Mio. €. "
            "Bewegt sich dieses Niveau grundsätzlich in Ihrem Budgetrahmen?")


def budget_bucket(val):
    if not val:
        return ("unbekannt", 0)
    v = val.lower()
    if "möchte kaufen" in v or "moechte kaufen" in v:
        return ("Kaufabsicht", 35)
    if "darstellbar" in v:
        return ("Budget darstellbar", 27)
    if "oberer bereich" in v:
        return ("Oberer Bereich", 20)
    return ("unbekannt", 0)


STATUS_SCORE = {
    "Qualifiziert": 25,
    "In Beratung/Prüfung": 18,
    "Kontaktiert": 8,
    "Unbearbeitet": 5,
    "Absage": -12,
}


def source_channel(lead):
    src = (funnel(lead, "utm_source") or "").lower()
    plat = (funnel(lead, "platform") or "").lower()
    if "instagram" in src or plat == "ig":
        return "Instagram"
    if "facebook" in src or plat == "fb":
        return "Facebook"
    if src in ("", "utm_source", "{{placement}}", "none") and not plat:
        return "Direkt/Unbekannt"
    return "Sonstige"


PROP_CANON = {
    "gestüt am starnberger see": "Gestüt am Starnberger See",
    "reitanlage im landkreis miesbach": "Reitanlage Landkreis Miesbach",
    "reitanalge im landkreis miesbach": "Reitanlage Landkreis Miesbach",
    "landsitz im tölzer voralpenland": "Landsitz Tölzer Voralpenland",
}


def properties(lead):
    raw = funnel(lead, "Welche Reitanlagen interessiert Sie?",
                 "Welche Reitanlage interessiert Sie?") or ""
    out = []
    for part in raw.split(","):
        key = part.strip().lower()
        if key in PROP_CANON:
            c = PROP_CANON[key]
            if c not in out:
                out.append(c)
    return out


def extract_enrichment(lead):
    """Anreicherungs-Recherche aus History/Funnel ziehen + Signale parsen."""
    msg = None
    for h in lead.get("history", []):
        m = h.get("message", "") or ""
        if "Kurzbeschreibung" in m or "KANDIDAT" in m:
            msg = m
    li = funnel(lead, "Lead Information")
    if li and ("KANDIDAT" in li or "Kurzbeschreibung" in li):
        msg = li if not msg else msg + "\n\n" + li

    res = {"hasResearch": bool(msg), "identified": False, "confidence": None,
           "matchStatus": None, "age": None, "location": None,
           "summary": "", "text": msg or ""}
    if not msg:
        return res

    # Match-Status (neueres Format)
    m = re.search(r"STATUS:\s*([A-ZÄÖÜ ]+)", msg)
    if m:
        res["matchStatus"] = m.group(1).strip().title()
    # Konfidenz in Prozent
    m = re.search(r"(\d{1,3})\s*%", msg)
    if m:
        res["confidence"] = int(m.group(1))
    # Alter
    m = re.search(r"Alter[^:]*:\s*([^\n]+)", msg)
    if m:
        a = m.group(1).strip()
        res["age"] = None if a.lower().startswith(("unbekannt", "nicht")) else a
    # Ort
    m = re.search(r"Ort:\s*([^\n]+)", msg)
    if m:
        o = m.group(1).strip()
        res["location"] = None if o.lower().startswith("unbekannt") else o
    # Kurzbeschreibung -> erste sinnvolle Zeile
    m = re.search(r"Kurzbeschreibung:\s*\n?\s*([^\n]+)", msg)
    if m:
        res["summary"] = m.group(1).strip()

    head = msg[:220].lower()
    unknown = ("kein name" in head or head.strip().startswith("name:\nalter")
               or (res["age"] is None and res["location"] is None
                   and not res["summary"]))
    res["identified"] = res["hasResearch"] and not unknown
    return res


def valid_email(e):
    return bool(e) and "@" in e and "test" not in e.lower() and "dummy" not in e.lower()


def valid_phone(p):
    if not p:
        return False
    digits = re.sub(r"\D", "", p)
    return len(digits) >= 9 and "dummy" not in p.lower()


# ---------------------------------------------------------------- Scoring ----

def score_lead(lead, enr):
    """Transparenter 0-100 Score mit nachvollziehbarem Breakdown."""
    parts = []
    bname, bpts = budget_bucket(funnel(lead, BUDGET_Q))
    if bpts:
        parts.append((f"Budget: {bname}", bpts))

    st = lead.get("status")
    spts = STATUS_SCORE.get(st, 0)
    if spts:
        parts.append((f"Status: {st}", spts))

    if enr["identified"]:
        base = 20
        if enr["confidence"] is not None:
            base = round(8 + enr["confidence"] * 0.16)  # 8..24
        parts.append(("Person identifiziert (Recherche)", base))

    if funnel(lead, "Wann dürfen wir Sie telefonisch kontaktieren?"):
        parts.append(("Kontaktzeit angegeben", 5))

    if valid_phone(lead.get("phone")):
        parts.append(("Telefon plausibel", 5))
    if valid_email(lead.get("email")):
        parts.append(("E-Mail plausibel", 4))

    if len(properties(lead)) >= 1:
        parts.append(("Konkretes Objektinteresse", 4))

    raw = sum(p for _, p in parts)
    score = max(0, min(100, raw))
    return score, parts


def bucket(score):
    if score >= 70:
        return "A"
    if score >= 45:
        return "B"
    return "C"


# ---------------------------------------------------------------- Build -------

def build():
    data = json.load(open(SRC, encoding="utf-8-sig"))
    leads = []
    for x in data:
        test = is_test_lead(x)
        enr = extract_enrichment(x)
        score, breakdown = score_lead(x, enr)
        bname, _ = budget_bucket(funnel(x, BUDGET_Q))
        leads.append({
            "id": x.get("leadID"),
            "name": (x.get("name") or "—").strip(),
            "email": x.get("email") or "",
            "phone": x.get("phone") or "",
            "status": x.get("status") or "Unbekannt",
            "createdAt": x.get("createdAt"),
            "date": (x.get("createdAt") or "")[:10],
            "isTest": test,
            "budget": bname,
            "source": source_channel(x),
            "properties": properties(x),
            "contactTime": funnel(x, "Wann dürfen wir Sie telefonisch kontaktieren?") or "",
            "identified": enr["identified"],
            "confidence": enr["confidence"],
            "matchStatus": enr["matchStatus"],
            "age": enr["age"],
            "location": enr["location"],
            "summary": enr["summary"],
            "research": enr["text"],
            "validPhone": valid_phone(x.get("phone")),
            "validEmail": valid_email(x.get("email")),
            "score": score if not test else 0,
            "bucket": bucket(score) if not test else "T",
            "breakdown": breakdown,
        })

    real = [l for l in leads if not l["isTest"]]

    def dist(key):
        c = Counter()
        for l in real:
            v = l[key]
            if isinstance(v, list):
                for i in v:
                    c[i] += 1
            else:
                c[v or "—"] += 1
        return c

    # Zeitreihe pro Monat
    by_month = Counter(l["date"][:7] for l in real if l["date"])
    qualified_by_month = Counter(l["date"][:7] for l in real
                                 if l["date"] and l["status"] in ("Qualifiziert", "In Beratung/Prüfung"))

    agg = {
        "total": len(leads),
        "real": len(real),
        "test": len(leads) - len(real),
        "avgScore": round(sum(l["score"] for l in real) / max(1, len(real)), 1),
        "buckets": dict(Counter(l["bucket"] for l in real)),
        "status": dict(dist("status")),
        "budget": dict(dist("budget")),
        "source": dict(dist("source")),
        "properties": dict(dist("properties")),
        "identified": sum(1 for l in real if l["identified"]),
        "qualifiedRate": round(100 * sum(1 for l in real if l["status"] == "Qualifiziert") / max(1, len(real)), 1),
        "buyIntent": sum(1 for l in real if l["budget"] == "Kaufabsicht"),
        "byMonth": [{"m": k, "leads": by_month[k], "qual": qualified_by_month.get(k, 0)}
                    for k in sorted(by_month)],
        "dateRange": [min((l["date"] for l in real if l["date"]), default=""),
                      max((l["date"] for l in real if l["date"]), default="")],
        "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }

    html = render(leads, agg)
    open(OUT, "w", encoding="utf-8").write(html)
    print(f"OK  {len(leads)} Leads -> {OUT}")
    print(f"    Real: {agg['real']}  Test: {agg['test']}  Ø-Score: {agg['avgScore']}")
    print(f"    Buckets: {agg['buckets']}")


# ---------------------------------------------------------------- Render ------

def render(leads, agg):
    payload = json.dumps({"leads": leads, "agg": agg}, ensure_ascii=False)
    tpl = open(os.path.join(ROOT, "scripts", "template.html"), encoding="utf-8").read()
    return tpl.replace("/*__DATA__*/", payload)


if __name__ == "__main__":
    build()
