"""Genera las tarjetas de estadísticas del README con datos de la API de GitHub.

Uso: GITHUB_TOKEN=... python3 scripts/stats.py
No depende de servicios externos: los SVG quedan versionados en assets/.
"""
import json
import os
import urllib.request
from collections import Counter
from html import escape

USER = "Zapalloman"
BG, TITLE, TEXT, MUTED, GRID = "#1a1b27", "#7aa2f7", "#c0caf5", "#8c96c0", "#2f3549"
FONT = "font-family=\"'Segoe UI',Ubuntu,Helvetica,Arial,sans-serif\""
# Formatos y configuración: no son lenguajes de programación.
SKIP = {"Jupyter Notebook", "Roff", "HTML", "CSS", "Makefile", "Batchfile", "TeX"}

QUERY = """query($login:String!){user(login:$login){
  repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){
    totalCount nodes{languages(first:20){nodes{name color}}}}
  contributionsCollection{
    totalPullRequestContributions
    contributionCalendar{totalContributions weeks{firstDay contributionDays{date contributionCount}}}}
}}"""


def fetch():
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "User-Agent": "profile-stats"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors"):
        raise SystemExit(f"GitHub respondió con errores: {body['errors']}")
    return body["data"]["user"]


def text(x, y, value, size=14, color=TEXT, weight=400, anchor="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" '
            f'text-anchor="{anchor}" {FONT}>{escape(str(value))}</text>')


def card(width, height, title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">'
            f'<rect width="{width}" height="{height}" rx="8" fill="{BG}"/>'
            f'{text(24, 36, title, 17, TITLE, 600)}{"".join(body)}</svg>\n')


def numbers_card(user):
    calendar = user["contributionsCollection"]["contributionCalendar"]
    days = [d["contributionCount"] for w in calendar["weeks"] for d in w["contributionDays"]]
    rows = [
        ("Contributions", calendar["totalContributions"]),
        ("Active days", sum(1 for d in days if d)),
        ("Pull requests", user["contributionsCollection"]["totalPullRequestContributions"]),
        ("Public repositories", user["repositories"]["totalCount"]),
    ]
    body = []
    for i, (label, value) in enumerate(rows):
        y = 74 + i * 32
        body += [text(24, y, label), text(396, y, f"{value:,}", 16, TEXT, 600, "end")]
    return card(420, 200, "Last 12 months", body)


def languages_card(user):
    count, colors = Counter(), {}
    for repo in user["repositories"]["nodes"]:
        for language in repo["languages"]["nodes"]:
            if language["name"] not in SKIP:
                count[language["name"]] += 1
                colors[language["name"]] = language["color"] or MUTED
    top = sorted(count.items(), key=lambda item: (-item[1], item[0]))[:6]
    body = []
    for i, (name, total) in enumerate(top):
        y = 66 + i * 22
        width = 200 * total / top[0][1]
        body += [
            text(24, y, name, 13),
            f'<rect x="130" y="{y - 9}" width="{width:.1f}" height="9" rx="3" fill="{colors[name]}"/>',
            text(396, y, total, 13, MUTED, 600, "end"),
        ]
    return card(420, 200, "Public repos using each language", body)


def activity_card(user):
    weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]
    totals = [(w["firstDay"], sum(d["contributionCount"] for d in w["contributionDays"])) for w in weeks]
    top = max(1, max(value for _, value in totals))
    left, right, base, height = 56, 836, 200, 136
    step = (right - left) / len(totals)
    body = []
    for fraction in (0, 0.5, 1):
        y = base - height * fraction
        body += [f'<line x1="{left}" x2="{right}" y1="{y}" y2="{y}" stroke="{GRID}"/>',
                 text(left - 10, y + 4, round(top * fraction), 11, MUTED, 400, "end")]
    names = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    previous, last_label = None, -99
    for i, (day, value) in enumerate(totals):
        x, bar = left + i * step, height * value / top
        body.append(f'<rect x="{x + 1.5:.1f}" y="{base - bar:.1f}" width="{step - 3:.1f}" '
                    f'height="{bar:.1f}" rx="2" fill="{TITLE}"/>')
        month = day[5:7]
        if month != previous and i - last_label >= 3 and i < len(totals) - 1:
            body.append(text(f"{x:.1f}", base + 20, names[int(month) - 1], 11, MUTED))
            last_label = i
        previous = month
    return card(860, 236, "Contributions per week", body)


if __name__ == "__main__":
    data = fetch()
    cards = {"stats": numbers_card(data), "languages": languages_card(data), "activity": activity_card(data)}
    os.makedirs("assets", exist_ok=True)
    for name, svg in cards.items():
        with open(f"assets/{name}.svg", "w", encoding="utf-8") as output:
            output.write(svg)
