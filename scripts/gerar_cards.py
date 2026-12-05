"""Gera os cards SVG do perfil (stats, linguagens, atividade, projetos) usando a API do GitHub.

Uso: GITHUB_TOKEN=... python scripts/gerar_cards.py <usuario> <pasta_saida> [repo_fixado ...]
     python scripts/gerar_cards.py --teste   (gera com dados falsos, sem internet)
"""
import json, os, sys, urllib.request
from datetime import date, timedelta
from xml.sax.saxutils import escape

BG, RED, DARK_RED, TXT, MUTED = "#0D0D0D", "#FF2D2D", "#7A0F14", "#E6E6E6", "#8B8B8B"
FONT = "font-family='Segoe UI, Ubuntu, Helvetica, Arial, sans-serif'"

QUERY = """query($login:String!){ user(login:$login){
  repositories(ownerAffiliations:OWNER, isFork:false, privacy:PUBLIC, first:100){ totalCount nodes{
    name description stargazerCount forkCount primaryLanguage{name color}
    languages(first:10, orderBy:{field:SIZE, direction:DESC}){ edges{ size node{ name color } } } } }
  pullRequests{ totalCount } issues{ totalCount }
  contributionsCollection{ totalCommitContributions contributionCalendar{ totalContributions
    weeks{ contributionDays{ date contributionCount } } } } } }"""


def buscar(usuario, token):
    req = urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": usuario}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"})
    resp = json.load(urllib.request.urlopen(req, timeout=60))
    if resp.get("errors"):
        raise SystemExit(f"Erro da API: {resp['errors']}")
    return resp["data"]["user"]


def svg(w, h, corpo):
    return (f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' viewBox='0 0 {w} {h}' {FONT}>"
            f"<rect x='0.5' y='0.5' width='{w-1}' height='{h-1}' rx='10' fill='{BG}' stroke='{DARK_RED}'/>{corpo}</svg>")


def titulo(texto, x=25, y=35):
    return f"<text x='{x}' y='{y}' fill='{RED}' font-size='18' font-weight='700'>{escape(texto)}</text>"


def card_stats(u):
    repos = u["repositories"]["nodes"]
    cc = u["contributionsCollection"]
    linhas = [
        ("Commits (último ano)", cc["totalCommitContributions"]),
        ("Contribuições (último ano)", cc["contributionCalendar"]["totalContributions"]),
        ("Pull requests", u["pullRequests"]["totalCount"]),
        ("Issues", u["issues"]["totalCount"]),
        ("Repositórios públicos", u["repositories"]["totalCount"]),
        ("Estrelas recebidas", sum(r["stargazerCount"] for r in repos)),
    ]
    corpo = titulo("Estatísticas no GitHub")
    for i, (nome, valor) in enumerate(linhas):
        y = 70 + i * 28
        corpo += (f"<circle cx='31' cy='{y-5}' r='4' fill='{RED}'/>"
                  f"<text x='45' y='{y}' fill='{TXT}' font-size='14'>{escape(nome)}</text>"
                  f"<text x='325' y='{y}' fill='#FFFFFF' font-size='14' font-weight='700' text-anchor='end'>{valor}</text>")
    return svg(350, 240, corpo)


def card_linguagens(u, maximo=8):
    total = {}
    cores = {}
    for r in u["repositories"]["nodes"]:
        for e in r["languages"]["edges"]:
            n = e["node"]["name"]
            total[n] = total.get(n, 0) + e["size"]
            cores[n] = e["node"]["color"] or MUTED
    top = sorted(total.items(), key=lambda kv: -kv[1])[:maximo]
    soma = sum(v for _, v in top) or 1
    corpo = titulo("Linguagens mais usadas")
    corpo += "<clipPath id='barra'><rect x='25' y='52' width='300' height='10' rx='5'/></clipPath><g clip-path='url(#barra)'>"
    x = 25.0
    for nome, v in top:
        w = 300 * v / soma
        corpo += f"<rect x='{x:.2f}' y='52' width='{w:.2f}' height='10' fill='{cores[nome]}'/>"
        x += w
    corpo += "</g>"
    for i, (nome, v) in enumerate(top):
        cx, cy = 25 + (i % 2) * 155, 90 + (i // 2) * 26
        corpo += (f"<circle cx='{cx+5}' cy='{cy-5}' r='5' fill='{cores[nome]}'/>"
                  f"<text x='{cx+16}' y='{cy}' fill='{TXT}' font-size='13'>{escape(nome)} "
                  f"<tspan fill='{MUTED}'>{100*v/soma:.1f}%</tspan></text>")
    return svg(350, 240, corpo)


def card_atividade(u, dias=31):
    todos = [d for w in u["contributionsCollection"]["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    pts = todos[-dias:]
    W, H, L, R, T, B = 1000, 300, 60, 30, 60, 50
    maior = max([d["contributionCount"] for d in pts] + [1])
    passo = (W - L - R) / max(len(pts) - 1, 1)
    xy = [(L + i * passo, H - B - (H - T - B) * d["contributionCount"] / maior) for i, d in enumerate(pts)]
    linha = " ".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    area = f"{L},{H-B} {linha} {xy[-1][0]:.1f},{H-B}"
    corpo = titulo("Atividade de contribuições (últimos 31 dias)", 30, 38)
    for k in range(5):
        y = H - B - (H - T - B) * k / 4
        corpo += (f"<line x1='{L}' y1='{y:.1f}' x2='{W-R}' y2='{y:.1f}' stroke='#2A2A2A'/>"
                  f"<text x='{L-10}' y='{y+4:.1f}' fill='{MUTED}' font-size='11' text-anchor='end'>{round(maior*k/4)}</text>")
    corpo += (f"<polygon points='{area}' fill='{RED}' fill-opacity='0.18'/>"
              f"<polyline points='{linha}' fill='none' stroke='{RED}' stroke-width='2.5'/>")
    for i, ((x, y), d) in enumerate(zip(xy, pts)):
        corpo += f"<circle cx='{x:.1f}' cy='{y:.1f}' r='3' fill='#FFFFFF'/>"
        if i % 5 == 0 or i == len(pts) - 1:
            corpo += f"<text x='{x:.1f}' y='{H-B+20}' fill='{MUTED}' font-size='11' text-anchor='middle'>{d['date'][8:]}/{d['date'][5:7]}</text>"
    return svg(W, H, corpo)


def card_repo(r):
    desc = r["description"] or "Sem descrição."
    if len(desc) > 55:
        desc = desc[:52].rstrip() + "..."
    lang = r["primaryLanguage"]
    corpo = (f"<text x='25' y='38' fill='{RED}' font-size='17' font-weight='700'>📁 {escape(r['name'])}</text>"
             f"<text x='25' y='68' fill='{TXT}' font-size='13'>{escape(desc)}</text>")
    x = 25
    if lang:
        corpo += (f"<circle cx='{x+6}' cy='100' r='6' fill='{lang['color'] or MUTED}'/>"
                  f"<text x='{x+18}' y='105' fill='{TXT}' font-size='13'>{escape(lang['name'])}</text>")
        x += 30 + 8 * len(lang["name"])
    corpo += f"<text x='{x}' y='105' fill='{TXT}' font-size='13'>★ {r['stargazerCount']}   ⑂ {r['forkCount']}</text>"
    return svg(400, 130, corpo)


def gerar(u, saida, fixados):
    os.makedirs(saida, exist_ok=True)
    arquivos = {"stats.svg": card_stats(u), "top-langs.svg": card_linguagens(u), "activity.svg": card_atividade(u)}
    por_nome = {r["name"].lower(): r for r in u["repositories"]["nodes"]}
    for nome in fixados:
        r = por_nome.get(nome.lower())
        if r is None:
            print(f"aviso: repositório {nome} não encontrado (é público?)")
            continue
        arquivos[f"repo-{nome}.svg"] = card_repo(r)
    for nome, conteudo in arquivos.items():
        with open(os.path.join(saida, nome), "w", encoding="utf-8") as f:
            f.write(conteudo)
    return arquivos


def teste():
    import tempfile, xml.dom.minidom
    hoje = date(2026, 12, 5)
    dias = [{"date": (hoje - timedelta(days=i)).isoformat(), "contributionCount": i % 7} for i in range(60)][::-1]
    u = {"repositories": {"totalCount": 2, "nodes": [
            {"name": "ALMOX", "description": "Sistema de almoxarifado <web> & mobile, com descrição bem comprida aqui",
             "stargazerCount": 3, "forkCount": 1, "primaryLanguage": {"name": "PHP", "color": "#4F5D95"},
             "languages": {"edges": [{"size": 700, "node": {"name": "PHP", "color": "#4F5D95"}},
                                     {"size": 300, "node": {"name": "JavaScript", "color": None}}]}},
            {"name": "vazio", "description": None, "stargazerCount": 0, "forkCount": 0, "primaryLanguage": None,
             "languages": {"edges": []}}]},
         "pullRequests": {"totalCount": 4}, "issues": {"totalCount": 0},
         "contributionsCollection": {"totalCommitContributions": 120, "contributionCalendar": {
             "totalContributions": 150, "weeks": [{"contributionDays": dias}]}}}
    with tempfile.TemporaryDirectory() as d:
        arqs = gerar(u, d, ["ALMOX", "vazio", "naoexiste"])
        assert set(arqs) == {"stats.svg", "top-langs.svg", "activity.svg", "repo-ALMOX.svg", "repo-vazio.svg"}
        for nome, c in arqs.items():
            xml.dom.minidom.parseString(c.encode())  # SVG precisa ser XML válido
        assert "70.0%" in arqs["top-langs.svg"] and "&lt;web&gt;" in arqs["repo-ALMOX.svg"]
    print("ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--teste"]:
        teste()
    else:
        usuario, saida, *fixados = sys.argv[1:]
        gerar(buscar(usuario, os.environ["GITHUB_TOKEN"]), saida, fixados)
