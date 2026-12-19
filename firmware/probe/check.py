import asyncio, time
from aioesphomeapi import APIClient
async def main():
    c=APIClient("127.0.0.1",16053,None); await c.connect(login=True)
    ents,svcs=await c.list_entities_services()
    k={e.name:e.key for e in ents}; st=svcs[0]
    print("action",st.name,[a.name for a in st.args],st.supports_response)
    ev=[]; q=asyncio.Queue()
    def on(s): ev.append(s); q.put_nowait((s.service,s.is_event,dict(s.data),time.monotonic()))
    c.subscribe_service_calls(on)
    logs=[]
    c.subscribe_logs(lambda m: logs.append((time.monotonic(),m.message.decode())), log_level=5)
    await asyncio.sleep(.3)
    n=lambda s: sum(s in m for _,m in logs)
    async def status(i,s):
        r=await c.execute_service(st,{"id":i,"status":s},return_response=False); return r.success,r.error_message
    async def tts():
        c.button_command(k["tts"]); return await asyncio.wait_for(q.get(),1)
    def check(name,ok): print("OK  " if ok else "FAIL",name)
    a=await tts(); i=a[2]["id"]
    check("Hinweg Ereignis+id+url", a[0]=="esphome.voiceport_tts" and a[1] and len(i)==16 and a[2]["url"].endswith("probe.flac") and set(a[2])=={"id","url"})
    check("unbekannter Status abgelehnt",await status(i,"foo")==(False,"unknown_status"))
    check("accepted angenommen",(await status(i,"accepted"))[0])
    check("playing angenommen",(await status(i,"playing"))[0])
    check("fremde id abgelehnt",await status("0"*16,"finished")==(False,"unknown_id"))
    c.button_command(k["stop"]); s=await asyncio.wait_for(q.get(),1)
    check("Stopp mit gleicher id", s[0]=="esphome.voiceport_stop" and s[2]=={"id":i})
    check("finished angenommen",(await status(i,"stopped"))[0]); await asyncio.sleep(.1)
    check("genau eine Freigabe",n("release")==1)
    check("zweite Meldung abgelehnt",await status(i,"finished")==(False,"unknown_id"))
    c.button_command(k["stop"]); await asyncio.sleep(.3); check("Stopp ohne Auftrag sendet nichts",q.empty())
    b=await tts(); await asyncio.sleep(1.2); check("vor Annahmefrist keine Freigabe",n("release")==1)
    await asyncio.sleep(.6); check("Timeout ohne Antwort",n("finished: timeout")==1 and n("release")==2)
    check("verspaetete Meldung abgelehnt",await status(b[2]["id"],"playing")==(False,"unknown_id"))
    d=await tts(); await status(d[2]["id"],"playing"); await asyncio.sleep(2.5); check("Wiedergabefrist laeuft",n("release")==2)
    await asyncio.sleep(.8); check("Timeout nach playing",n("finished: timeout")==2 and n("release")==3)
    g=await tts(); await status(g[2]["id"],"accepted"); await asyncio.sleep(1.7); check("accepted verlaengert Frist",n("release")==3)
    await asyncio.sleep(.6); check("Timeout nach accepted",n("release")==4)
    g=await tts(); await status(g[2]["id"],"playing"); c.button_command(k["stop"]); await asyncio.wait_for(q.get(),1); await asyncio.sleep(1.8); check("Stopp ohne Antwort: kurze Frist",n("release")==5)
    e=await tts(); c.button_command(k["tts"]); x=await asyncio.wait_for(q.get(),1); f=await asyncio.wait_for(q.get(),1)
    check("neuer Auftrag stoppt alten zuerst",x[0]=="esphome.voiceport_stop" and x[2]=={"id":e[2]["id"]} and f[0]=="esphome.voiceport_tts")
    check("neue id ersetzt alte",e[2]["id"]!=f[2]["id"] and (await status(e[2]["id"],"finished"))==(False,"unknown_id"))
    check("Fehlerstatus beendet",(await status(f[2]["id"],"error"))[0]); await asyncio.sleep(.1); check("Freigabe nach Fehler",n("release")==6)
    await c.disconnect()
asyncio.run(asyncio.wait_for(main(),50))
