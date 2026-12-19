"""Henter TV-programmet for de neste 14 dagene og lagrer det i data/-mappen.

Kilder:
  - RiksTV (play.rikstv.no): hovedkilden. Har alle kanalene, sjanger, sesong,
    episode, bilder og lenker til NRK TV og TV 2 Play.
  - NRK (psapi.nrk.no): NRKs egen åpne programoversikt, sier om NRK-programmer
    er reprise.
  - TMDB (themoviedb.org): filmdatabase. Kjenner titler på flere språk, så
    stjerner treffer på tvers av kanaler, og vet hvor noe kan strømmes i Norge
    (strømmedata fra JustWatch). Krever nøkkelen TMDB_TOKEN (hemmelig på GitHub).
  - Egen historikk (data/historikk.json): husker hver episode og film vi har sett
    på programmet før. Kommer den igjen, merkes den som reprise. Blir bedre jo
    lenger programmet har kjørt.

Filer som lages (nettsiden index.html leser dem):
  data/AAAA-MM-DD.json  alle programmer for én TV-dag (kl. 05 til kl. 05)
  data/indeks.json      kort liste over alle programmer i alle dager,
                        brukes til søk og stjernemerking
  data/historikk.json   første gang hver episode/film ble sendt (for reprise)
  data/tmdb.json        svar fra TMDB, så hver tittel bare slås opp én gang
Kjøres hver natt av GitHub (se .github/workflows/hent-tv.yml)."""
import json, os, re, time, datetime, pathlib, urllib.request, urllib.error, urllib.parse
from zoneinfo import ZoneInfo

OSLO = ZoneInfo("Europe/Oslo")
MAPPE = pathlib.Path(__file__).parent
DATA = MAPPE / "data"
DAGER = 15  # i dag + 14 dager fram

# kode: (navn, land, RiksTV-nummer, NRK-kanaler)
KANALER = {
    "nrk1":    ("NRK1",    "no", 47,  ["nrk1"]),
    "nrk2":    ("NRK2",    "no", 49,  ["nrk2"]),
    "nrk3":    ("NRK3",    "no", 46,  ["nrk3", "nrksuper"]),
    "tv2":     ("TV 2",    "no", 60,  []),
    "tv3":     ("TV3",     "no", 69,  []),
    "tvnorge": ("TVNorge", "no", 70,  []),
    "fem":     ("FEM",     "no", 27,  []),
    "rex":     ("REX",     "no", 43,  []),
    "vox":     ("VOX",     "no", 73,  []),
    "svt1":    ("SVT1",    "se", 55,  []),
    "svt2":    ("SVT2",    "se", 204, []),
    "tv4":     ("TV4",     "se", 205, []),
}


# Episodenavn som ikke sier noe («Avsnitt 3», «2026-12-20 07:58») tas ikke med
TOMT_NAVN = re.compile(r"^(\d{4}-\d\d-\d\d.*|(avsnitt|episode|episod|del|part)\s*\d+|\d+)$", re.I)


def hent(url):
    """Henter JSON fra en adresse. Prøver tre ganger før den gir opp."""
    for forsok in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (tvguide)"})
            with urllib.request.urlopen(req, timeout=20) as svar:
                return json.loads(svar.read().decode("utf-8"))
        except urllib.error.HTTPError as feil:
            if feil.code < 500:      # siden finnes ikke (f.eks. for langt fram): ikke prøv igjen
                return None
            time.sleep(2)
        except Exception as feil:
            if forsok == 2:
                print("  feil:", url, feil)
            time.sleep(2)
    return None


def minutter(iso):
    """Gjør om en UTC-tid som '2026-12-19T20:00:00Z' til minutter siden 1970."""
    t = datetime.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return int(t.timestamp() // 60)


def tv_dag(start_min):
    """TV-dagen går fra kl. 05 til kl. 05 norsk tid."""
    t = datetime.datetime.fromtimestamp(start_min * 60, OSLO) - datetime.timedelta(hours=5)
    return t.date().isoformat()


def kort(tekst, maks=420):
    tekst = " ".join((tekst or "").split())
    return tekst if len(tekst) <= maks else tekst[:maks].rsplit(" ", 1)[0] + " …"


def fra_rikstv(p, kode):
    """Plukker ut det vi trenger fra et RiksTV-program."""
    serie = p.get("programType") == "Serie"
    tittel = (p.get("seriesName") or p.get("name") or "").strip()
    navn = (p.get("name") or "").strip()
    lenke = p.get("externalPlaybackLinks") or {}
    ut = {
        "k": kode,
        "s": minutter(p["broadcastedTime"]),
        "e": minutter(p["broadcastedTimeEnd"]),
        "t": tittel,
        "ty": "S" if serie else "F",
        "g": p.get("genres") or [],
        "d": kort(p.get("description") or p.get("synopsis")),
    }
    if navn and navn != tittel and not TOMT_NAVN.match(navn):
        ut["n"] = navn
    for felt, nokkel in (("season", "se"), ("episode", "ep"), ("episodeCount", "ea"),
                         ("productionYear", "y"), ("productionCountry", "c"),
                         ("seriesId", "id"), ("originalTitle", "o"), ("ageLimit", "a")):
        if p.get(felt) not in (None, "", 0):
            ut[nokkel] = p[felt]
    if p.get("imdbRating"):
        ut["r"] = round(float(p["imdbRating"]), 1)
    if p.get("imagePackUri"):
        ut["b"] = p["imagePackUri"].replace("https://imageservice.rikstv.no/hash/", "")
    if p.get("isJunior"):
        ut["j"] = 1
    if p.get("actors"):
        ut["sk"] = p["actors"][:5]
    if p.get("directors"):
        ut["re"] = p["directors"][:2]
    if lenke.get("providerId") in ("nrk", "tv2play") and lenke.get("webPlaybackUri"):
        ut["l"] = lenke["webPlaybackUri"]
        ut["lp"] = lenke["providerId"]
    return ut


def nrk_reprise(nrk_kanaler, dato):
    """Starttider (minutter) for NRK-programmer som NRK selv merker som reprise."""
    ut = set()
    for kanal in nrk_kanaler:
        j = hent(f"https://psapi.nrk.no/epg/{kanal}?date={dato}") or []
        for dag in j if isinstance(j, list) else [j]:
            for p in dag.get("entries") or []:
                m = re.search(r"\((\d+)", p.get("plannedStart") or "")
                if m and p.get("reRun"):
                    ut.add(int(m.group(1)) // 60000)
        time.sleep(0.2)
    return ut


def episode_nokkel(p):
    """Kjennetegn for én bestemt episode eller film, uansett kanal."""
    tittel = re.sub(r"[^a-z0-9æøåäö]+", " ", p["t"].lower()).strip()
    if p["ty"] == "F":
        return f"F|{tittel}|{p.get('y', '')}"
    serie = p.get("id") or tittel
    if p.get("ep"):
        return f"S|{serie}|{p.get('se', '')}|{p['ep']}"
    if p.get("n"):
        return f"S|{serie}|{p['n'].lower()}"
    return None


def merk_reprise(alle):
    """Merker programmer som er sendt før (rp=1), og oppdaterer historikken."""
    fil = DATA / "historikk.json"
    try:
        hist = json.loads(fil.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        hist = {}
    for p in sorted(alle, key=lambda p: p["s"]):
        n = episode_nokkel(p)
        if not n:
            continue
        forste = hist.get(n)
        if forste is None or p["s"] < forste:
            hist[n] = forste = p["s"]
        if p["s"] > forste + 60:
            p["rp"] = 1
    grense = int(time.time() // 60) - 3 * 365 * 1440   # glem det som er over 3 år gammelt
    hist = {n: s for n, s in hist.items() if s > grense}
    fil.write_text(json.dumps(hist, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    return len(hist)


# ---------------- TMDB (filmdatabasen) ----------------
TMDB_TOKEN = os.environ.get("TMDB_TOKEN", "")
MAKS_OPPSLAG = 1500          # høyst så mange nye oppslag per natt
HOPP_OVER = ("Nyheter", "Sport")


def enkel(t):
    t = (t or "").lower()
    for a, b in (("æ", "ae"), ("ø", "o"), ("å", "a"), ("ä", "a"), ("ö", "o")):
        t = t.replace(a, b)
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def tmdb(sti, **q):
    url = "https://api.themoviedb.org/3/" + sti + "?" + urllib.parse.urlencode(q)
    for forsok in range(3):
        try:
            req = urllib.request.Request(url, headers={"Authorization": "Bearer " + TMDB_TOKEN, "accept": "application/json"})
            with urllib.request.urlopen(req, timeout=20) as svar:
                return json.loads(svar.read().decode("utf-8"))
        except urllib.error.HTTPError as feil:
            if feil.code == 429:
                time.sleep(3)
                continue
            return None
        except Exception:
            time.sleep(2)
    return None


def slaa_opp(p):
    """Finner filmen eller serien i TMDB. Godtar bare treff der tittelen
    faktisk stemmer med en av TMDBs titler (norsk, svensk, engelsk, original ...)."""
    film = p["ty"] == "F"
    slag = "movie" if film else "tv"
    vaar = {enkel(p["t"])} | ({enkel(p["o"])} if p.get("o") else set())
    for sok in [p["t"]] + ([p["o"]] if p.get("o") else []):
        q = {"query": sok, "language": "nb-NO"}
        if film and p.get("y"):
            q["year"] = p["y"]
        res = (tmdb(f"search/{slag}", **q) or {}).get("results") or []
        if not res and film and p.get("y"):
            q.pop("year")
            res = (tmdb(f"search/{slag}", **q) or {}).get("results") or []
        for kand in res[:3]:
            d = tmdb(f"{slag}/{kand['id']}", language="nb-NO", append_to_response="translations,alternative_titles,watch/providers")
            if not d:
                continue
            titler = {d.get("title") or d.get("name"), d.get("original_title") or d.get("original_name")}
            for x in (d.get("translations") or {}).get("translations") or []:
                titler.add((x.get("data") or {}).get("title") or (x.get("data") or {}).get("name"))
            alt = d.get("alternative_titles") or {}
            for x in alt.get("titles") or alt.get("results") or []:
                titler.add(x.get("title"))
            titler = {enkel(t) for t in titler if t}
            aar = (d.get("release_date") or d.get("first_air_date") or "")[:4]
            aar_ok = not (film and p.get("y") and aar.isdigit()) or abs(int(aar) - int(p["y"])) <= 1
            if vaar & titler and aar_ok:
                no = ((d.get("watch/providers") or {}).get("results") or {}).get("NO") or {}
                strom = []
                for x in no.get("flatrate") or []:
                    navn = x.get("provider_name", "")
                    if "Channel" in navn or navn in strom:
                        continue
                    strom.append(navn)
                return {"tm": f"{slag}/{d['id']}", "p": strom}
    return {"tm": None}


def merk_tmdb(alle):
    """Gir programmene TMDB-nummer (tm) og samler strømmetjenester per nummer."""
    fil = DATA / "tmdb.json"
    try:
        lager = json.loads(fil.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        lager = {}
    if not TMDB_TOKEN:
        print("TMDB: ingen nøkkel, hopper over")
        return {}
    idag = datetime.date.today()
    oppslag = 0
    for p in alle:
        if set(p.get("g") or []) & set(HOPP_OVER) or re.search(r"kanalpause", p["t"], re.I):
            continue
        n = f"{p['ty']}|{enkel(p['t'])}|{p.get('y', '') if p['ty'] == 'F' else ''}"
        rad = lager.get(n)
        gammel = rad and (idag - datetime.date.fromisoformat(rad["d"])).days
        # Nytt oppslag: aldri sett, ikke funnet for over 30 dager siden, eller strømming eldre enn 7 dager
        if rad is None or (rad.get("tm") is None and gammel > 30) or (rad.get("tm") and gammel > 7):
            if oppslag >= MAKS_OPPSLAG:
                continue
            ny = slaa_opp(p)
            ny["d"] = idag.isoformat()
            lager[n] = rad = ny
            oppslag += 1
            time.sleep(0.03)
        if rad.get("tm"):
            p["tm"] = rad["tm"]
    fil.write_text(json.dumps(lager, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    strom = {}
    for rad in lager.values():
        if rad.get("tm") and rad.get("p"):
            strom[rad["tm"]] = rad["p"]
    funnet = sum(1 for p in alle if p.get("tm"))
    print(f"TMDB: {oppslag} nye oppslag, {funnet} av {len(alle)} programmer gjenkjent")
    return strom


def main():
    DATA.mkdir(exist_ok=True)
    idag = datetime.datetime.now(OSLO).date()
    datoer = [idag - datetime.timedelta(days=1)] + [idag + datetime.timedelta(days=i) for i in range(DAGER)]
    alle = []
    status = {}
    for kode, (navn, land, rid, nrk) in KANALER.items():
        programmer = {}
        nrk_rp = set()
        dager_med = 0
        for dato in datoer:
            rikstv = hent(f"https://play.rikstv.no/api/content-search/1/channel/{rid}/epg/{dato}") or []
            liste = []
            for p in rikstv:
                try:
                    liste.append(fra_rikstv(p, kode))
                except (KeyError, ValueError):
                    pass
            if liste:
                dager_med += 1
            for p in liste:
                programmer[p["s"]] = p
            if nrk:
                nrk_rp |= nrk_reprise(nrk, dato)
            print(f"  {navn} {dato}: {len(liste)} programmer", flush=True)
            time.sleep(0.15)
        liste = sorted(programmer.values(), key=lambda p: p["s"])
        for p in liste:
            if any(p["s"] + a in nrk_rp for a in (0, -1, 1, -2, 2, -3, 3)):
                p["rp"] = 1
        # Fjern overlapp: et program slutter senest når det neste begynner
        for a, b in zip(liste, liste[1:]):
            if a["e"] > b["s"]:
                a["e"] = b["s"]
        alle += liste
        status[kode] = dager_med
        print(f"{navn}: {len(liste)} programmer, {dager_med} dager")

    if sum(1 for p in alle) < 200:
        raise SystemExit("For lite data hentet – beholder de gamle filene.")
    strom = merk_tmdb(alle)
    print("Historikk:", merk_reprise(alle), "episoder og filmer husket.",
          sum(1 for p in alle if p.get("rp")), "reprise i programmet.")

    # Én fil per TV-dag
    per_dag = {}
    for p in alle:
        per_dag.setdefault(tv_dag(p["s"]), []).append(p)
    behold = set()
    for dag, liste in sorted(per_dag.items()):
        if dag < (idag - datetime.timedelta(days=1)).isoformat():
            continue
        behold.add(f"{dag}.json")
        (DATA / f"{dag}.json").write_text(
            json.dumps(liste, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for fil in DATA.glob("2*-*-*.json"):
        if fil.name not in behold:
            fil.unlink()

    # Kort indeks for søk og stjerner
    indeks = []
    for p in alle:
        if tv_dag(p["s"]) + ".json" not in behold:
            continue
        rad = {x: p[x] for x in ("k", "s", "e", "t", "ty", "se", "ep", "id", "o", "rp", "dl", "l", "lp", "n", "tm") if x in p}
        rad["g"] = p["g"][:3]
        indeks.append(rad)
    oppdatert = datetime.datetime.now(OSLO).isoformat(timespec="minutes")
    (DATA / "indeks.json").write_text(json.dumps({
        "oppdatert": oppdatert,
        "dager": sorted(d[:-5] for d in behold),
        "kanaler": {k: {"navn": v[0], "land": v[1]} for k, v in KANALER.items()},
        "programmer": indeks,
        "strom": {tm: p for tm, p in strom.items() if any(r.get("tm") == tm for r in indeks)},
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("Ferdig:", len(alle), "programmer,", len(behold), "dager. Oppdatert", oppdatert)


if __name__ == "__main__":
    main()
