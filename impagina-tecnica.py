#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Alma Finanza — aggiorna il «Quadro tecnico» della pagina analisi-tecnica.html.

Per ogni mercato scarica da Yahoo Finance cinque anni di chiusure giornaliere e calcola, con regole fisse e dichiarate
nella pagina: media mobile a 50 e a 200 sedute, RSI a 14 sedute (metodo di Wilder), massimo e minimo delle ultime 52
settimane, ultimo incrocio fra le due medie. Disegna il grafico degli ultimi 12 mesi con le due medie.

Controlli (mai numeri non verificati):
  - si usano solo sedute CHIUSE: la barra della seduta in corso viene scartata;
  - un mercato con l'ultima chiusura più vecchia di 7 giorni non esce;
  - FTSE MIB, S&P 500 e gli altri indici presenti nei blocchi <!-- INDICI --> degli articoli vengono confrontati con la
    chiusura ufficiale della stessa data: se la differenza supera lo 0,15% il mercato non esce.

Uso:
  python3 impagina-tecnica.py            prova: calcola e stampa, non scrive
  python3 impagina-tecnica.py --applica  riscrive il blocco <!-- QUADRO --> … <!-- /QUADRO --> di analisi-tecnica.html
"""
import argparse, datetime, html, json, math, pathlib, re, sys, time, urllib.request

BASE = pathlib.Path(__file__).resolve().parent
PAGINA = BASE / "analisi-tecnica.html"

# simbolo Yahoo, nome, gruppo, decimali, unità, sedute in un anno (Bitcoin scambia tutti i giorni)
MERCATI = [
    ("FTSEMIB.MI", "FTSE MIB", "Europa", 0, "punti", 252),
    ("^GDAXI", "DAX", "Europa", 0, "punti", 252),
    ("^STOXX50E", "Euro Stoxx 50", "Europa", 0, "punti", 252),
    ("^GSPC", "S&P 500", "Stati Uniti", 0, "punti", 252),
    ("^NDX", "Nasdaq 100", "Stati Uniti", 0, "punti", 252),
    ("GC=F", "Oro", "Materie prime e valute", 0, "dollari l'oncia (future)", 252),
    ("BZ=F", "Petrolio Brent", "Materie prime e valute", 2, "dollari al barile (future)", 252),
    ("EURUSD=X", "Euro/dollaro", "Materie prime e valute", 4, "dollari per un euro", 260),
    ("BTC-USD", "Bitcoin", "Criptovalute", 0, "dollari", 365),
]
MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]
MESI_LUNGHI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre",
               "ottobre", "novembre", "dicembre"]
INDICI = re.compile(r'<!--\s*INDICI\s*\|\s*(\d{4}-\d{2}-\d{2})\s*\|(.*?)-->', re.S)


# ---------------------------------------------------------------- formati
def it(v, dec=2, segno=False):
    s = ("%." + str(dec) + "f") % abs(v)
    i, _, d = s.partition(".")
    i = ".".join([i[max(0, k - 3):k] for k in range(len(i), 0, -3)][::-1])
    r = i + ("," + d if dec else "")
    if v < 0 and round(abs(v), dec) != 0:
        return "−" + r
    return ("+" + r) if segno else r


def data_breve(d):
    return "%d %s %d" % (d.day, MESI[d.month - 1], d.year)


def data_lunga(d):
    return "%d %s %d" % (d.day, MESI_LUNGHI[d.month - 1], d.year)


# ---------------------------------------------------------------- dati
def scarica(sim):
    url = "https://query1.finance.yahoo.com/v8/finance/chart/%s?range=5y&interval=1d" % urllib.request.quote(sim)
    for tentativo in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            r = json.loads(urllib.request.urlopen(req, timeout=30).read())["chart"]["result"][0]
            break
        except Exception as err:
            if tentativo == 2:
                raise
            time.sleep(3)
    off = r["meta"].get("gmtoffset", 0)
    serie = []
    for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]):
        if c is None:
            continue
        d = datetime.datetime.fromtimestamp(t + off, datetime.timezone.utc).date()
        if serie and serie[-1][0] == d:      # doppione della stessa giornata: tiene l'ultimo
            serie[-1] = (d, c)
        else:
            serie.append((d, c))
    # seduta in corso: Yahoo mette una barra provvisoria che va scartata
    per = r["meta"].get("currentTradingPeriod", {}).get("regular", {})
    adesso = time.time()
    if per and adesso < per.get("end", 0):
        oggi = datetime.datetime.fromtimestamp(per["start"] + off, datetime.timezone.utc).date()
        if serie and serie[-1][0] >= oggi:
            serie.pop()
    return serie


def ufficiali():
    """Ultima chiusura ufficiale di ogni indice dai blocchi INDICI degli articoli: {simbolo: {data: chiusura}}."""
    u = {}
    for f in BASE.glob("articolo-*.html"):
        t = f.read_text(encoding="utf-8")
        if "INDICI |" not in t:
            continue
        for m in INDICI.finditer(t):
            for riga in m.group(2).split(";"):
                c = [x.strip() for x in riga.split("|")]
                if len(c) == 4:
                    try:
                        u.setdefault(c[0], {})[m.group(1)] = float(c[2])
                    except ValueError:
                        pass
    return u


def media(v, n):
    out, s = [None] * len(v), 0.0
    for i, x in enumerate(v):
        s += x
        if i >= n:
            s -= v[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def rsi(v, n=14):
    out = [None] * len(v)
    if len(v) <= n:
        return out
    g = [max(v[i] - v[i - 1], 0) for i in range(1, len(v))]
    p = [max(v[i - 1] - v[i], 0) for i in range(1, len(v))]
    ag, ap = sum(g[:n]) / n, sum(p[:n]) / n
    for i in range(n, len(v)):
        if i > n:
            ag = (ag * (n - 1) + g[i - 1]) / n
            ap = (ap * (n - 1) + p[i - 1]) / n
        out[i] = 100.0 if ap == 0 else 100 - 100 / (1 + ag / ap)
    return out


def analizza(sim, nome, gruppo, dec, unita, anno, uff):
    serie = scarica(sim)
    date = [d for d, _ in serie]
    v = [c for _, c in serie]
    assert len(v) > 400, "%s: serie troppo corta (%d sedute)" % (nome, len(v))
    ultimo = date[-1]
    eta = (datetime.date.today() - ultimo).days
    if eta > 7:
        raise ValueError("ultima chiusura del %s, più vecchia di 7 giorni" % ultimo)
    # confronto con la chiusura ufficiale (blocchi INDICI degli articoli)
    controllo = ""
    if sim in uff:
        comuni = [d for d in uff[sim] if d in {x.isoformat() for x in date}]
        if comuni:
            d0 = max(comuni)
            ufficiale = uff[sim][d0]
            nostro = v[[x.isoformat() for x in date].index(d0)]
            if abs(nostro / ufficiale - 1) > 0.0015:
                raise ValueError("Yahoo %s il %s, chiusura ufficiale %s: non tornano" % (nostro, d0, ufficiale))
            controllo = d0
    m50, m200, r14 = media(v, 50), media(v, 200), rsi(v)
    p, a, b, r = v[-1], m50[-1], m200[-1], r14[-1]
    finestra = v[-anno:]
    massimo, minimo = max(finestra), min(finestra)
    d_mass = date[len(v) - anno + finestra.index(massimo)]
    d_min = date[len(v) - anno + finestra.index(minimo)]
    # ultimo incrocio delle medie
    incrocio = None
    for i in range(len(v) - 1, 200, -1):
        if m50[i - 1] is None or m200[i - 1] is None:
            break
        prima, dopo = m50[i - 1] - m200[i - 1], m50[i] - m200[i]
        if prima <= 0 < dopo:
            incrocio = ("oro", date[i], i)
            break
        if prima >= 0 > dopo:
            incrocio = ("morte", date[i], i)
            break
    # variazioni
    def var(k):
        return (p / v[-1 - k] - 1) * 100 if len(v) > k else None
    inizio_anno = [c for d, c in serie if d.year < ultimo.year]
    da_inizio = (p / inizio_anno[-1] - 1) * 100 if inizio_anno else None
    # tendenza: regola fissa
    if p > b and a > b:
        tend = ("su", "Rialzista", "prezzo sopra la media a 200 sedute e media a 50 sopra quella a 200")
    elif p < b and a < b:
        tend = ("giu", "Ribassista", "prezzo sotto la media a 200 sedute e media a 50 sotto quella a 200")
    else:
        tend = ("mista", "Incerta", "prezzo e medie danno segnali opposti")
    zona = ("ipercomprato", "Ipercomprato") if r >= 70 else (("ipervenduto", "Ipervenduto") if r <= 30 else ("neutra", "Neutra"))
    return {
        "sim": sim, "nome": nome, "gruppo": gruppo, "dec": dec, "unita": unita, "anno": anno,
        "date": date, "v": v, "m50": m50, "m200": m200,
        "ultimo": ultimo, "p": p, "a": a, "b": b, "r": r, "massimo": massimo, "minimo": minimo,
        "d_mass": d_mass, "d_min": d_min, "incrocio": incrocio, "var1m": var(21), "da_inizio": da_inizio,
        "tend": tend, "zona": zona, "controllo": controllo,
    }


# ---------------------------------------------------------------- grafico
W, H, PL, PR, PT, PB = 640, 230, 6, 58, 12, 24


def grafico(m):
    n = m["anno"]
    d, v, a, b = m["date"][-n:], m["v"][-n:], m["m50"][-n:], m["m200"][-n:]
    tutti = [x for x in v + a + b if x is not None]
    lo, hi = min(tutti), max(tutti)
    pad = (hi - lo) * 0.06
    lo, hi = lo - pad, hi + pad
    X = lambda i: PL + (W - PL - PR) * i / (n - 1)
    Y = lambda y: PT + (H - PT - PB) * (1 - (y - lo) / (hi - lo))
    linea = lambda s: " ".join("%.1f,%.1f" % (X(i), Y(y)) for i, y in enumerate(s) if y is not None)
    # griglia: 4 valori "tondi"
    passo = 10 ** math.floor(math.log10((hi - lo) / 4))
    for k in (1, 2, 2.5, 5, 10):
        if (hi - lo) / (passo * k) <= 5:
            passo *= k
            break
    g, y0 = [], math.ceil(lo / passo) * passo
    while y0 < hi:
        g.append(y0)
        y0 += passo
    dg = 0 if passo >= 1 else (len(("%f" % passo).rstrip("0").split(".")[1]))
    griglia = "".join('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" class="gl"/><text x="%d" y="%.1f" class="ax">%s</text>'
                      % (PL, W - PR, Y(t), Y(t), W - PR + 6, Y(t) + 4, it(t, max(dg, 0))) for t in g)
    # mesi: un'etichetta ogni 3 mesi, sulla prima seduta del mese
    mesi, visti = "", set()
    for i, x in enumerate(d):
        if i > 3 and x.month % 3 == 1 and (x.year, x.month) not in visti and i < n - 8:
            visti.add((x.year, x.month))
            etich = MESI[x.month - 1] + (" %d" % x.year if x.month == 1 else "")
            mesi += '<line x1="%.1f" x2="%.1f" y1="%d" y2="%d" class="tk"/><text x="%.1f" y="%d" class="ax mid">%s</text>' % (
                X(i), X(i), H - PB, H - PB + 4, X(i), H - 6, etich)
    # incrocio delle medie, se cade nei 12 mesi
    segno = ""
    inc = m["incrocio"]
    if inc and inc[2] >= len(m["v"]) - n:
        i = inc[2] - (len(m["v"]) - n)
        segno = '<circle cx="%.1f" cy="%.1f" r="5" class="x-%s"/>' % (X(i), Y(a[i]), inc[0])
    dati = {"d": [x.isoformat() for x in d], "v": [round(x, m["dec"] + 1) for x in v],
            "a": [None if x is None else round(x, m["dec"] + 1) for x in a],
            "b": [None if x is None else round(x, m["dec"] + 1) for x in b], "dec": m["dec"],
            "geo": [W, H, PL, PR, PT, PB]}
    return ('<svg viewBox="0 0 %d %d" class="ch" role="img" aria-label="%s, ultimi 12 mesi: prezzo e medie mobili a 50 e 200 sedute" '
            "data-serie='%s'>%s%s<line x1=\"%d\" x2=\"%d\" y1=\"%d\" y2=\"%d\" class=\"base\"/>"
            '<polyline class="l-b" points="%s"/><polyline class="l-a" points="%s"/><polyline class="l-p" points="%s"/>%s'
            '<line class="cur" x1="0" x2="0" y1="%d" y2="%d"/></svg>'
            % (W, H, html.escape(m["nome"]), json.dumps(dati, separators=(",", ":")).replace("&", "&amp;").replace("'", "&#39;"),
               griglia, mesi, PL, W - PR, H - PB, H - PB, linea(b), linea(a), linea(v), segno, PT, H - PB))


# ---------------------------------------------------------------- html
def pill(classe, testo):
    return '<span class="pl %s">%s</span>' % (classe, testo)


def scheda(m):
    dec = m["dec"]
    dist200 = (m["p"] / m["b"] - 1) * 100
    dist50 = (m["p"] / m["a"] - 1) * 100
    dal_max = (m["p"] / m["massimo"] - 1) * 100
    dal_min = (m["p"] / m["minimo"] - 1) * 100
    inc = m["incrocio"]
    if inc:
        nome_inc = "Golden Cross (incrocio d'oro)" if inc[0] == "oro" else "Death Cross (incrocio della morte)"
        g = inc[1]
        art = "l'" if g.day in (8, 11) else "il "
        txt_inc = "%s %s%s" % (nome_inc, art, data_breve(g).replace("1 ", "1° ", 1) if g.day == 1 else data_breve(g))
    else:
        txt_inc = "nessun incrocio negli ultimi cinque anni"
    righe = [
        ("Ultima chiusura", "%s <small>%s</small>" % (it(m["p"], dec), data_breve(m["ultimo"]))),
        ("Media a 50 sedute", "%s <small class=\"%s\">%s%%</small>" % (it(m["a"], dec), "pos" if dist50 >= 0 else "neg", it(dist50, 1, True))),
        ("Media a 200 sedute", "%s <small class=\"%s\">%s%%</small>" % (it(m["b"], dec), "pos" if dist200 >= 0 else "neg", it(dist200, 1, True))),
        ("RSI a 14 sedute", "%s <small>%s</small>" % (it(m["r"], 0), m["zona"][1].lower())),
        ("Massimo a 52 settimane", "%s <small>%s · %s%%</small>" % (it(m["massimo"], dec), data_breve(m["d_mass"]), it(dal_max, 1, True))),
        ("Minimo a 52 settimane", "%s <small>%s · %s%%</small>" % (it(m["minimo"], dec), data_breve(m["d_min"]), it(dal_min, 1, True))),
        ("Ultimo incrocio delle medie", "<small class=\"lng\">%s</small>" % txt_inc),
    ]
    return ('<article class="sc" id="%s"><header><div><h3>%s</h3><p>%s</p></div>%s</header>'
            '<div class="lg"><span class="k-p">Prezzo</span><span class="k-a">Media 50 sedute</span><span class="k-b">Media 200 sedute</span></div>'
            '<div class="cw">%s<div class="tt" hidden></div></div><dl>%s</dl></article>'
            % (re.sub(r"[^a-z0-9]+", "-", m["nome"].lower()).strip("-"), html.escape(m["nome"]), html.escape(m["unita"]),
               pill("t-" + m["tend"][0], m["tend"][1]), grafico(m),
               "".join("<div><dt>%s</dt><dd>%s</dd></div>" % r for r in righe)))


def tabella(ms):
    righe = ""
    for m in ms:
        dist200 = (m["p"] / m["b"] - 1) * 100
        dal_max = (m["p"] / m["massimo"] - 1) * 100
        ancora = re.sub(r"[^a-z0-9]+", "-", m["nome"].lower()).strip("-")
        righe += ('<tr><th scope="row"><a href="#%s">%s</a></th><td>%s</td><td class="%s">%s%%</td><td>%s <small>%s</small></td>'
                  '<td class="%s">%s%%</td></tr>'
                  % (ancora, html.escape(m["nome"]), pill("t-" + m["tend"][0], m["tend"][1]), "pos" if dist200 >= 0 else "neg",
                     it(dist200, 1, True), it(m["r"], 0), m["zona"][1].lower(), "pos" if dal_max >= 0 else "neg", it(dal_max, 1, True)))
    return ('<div class="tw"><table class="qt"><thead><tr><th scope="col">Mercato</th><th scope="col">Tendenza</th>'
            '<th scope="col">Dalla media a 200</th><th scope="col">RSI 14</th><th scope="col">Dal massimo a 52 sett.</th></tr></thead>'
            '<tbody>%s</tbody></table></div>' % righe)


def quadro(ms):
    ultimo = max(m["ultimo"] for m in ms)
    gruppi = ['<div class="sg">%s</div>' % "".join(scheda(m) for m in ms)]
    controllati = sorted({m["nome"] for m in ms if m["controllo"]})
    nota = ("Dati: Yahoo Finance, chiusure giornaliere delle sedute concluse, ultima al %s. %s"
            "Oro e Brent sono i contratti future più vicini alla scadenza: al cambio di contratto il prezzo può fare piccoli salti."
            % (data_lunga(ultimo),
               ("Per %s il dato è confrontato con la chiusura ufficiale riportata nei nostri articoli. " % ", ".join(controllati)) if controllati else ""))
    return ('<!-- QUADRO -->\n<p class="agg">Aggiornato con le chiusure al <b>%s</b></p>\n%s\n%s\n<p class="fonte">%s</p>\n<!-- /QUADRO -->'
            % (data_lunga(ultimo), tabella(ms), "\n".join(gruppi), nota))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--applica", action="store_true", help="scrive il quadro in analisi-tecnica.html")
    a = ap.parse_args()
    uff = ufficiali()
    ms = []
    for riga in MERCATI:
        try:
            m = analizza(*riga, uff)
        except Exception as err:
            print("  ✗ %-15s escluso: %s" % (riga[1], str(err)[:90]))
            continue
        ms.append(m)
        print("  ✓ %-15s %s  chiusura %s  m50 %s  m200 %s  RSI %s  %s%s" % (
            m["nome"], m["ultimo"], it(m["p"], m["dec"]), it(m["a"], m["dec"]), it(m["b"], m["dec"]), it(m["r"], 1),
            m["tend"][1], ("  (confrontato con la chiusura ufficiale del %s)" % m["controllo"]) if m["controllo"] else ""))
    assert len(ms) >= 5, "troppi mercati esclusi: il quadro non si aggiorna"
    blocco = quadro(ms)
    if not a.applica:
        print("prova: nulla scritto (usa --applica)")
        return
    t = PAGINA.read_text(encoding="utf-8")
    assert t.count("<!-- QUADRO -->") == 1 and t.count("<!-- /QUADRO -->") == 1, "segnaposto QUADRO mancante"
    t = re.sub(r"<!-- QUADRO -->[\s\S]*?<!-- /QUADRO -->", lambda _: blocco, t)
    ultimo = max(m["ultimo"] for m in ms)
    t = re.sub(r'(<meta property="article:modified_time" content=")[^"]*', r"\g<1>" + ultimo.isoformat(), t)
    PAGINA.write_text(t, encoding="utf-8")
    print("scritto %s (%d mercati, chiusure al %s)" % (PAGINA.name, len(ms), ultimo))


if __name__ == "__main__":
    sys.exit(main())
