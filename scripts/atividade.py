"""Desenha o painel de atividade do GitHub (assets/atividade.svg) no visual do site.

Roda todo dia pelo GitHub Actions (.github/workflows/atividade.yml).
Lê só dados públicos da conta, com o token que o próprio Actions fornece.

Uso: python scripts/atividade.py SAIDA.svg            (precisa de GITHUB_TOKEN e USUARIO)
     python scripts/atividade.py SAIDA.svg --dados X  (desenha a partir de um JSON salvo, para testar o visual)
"""

import datetime as dt
import json
import os
import sys
import urllib.request
from pathlib import Path

PRETO, PAPEL, CINZA, VERMELHO = "#0E0E0F", "#E8E6E1", "#A3A19C", "#D21A16"
W = 1280
AQUI = Path(__file__).resolve().parent

CONSULTA = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount weekday } }
      }
    }
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
      totalCount
      nodes { languages(first: 10) { edges { size node { name } } } }
    }
  }
}
"""


def buscar(login, token):
    corpo = json.dumps({"query": CONSULTA, "variables": {"login": login}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", data=corpo, headers={
        "Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "painel-atividade"})
    with urllib.request.urlopen(req, timeout=30) as r:
        resp = json.load(r)
    if "errors" in resp:
        sys.exit(f"Erro da API: {resp['errors']}")
    return resp["data"]["user"]


def sequencias(dias):
    """dias: lista (data, contagem) em ordem. Retorna (sequência atual, maior sequência)."""
    maior = atual = 0
    for _, n in dias:
        atual = atual + 1 if n > 0 else 0
        maior = max(maior, atual)
    # a sequência atual não quebra só porque hoje ainda não teve atividade
    resto = dias[:-1] if dias and dias[-1][1] == 0 else dias
    seq = 0
    for _, n in reversed(resto):
        if n == 0:
            break
        seq += 1
    return seq, maior


def linguagens(repos):
    total = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            total[e["node"]["name"]] = total.get(e["node"]["name"], 0) + e["size"]
    soma = sum(total.values()) or 1
    ordem = sorted(total.items(), key=lambda x: -x[1])
    top = [(n, v / soma) for n, v in ordem[:5]]
    outras = sum(v for _, v in ordem[5:]) / soma
    if outras >= .005:
        top.append(("Outras / Other", outras))
    return top


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def desenhar(u, hoje):
    fontes = json.loads((AQUI / "fontes.json").read_text(encoding="utf-8"))
    cal = u["contributionsCollection"]["contributionCalendar"]
    semanas = cal["weeks"]
    dias = [(d["date"], d["contributionCount"]) for s in semanas for d in s["contributionDays"]]
    ativos = sum(1 for _, n in dias if n > 0)
    seq, maior = sequencias(dias)
    contagens = sorted(n for _, n in dias if n > 0)

    def nivel(n):
        if n == 0 or not contagens:
            return 0
        pos = sum(1 for c in contagens if c <= n) / len(contagens)
        return 1 if pos <= .25 else 2 if pos <= .5 else 3 if pos <= .75 else 4

    opac = {1: .3, 2: .55, 3: .8, 4: 1}
    passo, lado = 19, 15
    gx, gy = 32, 92
    cel, meses, mes_ant = [], [], None
    for i, s in enumerate(semanas):
        for d in s["contributionDays"]:
            x, y = gx + i * passo, gy + d["weekday"] * passo
            n = d["contributionCount"]
            lv = nivel(n)
            dica = f'<title>{d["date"]}: {n}</title>'
            if lv == 0:
                cel.append(f'<rect x="{x}" y="{y}" width="{lado}" height="{lado}" fill="none" stroke="{PAPEL}" stroke-opacity=".16">{dica}</rect>')
            else:
                cel.append(f'<rect x="{x}" y="{y}" width="{lado}" height="{lado}" fill="{PAPEL}" fill-opacity="{opac[lv]}">{dica}</rect>')
            if d["date"] == hoje:
                cel.append(f'<rect x="{x - 2}" y="{y - 2}" width="{lado + 4}" height="{lado + 4}" fill="none" stroke="{VERMELHO}" stroke-width="1.6"/>')
        mes = s["contributionDays"][0]["date"][5:7]
        proximo_mes_logo = i == 0 and len(semanas) > 2 and semanas[2]["contributionDays"][0]["date"][5:7] != mes
        if mes != mes_ant and i < len(semanas) - 2 and not proximo_mes_logo:
            meses.append(f'<text class="m" x="{gx + i * passo}" y="{gy - 12}" font-size="11" style="fill:{CINZA}">{mes}</text>')
        mes_ant = mes
    fim_grade = gx + len(semanas) * passo

    leg_x = fim_grade - 5 * passo - 96
    legenda = [f'<text class="m" x="{leg_x - 8}" y="{gy + 7 * passo + 26}" font-size="11" text-anchor="end" style="fill:{CINZA}">MENOS / LESS</text>']
    for k in range(5):
        x = leg_x + k * passo
        y = gy + 7 * passo + 14
        if k == 0:
            legenda.append(f'<rect x="{x}" y="{y}" width="{lado}" height="{lado}" fill="none" stroke="{PAPEL}" stroke-opacity=".16"/>')
        else:
            legenda.append(f'<rect x="{x}" y="{y}" width="{lado}" height="{lado}" fill="{PAPEL}" fill-opacity="{opac[k]}"/>')
    legenda.append(f'<text class="m" x="{leg_x + 5 * passo + 4}" y="{gy + 7 * passo + 26}" font-size="11" style="fill:{CINZA}">MAIS / MORE</text>')

    def numero(x, y, rotulo, valor, tam=44):
        return (f'<text class="m" x="{x}" y="{y}" font-size="11" style="fill:{CINZA}">{rotulo}</text>'
                f'<text x="{x}" y="{y + tam + 6}" font-family="T" font-weight="500" font-size="{tam}" fill="{PAPEL}">{valor}</text>')

    rx = fim_grade + 40
    direita = numero(rx, gy, "CONTRIBUIÇÕES", cal["totalContributions"]) + \
        f'<text class="m" x="{rx}" y="{gy + 70}" font-size="11" style="fill:{CINZA}">CONTRIBUTIONS · 12M</text>'

    y_linha = gy + 7 * passo + 52
    base = y_linha + 34
    blocos = numero(32, base, "SEQUÊNCIA ATUAL / CURRENT STREAK", f"{seq}", 34) + \
        numero(332, base, "MAIOR SEQUÊNCIA / LONGEST STREAK", f"{maior}", 34) + \
        numero(632, base, "DIAS ATIVOS / ACTIVE DAYS", f"{ativos}", 34)

    langs = linguagens(u["repositories"]["nodes"])
    lx, lw = 932, W - 32 - 932
    barra, x = [], lx
    tons = [1, .72, .5, .34, .22, .12]
    rot = []
    for k, (nome, frac) in enumerate(langs):
        w = max(lw * frac, 2)
        barra.append(f'<rect x="{x:.1f}" y="{base + 14}" width="{w:.1f}" height="10" fill="{PAPEL}" fill-opacity="{tons[k]}"/>')
        x += w
        rot.append(f'<rect x="{lx}" y="{base + 40 + k * 18}" width="7" height="7" fill="{PAPEL}" fill-opacity="{tons[k]}"/>'
                   f'<text class="m" x="{lx + 16}" y="{base + 47 + k * 18}" font-size="11">{esc(nome.upper())}</text>'
                   f'<text class="m" x="{W - 32}" y="{base + 47 + k * 18}" font-size="11" text-anchor="end" style="fill:{CINZA}">{frac * 100:.0f}%</text>')
    linguas = f'<text class="m" x="{lx}" y="{base}" font-size="11" style="fill:{CINZA}">LINGUAGENS / LANGUAGES</text>' + "".join(barra) + "".join(rot)

    H = base + 40 + max(len(langs), 1) * 18 + 22
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Atividade no GitHub / GitHub activity">
<title>Atividade no GitHub / GitHub activity</title>
<defs><style>@font-face{{font-family:T;src:url(data:font/woff2;base64,{fontes['tektur']}) format('woff2')}}@font-face{{font-family:M;src:url(data:font/woff2;base64,{fontes['mono']}) format('woff2')}}.m{{font-family:M,monospace;letter-spacing:.08em;fill:{PAPEL}}}</style>
<filter id="g"><feTurbulence type="fractalNoise" baseFrequency="1.1" numOctaves="3" stitchTiles="stitch"/><feColorMatrix type="matrix" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 1.6 -0.55"/></filter></defs>
<rect width="{W}" height="{H}" fill="{PRETO}"/>
<rect width="{W}" height="{H}" filter="url(#g)" opacity=".22" style="mix-blend-mode:screen"/>
<text class="m" x="32" y="31" font-size="15">ATIVIDADE / ACTIVITY</text>
<text class="m" x="{W - 32}" y="31" font-size="15" text-anchor="end">ATUALIZADO / UPDATED {hoje}</text>
<rect x="0" y="48" width="{W}" height="2" fill="{PAPEL}"/>
{''.join(meses)}{''.join(cel)}{''.join(legenda)}
{direita}
<rect x="32" y="{y_linha}" width="{W - 64}" height="1" fill="{PAPEL}" fill-opacity=".5"/>
{blocos}
{linguas}
</svg>
"""


def main():
    saida = Path(sys.argv[1])
    if "--dados" in sys.argv:
        u = json.loads(Path(sys.argv[sys.argv.index("--dados") + 1]).read_text(encoding="utf-8"))
    else:
        u = buscar(os.environ["USUARIO"], os.environ["GITHUB_TOKEN"])
    fuso = dt.timezone(dt.timedelta(hours=-3))  # horário de Brasília
    hoje = dt.datetime.now(fuso).date().isoformat()
    saida.write_text(desenhar(u, hoje), encoding="utf-8")
    print(saida)


if __name__ == "__main__":
    main()
