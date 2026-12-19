"""Observe a single Chrome job. No page clicks, submissions, reloads or model calls."""
import hashlib
import json
import re
import subprocess
import time

# Only this constant program is evaluated. Never interpolate DOM text or user input.
PROBE = r"""(() => {
 const p=PROVIDER;
 if(location.origin!==ORIGIN || (p==='kling' &&
    (location.pathname!=='/ai/video'||new URLSearchParams(location.search).get('model')!=='kling_4_5_preview')))return 'skip';
 if(!navigator.onLine)return 'offline';
 QUOTA_CHECK
 const rows=[];
 const attr=['data-job-id','data-generation-id','data-task-id'];
 function mediaLinks(root){
   const links=new Set();
   for(const node of root.querySelectorAll('a[href],video,source')){
     const link=node.href||node.currentSrc||node.src;
     if(!link||link.length>4096)continue;
     let u; try{u=new URL(link,location.href);}catch(_){continue;}
     if(u.origin===MEDIA && (/\.mp4$/.test(u.pathname)||
        (p==='soulx'&&u.pathname.endsWith('/playlist-file'))))links.add(u.href);
   }
   return [...links].slice(0,3);
 }
 if(p==='kling'){
   const marker=(why,n,busy)=>JSON.stringify([{id:'unconfirmed',busy,failed:false,links:[],unconfirmed:why,cards:n}]);
   const recognized=[];
   for(const card of document.querySelectorAll('div[id="container-grid"][class~="group/card"]')){
     const panel=card.querySelector(':scope > [id="action-panel"]');
     const model=panel?.querySelector(':scope > span:first-child');
     if(!model||!/^kling 4\.5 preview$/i.test((model.textContent||'').trim()))continue;
     const media=card.querySelector(':scope > .media');
     const state=card.getAttribute('data-status')||card.getAttribute('data-state')||'';
     const status=media?.querySelector(':scope > span');
     const busy=/^(queued|pending|running|processing|generating|in_progress|loading)$/i.test(state)||
        /^(generating|queued|processing|in progress)$/i.test((status?.textContent||'').trim())||
        !!media?.querySelector(':scope > [role=progressbar],:scope > [aria-busy=true]');
     const values=attr.map(a=>card.getAttribute(a)).filter(x=>x!==null);
     const good=values.filter(x=>/^[a-zA-Z0-9][a-zA-Z0-9._:-]{0,159}$/.test(x)&&!/^slot:/i.test(x));
     const invalid=values.some(x=>x.trim()!==''&&!good.includes(x));
     const conflicting=(good.length>0&&values.length!==good.length)||new Set(good).size>1;
     recognized.push({id:good[0]||'',busy,failed:/^(error|failed|cancelled|canceled)$/i.test(state),invalid:invalid||conflicting,
        links:media?mediaLinks(media):[]});
   }
   const ids=recognized.map(r=>r.id).filter(Boolean);
   if(recognized.some(r=>r.invalid)||new Set(ids).size!==ids.length)
     return marker('ambiguous',recognized.length,recognized.some(r=>r.busy));
   if(recognized.some(r=>!r.id))
     return marker('absent',recognized.length,recognized.some(r=>r.busy));
   return JSON.stringify(recognized.slice(0,100).map(({invalid,...r})=>r));
 }
 let cards=[...document.querySelectorAll(attr.map(a=>'['+a+']').join(','))];
 if(!cards.length && p!=='kling'){
   const outputs=p==='wan' ? document.querySelectorAll('.gradio-video:not(:has(input[type=file]))')
      : document.querySelectorAll(p==='soulx'?'#component-20':'#component-29');
   if(outputs.length===1 && outputs[0].id)cards=[outputs[0]];
 }
 for(const card of cards){
   const key=attr.map(a=>card.getAttribute(a)).find(Boolean);
   const id=key||('slot:'+performance.timeOrigin+':'+card.id);
   if(!/^[a-zA-Z0-9._:-]{1,160}$/.test(id))continue;
   const state=(card.getAttribute('data-status')||card.getAttribute('data-state')||'').toLowerCase();
   const busy=/^(queued|pending|running|processing|generating|in_progress|loading)$/.test(state)
     ||card.matches('[aria-busy=true]')||!!card.querySelector('[role=progressbar],.progress-bar,.eta-bar,[aria-busy=true]');
   const failed=/^(error|failed|cancelled|canceled)$/.test(state);
   rows.push({id,busy,failed,links:mediaLinks(card)});
 }
 return JSON.stringify(rows.slice(0,100));
})()"""


class TrackingError(ValueError):
    pass


class BrowserPending(TrackingError):
    """Chrome or the original embedded Space may still be restoring."""


SPACES = {
    "wan": "https://huggingface.co/spaces/zerogpu-aoti/wan2-2-fp8da-aoti-faster",
    "raccord": "https://huggingface.co/spaces/multimodalart/wan-2-2-first-last-frame",
    "soulx": "https://huggingface.co/spaces/Soul-AILab/SoulX-FlashHead",
}

# The Hub and its embedded Space have different origins. Never inspect a
# different tab or infer that the user is signed in from the Chrome profile.
HUB = r"""(() => {
 if(location.origin+location.pathname.replace(/\/$/,'')!==PAGE)return 'skip';
 if(!navigator.onLine || document.readyState==='loading')return 'offline';
 const nav=document.querySelector('header');
 if(!nav || nav.querySelector('a[href^="/login"]') ||
    !nav.querySelector('a[href^="/settings/"],a[href="/logout"],button[aria-label="User menu"],img[alt="User avatar"]'))return 'login';
 const frames=[...document.querySelectorAll('iframe')].filter(f=>f.src.startsWith(MEDIA+'/'));
 if(frames.length!==1)return 'frame';
 QUOTA_CHECK
 if(VERIFY || !SUPPORTED)return 'authenticated';
 const frame=frames[0], attr='data-nova-hf-sample';
 const tag='nova-hf-v1:'+crypto.randomUUID()+RECEIPT_SUFFIX;
 const receive=event=>{
   if(event.origin!==MEDIA || event.source!==frame.contentWindow || event.data?.nova!==tag)return;
   removeEventListener('message',receive);
   if(frame.getAttribute(attr)!==tag)return;
   const rows=event.data.rows;
   if(rows==='ambiguous'||rows==='unreadable'){
     frame.setAttribute(attr,tag+'|'+rows);
     return;
   }
   if(!Array.isArray(rows)||rows.length>1)return;
   const raw=JSON.stringify(rows);
   if(raw.length<=8192)frame.setAttribute(attr,tag+'|'+raw);
 };
 frame.setAttribute(attr,tag);
 addEventListener('message',receive);
 setTimeout(()=>{
   removeEventListener('message',receive);
   if(frame.getAttribute(attr)?.startsWith(tag))frame.removeAttribute(attr);
 },4000);
 frame.contentWindow.postMessage(tag,MEDIA);
 return tag;
})()"""


QUOTA_CHECK = r"""if([...document.querySelectorAll('[role=alert]')].some(el=>
 el.getClientRects().length && /(?:zerogpu |generation |daily )?quota (?:has been )?(?:exceeded|exhausted)|exceeded (?:your )?(?:zerogpu |daily )?quota|insufficient credits|quota épuisé/i.test(el.innerText)))return 'quota';"""
HUB = HUB.replace("QUOTA_CHECK", QUOTA_CHECK)
PROBE = PROBE.replace("QUOTA_CHECK", QUOTA_CHECK)


class Quota(TrackingError):
    pass


def config(provider, hosts):
    host = hosts[provider]
    if provider in SPACES:
        page = SPACES[provider]
        return page, (HUB.replace("PAGE", json.dumps(page)).replace("MEDIA", json.dumps("https://"+host))
                      .replace("SUPPORTED", json.dumps(provider in ("wan", "soulx"))))
    origin = "https://higgsfield.ai"
    program = (PROBE.replace("PROVIDER", json.dumps(provider))
               .replace("ORIGIN", json.dumps(origin)).replace("MEDIA", json.dumps("https://"+host)))
    return origin, program


def _user_chrome():
    """Only the current user's ordinary Chrome. Never launch another browser."""
    import os
    try:
        ids = subprocess.run(["/usr/bin/pgrep", "-u", str(os.getuid()), "-x", "Google Chrome"],
                             capture_output=True, text=True, timeout=3).stdout.split()
        candidates = []
        for pid in ids:
            if not pid.isdigit():
                continue
            args = subprocess.run(["/bin/ps", "-p", pid, "-o", "args="],
                                  capture_output=True, text=True, timeout=3).stdout.strip()
            if ("/Google Chrome.app/Contents/MacOS/Google Chrome" in args
                    and not any(flag in args for flag in
                                ("--user-data-dir", "--enable-automation", "--headless", "--guest"))):
                candidates.append(int(pid))
        if len(candidates) == 1:
            return candidates[0]
    except (OSError, subprocess.SubprocessError):
        pass
    raise BrowserPending("Ouvre une fenêtre Chrome standard de ton profil au premier plan.")


def chrome(origin, program, target=None, *, tab_only=False, verify=False, active=False, focus=False,
           restore=None, receipt=None):
    if receipt is not None and (origin not in (SPACES["wan"], SPACES["soulx"])
                                or not re.fullmatch("[0-9a-f]{32}", receipt)):
        raise TrackingError("Référence locale invalide.")
    if program:
        program = program.replace("RECEIPT_SUFFIX", json.dumps(":"+receipt if receipt else ""))
    if restore and (origin not in (SPACES["wan"], SPACES["soulx"])
                    or not re.fullmatch("[0-9a-f]{64}", restore)):
        raise TrackingError("Identité de reprise invalide.")
    if focus and not (target and tab_only):
        raise TrackingError("Onglet associé requis.")
    pid = _user_chrome()
    if target is not None:
        route, sep, tab_id = str(target).partition(":")
        if route != str(pid) or not sep or not tab_id.isdigit():
            raise BrowserPending("Session Chrome remplacée. Suivi arrêté.")
    else:
        tab_id = ""
    prefix = origin + ("/ai/video?" if origin == "https://higgsfield.ai" else "")
    if tab_only and verify:
        raise TrackingError("Vérification du compte impossible.")
    program = program.replace("VERIFY", json.dumps(bool(verify))) if program else program
    script = f'''const app=Application({pid}), target={json.dumps(tab_id)}, restore={json.dumps(restore)}, receipt={json.dumps(receipt)};
const focus={json.dumps(focus)}, active={json.dumps(active)}, prefix={json.dumps(prefix)}, probe={json.dumps(None if tab_only else program)};
''' + """
(function(){
 let found='';
 for(const w of app.windows()){
   if(w.mode()==='normal'){
     for(const tab of (active?[w.activeTab()]:w.tabs())){
       const id=String(tab.id());
       if(target && id!==target)continue;
       const u=(tab.url()||'').split('#')[0];
       if(prefix.endsWith('?')){
         if(!u.startsWith(prefix)||!u.split('?')[1].split('&').includes('model=kling_4_5_preview'))continue;
       }else if(u.split('?')[0].replace(/[/]$/,'')!==prefix)continue;
       if(focus){
         const index=w.tabs().findIndex(t=>String(t.id())===target);
         if(index<0)return '';
         w.activeTabIndex=index+1;
         w.index=1;
         app.activate();
         if(String(app.windows[0].activeTab().id())!==target)return '';
       }
       let answer=probe===null?'[]':tab.execute({javascript:probe});
       if(/^nova-hf-v1:[0-9a-f-]{36}(?::[a-f0-9]{32})?$/.test(answer)){
         const tag=answer;
         const readFrame = function(key,page){
           if(location.origin+location.pathname.replace(/[/]$/,'')!==page)return 'frame';
           const attr='data-nova-hf-sample';
           for(const frame of document.querySelectorAll('iframe')){
             const value=frame.getAttribute(attr)||'';
             if(value.startsWith(key+'|')){
               frame.removeAttribute(attr);
               return value.slice(key.length+1, key.length+8194);
             }
           }
           return '';
         };
         const query='('+readFrame.toString()+')('+JSON.stringify(tag)+','+JSON.stringify(prefix)+')';
         answer='';
         for(let n=0;n<12&&!answer;n++){
           delay(0.1);
           answer=tab.execute({javascript:query});
         }
         if(!answer)answer='no-observer';
       }
       if(answer==='skip')continue;
       if(restore || receipt){
         let rows;
         try{rows=JSON.parse(answer);}catch(_){continue;}
         if(!Array.isArray(rows)||rows.length!==1||!rows[0])continue;
         if(!(restore && rows[0].durable===restore || receipt && rows[0].receipt===receipt))continue;
       }
       if(found)return 'ambiguous';
       found=id+'|'+answer;
     }
   }
   if(!target&&!restore&&!receipt)break;
 }
 return found;
})()"""
    try:
        proc = subprocess.run(["/usr/bin/osascript","-l","JavaScript","-"], input=script, capture_output=True,
                              text=True, timeout=8)
    except subprocess.TimeoutExpired:
        return None
    if proc.returncode:
        if "(12)" in proc.stderr and "javascript" in proc.stderr.lower():
            raise TrackingError("Chrome bloque JavaScript via Apple Events. Suivi automatique indisponible. Le lien MP4 manuel reste utilisable.")
        raise BrowserPending("Lecture Chrome indisponible (automatisation ou JavaScript via Apple Events). Utilise le lien direct.")
    raw = proc.stdout.strip()
    if raw == "ambiguous":
        raise TrackingError("Plusieurs onglets possibles. Utilise le lien direct.")
    if "|" not in raw:
        return None
    tab, answer = raw.split("|",1)
    if answer == "quota":
        raise Quota("Quota épuisé. Aucun nouvel envoi.")
    if answer == "login":
        raise TrackingError("Connexion Hugging Face non confirmée. Vérifie ton compte dans cet onglet.")
    if answer == "frame":
        raise TrackingError("Générateur intégré non identifié. Aucun envoi.")
    if answer == "authenticated" and verify and target:
        return f"{pid}:{tab}", []
    if answer == "authenticated":
        raise TrackingError("Space intégré : suivi interne indisponible. Utilise le lien MP4 du rendu existant.")
    if answer == "no-observer":
        raise BrowserPending("Suivi HF absent ou lent. Active NOVA · Suivi Wan et SoulX dans ce profil avant le prochain rendu. Ne recharge pas un rendu en cours.")
    if answer in ("ambiguous", "unreadable"):
        raise TrackingError("Sortie vidéo intégrée ambiguë ou illisible. Aucun nouvel envoi.")
    if answer == "offline":
        return None
    try:
        rows = json.loads(answer)
        if origin in (SPACES["wan"], SPACES["soulx"]) and not tab_only:
            if not isinstance(rows, list) or len(rows) > 1:
                raise ValueError()
            for row in rows:
                if (not isinstance(row, dict) or not re.fullmatch(r"hf:[0-9a-f-]{36}", str(row.get("id")))
                        or not isinstance(row.get("busy"), bool) or not isinstance(row.get("failed"), bool)
                        or not isinstance(row.get("links"), list) or len(row["links"]) > 1
                        or not isinstance(row.get("previous", []), list) or len(row.get("previous", [])) > 8
                        or ("durable" in row and not re.fullmatch("[a-f0-9]{64}", str(row["durable"])))
                        or ("receipt" in row and not re.fullmatch("[a-f0-9]{32}", str(row["receipt"])))
                        or (row.get("cached") and (not receipt or row.get("receipt") != receipt))
                        or any(not isinstance(link, str) or len(link) > 4096
                               for link in row["links"] + row.get("previous", []))):
                    raise ValueError()
        return f"{pid}:{tab}", rows
    except ValueError:
        raise TrackingError("État du rendu illisible.") from None


def open_portal(provider, hosts, *, status=False):
    origin, _ = config(provider, hosts)
    url = origin + ("/ai/video?model=kling_4_5_preview" if provider=="kling" else "")
    pid = _user_chrome()
    script = f'''const app=Application({pid}), url={json.dumps(url)}, origin={json.dumps(origin)};
''' + """
(function(){
 const wins=app.windows();
 if(!wins.length || wins[0].mode()!=='normal')return 'closed';
 let hit=-1, elsewhere=false;
 for(let i=0;i<wins.length;i++){
   const tabs=wins[i].tabs();
   for(let j=0;j<tabs.length;j++){
     const u=(tabs[j].url()||'').split('#')[0];
     if(origin==='https://higgsfield.ai'){
       if(!u.startsWith(origin+'/ai/video?') ||
          !u.split('?')[1].split('&').includes('model=kling_4_5_preview'))continue;
     }else if(u.split('?')[0].replace(/[/]$/,'')!==origin)continue;
     if(i){elsewhere=true;continue;}
     if(hit!==-1)return 'ambiguous';
     hit=j;
   }
 }
 const win=wins[0], opened=hit===-1;
 if(hit===-1){
   if(elsewhere)return 'elsewhere';
   win.tabs.push(app.Tab({url:url}));
   hit=win.tabs.length-1;
 }
 win.activeTabIndex=hit+1;
 const id=String(win.tabs[hit].id());
 app.activate();
 return (opened?'opened:':'reused:')+id;
})()"""
    try:
        answer = subprocess.run(["/usr/bin/osascript","-l","JavaScript","-"],input=script,capture_output=True,
                                text=True,timeout=12,check=True).stdout.strip()
    except (OSError,subprocess.SubprocessError):
        raise TrackingError("Ouverture Chrome non confirmée.") from None
    if answer=="ambiguous":
        raise TrackingError("Plusieurs onglets possibles. Aucun suivi lancé.")
    if answer=="elsewhere":
        raise TrackingError("Place la fenêtre Chrome du rendu au premier plan puis relance /video.")
    action, _, answer = answer.partition(":")
    if action not in {"opened","reused"} or not (answer.isascii() and answer.isdigit()):
        raise TrackingError("Ouvre ton profil Chrome avant /video.")
    token = f"{pid}:{answer}"
    return (token, action) if status else token


def follow(provider, hosts, notify, *, read=chrome, pause=time.sleep, auto=False,
           cancelled=lambda:False, bound=None, checkpoint=None, saved=None):
    if provider not in hosts:
        raise TrackingError("Fournisseur inconnu.")
    params = config(provider, hosts)
    def fingerprint(value):
        return hashlib.sha256(value.encode()).hexdigest()

    initial_tab = saved["tab"] if saved else bound or (open_portal(provider,hosts) if auto else None)
    pinned = None
    old = set()
    interrupted = False
    durable = None
    receipt = None
    restoring = False
    end = time.monotonic()+300
    if saved:
        durable = saved.get("durable") if provider in ("wan", "soulx") else None
        receipt = saved.get("receipt") if provider in ("wan", "soulx") else None
        deadline = saved["retain"] if durable or receipt else saved["expires"]
        remaining = deadline - time.time()
        if (durable or receipt) and remaining <= 86400:
            remaining = min(300, remaining)
        if not 0 < remaining <= 300 or not re.fullmatch(r"[0-9]+:[0-9]+", initial_tab):
            raise TrackingError("Suivi expiré ou onglet inconnu. Aucun nouvel envoi.")
        end = time.monotonic() + remaining
        pinned = (initial_tab, saved["identity"])
        restoring = bool(durable or receipt)
        old.update(saved["old"])
        interrupted = True
    while time.monotonic()<end:
        if cancelled():
            raise TrackingError("Suivi arrêté. Rendu distant inchangé.")
        try:
            if restoring:
                sample = read(*params, restore=durable, **({"receipt":receipt} if receipt else {}))
            else:
                sample = read(*params, target=initial_tab) if initial_tab else read(*params)
        except BrowserPending:
            if not (durable or receipt):
                raise
            restoring = True
            sample = None
        except Quota:
            if pinned:
                raise TrackingError("Quota signalé après démarrage. Rendu conservé, aucun renvoi.") from None
            raise
        if sample is None:
            if not pinned and not auto:
                raise TrackingError("Ouvre le rendu en cours dans Chrome (page complète Hugging Face ou Kling 4.5).")
            interrupted = True
            if durable or receipt:
                restoring = True
            notify("Rouvre le Space dans le profil Chrome d’origine · recherche du même rendu…"
                   if restoring else "Connexion interrompue · attente du même rendu…")
        else:
            tab, rows = sample
            if provider == "kling" and any(isinstance(r, dict) and r.get("unconfirmed") for r in rows):
                why = next(r["unconfirmed"] for r in rows if isinstance(r, dict) and r.get("unconfirmed"))
                raise TrackingError(
                    "Carte Kling repérée, identité du rendu non confirmée"
                    + (" (identifiants ambigus)" if why == "ambiguous" else " (aucun identifiant stable dans la page)")
                    + ". Suivi et téléchargement automatiques refusés, rien n'est envoyé ni annulé chez Higgsfield. "
                    "Option : colle le lien direct MP4 du rendu terminé dans « Lien direct MP4 facultatif ».")
            if pinned is None:
                if initial_tab is not None and initial_tab != tab:
                    raise TrackingError("Onglet remplacé. Suivi arrêté.")
                initial_tab = tab
                active = [r for r in rows if r["busy"] and not r["failed"]]
                if not active and auto:
                    old.update(fingerprint(link) for row in rows for link in row["links"])
                    notify(("Suivi rétabli" if interrupted else "Chrome connecté")+" · en attente du rendu · 5 min maximum")
                    pause(2)
                    continue
                if len(active)!=1:
                    raise TrackingError("Un seul rendu en cours doit être identifiable. Sinon, utilise le lien direct.")
                identity = active[0]["id"]
                if provider in ("wan", "soulx"):
                    durable = active[0].get("durable")
                    receipt = active[0].get("receipt")
                    old.update(fingerprint(link) for link in active[0].get("previous", []))
                pinned = (tab, fingerprint(identity))
                old.update(fingerprint(link) for row in rows for link in row["links"])
                if checkpoint and identity and not identity.startswith("slot:") and len(old) <= 4096:
                    checkpoint(provider=provider, tab=tab, identity=pinned[1], old=sorted(old),
                               durable=durable, receipt=receipt, retain=time.time()+86400,
                               expires=time.time() + end - time.monotonic())
                elif checkpoint:
                    notify("Identifiant non durable · garde NOVA ouverte pour ce rendu.")
            if durable or receipt:
                matches = [r for r in rows if (durable and r.get("durable") == durable)
                           or (receipt and r.get("receipt") == receipt)]
                if not matches and not restoring:
                    restoring = True
                    notify("Identité à vérifier · recherche du rendu initial uniquement…")
                    pause(2)
                    continue
                if not matches and not rows:
                    restoring = True
                    pause(2)
                    continue
                if len(matches) == 1:
                    initial_tab = tab
                    restoring = False
            else:
                matches = [r for r in rows if (tab,fingerprint(r["id"])) == pinned]
            if len(matches)!=1 or matches[0]["failed"]:
                raise TrackingError("Rendu perdu, différent ou en erreur. Aucun nouvel envoi.")
            row = matches[0]
            if not row["busy"]:
                fresh = {link for link in row["links"] if fingerprint(link) not in old}
                if len(fresh)>1:
                    raise TrackingError("Plusieurs résultats possibles. Utilise le lien direct.")
                if fresh:
                    if row.get("cached"):
                        notify("MP4 retrouvé grâce au suivi local du profil Chrome…")
                    return fresh.pop(), interrupted
            detail = " · identifiant repéré, reprise possible si le Space le conserve" if durable else (
                " · garde Chrome ouvert jusqu’au MP4 · repère local actif" if receipt else
                " · garde cet onglet ouvert" if provider in ("wan","soulx") else "")
            notify(("Suivi rétabli · même rendu" if interrupted else "Rendu en cours · suivi Chrome")+detail)
        pause(2)
    if durable or receipt:
        raise BrowserPending("Suivi en pause · rouvre le Space puis NOVA dans les 24 h du départ. Aucun nouvel envoi.")
    raise TrackingError("Suivi expiré après 5 minutes. Aucun nouvel envoi.")
