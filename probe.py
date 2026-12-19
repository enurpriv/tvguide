import json, urllib.request, datetime, collections
def get(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=30)
        return json.loads(r.read().decode("utf-8","replace"))
    except Exception as e: return None
d=datetime.date.today()
ch={47:"NRK1",49:"NRK2",46:"NRK3",60:"TV2",69:"TV3",70:"TVNorge",27:"FEM",43:"REX",73:"VOX",55:"SVT1",204:"SVT2",205:"TV4"}
keys=collections.Counter(); ptype=collections.Counter(); gen=collections.Counter(); prov=collections.Counter(); egen=collections.Counter()
ex={}
for cid,n in ch.items():
    days=[]
    for k in range(0,16):
        j=get(f"https://play.rikstv.no/api/content-search/1/channel/{cid}/epg/{d+datetime.timedelta(k)}")
        days.append(len(j) if j else 0)
        for it in (j or [])[:400]:
            keys.update(it.keys()); ptype[it.get("programType")]+=1
            for g in it.get("genres") or []: gen[g]+=1
            for g in it.get("externalGenres") or []: egen[g]+=1
            l=it.get("externalPlaybackLinks") or {}
            prov[(n,l.get("providerId"),(l.get("webPlaybackUri") or "")[:30])]+=1
            for kk in it:
                if any(s in kk.lower() for s in ("orig","rerun","repris","premi","live","new","first","rating","age")): ex.setdefault(kk,(n,it[kk]))
    print(n,"programmer per dag:",days)
print("NØKLER",keys.most_common())
print("TYPE",ptype.most_common())
print("SJANGER",gen.most_common(60))
print("EKSTSJANGER",egen.most_common(40))
print("STREAM",prov.most_common(40))
print("EKS",json.dumps(ex,ensure_ascii=False)[:3000])
j=get(f"https://play.rikstv.no/api/content-search/1/channel/205/epg/{d}")
it=[x for x in j if x.get("programType")!="Serie"][:1]+[x for x in j if x.get("programType")=="Serie"][:1]
for x in it:
    x.pop("_links",None);x.pop("card",None);x.pop("originChannel",None);print(json.dumps(x,ensure_ascii=False)[:2500])
# tv.nu
for s in ["nrk1","tv2-norge","tv3-norge","tvnorge","fem","rex","vox"]:
    j=get(f"https://web-api.tv.nu/channels/{s}/schedule?date={d}&fullDay=true")
    b=(j or {}).get("data",{}).get("broadcasts",[]) if j else []
    print("tvnu",s,len(b), json.dumps(b[3],ensure_ascii=False)[:600] if len(b)>3 else "")
