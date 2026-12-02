"""S10 AI SEARCH v2 — transparent read-only web research for agents.
It searches, can read a limited number of public HTTP(S) pages, logs every action,
and blocks localhost/private-network URLs. It never logs in, posts, installs or downloads executables.
"""
from __future__ import annotations
import re, html, urllib.request, urllib.parse, time, os, json, socket, ipaddress
from html.parser import HTMLParser

OFFICIAL_HINTS = (".gov", ".edu", "docs.", "developer.", "learn.microsoft.com", "support.")
LOW_RELIABILITY = ("pinterest", "quora.com", "clickbait")

class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts=[]; self.skip=0
    def handle_starttag(self, tag, attrs):
        if tag.lower() in ("script","style","noscript","svg"): self.skip += 1
    def handle_endtag(self, tag):
        if tag.lower() in ("script","style","noscript","svg") and self.skip: self.skip -= 1
    def handle_data(self, data):
        if not self.skip:
            t=" ".join(data.split())
            if t: self.parts.append(t)

class S10Search:
    def __init__(self, root=None, timeout=12, max_page_bytes=800_000):
        self.root=root; self.timeout=timeout; self.max_page_bytes=max_page_bytes
        self.log_path = os.path.join(root, "logs", "search", "history.jsonl") if root else None
        if self.log_path: os.makedirs(os.path.dirname(self.log_path), exist_ok=True)

    def _log(self, obj):
        if not self.log_path: return
        obj={"ts":time.time(), **obj}
        with open(self.log_path,"a",encoding="utf-8") as f: f.write(json.dumps(obj,ensure_ascii=False)+"\n")

    def _public_url(self, url):
        p=urllib.parse.urlparse(url)
        if p.scheme not in ("http","https") or not p.hostname: return False, "only public http(s) URLs are allowed"
        host=p.hostname.lower()
        if host in ("localhost",) or host.endswith(".local"): return False, "local host blocked"
        try:
            for info in socket.getaddrinfo(host, p.port or (443 if p.scheme=="https" else 80), type=socket.SOCK_STREAM):
                ip=ipaddress.ip_address(info[4][0])
                if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                    return False, f"private/reserved address blocked: {ip}"
        except socket.gaierror:
            return False, "host resolution failed"
        return True, ""

    def search(self, query, reason="research", agent="Researcher", freshness=None, source_type=None, limit=8):
        self._log({"action":"search","agent":agent,"query":query,"reason":reason,"freshness":freshness,"source_type":source_type})
        url="https://lite.duckduckgo.com/lite/?q="+urllib.parse.quote(query)
        req=urllib.request.Request(url,headers={"User-Agent":"S10-AgentSearch/2.0 (read-only)"})
        try:
            with urllib.request.urlopen(req,timeout=self.timeout) as r: body=r.read(self.max_page_bytes).decode("utf-8",errors="replace")
        except Exception as e:
            self._log({"action":"search_error","agent":agent,"query":query,"error":str(e)})
            return {"ok":False,"error":str(e),"results":[],"query":query}
        results=[]; seen=set()
        # DDG lite result links may be direct or redirect URLs
        for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', body, re.I|re.S):
            link=html.unescape(m.group(1)); title=html.unescape(re.sub("<.*?>","",m.group(2))).strip()
            if not title: continue
            if link.startswith("//"): link="https:"+link
            if link.startswith("/"): link=urllib.parse.urljoin("https://duckduckgo.com",link)
            parsed=urllib.parse.urlparse(link)
            if "duckduckgo.com" in (parsed.hostname or ""):
                q=urllib.parse.parse_qs(parsed.query); cand=(q.get("uddg") or [None])[0]
                if cand: link=urllib.parse.unquote(cand)
            if not link.startswith(("http://","https://")) or link in seen: continue
            seen.add(link)
            results.append({"title":title,"url":link,"date":None,"source_type":source_type or "web",
                            "reliability":self._reliability(link),"excerpt":""})
            if len(results)>=limit: break
        self._log({"action":"search_results","agent":agent,"query":query,"count":len(results),"urls":[r["url"] for r in results]})
        return {"ok":True,"query":query,"reason":reason,"agent":agent,"results":results,"duplicates_removed":max(0,len(seen)-len(results))}

    def fetch_text(self, url, agent="Researcher", reason="read source"):
        ok, why=self._public_url(url)
        if not ok:
            self._log({"action":"read_blocked","agent":agent,"url":url,"reason":why}); return {"ok":False,"error":why,"url":url}
        req=urllib.request.Request(url,headers={"User-Agent":"S10-AgentSearch/2.0 (read-only)","Accept":"text/html,text/plain;q=0.9,*/*;q=0.1"})
        self._log({"action":"read","agent":agent,"url":url,"reason":reason})
        try:
            with urllib.request.urlopen(req,timeout=self.timeout) as r:
                ctype=(r.headers.get("Content-Type") or "").lower(); raw=r.read(self.max_page_bytes)
            if not ("text/" in ctype or "html" in ctype or not ctype): return {"ok":False,"error":f"non-text content blocked: {ctype}","url":url}
            text=raw.decode("utf-8",errors="replace")
            if "html" in ctype or "<html" in text[:500].lower():
                ex=_TextExtractor(); ex.feed(text); text="\n".join(ex.parts)
            text=re.sub(r"\n{3,}","\n\n",text); text=text[:12000]
            self._log({"action":"read_done","agent":agent,"url":url,"chars":len(text)})
            return {"ok":True,"url":url,"text":text,"reliability":self._reliability(url)}
        except Exception as e:
            self._log({"action":"read_error","agent":agent,"url":url,"error":str(e)}); return {"ok":False,"error":str(e),"url":url}

    def research(self, query, reason="deep research", agent="Researcher", top_n=6, read_pages=3):
        sr=self.search(query,reason,agent,limit=top_n)
        if not sr.get("ok"): return sr
        read=[]
        for item in sr["results"][:read_pages]:
            page=self.fetch_text(item["url"],agent=agent,reason=f"source for: {query}")
            if page.get("ok"):
                item["excerpt"]=page["text"][:2400]; read.append(item)
        return {**sr,"read_results":read}

    def history_tail(self, limit=30):
        if not self.log_path or not os.path.exists(self.log_path): return []
        try:
            with open(self.log_path,encoding="utf-8") as f: lines=f.readlines()[-limit:]
            return [json.loads(x) for x in lines]
        except Exception: return []

    def _reliability(self, link):
        host=(urllib.parse.urlparse(link).hostname or "").lower()
        if any(b in host for b in LOW_RELIABILITY): return "low"
        if any(h in host for h in OFFICIAL_HINTS) or host.endswith("github.com"): return "high"
        return "medium"
