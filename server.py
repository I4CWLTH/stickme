import os,json,datetime,urllib.parse,urllib.request
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from functools import lru_cache

@lru_cache(maxsize=32)
def bids(state,day):
    key=os.environ.get("SAM_API_KEY")
    if not key: raise ValueError("SAM.gov API key not configured")
    today=datetime.date.fromisoformat(day)
    q=dict(api_key=key,postedFrom=(today-datetime.timedelta(days=60)).strftime("%m/%d/%Y"),postedTo=today.strftime("%m/%d/%Y"),state=state,limit=1000,offset=0)
    with urllib.request.urlopen("https://api.sam.gov/opportunities/v2/search?"+urllib.parse.urlencode(q),timeout=30) as r:
        data=json.load(r)
    rows=[]
    for x in data.get("opportunitiesData",[]):
        if x.get("type") not in ("Solicitation","Combined Synopsis/Solicitation","Presolicitation"): continue
        deadline=x.get("responseDeadLine") or ""
        if deadline and deadline[:10]<day: continue
        rows.append(dict(title=x.get("title"),deadline=deadline,agency=x.get("fullParentPathName"),naics=x.get("naicsCode"),url="https://sam.gov/opp/"+str(x.get("noticeId"))+"/view"))
    return dict(results=rows,total_source_records=data.get("totalRecords"),coverage="First page, notices posted in past 60 days")

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        p=urllib.parse.urlsplit(self.path)
        if p.path=="/api/bids":
            try:
                state=urllib.parse.parse_qs(p.query).get("state",["MI"])[0].upper()
                if len(state)!=2 or not state.isalpha(): raise ValueError("Enter a two-letter state code")
                body=json.dumps(bids(state,datetime.date.today().isoformat())).encode(); status=200
            except ValueError as e: body=json.dumps({"error":str(e)}).encode(); status=503
            except Exception: body=b'{"error":"Government feed unavailable; try again later."}'; status=502
            mime="application/json"
        elif p.path=="/":
            with open("index.html","rb") as f: body=f.read()
            status=200; mime="text/html; charset=utf-8"
        else: body=b"Not found"; status=404; mime="text/plain"
        self.send_response(status); self.send_header("Content-Type",mime); self.end_headers(); self.wfile.write(body)

if __name__=="__main__":
    ThreadingHTTPServer(("0.0.0.0",int(os.environ.get("PORT","8000"))),Handler).serve_forever()
