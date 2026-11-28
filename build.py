#!/usr/bin/env python3
"""Build index.html from the greenery bill-of-materials CSV.

Usage:  python3 build.py

Standard library only. Edit the CSV (or photos.json), re-run, commit, push.
Every row of the CSV ends up on the page, grouped by its "Record Type".
"""
from __future__ import annotations

import csv
import html
import json
import re
from pathlib import Path
from urllib.parse import quote_plus, urlparse

ROOT = Path(__file__).resolve().parent
CSV_PATH = ROOT / "coevcon_greenery_bill_of_materials.csv"
PHOTOS_PATH = ROOT / "photos.json"
OUT_PATH = ROOT / "index.html"
SITE_URL = "https://chrisleet.github.io/coevcon/"

PHONE_RE = re.compile(r"^\(?\d{3}\)?[-.\s]\d{3}[-.]\d{4}$")
STEP_RE = re.compile(r"^(\d+)\.\s+(.*)$")


# ---------------------------------------------------------------- helpers
def e(value) -> str:
    return html.escape(str(value), quote=True)


def lines(cell: str) -> list[str]:
    return [ln.strip() for ln in (cell or "").splitlines() if ln.strip()]


def prose(cell: str) -> str:
    """Spreadsheet cells are hard-wrapped; rejoin them into running text."""
    return " ".join(lines(cell))


def money(value) -> str:
    return f"${float(value):,.2f}"


def money_round(value) -> str:
    number = float(value)
    return f"${number:,.0f}" if number == int(number) else f"${number:,.2f}"


def count(value) -> str:
    number = float(value)
    return f"{int(number):,}" if number == int(number) else f"{number:,g}"


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def host(url: str) -> str:
    netloc = urlparse(url).netloc
    return netloc[4:] if netloc.startswith("www.") else netloc


def ext(url: str, label: str, cls: str = "") -> str:
    attr = f' class="{cls}"' if cls else ""
    return (
        f'<a{attr} href="{e(url)}" target="_blank" rel="noopener">'
        f'{e(label)}<span aria-hidden="true">&nbsp;↗</span></a>'
    )


def split_item(item: str) -> tuple[str, str]:
    """'Monstera — artificial' -> ('Monstera', 'Artificial')."""
    name, _, kind = item.partition(" — ")
    return name.strip(), kind.strip().capitalize()


# ---------------------------------------------------------------- load
with CSV_PATH.open(newline="", encoding="utf-8-sig") as fh:
    ROWS = list(csv.DictReader(fh))
PHOTOS = json.loads(PHOTOS_PATH.read_text(encoding="utf-8"))


def rows_of(record_type: str) -> list[dict]:
    return [r for r in ROWS if r["Record Type"] == record_type]


BOM = rows_of("BOM")
SUMMARY = {r["Item"]: r for r in rows_of("Summary")}
COVERAGE = rows_of("Coverage")
PICKUP = rows_of("Pickup")
MOSS = rows_of("Moss detail")
NOTES: dict[str, list[dict]] = {}
for _row in rows_of("Note"):
    NOTES.setdefault(_row["Item"] or "General", []).append(_row)

KNOWN_TYPES = {"BOM", "Summary", "Coverage", "Pickup", "Moss detail", "Note"}
OTHER = [r for r in ROWS if r["Record Type"] not in KNOWN_TYPES]


def total_of(name: str) -> float | None:
    row = SUMMARY.get(name)
    return float(row["Total USD"]) if row and row["Total USD"] else None


BUDGET = total_of("Budget")
GOODS = total_of("Goods and supplies")
TAX = total_of("Tax reserve")
PLANNED = total_of("Planned total")
REMAINING = total_of("Budget remaining")


# ---------------------------------------------------------------- sections
def photo_for(item: str) -> dict | None:
    photo = PHOTOS.get(item)
    if photo and (ROOT / photo["file"]).exists():
        return photo
    return None


def confirm_html(row: dict) -> str:
    """Green 'Confirmed' box, with where the confirmation came from."""
    confirmed = prose(row.get("Confirmed") or "")
    if not confirmed:
        return ""
    source = prose(row.get("Confirmation Source") or "")
    source_html = f'<span class="confirm__source">Source: {e(source)}</span>' if source else ""
    return (
        '<div class="confirm"><span class="confirm__mark" aria-hidden="true">✓</span>'
        f'<p><b>Confirmed</b> {e(confirmed)}{source_html}</p></div>'
    )


def credit_html(photo: dict) -> str:
    parts = [f'Photo: {ext(photo["credit_url"], photo["credit"])}']
    if photo.get("license"):
        parts.append(ext(photo["license_url"], photo["license"]))
    text = ", ".join(parts)
    if photo.get("note"):
        text += f' ({e(photo["note"])})'
    return text


def hero() -> str:
    featured = [(r, photo_for(r["Item"])) for r in BOM]
    featured = [(r, p) for r, p in featured if p][:3]
    tiles = []
    for i, (row, photo) in enumerate(featured):
        name, _ = split_item(row["Item"])
        cls = "mosaic__tile mosaic__tile--big" if i == 0 else "mosaic__tile"
        tiles.append(
            f'<a class="{cls}" href="#item-{slug(row["Item"])}">'
            f'<img src="{e(photo["file"])}" alt="{e(photo["alt"])}" width="800" height="800">'
            f'<span class="mosaic__label">{e(name)} <b>× {count(row["Quantity"])}</b></span></a>'
        )
    bits = [f"{len(BOM)} line items"]
    if PLANNED is not None and BUDGET is not None:
        bits.append(f"planned at {money(PLANNED)} against a {money_round(BUDGET)} budget")
    lede = ", ".join(bits) + "."
    status = NOTES.get("BOM", [{}])[0].get("Availability / Notes", "")
    callout = f'<p class="hero__status">{e(prose(status))}</p>' if status else ""
    return f"""
<section class="hero">
  <div class="wrap hero__grid">
    <div class="hero__text">
      <p class="eyebrow">coevcon · event greenery</p>
      <h1>Greenery bill of materials</h1>
      <p class="hero__lede">{e(lede[0].upper() + lede[1:])}</p>
      {callout}
    </div>
    <div class="mosaic">{''.join(tiles)}</div>
  </div>
</section>"""


def kpis() -> str:
    tiles = []
    for row in COVERAGE:
        label = re.sub(r"\s*\([^)]*\)\s*$", "", row["Item"])
        unit = row["Size / Unit"].strip()
        note = prose(row["Availability / Notes"])
        tiles.append(
            '<div class="kpi">'
            f'<p class="kpi__label">{e(label)}</p>'
            f'<p class="kpi__value">{count(row["Quantity"])}<span class="kpi__unit"> {e(unit)}</span></p>'
            + (f'<p class="kpi__note">{e(note)}</p>' if note else "")
            + "</div>"
        )
    if PLANNED is not None:
        note = []
        if BUDGET is not None:
            note.append(f"of {money_round(BUDGET)} budget")
        if REMAINING is not None:
            note.append(f"{money(REMAINING)} remaining")
        tiles.append(
            '<div class="kpi">'
            '<p class="kpi__label">Planned total</p>'
            f'<p class="kpi__value">{money(PLANNED)}</p>'
            f'<p class="kpi__note">{e(" · ".join(note))}</p>'
            "</div>"
        )
    return f'<section class="wrap kpis" aria-label="Coverage and budget at a glance">{"".join(tiles)}</section>'


def item_card(row: dict) -> str:
    name, kind = split_item(row["Item"])
    photo = photo_for(row["Item"])
    supplier = lines(row["Supplier"])
    facts = []
    if lines(row["Size / Unit"]):
        facts.append(("Size", e(" · ".join(lines(row["Size / Unit"])))))
    if supplier:
        detail = f' <span class="muted">{e(" · ".join(supplier[1:]))}</span>' if supplier[1:] else ""
        facts.append(("Supplier", e(supplier[0]) + detail))
    if prose(row["Availability / Notes"]):
        facts.append(("Status", e(prose(row["Availability / Notes"]))))
    dl = "".join(f"<dt>{label}</dt><dd>{value}</dd>" for label, value in facts)

    if photo:
        figure = f'<img src="{e(photo["file"])}" alt="{e(photo["alt"])}" width="800" height="800" loading="lazy">'
        credit = f'<p class="card__credit">{credit_html(photo)}</p>'
    else:
        figure = '<div class="card__nophoto" role="img" aria-label="No photo yet"></div>'
        credit = ""
    tag = f'<span class="tag">{e(kind)}</span>' if kind else ""
    link = ""
    if row["Product URL"]:
        link = ext(row["Product URL"], "Product page", "btn")
    return f"""
<article class="card" id="item-{slug(row['Item'])}">
  <div class="card__photo">{figure}{tag}<span class="qty">× {count(row['Quantity'])}</span></div>
  <div class="card__body">
    <h3>{e(name)}</h3>
    <p class="card__price"><span>{count(row['Quantity'])} × {money(row['Unit Price USD'])}</span><strong>{money(row['Total USD'])}</strong></p>
    <dl class="facts">{dl}</dl>
    {confirm_html(row)}
    <div class="card__foot">{link}{credit}</div>
  </div>
</article>"""


def items() -> str:
    cards = "".join(item_card(r) for r in BOM)
    n_confirmed = sum(1 for r in BOM if prose(r.get("Confirmed") or ""))
    confirmed_note = f" Stock confirmed for {n_confirmed} of {len(BOM)}." if n_confirmed else ""
    if GOODS is not None:
        cards += f"""
<a class="card card--total" href="#budget">
  <p class="kpi__label">Goods and supplies</p>
  <p class="card--total__value">{money(GOODS)}</p>
  <p>{len(BOM)} line items, before the tax reserve.</p>
  <p class="card--total__more">See the budget <span aria-hidden="true">→</span></p>
</a>"""
    return f"""
<section class="wrap section" id="items">
  <header class="section__head">
    <h2>The items</h2>
    <p>{len(BOM)} line items. Quantities are proposed, not ordered.{confirmed_note}</p>
  </header>
  <div class="cards">{cards}</div>
</section>"""


def budget() -> str:
    body = "".join(
        f"<tr><th scope=\"row\">{e(r['Item'])}</th><td>{count(r['Quantity'])}</td>"
        f"<td>{money(r['Unit Price USD'])}</td><td>{money(r['Total USD'])}</td></tr>"
        for r in BOM
    )
    foot = ""
    for row in SUMMARY.values():
        strong = ' class="is-strong"' if row["Item"] == "Planned total" else ""
        note = prose(row["Availability / Notes"])
        note_html = f'<span class="muted"> — {e(note)}</span>' if note else ""
        foot += (
            f'<tr{strong}><th scope="row" colspan="3">{e(row["Item"])}{note_html}</th>'
            f'<td>{money(row["Total USD"])}</td></tr>'
        )

    meter = ""
    if None not in (BUDGET, GOODS, TAX, REMAINING, PLANNED) and BUDGET > 0:
        parts = [
            ("Goods and supplies", GOODS, "seg--goods"),
            ("Tax reserve", TAX, "seg--tax"),
            ("Budget remaining", REMAINING, "seg--rest"),
        ]
        segs, legend = "", ""
        for label, value, cls in parts:
            share = value / BUDGET * 100
            tip = f"<b>{money(value)}</b> {e(label)} · {share:.1f}% of budget"
            if value > 0:
                segs += (
                    f'<span class="seg {cls}" style="flex-grow:{value:.2f}" tabindex="0" '
                    f'aria-label="{e(label)}: {money(value)}, {share:.1f}% of budget">'
                    f'<i></i><span class="seg__tip" role="tooltip">{tip}</span></span>'
                )
            legend += (
                f'<li><span class="swatch {cls}"></span><span>{e(label)}</span>'
                f'<span class="num">{money(value)}</span><span class="num muted">{share:.1f}%</span></li>'
            )
        meter = f"""
    <aside class="panel meter">
      <p class="kpi__label">Planned total</p>
      <p class="meter__hero">{money(PLANNED)}</p>
      <p class="muted">of a {money_round(BUDGET)} budget</p>
      <div class="bar" role="group" aria-label="How the {money_round(BUDGET)} budget splits">{segs}</div>
      <ul class="legend">{legend}</ul>
    </aside>"""

    return f"""
<section class="wrap section" id="budget">
  <header class="section__head">
    <h2>Budget</h2>
    <p>Line totals, the tax reserve and what is left.</p>
  </header>
  <div class="budget">
    <div class="panel table-wrap">
      <table class="receipt">
        <thead><tr><th scope="col">Item</th><th scope="col">Qty</th><th scope="col">Unit</th><th scope="col">Total</th></tr></thead>
        <tbody>{body}</tbody>
        <tfoot>{foot}</tfoot>
      </table>
    </div>{meter}
  </div>
</section>"""


def moss() -> str:
    if not MOSS:
        return ""
    cards = ""
    for row in MOSS:
        note = prose(row["Availability / Notes"])
        label, sep, rest = note.partition(": ")
        if not sep or len(label) > 40:
            label, rest = "", note
        chip = f'<p class="chip">{e(label)}</p>' if label else ""
        link = f'<p class="links">{ext(row["Product URL"], host(row["Product URL"]))}</p>' if row["Product URL"] else ""
        cards += f'<article class="panel">{chip}<h3>{e(row["Item"])}</h3><p>{e(rest)}</p>{link}</article>'
    return f"""
<section class="wrap section" id="moss">
  <header class="section__head">
    <h2>Moss detail</h2>
    <p>The wholesale mat, the retail backup and how it goes up.</p>
  </header>
  <div class="trio">{cards}</div>
</section>"""


def note_item(row: dict, text: str | None = None) -> str:
    text = prose(row["Availability / Notes"]) if text is None else text
    links = [row[c] for c in ("Product URL", "Store URL", "Related URL") if row[c]]
    tail = "".join(f" {ext(u, host(u))}" for u in links)
    confirm = confirm_html(row)
    cls = ' class="is-done"' if confirm else ""
    return f"<li{cls}><span>{e(text)}{tail}</span>{confirm}</li>"


def pickup() -> str:
    cards = ""
    for row in PICKUP:
        where = lines(row["Pickup Location"])
        address = next((ln for ln in where if not PHONE_RE.match(ln)), "")
        where_html = []
        for ln in where:
            if PHONE_RE.match(ln):
                where_html.append(f'<a href="tel:+1{re.sub(r"[^0-9]", "", ln)}">{e(ln)}</a>')
            else:
                where_html.append(e(ln))
        links = []
        if address:
            links.append(ext("https://www.google.com/maps/search/?api=1&query=" + quote_plus(address), "Map"))
        if row["Store URL"]:
            links.append(ext(row["Store URL"], "Store page"))
        if row["Related URL"]:
            links.append(ext(row["Related URL"], host(row["Related URL"])))
        cards += f"""
<article class="panel stop">
  <h3>{e(row['Supplier'])}</h3>
  <p>{e(prose(row['Availability / Notes']))}</p>
  {confirm_html(row)}
  <dl class="facts">
    <dt>Where</dt><dd>{'<br>'.join(where_html)}</dd>
    <dt>When</dt><dd>{'<br>'.join(e(ln) for ln in lines(row['Pickup Hours / Timing']))}</dd>
  </dl>
  <p class="links">{''.join(links)}</p>
</article>"""

    steps, others = [], []
    for row in NOTES.get("Pickup", []):
        match = STEP_RE.match(prose(row["Availability / Notes"]))
        if match:
            steps.append((int(match.group(1)), note_item(row, match.group(2))))
        else:
            others.append(note_item(row))
    extra = ""
    if steps:
        ordered = "".join(item for _, item in sorted(steps, key=lambda s: s[0]))
        extra += f'<div class="panel"><h3>Order of operations</h3><ol class="steps">{ordered}</ol></div>'
    if others:
        extra += f'<div class="panel"><h3>Pickup notes</h3><ul class="notes">{"".join(others)}</ul></div>'
    return f"""
<section class="wrap section" id="pickup">
  <header class="section__head">
    <h2>Pickup</h2>
    <p>{len(PICKUP)} stops and what to confirm at each.</p>
  </header>
  <div class="stops">{cards}</div>
  <div class="duo">{extra}</div>
</section>"""


def notes() -> str:
    blocks = ""
    for group, rows in NOTES.items():
        if group == "Pickup":
            continue
        heading = "Bill of materials" if group == "BOM" else group
        blocks += (
            f'<div class="panel"><h3>{e(heading)}</h3>'
            f'<ul class="notes notes--cols">{"".join(note_item(r) for r in rows)}</ul></div>'
        )
    if OTHER:
        cells = "".join(
            "<li>" + e(" · ".join(prose(v) for v in r.values() if prose(v))) + "</li>" for r in OTHER
        )
        blocks += f'<div class="panel"><h3>Other rows</h3><ul class="notes">{cells}</ul></div>'
    if not blocks:
        return ""
    return f"""
<section class="wrap section" id="notes">
  <header class="section__head">
    <h2>Notes</h2>
    <p>Assumptions behind the numbers.</p>
  </header>
  {blocks}
</section>"""


def footer() -> str:
    credits = []
    for row in BOM:
        photo = photo_for(row["Item"])
        if photo:
            name, _ = split_item(row["Item"])
            credits.append(f"<li>{e(name)}: {credit_html(photo).replace('Photo: ', '', 1)}</li>")
    return f"""
<footer class="footer">
  <div class="wrap footer__grid">
    <div>
      <p class="brand brand--footer">coevcon <span>greenery</span></p>
      <p>Generated from <a href="{e(CSV_PATH.name)}">{e(CSV_PATH.name)}</a>. Every row of the sheet is on this page.</p>
      <p>Product photos belong to their suppliers and are shown to identify the items.</p>
    </div>
    <div>
      <p class="kpi__label">Photo credits</p>
      <ul class="credits">{''.join(credits)}</ul>
    </div>
  </div>
</footer>"""


# ---------------------------------------------------------------- page
def page() -> str:
    title = "coevcon greenery — bill of materials"
    desc = f"{len(BOM)} greenery line items"
    if PLANNED is not None and BUDGET is not None:
        desc += f", planned at {money(PLANNED)} against a {money_round(BUDGET)} budget"
    desc += "."
    og_photo = next((photo_for(r["Item"]) for r in BOM if photo_for(r["Item"])), None)
    og = f'<meta property="og:image" content="{e(SITE_URL + og_photo["file"])}">' if og_photo else ""
    icon = "data:image/svg+xml," + quote_plus(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><text y=".9em" font-size="90">🌿</text></svg>'
    ).replace("+", "%20")
    nav = "".join(
        f'<a href="#{anchor}">{label}</a>'
        for anchor, label in (
            ("items", "Items"),
            ("budget", "Budget"),
            ("moss", "Moss"),
            ("pickup", "Pickup"),
            ("notes", "Notes"),
        )
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<meta name="robots" content="noindex">
<meta property="og:type" content="website">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(SITE_URL)}">
{og}
<link rel="icon" href="{icon}">
<link rel="stylesheet" href="style.css">
</head>
<body>
<a class="skip" href="#items">Skip to the items</a>
<header class="topbar">
  <div class="wrap topbar__row">
    <a class="brand" href="#top">coevcon <span>greenery</span></a>
    <nav aria-label="Sections">{nav}</nav>
  </div>
</header>
<main id="top">
{hero()}
{kpis()}
{items()}
{budget()}
{moss()}
{pickup()}
{notes()}
</main>
{footer()}
</body>
</html>
"""


if __name__ == "__main__":
    OUT_PATH.write_text(page(), encoding="utf-8")
    print(f"wrote {OUT_PATH.name}: {len(BOM)} items, {len(ROWS)} CSV rows")
