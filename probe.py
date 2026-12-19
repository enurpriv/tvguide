import json, urllib.request, datetime
def get(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=30)
        return r.read().decode("utf-8","replace")
    except Exception as e: return "FEIL "+repr(e)
d=datetime.date.today()
def show(name,u,n=2500):
    t=get(u); print("=====",name,u,len(t)); print(t[:n])
show("rikstv kanaler","https://play.rikstv.no/api/content-search/1/channel?includePrograms=false",400)
t=get("https://play.rikstv.no/api/content-search/1/channel?includePrograms=false")
try:
    for c in json.loads(t): print(c.get("channelId"),c.get("serviceName"))
except Exception as e: print(e)
show("rikstv nrk1 idag",f"https://play.rikstv.no/api/content-search/1/channel/47/epg/{d}",4000)
for k in (7,10,14,20):
    t=get(f"https://play.rikstv.no/api/content-search/1/channel/47/epg/{d+datetime.timedelta(k)}"); print("rikstv +",k,len(t),t[:80])
    t=get(f"https://play.rikstv.no/api/content-search/1/channel/55/epg/{d+datetime.timedelta(k)}"); print("rikstv svt1 +",k,len(t),t[:80])
show("tvnu svt1",f"https://web-api.tv.nu/channels/svt1/schedule?date={d}&fullDay=true",4000)
for k in (7,10,14):
    t=get(f"https://web-api.tv.nu/channels/tv4/schedule?date={d+datetime.timedelta(k)}&fullDay=true"); print("tvnu tv4 +",k,len(t),t.count('"title"'))
show("nrk epg",f"https://psapi.nrk.no/epg/nrk1?date={d}",4000)
show("nrk search","https://psapi.nrk.no/search?q=dagsrevyen",2500)
show("nrk tv search 2","https://psapi.nrk.no/tv/search?q=vera",2500)
