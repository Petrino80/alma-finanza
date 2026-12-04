# Alma Finanza — Regole di Progetto

## Portale
Alma Finanza è un portale di notizie finanziarie in italiano, pubblicato su GitHub Pages, destinato a italiani che vogliono capire la finanza in modo accessibile.

## Regola Linguistica
Ogni termine tecnico in inglese, quando necessario perché di uso comune nel settore finanziario, deve essere sempre accompagnato dalla migliore traduzione italiana tra parentesi.
Esempi: "Relief Rally (rally di sollievo)", "War Premium (premio di guerra)", "Triple Witching (tripla scadenza)", "Earnings Season (stagione delle trimestrali)".
Questa regola si applica a: articoli, titoli, card homepage, info-box, sezione "Impara la Finanza", categorie.

## Git
- Commit sempre firmati come Alma Finanza: `git -c user.name="Alma Finanza" -c user.email="pf@almafinanza.com" commit`
- Mai dati personali del proprietario (nome, cognome, nome utente del computer, email personali, percorsi tipo `/Users/...`) nei file versionati né nei messaggi di commit: tutto ciò che è nel repository è leggibile su GitHub e su almafinanza.com. Dove serve un nome si scrive "Alma Finanza"
- Documenti interni e script usa e getta non si versionano: restano sul computer e vanno elencati in `.gitignore`
- Google Analytics: G-E88FFDTPMP

## Stack Tecnico
- HTML statico + Tailwind CSS (CDN) con `darkMode:'class'`
- Anti-flash dark mode script nel `<head>`
- Font attuali: Lobster (logo), Montserrat (titoli), Inter (corpo). Intoccabile solo la "A" del logo (Lobster): tutti gli altri font di homepage e articoli si possono cambiare nei restyling
- Theme toggle con animazione spring: `cubic-bezier(0.68,-0.55,0.27,1.55)`
- SEO: Open Graph, Twitter Card, Schema.org NewsArticle, canonical URL, sitemap.xml con news:news

## Struttura Articoli
- Banner colorato per categoria: blu (Wall Street), emerald (Piazza Affari), rosso (Macro/Geopolitica), amber (Commodities/Crypto), viola (Tech/AI), sky (Corporate)
- Minimo 5 sezioni di contenuto, 2 tabelle dati, 2 info-box educativi
- Disclaimer e nota metodologica nel footer

## Layout articoli "D" (dal 12 novembre 2026, solo articoli nuovi)
- Si scrive l'articolo col modello, si applica foto/firma (`applica-foto-articolo.py`) e poi si impagina: `python3 impagina-articolo.py articolo-*-DDmese-*.html --applica` (prima senza `--applica` per la prova), una volta sola su tutti gli articoli del giorno
- Blocchi nel testo dopo il lead: `<!-- SINTESI -->` (obbligatorio, 4-5 punti), `<!-- INDICI | data | simbolo|nome|chiusura|variazione ; ... -->` (solo articoli di chiusura Wall Street/Piazza Affari, grafici reali della seduta), `<!-- SCHEDA | ... -->` (opzionale, articoli aziendali). Dettagli in FASE 2D del Master Prompt
- Stile in `articolo-d.css`, comportamenti in `articolo-d.js`; titoli Manrope, corpo Inter. Gli articoli vecchi non si convertono
- Newsletter (Brevo, pagine `newsletter.html`, `newsletter-confermata.html`, `privacy.html`): link "Newsletter" nella testata e box "Iscriviti" a fine articolo generati da `impagina-articolo.py`; fascia newsletter in homepage generata da `impagina-home.py`. Mai nome o dati personali del proprietario nelle pagine: solo "Alma Finanza", P. IVA e città
- Mai grafici o serie inventati: se la serie non torna con la chiusura ufficiale la scheda esce senza grafico

## Analisi Tecnica (dal 4 dicembre 2026)
- Pagina `analisi-tecnica.html` (menu «Analisi Tecnica» di tutto il sito e della testata degli articoli D): «Quadro dei mercati» + regole di lettura + titoli di Piazza Affari + «Il grafico della settimana» + guida agli strumenti + limiti
- I blocchi `<!-- QUADRO -->` (9 mercati, confronto con le chiusure ufficiali), `<!-- TITOLI -->` (15 titoli del FTSE MIB, solo se della stessa seduta del FTSE MIB) e `<!-- SETTIMANA -->` (elenco degli articoli della serie) sono generati da `python3 impagina-tecnica.py --applica` (dati Yahoo, solo sedute chiuse): si riesegue a ogni aggiornamento serale, mai a mano
- «Il grafico della settimana» (dal 4 dicembre 2026): articolo del venerdì, titolo che inizia con «Il grafico della settimana: », soggetto scelto con `impagina-tecnica.py --settimana`, numeri da `--grafico SIMBOLO --al DATA`, grafico nel testo col blocco `<!-- GRAFICO | SIMBOLO | AAAA-MM-GG -->` di `impagina-articolo.py`. Dettagli in FASE 2F del Master Prompt
- Stili dei grafici tecnici in `articolo-d.css`, riquadro dei valori in `articolo-d.js` (condivisi da pagina e articoli)
- Regole fisse dichiarate nella pagina: tendenza da prezzo e medie a 50/200 sedute, RSI 14 (70/30), incroci delle medie, massimi e minimi a 52 settimane. Descrivono il grafico, non prevedono: mai trasformarle in consigli

## Glossario Finanziario (glossario.html)
- Ogni termine tecnico inglese usato negli articoli deve essere presente nel glossario
- Ad ogni aggiornamento quotidiano, i nuovi termini vengono aggiunti automaticamente al glossario
- Formato: termine inglese, traduzione italiana, spiegazione educativa, link all'articolo di riferimento
- Organizzato in ordine alfabetico con ricerca live e navigazione per lettera

## Aggiornamenti Giornalieri (Master Prompt)
- Script Python per aggiornamenti batch (ticker, stats, hero, card, sitemap, categorie, impara la finanza, glossario)
- 5 articoli per aggiornamento, generati in parallelo con agenti background
- Verificare sempre che l'hero sia stato aggiornato correttamente dopo l'esecuzione dello script
- Verificare che i nuovi termini finanziari siano stati aggiunti al glossario
- Qualità dei dati (dal 21 novembre 2026): numeri di mercato solo dall'API Yahoo Finance calcolati da uno script con controlli (seduta chiusa, data giusta), FTSE MIB confrontato con la chiusura ufficiale; mai cifre dai riassunti di WebSearch, mai fatti o citazioni a memoria; verifica FASE 2E prima di pubblicare. Dettagli nel Master Prompt («QUALITÀ DEI DATI»)

## Homepage e Archivio (disposizione del novembre 2026)
- Homepage: Ticker Live, "In primo piano" con gli articoli di oggi, "Ultime notizie" con filtri, ultime 10 giornate; il resto nelle pagine `archivio-AAAA-MM.html`
- Le impagina `impagina-home.py`: si incolla il blocco `<!-- GIORNO AAAA-MM-GG | ... -->` sotto `<!-- NUOVO-GIORNO -->` in index.html e si esegue `python3 impagina-home.py --applica`
- Striscia "Mercati" sopra "In primo piano" (dal 12 novembre 2026): generata da `impagina-home.py` dai blocchi `<!-- INDICI | ... -->` degli articoli di chiusura, con grafici reali; se per un mercato manca l'articolo di chiusura della seduta più recente (es. niente chiusura di Piazza Affari), lo script prende la chiusura ufficiale da Yahoo Finance e collega la scheda alla pagina categoria: rieseguire `impagina-home.py --applica` dopo la chiusura di Wall Street, così tutte e quattro le schede sono della stessa sera; font titoli homepage/archivi Manrope
- Mai modificare a mano primo piano, sezioni giorno, blocco archivio e pagine archivio: sono generati
- Mai classi col-span scritte a mano sulle schede: la larghezza la decide il numero di articoli del giorno
- Data di un articolo = giorno a cui sono aggiornati i dati usati (non il giorno in cui si scrive), identica su riquadro, articolo, nome file, categorie e sitemap; salvo data diversa chiesta espressamente dall'utente
- Il giorno della settimana si ricava sempre dalla data, mai a memoria
- Ticker Live (TradingView): usare solo simboli in tempo reale che mostrano lo stesso valore nella pagina collegata: DAX = `FOREXCOM:GRXEUR`, FTSE MIB = `FOREXCOM:ITA40`, Nasdaq = `FOREXCOM:NSXUSD` con titolo "Nasdaq 100". Mai `XETR:DAX` (dati di fine giornata, valore diverso dalla pagina) né `MIL:FTSEMIB` (simbolo non valido nel widget)
- Telefono: nessuno scorrimento orizzontale (verificare a 390 e 360px), riga dati entro ~34 caratteri, tabelle degli articoli compatte senza display:block, foto di testa con -mx-4; regole complete nel Master Prompt (blocco TELEFONO)
- Telefono: i tre riquadri del primo piano sono tutti alti 424px e tutti con "Perché conta" (come i riquadri normali)
- Con più di 3 articoli nel giorno, i primi 3 vanno in primo piano e gli altri nella sezione "Oggi" sotto "Ultime notizie"
- Ordine dentro la giornata = data e ora di pubblicazione, il più recente per primo (dal 12 novembre 2026): lo applica `impagina-home.py` leggendo l'orario dell'articolo, non conta l'ordine in cui si incollano i riquadri. Mai un articolo più recente dietro a uno più vecchio
- Stile dei riquadri (dall'11 novembre 2026): la foto sfuma nel fondo scuro, generato dal CSS di `impagina-home.py`; il markup `.n-card` non cambia
- `impagina-home-stile-precedente.py` e `index-stile-precedente.html` sono copie di riserva ferme dello stile chiaro: non usarle negli aggiornamenti e non aggiornarle
