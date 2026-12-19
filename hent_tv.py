"""Henter TV-programmet for de neste 14 dagene og lagrer det i data/-mappen.

Kilder:
  - RiksTV (play.rikstv.no): hovedkilden. Har alle kanalene, sjanger, sesong,
    episode, bilder og lenker til NRK TV og TV 2 Play.
  - tv.nu (web-api.tv.nu): brukes til å merke reprise og direkte, og som
    reserve hvis RiksTV mangler en dag for en kanal.

Filer som lages (nettsiden index.html leser dem):
  data/AAAA-MM-DD.json  alle programmer for én TV-dag (kl. 05 til kl. 05)
  data/indeks.json      kort liste over alle programmer i alle dager,
                        brukes til søk og stjernemerking
Kjøres hver natt av GitHub (se .github/workflows/hent-tv.yml)."""
import json, re, time, datetime, pathlib, urllib.request, urllib.error
from zoneinfo import ZoneInfo

OSLO = ZoneInfo("Europe/Oslo")
MAPPE = pathlib.Path(__file__).parent
DATA = MAPPE / "data"
DAGER = 15  # i dag + 14 dager fram

# kode: (navn, land, RiksTV-nummer, tv.nu-navn)
KANALER = {
    "nrk1":    ("NRK1",    "no", 47,  "nrk1"),
    "nrk2":    ("NRK2",    "no", 49,  "nrk2"),
    "nrk3":    ("NRK3",    "no", 46,  "nrk3"),
    "tv2":     ("TV 2",    "no", 60,  "tv2-norge"),
    "tv3":     ("TV3",     "no", 69,  "tv3-norge"),
    "tvnorge": ("TVNorge", "no", 70,  None),
    "fem":     ("FEM",     "no", 27,  None),
    "rex":     ("REX",     "no", 43,  None),
    "vox":     ("VOX",     "no", 73,  None),
    "svt1":    ("SVT1",    "se", 55,  "svt1"),
    "svt2":    ("SVT2",    "se", 204, "svt2"),
    "tv4":     ("TV4",     "se", 205, "tv4"),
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


def fra_tvnu(p, kode):
    """Reserve: gjør om et tv.nu-program til samme form."""
    b = p.get("broadcast") or {}
    ut = {
        "k": kode,
        "s": int(b["startTime"] // 60000),
        "e": int(b["endTime"] // 60000),
        "t": (p.get("title") or "").strip(),
        "ty": "F" if p.get("isMovie") else "S",
        "g": [g["name"] for g in p.get("genres") or []],
        "d": kort(p.get("description")),
    }
    if p.get("seasonNumber"):
        ut["se"] = p["seasonNumber"]
    if p.get("episodeNumber"):
        ut["ep"] = p["episodeNumber"]
    if p.get("year"):
        ut["y"] = p["year"]
    return ut


def merk_fra_tvnu(programmer, tvnu):
    """Setter reprise (rp) og direkte (dl) ut fra tv.nu, når starttiden stemmer."""
    etter_tid, funnet = {}, 0
    for p in tvnu:
        b = p.get("broadcast") or {}
        if b.get("startTime"):
            etter_tid[int(b["startTime"] // 60000)] = p
    for p in programmer:
        treff = None
        for avvik in (0, -1, 1, -2, 2, -3, 3, -5, 5):
            treff = etter_tid.get(p["s"] + avvik)
            if treff:
                break
        if not treff:
            continue
        funnet += 1
        if treff.get("isRerun"):
            p["rp"] = 1
        if treff.get("isLive"):
            p["dl"] = 1
    return funnet


def main():
    DATA.mkdir(exist_ok=True)
    idag = datetime.datetime.now(OSLO).date()
    datoer = [idag - datetime.timedelta(days=1)] + [idag + datetime.timedelta(days=i) for i in range(DAGER)]
    alle = []
    status = {}
    for kode, (navn, land, rid, tvnu_id) in KANALER.items():
        programmer = {}
        tvnu = []
        dager_med = 0
        for dato in datoer:
            rikstv = hent(f"https://play.rikstv.no/api/content-search/1/channel/{rid}/epg/{dato}") or []
            nu = []
            if tvnu_id and dato <= idag + datetime.timedelta(days=11):
                j = hent(f"https://web-api.tv.nu/channels/{tvnu_id}/schedule?date={dato}&fullDay=true")
                nu = ((j or {}).get("data") or {}).get("broadcasts") or []
                tvnu += nu
                time.sleep(0.4)
            liste = []
            for p in rikstv:
                try:
                    liste.append(fra_rikstv(p, kode))
                except (KeyError, ValueError):
                    pass
            if len(liste) < 3 and nu:
                print(f"  {navn} {dato}: RiksTV mangler, bruker tv.nu")
                liste = [fra_tvnu(p, kode) for p in nu if (p.get("broadcast") or {}).get("startTime")]
            if liste:
                dager_med += 1
            for p in liste:
                programmer[p["s"]] = p
            print(f"  {navn} {dato}: {len(liste)} fra RiksTV, {len(nu)} fra tv.nu", flush=True)
            time.sleep(0.15)
        liste = sorted(programmer.values(), key=lambda p: p["s"])
        merket = merk_fra_tvnu(liste, tvnu)
        print(f"  {navn}: {merket} av {len(liste)} programmer fant igjen i tv.nu")
        # Fjern overlapp: et program slutter senest når det neste begynner
        for a, b in zip(liste, liste[1:]):
            if a["e"] > b["s"]:
                a["e"] = b["s"]
        alle += liste
        status[kode] = dager_med
        print(f"{navn}: {len(liste)} programmer, {dager_med} dager")

    if sum(1 for p in alle) < 200:
        raise SystemExit("For lite data hentet – beholder de gamle filene.")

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
    for fil in DATA.glob("20*.json"):
        if fil.name not in behold:
            fil.unlink()

    # Kort indeks for søk og stjerner
    indeks = []
    for p in alle:
        if tv_dag(p["s"]) + ".json" not in behold:
            continue
        rad = {x: p[x] for x in ("k", "s", "e", "t", "ty", "se", "ep", "id", "o", "rp", "dl", "l", "lp", "n") if x in p}
        rad["g"] = p["g"][:3]
        indeks.append(rad)
    oppdatert = datetime.datetime.now(OSLO).isoformat(timespec="minutes")
    (DATA / "indeks.json").write_text(json.dumps({
        "oppdatert": oppdatert,
        "dager": sorted(d[:-5] for d in behold),
        "kanaler": {k: {"navn": v[0], "land": v[1]} for k, v in KANALER.items()},
        "programmer": indeks,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("Ferdig:", len(alle), "programmer,", len(behold), "dager. Oppdatert", oppdatert)


if __name__ == "__main__":
    main()
