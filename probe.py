import json, os, urllib.request, urllib.parse
T=os.environ.get("TMDB_TOKEN","")
print("nøkkel finnes:", bool(T), len(T))
def get(path, **q):
    u="https://api.themoviedb.org/3/"+path+"?"+urllib.parse.urlencode(q)
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={"Authorization":"Bearer "+T,"accept":"application/json"}),timeout=20)
        return json.loads(r.read())
    except Exception as e: return {"FEIL":repr(e)}
for t,kind,y in [("Mordene i Marlow","tv",None),("Mord og mysterier","tv",None),("Indiana Jones och kristalldödskallens rike","movie",2008),("Fabeldyr og hvor de er å finne","movie",2016),("Med hjertet på rette staden","tv",None),("Bröllop, begravning och dop - Filmen","movie",2021),("Helgemorgen","tv",None)]:
    q={"query":t,"language":"nb-NO"}
    if y: q["year" if kind=="movie" else "first_air_date_year"]=y
    r=get(f"search/{kind}",**q)
    res=r.get("results",[])[:3]
    print("==",t,"->",[(x["id"],x.get("title") or x.get("name"),x.get("original_title") or x.get("original_name")) for x in res], r.get("FEIL",""))
    if res:
        d=get(f"{kind}/{res[0]['id']}",language="nb-NO",append_to_response="translations,alternative_titles,watch/providers")
        tr=[(x["iso_3166_1"],(x["data"].get("title") or x["data"].get("name"))) for x in d.get("translations",{}).get("translations",[]) if x["iso_3166_1"] in ("NO","SE","US","GB","DK")]
        alt=d.get("alternative_titles",{}); alt=alt.get("titles") or alt.get("results") or []
        wp=d.get("watch/providers",{}).get("results",{}).get("NO",{})
        print("   oversatt:",tr)
        print("   alt:",[(a["iso_3166_1"],a["title"]) for a in alt if a["iso_3166_1"] in ("NO","SE")])
        print("   NO strøm:",{k:[p["provider_name"] for p in v] for k,v in wp.items() if isinstance(v,list)}, "poster",d.get("poster_path"))
