import json, secrets, time, threading, os
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
rooms={}; lock=threading.Lock()
class Handler(BaseHTTPRequestHandler):
 def reply(self,n,obj):
  self.send_response(n); self.send_header('Content-Type','application/json'); self.send_header('Access-Control-Allow-Origin','*'); self.send_header('Access-Control-Allow-Headers','Content-Type'); self.send_header('Access-Control-Allow-Methods','GET, POST, OPTIONS'); self.end_headers(); self.wfile.write(json.dumps(obj,ensure_ascii=False).encode())
 def do_GET(self):
  if self.path=='/health': self.reply(200,{'version':'V35.2','ok':True})
  else: self.reply(404,{'error':'Not found'})
 def do_OPTIONS(self): self.reply(200,{})
 def do_POST(self):
  try:
   size=int(self.headers.get('Content-Length','0'))
   if not 0<size<=4096: raise ValueError('Invalid request')
   d=json.loads(self.rfile.read(size)); now=time.time()
   if not isinstance(d,dict): raise ValueError('Invalid request')
   if self.path=='/health': return self.reply(200,{'version':'V35.2','ok':True})
   with lock:
    for c,r in list(rooms.items()):
     r['players']={k:v for k,v in r['players'].items() if now-v['seen']<90}
     if not r['players']: del rooms[c]
    code=str(d.get('code','')).strip().upper(); token=d.get('token'); action=self.path
    if action in ('/create','/join'):
     name=str(d.get('name','')).strip()[:24]
     if not name: raise ValueError('Хоч оруулна уу')
     if action=='/create':
      mode=d.get('mode')
      if mode not in ('1v1','3v3','5v5'): raise ValueError('Invalid mode')
      if len(rooms)>=100: raise ValueError('Сервер дүүрсэн')
      code=secrets.token_hex(3).upper()
      while code in rooms: code=secrets.token_hex(3).upper()
      rooms[code]={'mode':mode,'players':{}}
     r=rooms.get(code)
     if not r: raise ValueError('Өрөө олдсонгүй')
     if len(r['players'])>=2*int(r['mode'][0]): raise ValueError('Өрөө дүүрсэн')
     token=secrets.token_urlsafe(24);r['players'][token]={'name':name,'ready':False,'seen':now}
    else:
     r=rooms.get(code)
     if not r or not isinstance(token,str) or token not in r['players']: raise ValueError('Холболт дууссан')
     if action=='/leave': del r['players'][token]
     elif action in ('/ready','/status'):
      r['players'][token]['seen']=now
      if action=='/ready': r['players'][token]['ready']=True
     else: raise ValueError('Unknown action')
    result={'code':code,'mode':r['mode'],'players':[{'name':v['name'],'ready':v['ready']} for v in r['players'].values()]}
    if action in ('/create','/join'): result['token']=token
    if not r["players"]: rooms.pop(code,None)
   self.reply(200,result)
  except Exception as e: self.reply(400,{'error':str(e) or 'Invalid request'})
if __name__=='__main__': ThreadingHTTPServer((os.environ.get('HOST','0.0.0.0'),int(os.environ.get('PORT','8765'))),Handler).serve_forever()
