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

Titoli di Piazza Affari (blocco <!-- TITOLI -->): i principali titoli del FTSE MIB con le stesse regole; un titolo esce
solo se la sua ultima chiusura è della stessa seduta del FTSE MIB e se nei 12 mesi non ha variazioni giornaliere
implausibili (oltre il 40%).

Uso:
  python3 impagina-tecnica.py            prova: calcola e stampa, non scrive
  python3 impagina-tecnica.py --applica  riscrive i blocchi <!-- QUADRO --> e <!-- TITOLI --> di analisi-tecnica.html
  python3 impagina-tecnica.py --settimana
        segnali tecnici della settimana per mercati e titoli (incroci, nuovi massimi/minimi, media a 200 attraversata,
        RSI estremo, variazione settimanale), in ordine di importanza: serve a scegliere «Il grafico della settimana»
  python3 impagina-tecnica.py --grafico SIMBOLO --al AAAA-MM-GG
        numeri del grafico (chiusura, medie, RSI, massimi, incrocio) fino a quella seduta, per scrivere l'articolo;
        nell'articolo si mette il blocco <!-- GRAFICO | SIMBOLO | AAAA-MM-GG --> e il grafico lo disegna impagina-articolo.py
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
# principali titoli di Piazza Affari: simbolo Yahoo, nome, settore
TITOLI = [
    ("UCG.MI", "UniCredit", "Banche"), ("ISP.MI", "Intesa Sanpaolo", "Banche"), ("BMPS.MI", "Monte dei Paschi", "Banche"),
    ("BAMI.MI", "Banco Bpm", "Banche"), ("G.MI", "Generali", "Assicurazioni"), ("PST.MI", "Poste Italiane", "Servizi finanziari"),
    ("ENEL.MI", "Enel", "Energia elettrica"), ("ENI.MI", "Eni", "Petrolio e gas"), ("TEN.MI", "Tenaris", "Tubi per l'energia"),
    ("RACE.MI", "Ferrari", "Auto"), ("STLAM.MI", "Stellantis", "Auto"), ("MONC.MI", "Moncler", "Lusso"),
    ("LDO.MI", "Leonardo", "Difesa e aerospazio"), ("PRY.MI", "Prysmian", "Cavi"), ("STMMI.MI", "STMicroelectronics", "Semiconduttori"),
]
CORTI = {"STMicroelectronics": "STMicro"}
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


def il_data(d):
    """«il 3 dic 2026», «l'8 dic 2026», «il 1° dic 2026»."""
    return ("l'" if d.day in (8, 11) else "il ") + (data_breve(d).replace("1 ", "1° ", 1) if d.day == 1 else data_breve(d))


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


def riga_titolo(sim, nome, settore):
    """Un titolo ha la stessa forma di un mercato: decimali secondo il prezzo, unità euro."""
    return (sim, nome, settore, None, "euro", 252)


def cerca(sim):
    for r in MERCATI:
        if r[0] == sim:
            return r
    for r in TITOLI:
        if r[0] == sim:
            return riga_titolo(*r)
    raise SystemExit("simbolo %s non presente fra MERCATI e TITOLI" % sim)


def tendenza(p, a, b):
    """Regola fissa dichiarata nella pagina."""
    if p > b and a > b:
        return ("su", "Rialzista", "prezzo sopra la media a 200 sedute e media a 50 sopra quella a 200")
    if p < b and a < b:
        return ("giu", "Ribassista", "prezzo sotto la media a 200 sedute e media a 50 sotto quella a 200")
    return ("mista", "Incerta", "prezzo e medie danno segnali opposti")


def analizza(sim, nome, gruppo, dec, unita, anno, uff, fino_a=None, entro=None):
    """fino_a: l'ultima seduta deve essere quel giorno; entro: ultima seduta non oltre quel giorno (newsletter)."""
    serie = scarica(sim)
    if entro:
        serie = [x for x in serie if x[0] <= entro]
    if fino_a:
        serie = [x for x in serie if x[0] <= fino_a]
        if not serie or serie[-1][0] != fino_a:
            raise ValueError("nessuna seduta chiusa il %s" % fino_a)
    if dec is None:                       # titoli: 3 decimali sotto i 10 euro, 2 sopra
        dec = 3 if serie[-1][1] < 10 else 2
    date = [d for d, _ in serie]
    v = [c for _, c in serie]
    assert len(v) > 400, "%s: serie troppo corta (%d sedute)" % (nome, len(v))
    ultimo = date[-1]
    eta = (datetime.date.today() - ultimo).days
    if entro:
        eta = (entro - ultimo).days
    if eta > 7 and not fino_a:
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
    salto = max(abs(v[i] / v[i - 1] - 1) for i in range(len(v) - anno, len(v)))
    if salto > 0.40:
        raise ValueError("variazione giornaliera del %.0f%% nei 12 mesi: dato sospetto" % (salto * 100))
    # variazioni
    def var(k):
        return (p / v[-1 - k] - 1) * 100 if len(v) > k else None
    inizio_anno = [c for d, c in serie if d.year < ultimo.year]
    da_inizio = (p / inizio_anno[-1] - 1) * 100 if inizio_anno else None
    tend = tendenza(p, a, b)
    # segnali delle sedute dell'ultima settimana (date successive a 7 giorni prima dell'ultima)
    sett = [i for i in range(len(v)) if date[i] > ultimo - datetime.timedelta(days=7)]
    eventi = []
    if incrocio and incrocio[2] >= sett[0]:
        eventi.append((5, "Golden Cross (incrocio d'oro)" if incrocio[0] == "oro" else "Death Cross (incrocio della morte)"))
    ultimi = {}
    for i in sett:
        fin = v[i - anno + 1:i + 1]
        if v[i] >= max(fin):
            ultimi["max"] = (4, "nuovo massimo a 52 settimane %s" % il_data(date[i]))
        elif v[i] <= min(fin):
            ultimi["max"] = (4, "nuovo minimo a 52 settimane %s" % il_data(date[i]))
        if v[i - 1] <= m200[i - 1] and v[i] > m200[i]:
            ultimi["m200"] = (3, "torna sopra la media a 200 sedute %s" % il_data(date[i]))
        elif v[i - 1] >= m200[i - 1] and v[i] < m200[i]:
            ultimi["m200"] = (3, "scende sotto la media a 200 sedute %s" % il_data(date[i]))
    eventi += list(ultimi.values())
    if r >= 70 or r <= 30:
        eventi.append((2, "RSI a %s (%s)" % (it(r, 0), "ipercomprato" if r >= 70 else "ipervenduto")))
    var_sett = (p / v[sett[0] - 1] - 1) * 100
    k = sett[0] - 1
    tend_prima = tendenza(v[k], m50[k], m200[k])        # tendenza alla vigilia della settimana
    zona = ("ipercomprato", "Ipercomprato") if r >= 70 else (("ipervenduto", "Ipervenduto") if r <= 30 else ("neutra", "Neutra"))
    return {
        "sim": sim, "nome": nome, "gruppo": gruppo, "dec": dec, "unita": unita, "anno": anno,
        "date": date, "v": v, "m50": m50, "m200": m200,
        "ultimo": ultimo, "p": p, "a": a, "b": b, "r": r, "massimo": massimo, "minimo": minimo,
        "d_mass": d_mass, "d_min": d_min, "incrocio": incrocio, "var1m": var(21), "da_inizio": da_inizio,
        "tend": tend, "zona": zona, "controllo": controllo,
        "eventi": eventi, "var_sett": var_sett, "inizio_sett": date[sett[0]], "tend_prima": tend_prima,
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
        txt_inc = "%s %s" % (nome_inc, il_data(g))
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


def spark(m):
    """Grafico piccolo per la tabella dei titoli: un punto a settimana negli ultimi 12 mesi, prezzo e media a 200."""
    n, w, h = m["anno"], 120, 34
    idx = list(range(len(m["v"]) - 1, len(m["v"]) - n - 1, -5))[::-1]
    pv = [m["v"][i] for i in idx]
    pb = [m["m200"][i] for i in idx]
    tutti = pv + [x for x in pb if x is not None]
    lo, hi = min(tutti), max(tutti)
    X = lambda k: 1 + (w - 2) * k / (len(idx) - 1)
    Y = lambda y: 2 + (h - 4) * (1 - (y - lo) / (hi - lo))
    linea = lambda serie: " ".join("%.1f,%.1f" % (X(k), Y(y)) for k, y in enumerate(serie) if y is not None)
    return ('<svg viewBox="0 0 %d %d" class="spk-t" role="img" aria-label="%s negli ultimi 12 mesi: minimo %s, massimo %s euro">'
            '<polyline class="l-b" points="%s"/><polyline class="l-p" points="%s"/></svg>'
            % (w, h, html.escape(m["nome"]), it(m["minimo"], m["dec"]), it(m["massimo"], m["dec"]), linea(pb), linea(pv)))


def titoli(ts):
    ts = sorted(ts, key=lambda m: m["nome"].lower())
    conta = {}
    for m in ts:
        conta[m["tend"][1]] = conta.get(m["tend"][1], 0) + 1
    sintesi = ", ".join("%d %s" % (conta[k], k.lower()) for k in ("Rialzista", "Incerta", "Ribassista") if k in conta)
    righe = ""
    for m in ts:
        dist200 = (m["p"] / m["b"] - 1) * 100
        dal_max = (m["p"] / m["massimo"] - 1) * 100
        nome = html.escape(m["nome"])
        if m["nome"] in CORTI:            # nome lungo: sul telefono si legge la forma breve
            nome = '<span class="n-l">%s</span><span class="n-c">%s</span>' % (nome, html.escape(CORTI[m["nome"]]))
        righe += ('<tr><th scope="row">%s<small>%s</small></th><td class="c-ch">%s</td><td>%s</td><td class="%s">%s%%</td>'
                  '<td>%s <small>%s</small></td><td class="%s">%s%%</td><td class="c-sp">%s</td></tr>'
                  % (nome, html.escape(m["gruppo"]), it(m["p"], m["dec"]), pill("t-" + m["tend"][0], m["tend"][1]),
                     "pos" if dist200 >= 0 else "neg", it(dist200, 1, True), it(m["r"], 0), m["zona"][1].lower(),
                     "pos" if dal_max >= 0 else "neg", it(dal_max, 1, True), spark(m)))
    return ('<!-- TITOLI -->\n<p class="agg">Chiusure della seduta del <b>%s</b> · %d titoli: %s</p>\n'
            '<div class="tw"><table class="qt qt-t"><thead><tr><th scope="col">Titolo</th><th scope="col" class="c-ch">Chiusura (euro)</th>'
            '<th scope="col">Tendenza</th><th scope="col">Dalla media a 200</th><th scope="col">RSI 14</th><th scope="col">Dal massimo a 52 sett.</th>'
            '<th scope="col" class="c-sp">12 mesi <span class="k-sp">prezzo e media 200</span></th></tr></thead><tbody>%s</tbody></table></div>\n'
            '<p class="fonte">Dati: Yahoo Finance, chiusure giornaliere. Un titolo compare solo se la sua ultima chiusura è della stessa seduta '
            'del FTSE MIB. I prezzi non sono corretti per i dividendi: nel giorno in cui un titolo stacca la cedola il prezzo scende '
            'di quell\'importo.</p>\n<!-- /TITOLI -->'
            % (data_lunga(ts[0]["ultimo"]), len(ts), sintesi, righe))


def figura(m):
    """Grafico per un articolo (blocco <!-- GRAFICO | simbolo | data --> di impagina-articolo.py)."""
    return ('<figure class="gt"><header><div><h4>%s: gli ultimi 12 mesi</h4><p>%s · chiusure giornaliere</p></div>%s</header>'
            '<div class="lg"><span class="k-p">Prezzo</span><span class="k-a">Media 50 sedute</span><span class="k-b">Media 200 sedute</span></div>'
            '<div class="cw">%s<div class="tt" hidden></div></div>'
            '<figcaption>Fonte: Yahoo Finance, chiusure fino %s. Medie mobili semplici a 50 e 200 sedute; il pallino segna '
            'l\'ultimo incrocio delle medie, se cade nei 12 mesi. Le regole con cui leggiamo i segnali sono nella pagina '
            '<a href="analisi-tecnica.html#regole">Analisi Tecnica</a>.</figcaption></figure>'
            % (html.escape(m["nome"]), html.escape(m["unita"]), pill("t-" + m["tend"][0], m["tend"][1]), grafico(m), ("all'" if m["ultimo"].day in (1, 8, 11) else "al ") + data_lunga(m["ultimo"])))


def settimana():
    """Elenco degli articoli «Il grafico della settimana» (titolo che inizia così), dal più recente."""
    arts = []
    for f in BASE.glob("articolo-*.html"):
        t = f.read_text(encoding="utf-8")
        h1 = re.search(r"<h1[^>]*>\s*Il grafico della settimana\s*[:—-]\s*(.*?)</h1>", t, re.S)
        if not h1:
            continue
        quando = re.search(r'<meta property="article:published_time" content="([^"]+)"', t)
        img = re.search(r'<meta property="og:image" content="([^"]+)"', t)
        arts.append((quando.group(1) if quando else "", f.name, re.sub(r"<[^>]+>", "", h1.group(1)).strip(),
                     img.group(1).replace("https://www.almafinanza.com/", "") if img else ""))
    arts.sort(reverse=True)
    if not arts:
        corpo = '<p class="vuoto">Il primo articolo della serie esce con la chiusura di venerdì.</p>'
    else:
        corpo = '<div class="gs">%s</div>' % "".join(
            '<a href="%s">%s<div><small>%s</small><b>%s</b></div></a>'
            % (f, ('<img src="%s" alt="" loading="lazy">' % html.escape(im)) if im else "",
               data_lunga(datetime.date.fromisoformat(q[:10])) if q else "", html.escape(h, quote=False))
            for q, f, h, im in arts[:6])
    return "<!-- SETTIMANA -->\n%s\n<!-- /SETTIMANA -->" % corpo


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


def numeri(m):
    """I numeri di un grafico, per scrivere il testo dell'articolo (mai a mano)."""
    inc = m["incrocio"]
    return {
        "simbolo": m["sim"], "nome": m["nome"], "seduta": m["ultimo"].isoformat(), "chiusura": round(m["p"], m["dec"]),
        "media50": round(m["a"], m["dec"]), "media200": round(m["b"], m["dec"]),
        "dalla_media50_pct": round((m["p"] / m["a"] - 1) * 100, 2), "dalla_media200_pct": round((m["p"] / m["b"] - 1) * 100, 2),
        "rsi14": round(m["r"], 1), "zona_rsi": m["zona"][1], "tendenza": m["tend"][1], "regola": m["tend"][2],
        "massimo_52sett": round(m["massimo"], m["dec"]), "data_massimo": m["d_mass"].isoformat(),
        "minimo_52sett": round(m["minimo"], m["dec"]), "data_minimo": m["d_min"].isoformat(),
        "dal_massimo_pct": round((m["p"] / m["massimo"] - 1) * 100, 2), "dal_minimo_pct": round((m["p"] / m["minimo"] - 1) * 100, 2),
        "ultimo_incrocio": None if not inc else {"tipo": "Golden Cross" if inc[0] == "oro" else "Death Cross", "data": inc[1].isoformat()},
        "var_settimana_pct": round(m["var_sett"], 2), "settimana_dal": m["inizio_sett"].isoformat(),
        "var_1_mese_pct": None if m["var1m"] is None else round(m["var1m"], 2),
        "var_da_inizio_anno_pct": None if m["da_inizio"] is None else round(m["da_inizio"], 2),
        "segnali_settimana": [e[1] for e in sorted(m["eventi"], reverse=True)],
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--applica", action="store_true", help="scrive quadro e titoli in analisi-tecnica.html")
    ap.add_argument("--settimana", action="store_true", help="segnali della settimana, per scegliere il grafico della settimana")
    ap.add_argument("--grafico", metavar="SIMBOLO", help="numeri del grafico di un mercato o di un titolo")
    ap.add_argument("--al", metavar="AAAA-MM-GG", help="con --grafico: ultima seduta del grafico")
    a = ap.parse_args()
    uff = ufficiali()
    if a.grafico:
        al = datetime.date.fromisoformat(a.al) if a.al else None
        m = analizza(*cerca(a.grafico), uff, fino_a=al)
        print(json.dumps(numeri(m), ensure_ascii=False, indent=1))
        print("\nnell'articolo: <!-- GRAFICO | %s | %s -->" % (m["sim"], m["ultimo"].isoformat()))
        return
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
    ftse = [m for m in ms if m["sim"] == "FTSEMIB.MI"]
    assert ftse, "FTSE MIB escluso: senza la sua seduta i titoli non si controllano"
    ts = []
    for riga in TITOLI:
        try:
            m = analizza(*riga_titolo(*riga), uff)
            if m["ultimo"] != ftse[0]["ultimo"]:
                raise ValueError("ultima chiusura del %s, il FTSE MIB è al %s" % (m["ultimo"], ftse[0]["ultimo"]))
        except Exception as err:
            print("  ✗ %-18s escluso: %s" % (riga[1], str(err)[:90]))
            continue
        ts.append(m)
        print("  ✓ %-18s %s  chiusura %s  m200 %s  RSI %s  %s" % (
            m["nome"], m["ultimo"], it(m["p"], m["dec"]), it(m["b"], m["dec"]), it(m["r"], 1), m["tend"][1]))
    assert len(ts) >= 10, "troppi titoli esclusi: la tabella dei titoli non si aggiorna"
    if a.settimana:
        tutti = sorted(ms + ts, key=lambda m: (sum(e[0] for e in m["eventi"]) + abs(m["var_sett"]) / 2), reverse=True)
        print("\nSEGNALI DELLA SETTIMANA (dal %s), in ordine di importanza:" % data_breve(ms[0]["inizio_sett"]))
        for m in tutti:
            print("  %-18s %s%%  %s" % (m["nome"], it(m["var_sett"], 2, True),
                                       "; ".join(e[1] for e in sorted(m["eventi"], reverse=True)) or "nessun segnale"))
        print("\nper i numeri di uno: python3 impagina-tecnica.py --grafico SIMBOLO --al AAAA-MM-GG")
        return
    blocco = quadro(ms)
    blocco_t = titoli(ts)
    if not a.applica:
        print("prova: nulla scritto (usa --applica)")
        return
    t = PAGINA.read_text(encoding="utf-8")
    for seg in ("QUADRO", "TITOLI", "SETTIMANA"):
        assert t.count("<!-- %s -->" % seg) == 1 and t.count("<!-- /%s -->" % seg) == 1, "segnaposto %s mancante" % seg
    t = re.sub(r"<!-- QUADRO -->[\s\S]*?<!-- /QUADRO -->", lambda _: blocco, t)
    t = re.sub(r"<!-- TITOLI -->[\s\S]*?<!-- /TITOLI -->", lambda _: blocco_t, t)
    t = re.sub(r"<!-- SETTIMANA -->[\s\S]*?<!-- /SETTIMANA -->", lambda _: settimana(), t)
    ultimo = max(m["ultimo"] for m in ms)
    t = re.sub(r'(<meta property="article:modified_time" content=")[^"]*', r"\g<1>" + ultimo.isoformat(), t)
    PAGINA.write_text(t, encoding="utf-8")
    print("scritto %s (%d mercati, %d titoli, chiusure al %s)" % (PAGINA.name, len(ms), len(ts), ultimo))


if __name__ == "__main__":
    sys.exit(main())
