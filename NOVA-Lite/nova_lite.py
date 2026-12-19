#!/usr/bin/env python3
"""NOVA Lite: web UI on a loopback-only, ephemeral HTTP server."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import http.client
import json
from pathlib import Path
import re
import secrets
from urllib.parse import urlsplit
import webbrowser
import socket
import subprocess
from local_key import LocalKey
import openai_chat
import nova_updates
import ollama_local
import history_store
import dependencies
SESSION = secrets.token_hex(32)

BASE = Path(__file__).resolve().parent
LIMIT = 131072
import base64
import local_montage
import remote_delivery
import render_watch
import video_resume
from video_accounts import Accounts, ChooseSession

accounts = Accounts(render_watch, remote_delivery.HOSTS)
import threading

editing = threading.Lock()
recovery = {}
recovery_lock = threading.Lock()
delivery_lock = threading.Lock()
active_lock = threading.Lock()
active_delivery = {"stop": None, "started": False}
live_delivery = {}


def delivery_progress(line=None, *, active=True):
    with recovery_lock:
        if line is None:
            return dict(live_delivery)
        live_delivery.update(text=line, active=active)


def restore_video(kind):
    def progress(line, active=True):
        with recovery_lock:
            recovery[kind] = dict(text=line, active=active)

    try:
        if kind == "edit":
            with editing:
                path, report = local_montage.assemble(None, "Lite", None, progress)
                message = report + " · Films/" + path.parent.name + "/" + path.name
        else:
            with delivery_lock:
                result, prefix = video_resume.collect(render_watch, remote_delivery, accounts,
                                                      "Lite", "local", None, progress, restart=True)
            message = prefix + remote_delivery.report(result)
    except (local_montage.Stop, remote_delivery.Stop, render_watch.TrackingError) as exc:
        message = str(exc)
    except Exception:
        message = "Reprise impossible. Vérifie les fichiers ou l’onglet Chrome. Aucun nouvel envoi."
    progress(message, False)


def montage(data):
    if not isinstance(data, dict) or set(data) != {"clips"}:
        return 400, {"error": "Le montage local ne reçoit que les deux clips."}
    if not editing.acquire(False):
        return 409, {"error": "Montage déjà en cours. Aucun doublon lancé."}
    try:
        clips = data["clips"]
        max_b64 = 4 * ((local_montage.LIMIT + 2) // 3)
        if (not isinstance(clips, list) or len(clips) != 2 or
                any(not isinstance(clip, str) or not 1 <= len(clip) <= max_b64 for clip in clips)):
            return 422, {"error": "Choisis exactement deux vidéos de 16 Mio maximum chacune."}
        files = [base64.b64decode(item, validate=True) for item in clips]
        if any(not 1 <= len(item) <= local_montage.LIMIT for item in files):
            return 422, {"error": "Choisis exactement deux vidéos de 16 Mio maximum chacune."}
        path, report = local_montage.assemble(files, "Lite", None, lambda line: None)
        return 200, {"result": report + " · Films/" + path.parent.name + "/" + path.name}
    except local_montage.Stop as exc:
        return 422, {"error": str(exc)}
    except Exception:
        return 422, {"error": "Montage interrompu. Vérifie que tes clips sont lisibles et que FFmpeg est installé."}
    finally:
        editing.release()
ROUTERS = {'FreeLLMAPI': '31415', 'OmniRoute': '20128'}
LOCAL = re.compile(r"http://127\.0\.0\.1:(\d{1,5})/v1/?\Z")
def route(data, own_port):
    if not isinstance(data, dict) or data.get('provider') not in (*ROUTERS,'OpenAI','Ollama'):
        raise ValueError()
    m = LOCAL.fullmatch(data.get('url', ''))
    port = int(m[1]) if m else 0
    key, model, msgs = (data.get(x) for x in ('key', 'model', 'messages'))
    direct = data["provider"] == "OpenAI"
    local = data["provider"] == "Ollama"
    if local:
        if data.get("url") != ollama_local.URL or key != "":
            raise ValueError()
    elif direct:
        if data.get("url") != openai_chat.URL or model != openai_chat.MODEL:
            raise ValueError()
    elif str(port) != ROUTERS[data['provider']] or port == own_port:
        raise ValueError()
    if not local and key == '':
        key = LocalKey(data['provider']).read()
    if not local and (not isinstance(key,str) or not re.fullmatch(r'[!-~]{1,512}',key) or (not direct and key.startswith(('fm_', 'sk-proj-')))):
        raise ValueError()
    if not isinstance(model,str) or not re.fullmatch(r'[\w./:@+-]{1,160}',model):
        raise ValueError()
    if not isinstance(msgs,list) or not 1 <= len(msgs) <= 21 or msgs[-1].get('role')!='user':
        raise ValueError()
    if any(not isinstance(m,dict) or m.get('role') not in ('user','assistant')
           or not isinstance(m.get('content'),str) or not 1 <= len(m['content']) <= (14000 if m is msgs[-1] else 6000) for m in msgs):
        raise ValueError()
    if local:
        return ollama_local.respond(model,msgs)
    if key in model or any(key in m['content'] for m in msgs):
        raise ValueError()
    def fallback(status,payload):
        if data.get("localRelay") is True:
            return ollama_local.resume(msgs,data.get("preferred",""))
        return status,payload
    if direct:
        return openai_chat.respond(key,msgs)
    conn = http.client.HTTPConnection('127.0.0.1',port,timeout=60)
    try:
        request = {'model':model,'messages':msgs,'stream':False,'max_tokens':512}
        if data['provider']=='FreeLLMAPI' and model=='auto':
            request['max_tokens']=1024
        conn.request('POST','/v1/chat/completions',json.dumps(request),
                     {'Authorization':'Bearer '+key,'Content-Type':'application/json'})
        response = conn.getresponse()
        if response.status != 200:
            if response.status in (502,503,504) and data.get("localRelay") is True:
                return ollama_local.resume(msgs,data.get("preferred",""))
            hint = {401:'Clé du routeur refusée.',429:'Limite de requêtes ou quota atteint.',
                    503:'Service indisponible.',504:'Délai dépassé côté passerelle.'}
            return 502, {'upstreamStatus':response.status, 'error':f"Erreur API HTTP {response.status} · {hint.get(response.status,'Requête refusée par le service.')}"}
        result = json.loads(response.read(1048576))
        choice = result['choices'][0]
        truncated = choice.get('finish_reason') == 'length'
        answer = choice['message'].get('content')
        if not isinstance(answer,str) or not answer.strip():
            return 502, {'error':'Budget épuisé avant la réponse.' if truncated else 'Réponse API sans texte.'}
        payload = {'answer':answer.replace(key,'[clé masquée]'), 'truncated':truncated}
        def label(value):
            if isinstance(value,str) and key not in value and re.fullmatch(r'[A-Za-z0-9._:/@+-]{1,160}',value):
                return value
            return ''
        via = label(response.getheader('X-Routed-Via'))
        platform, _, served = via.partition('/')
        if not platform or not served:
            platform = label(response.getheader('X-Provider')) or label(result.get('provider'))
            served = label(response.getheader('X-Model')) or label(result.get('model'))
        payload.update(upstream=platform, servedModel='' if served.split(':')[0]=='auto' else served)
        return 200, payload
    except socket.timeout:
        return fallback(504, {'error': 'Délai local de 60 s dépassé en attente du routeur. Le secours peut ne pas avoir abouti. Aucun renvoi par NOVA.'})
    except (OSError,http.client.HTTPException):
        return fallback(502, {'error':'Routeur inaccessible.'})
    finally:
        conn.close()

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,status,body,mime='application/json'):
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)
    def valid_host(self):
        return self.headers.get('Host') == f'127.0.0.1:{self.server.server_port}'
    def do_GET(self):
        files={'/':('index.html','text/html'),'/app.js':('app.js','application/javascript'),'/style.css':('style.css','text/css')}
        item=files.get(self.path)
        if not self.valid_host() or not item:
            return self.reply(404,b'{}')
        self.reply(200,(BASE/item[0]).read_bytes(),item[1]+'; charset=utf-8')
    def do_POST(self):
        origin=f'http://127.0.0.1:{self.server.server_port}'
        if not self.valid_host() or self.path not in ('/chat','/config','/montage','/delivery','/history') or self.headers.get('Origin')!=origin or self.headers.get('X-Nova-Client')!=SESSION:
            return self.reply(403,b'{}')
        try:
            n=int(self.headers.get('Content-Length','0'))
            limit = 44 * 1024 * 1024 if self.path == '/montage' else LIMIT
            if not 1<=n<=limit or self.headers.get_content_type()!='application/json':
                raise ValueError()
            data=json.loads(self.rfile.read(n))
            if self.path == '/history':
                status,payload=200,history_store.handle(data)
            elif self.path == '/delivery':
                try:
                    source = data['provider']
                    if 'accountAction' in data:
                        try:
                            if data['accountAction'] == 'confirm':
                                result = dict(text=accounts.confirm(source, data['ticket'], data['alias']))
                            else:
                                result = accounts.update(data['accountAction'], source, data.get('alias', ''))
                        except ValueError as exc:
                            return self.reply(400, json.dumps(dict(error=str(exc))).encode())
                        return self.reply(200, json.dumps(result).encode())
                    link, prefix = data['link'], ""
                    if not delivery_lock.acquire(False):
                        return self.reply(409, json.dumps(dict(error="Suivi déjà actif. Aucun doublon lancé.")).encode())
                    try:
                        delivery_progress("Vérification du rendu dans Chrome…" if link == "" else "Réception du MP4…")
                        if link == "":
                            stop = threading.Event()
                            with active_lock:
                                active_delivery.update(stop=stop, started=False)

                            def begin():
                                # Atomique avec « Arrêter le suivi » : après ce point le transfert a commencé.
                                with active_lock:
                                    if stop.is_set():
                                        raise remote_delivery.Stop("Suivi arrêté avant le téléchargement. Rien n’a été reçu · rendu distant inchangé.")
                                    active_delivery["started"] = True
                            try:
                                result,prefix = video_resume.collect(render_watch,remote_delivery,accounts,
                                                                     "Lite","local",source,delivery_progress,
                                                                     auto=data.get('auto') is True,
                                                                     cancelled=stop.is_set, begin=begin)
                            finally:
                                with active_lock:
                                    active_delivery.update(stop=None, started=False)
                        else:
                            result=remote_delivery.recover(source,link,Path.home()/'Movies'/'NOVA-Lite',delivery_progress)
                        status,payload=200,dict(text=prefix+remote_delivery.report(result))
                    finally:
                        delivery_progress("",active=False)
                        delivery_lock.release()
                except ChooseSession as exc:
                    status,payload=409,dict(choice=exc.options, text=str(exc))
                except (remote_delivery.Stop,render_watch.TrackingError) as exc:
                    status,payload=400,dict(error=str(exc))
                except OSError:
                    status,payload=502,dict(error="Réception impossible. Aucun rendu relancé.")
            elif self.path == '/montage':
                status,payload=montage(data)
            elif self.path=='/config' and data.get('action')=='stopVideo':
                # Vise le suivi actif seulement ; aucune requête au fournisseur, rendu distant inchangé.
                with active_lock:
                    stop = active_delivery["stop"]
                    if stop is None:
                        status,payload=409,dict(text="Aucun suivi actif.")
                    elif active_delivery["started"]:
                        status,payload=409,dict(text="Téléchargement déjà commencé · il se termine. Rendu distant inchangé.")
                    else:
                        stop.set()
                        status,payload=200,dict(text="Arrêt du suivi demandé · rendu distant inchangé.")
            elif self.path=='/config' and data.get('action')=='forgetVideo':
                try:
                    with recovery_lock:
                        if recovery.get("watch", {}).get("active"):
                            raise ValueError()
                        video_resume.forget("Lite", "local")
                        recovery.pop("watch", None)
                    status,payload=200,dict(text="Suivi oublié · rendu distant inchangé.")
                except (ValueError, OSError):
                    status,payload=409,dict(text="Aucun suivi en attente ou suivi encore actif.")
            elif self.path=='/config' and data.get('action')=='deliveryStatus':
                status,payload=200,delivery_progress()
            elif self.path=='/config' and data.get('action')=='videoStatus':
                with recovery_lock:
                    status,payload=200,dict(recovery)
            elif self.path=='/config' and data.get('action')=='dependencies':
                status,payload=200,dependencies.status()
            elif self.path=='/config' and data.get('action')=='updates':
                status,payload=200,nova_updates.check("Lite",data.get("force") is True)
            elif self.path=='/chat':
                status,payload=route(data,self.server.server_port)
            elif data.get("provider")=="Ollama" and data.get("action")=="progress":
                status,payload=200,dict(text=ollama_local.progress)
            elif data.get("provider")=="Ollama" and data.get("action") in ("status","pull"):
                status,payload=200,ollama_local.inspect_models(data["action"]=="pull", requested=data.get("model",""))
            else:
                provider=data['provider']
                store=LocalKey(provider)
                action=data['action']
                if action=='save':
                    store.save(data['key'])
                elif action=='erase':
                    store.forget()
                elif action=='folder':
                    store.check()
                    if subprocess.call(['/usr/bin/open','-a','Finder',str(store.path.parent)]):
                        raise OSError()
                elif action!='status':
                    raise ValueError()
                try:
                    listening=False
                    if provider in ROUTERS:
                        with socket.create_connection(('127.0.0.1',int(ROUTERS[provider])),timeout=.3):
                            listening=True
                except OSError:
                    listening=False
                status,payload=200,dict(configured=bool(store.read()),listening=listening)
        except (ValueError,TypeError,AttributeError,KeyError,IndexError):
            status,payload=400,{'error':'Entrée invalide ou réponse inattendue. Vérifie que le routeur utilise une URL locale 127.0.0.1 et un modèle valide.'}
        except history_store.sqlite3.Error:
            status,payload=500,dict(error='Historique local indisponible.')
        except (OSError,http.client.HTTPException):
            if self.path in ('/config','/history'):
                return self.reply(500,json.dumps({'error':'Dossier privé inaccessible : vérifie les permissions.'}).encode())
            status,payload=502,{'error':'Connexion au routeur local impossible ou interrompue. Vérifie qu’il est démarré.'}
        self.reply(status,json.dumps(payload).encode())

if __name__=='__main__':
    with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
        url=f'http://127.0.0.1:{server.server_port}/'
        print(f'NOVA Lite : {url}',flush=True)
        print('Ferme ce terminal ou fais Ctrl+C pour arrêter NOVA Lite.',flush=True)
        for kind in ("edit", "watch"):
            if video_resume.pending("Lite", "local", kind):
                with recovery_lock:
                    recovery[kind] = dict(text="Vérification en cours…", active=True)
                threading.Thread(target=restore_video, args=(kind,), daemon=True).start()
        webbrowser.open(url+'#'+SESSION)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
