"""Live, opt-in context probe. Synthetic input only."""
import argparse, json, secrets, time
import gateway, httpx

def probe(limit):
    key = gateway.credential()
    for n in (8192, 131072, 1048576, 4100000):
        if n>limit: break
        markers=[secrets.token_hex(4) for _ in range(3)]
        body=(' x'*(n//2)).join(f'\nMARKER {x}\n' for x in markers)
        t=time.time()
        try:
            r=httpx.post(gateway.URL,headers={'Authorization':'Bearer '+key},trust_env=False,timeout=420,
                json={'model':gateway.MODEL,'max_tokens':1200,'messages':[{'role':'user','content':body+'\nList the three MARKER values in order. Only values.'}]})
            d=r.json() if r.is_success else {}
            answer=d.get('choices',[{}])[0].get('message',{}).get('content') or ''
            pos=[answer.find(x) for x in markers]
            count=d.get('usage',{}).get('prompt_tokens')
            print(json.dumps(dict(target=n,http=r.status_code,actual=count,output=d.get('usage',{}).get('completion_tokens'),
                found=sum(i>=0 for i in pos),ordered=min(pos)>=0 and pos==sorted(pos),seconds=round(time.time()-t,1))),flush=True)
            if not r.is_success or not count or count>n*1.1: break
        except Exception as exc:
            print(type(exc).__name__,flush=True)
            break

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--live-up-to',type=int,required=True)
    probe(p.parse_args().live_up_to)
