# TV-guiden

TV-programmet for norske og svenske kanaler de neste 14 dagene, med stjernemerking av programmer du vil følge med på.

**Adresse:** https://enurpriv.github.io/tvguide/

## Kanaler
- **Norske:** NRK1, NRK2, NRK3, TV 2, TV3, TVNorge, FEM, REX og VOX
- **Svenske:** SVT1, SVT2 og TV4

## Hva den kan
- **Nå og neste** for hver kanal, med stripe som viser hvor langt programmet har kommet
- **Kveldens tips:** filmer og premierer i kveld
- **Programoversikt** per dag, for alle kanaler eller én kanal om gangen, inntil 14 dager fram
- **Kategorier:** film, serier, krim, drama, komedie, reality, dokumentar, sport og flere, én dag om gangen
- **Søk** i alle kanaler og alle dager
- **Stjerner** i to nivåer:
  - ⭐ *Overvåk*: appen viser neste sending og merker reprise, premiere og ny sesong
  - 📅 *Overvåk og kalender*: i tillegg en knapp som legger sendingen i Google Kalender (eller en .ics-fil)
- Varsler hvis en sending du har lagt i kalenderen er flyttet
- Lenke til NRK TV og TV 2 Play når programmet finnes der
- Viser hvilke strømmetjenester i Norge som har filmen eller serien (fra TMDB/JustWatch), og sier fra når noe stjernemerket blir nytt på strømming
- Stjerner kjenner igjen samme film eller serie under norsk, svensk og engelsk tittel (via TMDB)
- Fra TMDB i programvinduet: brukerscore, originaltittel, trailer, bilder, skuespillere med bilde og lenke til TMDB
- Serie-status for stjernemerkede serier: avsluttet, fortsetter, eller når neste sesong ventes
- Skjul kanaler du ikke ser på
- Kan installeres som app på mobilen
- Gul «?» øverst til høyre med hjelp i faner om alle funksjonene, og signaturen «Et Enur-program» med versjon og når TV-programmet sist ble hentet. Fanen «Personvern» sier hva som samles inn
- 💬 *Gi tilbakemelding* nederst i «?»-vinduet: feil, forslag, ros eller annet, med frivillig e-post. Sendes til en egen mottaker og blir en sak i et privat repo

Stjerner og valg lagres bare i nettleseren, så hver person har sine egne.

## Slik virker det
- `hent_tv.py` henter programmet fra RiksTV (hovedkilde) og NRK (merker reprise) og lagrer det i `data/`.
- `data/historikk.json` husker hver episode og film som har vært sendt, så en ny sending av den samme blir merket «Reprise». Merkingen blir bedre jo lenger appen har kjørt.
- GitHub kjører hentingen hver natt (`.github/workflows/hent-tv.yml`), så endringer i programmet blir rettet av seg selv.
- `index.html` er selve appen og leser filene i `data/`.

## Filmdatabasen (TMDB)
- Nattjobben slår opp hver film og serie i TMDB én gang og husker svaret i `data/tmdb.json`. Strømmetjenester sjekkes på nytt hver uke.
- Nøkkelen ligger hemmelig på GitHub som `TMDB_TOKEN` (Settings → Secrets and variables → Actions).
- Denne appen bruker TMDB API, men er ikke godkjent eller sertifisert av TMDB.

## Deling
Egen delekopi uten spor av GitHub: **https://tvguide.enurr.workers.dev**. Den oppdateres av seg selv når appen endres og etter hver natts henting (`.github/workflows/del-cloudflare.yml`). Bare appen og TV-dataene følger med. Stjerner og valg ligger i hver persons nettleser.

## Versjon
**1.2** (27. desember 2026): knapp for tilbakemelding og hjelpefane «Personvern». Versjonen står i hjelpevinduet og nederst på Nå-fanen, sammen med når TV-programmet sist ble hentet. Den økes ved hver endring som legges ut.

## Status
Versjon 1.7 (2.1.2027): lysegrønn knapp «Flere programmer i Enurs verksted» nederst under «?», synlig på alle faner.

Versjon 1.6 (2.1.2027): hjelpevinduet er bredere på PC, og fanene går over flere linjer, så alle er synlige på både PC og mobil.

Versjon 1.5 (30.12.2026): ny hjelpefane «Hvem står bak?», med lenke til Enurs verksted.

Versjon 1.4 (30.12.2026): «Hvem har laget dette?» nederst i hjelpefanen «Personvern».

Versjon 1.3 (29.12.2026): 👍 tommel opp ved siden av tilbakemeldingsknappen under «?». Bare programnavnet sendes, og nettleseren husker at den er gitt.

Laget 19. desember 2026. Filmdatabasen (TMDB) lagt til samme dag. Standardpakken (versjon, hjelp, ingen GitHub-spor i appen, automatisk delekopi på Cloudflare) 25. desember 2026.

## Besøkstelling (fra versjon 1.1)
Bare delekopien teller besøk, med Cloudflare Web Analytics (sidevisninger, land og type enhet, ikke hvem).
Jobben `.github/workflows/del-cloudflare.yml` setter inn kodelinjen og et avsnitt under «Personvern» i hjelpen der `index.html` har merkene `telling-hjelp` og `telling-kode`.
Adressen på GitHub teller ingenting. Tom `TELLEKODE` i jobben slår tellingen av.
