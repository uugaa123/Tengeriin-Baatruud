import math, json, secrets, time, threading, os
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
rooms={}; lock=threading.Lock()
class Handler(BaseHTTPRequestHandler):
 def reply(self,n,obj):
  self.send_response(n); self.send_header('Content-Type','application/json'); self.send_header('Access-Control-Allow-Origin','*'); self.send_header('Access-Control-Allow-Headers','Content-Type'); self.send_header('Access-Control-Allow-Methods','GET, POST, OPTIONS'); self.end_headers(); self.wfile.write(json.dumps(obj,ensure_ascii=False).encode())
 def do_GET(self):
  if self.path=='/health': self.reply(200,{'version':'V36.7','ok':True})
  else: self.reply(404,{'error':'Not found'})
 def do_OPTIONS(self): self.reply(200,{})
 def do_POST(self):
  try:
   size=int(self.headers.get('Content-Length','0'))
   if not 0<size<=4096: raise ValueError('Invalid request')
   d=json.loads(self.rfile.read(size)); now=time.time()
   if not isinstance(d,dict): raise ValueError('Invalid request')
   if self.path=='/health': return self.reply(200,{'version':'V36.7','ok':True})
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
     if r.get('start'): raise ValueError('Тоглолт эхэлсэн')
     if len(r['players'])>=2*int(r['mode'][0]): raise ValueError('Өрөө дүүрсэн')
     token=secrets.token_urlsafe(24);r['players'][token]={'name':name,'ready':False,'seen':now,'id':secrets.token_hex(6),'x':0.2 if not r['players'] else 0.8,'y':0.5,'hp':100,'energy':100,'cool':{},'regen':now,'mounted':False,'companion':False,'xp':0.0,'mountReward':False,'petReward':False}
    else:
     r=rooms.get(code)
     if not r or not isinstance(token,str) or token not in r['players']: raise ValueError('Холболт дууссан')
     if action=='/leave': del r['players'][token]; r.pop('start',None); r.pop('winner',None)
     elif action=='/skill':
      v=r['players'][token]; v['seen']=now
      if not r.get('start') or now<r['start'] or len(r['players'])!=2 or r.get('winner'): raise ValueError('Тоглолт бэлэн биш')
      k=str(d.get('skill')); rules={'0':(0,10,.8,.18),'1':(15,20,3,.28),'2':(20,0,5,0),'3':(30,30,7,.35)}
      if k not in rules: raise ValueError('Invalid skill')
      cost,power,delay,reach=rules[k]
      if v['energy']<cost or now<v['cool'].get(k,0): raise ValueError('Чадвар цэнэглэж байна')
      other=next(w for t,w in r['players'].items() if t!=token)
      if power and math.hypot(v['x']-other['x'],(v['y']-other['y'])/2)>reach: raise ValueError('Хэт хол байна')
      v['energy']-=cost; v['cool'][k]=now+delay
      if k=='2': v['hp']=min(100,v['hp']+20)
      else: other['hp']=max(0,other['hp']-power)
      if other['hp']==0: r['winner']=v['id']
     elif action=='/move':
      v=r['players'][token]; v['seen']=now
      if r.get('start',now+1)<=now and len(r['players'])==2 and not r.get('winner'):
       x,y=float(d['x']),float(d['y'])
       if not math.isfinite(x) or not math.isfinite(y): raise ValueError('Invalid position')
       nx=max(.03,min(.97,x));ny=max(.05,min(.95,y))
       v['xp']=min(700,v['xp']+min(0.18,math.hypot(nx-v['x'],(ny-v['y'])/2))*20);v['x']=nx;v['y']=ny
     elif action=='/animal':
      v=r['players'][token];v['seen']=now
      if not r.get('start') or now<r['start'] or r.get('winner') or len(r['players'])!=2: raise ValueError('Тоглолт бэлэн биш')
      kind=d.get('kind')
      if kind not in ('mounted','companion'): raise ValueError('Invalid animal')
      if not v[kind]:
       spots=[(645,290),(260,320)] if kind=='mounted' else [(155,105)]
       if not any(math.hypot(v['x']*800-x,v['y']*400-y)<77 for x,y in spots): raise ValueError('Амьтанд ойртоорой')
       reward='mountReward' if kind=='mounted' else 'petReward'
       if not v[reward]: v['xp']=min(700,v['xp']+10);v[reward]=True
      v[kind]=not v[kind]
     elif action in ('/ready','/status'):
      r['players'][token]['seen']=now
      if action=='/ready': r['players'][token]['ready']=True
     else: raise ValueError('Unknown action')
    if r['mode']=='1v1' and len(r['players'])==2 and all(v['ready'] for v in r['players'].values()): r.setdefault('start',now+3)
    if len(r['players'])!=2: r.pop('start',None)
    for v in r['players'].values():
     v['energy']=min(100,v['energy']+max(0,now-v['regen'])*4);v['regen']=now
    result={'code':code,'mode':r['mode'],'players':[{'name':v['name'],'ready':v['ready'],'id':v['id'],'x':v['x'],'y':v['y'],'hp':v['hp'],'energy':round(v['energy']),'cool':v['cool'],'mounted':v['mounted'],'companion':v['companion'],'xp':int(v['xp']),'level':min(15,1+int(v['xp']//50))} for v in r['players'].values()]}
    result.update(winner=r.get('winner'),start=r.get('start'),now=now,you=r['players'].get(token,{}).get('id'))
    if action in ('/create','/join'): result['token']=token
    if not r["players"]: rooms.pop(code,None)
   self.reply(200,result)
  except Exception as e: self.reply(400,{'error':str(e) or 'Invalid request'})
if __name__=='__main__': ThreadingHTTPServer((os.environ.get('HOST','0.0.0.0'),int(os.environ.get('PORT','8765'))),Handler).serve_forever()
