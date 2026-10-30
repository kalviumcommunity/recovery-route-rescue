"""Protected local-only app-process failover and snapshot restore simulation."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from multiprocessing import Process, Pipe
from pathlib import Path
from urllib.request import urlopen
from urllib.error import URLError, HTTPError
from datetime import datetime
import json, time, threading
from support import ROOT, load, require

NOTES = load('fixtures/acknowledged.json')['notes']


def app(identity, pipe):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_): pass
        def do_GET(self):
            if self.path not in ('/health', '/notes'):
                self.send_error(404); return
            body = json.dumps({'replica': identity, 'notes': NOTES}).encode()
            self.send_response(200); self.end_headers(); self.wfile.write(body)
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    pipe.send(server.server_port); pipe.close()
    server.serve_forever()


def get(url):
    with urlopen(url, timeout=0.3) as response:
        return json.load(response)


def restore():
    cfg = load('ops/restore.json')
    require(cfg['snapshot'] == 'fixtures/backup-new.json', 'Latest valid snapshot is backup-new.json (see timestamps).')
    require(cfg['destination'] == 'scratch/restored.json', 'Restore only into scratch/restored.json; never overwrite source/live data.')
    expected = load('fixtures/acknowledged.json')
    backup = load(cfg['snapshot'])
    require(cfg['expected_ids'] == [n['id'] for n in expected['notes']], 'Verify all three acknowledged IDs in documented order.')
    require(cfg['verify_contents'] is True, 'Exact content comparison must be enabled.')
    start = time.monotonic()
    dest = ROOT / cfg['destination']; dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(backup['notes']))
    restored = json.loads(dest.read_text())
    require(restored == expected['notes'], 'Restored note IDs/content differ from acknowledged baseline.')
    rpo = (datetime.fromisoformat(expected['failure_at'].replace('Z','+00:00')) -
           datetime.fromisoformat(backup['captured_at'].replace('Z','+00:00'))).total_seconds()
    elapsed = time.monotonic() - start
    print('Snapshot:', cfg['snapshot'], 'captured_at='+backup['captured_at'])
    print('Restored:', ','.join(n['id'] for n in restored), 'exact_contents=True')
    print(f'Snapshot age at supplied failure={rpo:.0f}s; restore_elapsed={elapsed:.4f}s')
    print('RPO target=0s of acknowledged-note loss; RTO target=10s for this local restore.')
    require(rpo == 0 and elapsed <= 10, 'Restore exceeds fixed recovery targets.')
    result = dict(snapshot=cfg['snapshot'], restored_ids=[n['id'] for n in restored],
                  exact_contents=True, snapshot_age_seconds=rpo, acknowledged_notes_lost=0,
                  restore_seconds=elapsed, rpo_target_seconds=0, rto_target_seconds=10)
    out=ROOT/'evidence';out.mkdir(exist_ok=True)
    (out/'restore-result.json').write_text(json.dumps(result,indent=2))
    return result


def failover():
    cfg = load('ops/failover.json')
    require(cfg == dict(primary='app1',secondary='app2',health_path='/health',interval_seconds=0.1),
            'Use app1 primary, app2 survivor, /health, interval_seconds=0.1 per contract.')
    processes = []; proxy = None; thread = None; stop = threading.Event()
    state = {'active':None}; lock=threading.Lock()
    ports={}
    try:
        for identity in ('app1','app2'):
            parent, child = Pipe()
            proc=Process(target=app,args=(identity,child));proc.start();processes.append(proc)
            require(parent.poll(5), 'Replica startup timed out; report environment failure.')
            ports[identity]=parent.recv();parent.close()
        def choose():
            chosen=None
            for identity in (cfg['primary'],cfg['secondary']):
                try:
                    get(f'http://127.0.0.1:{ports[identity]}'+cfg['health_path'])
                    chosen=identity;break
                except (OSError,URLError,HTTPError): pass
            with lock: state['active']=chosen
        def watch():
            while not stop.is_set():
                choose();stop.wait(cfg['interval_seconds'])
        class Proxy(BaseHTTPRequestHandler):
            def log_message(self,*_): pass
            def do_GET(self):
                with lock: selected=state['active']
                if selected is None:
                    self.send_error(503);return
                try: payload=get(f'http://127.0.0.1:{ports[selected]}'+self.path)
                except (OSError,URLError,HTTPError):
                    self.send_error(503);return
                self.send_response(200);self.end_headers();self.wfile.write(json.dumps(payload).encode())
        choose()
        proxy=ThreadingHTTPServer(('127.0.0.1',0),Proxy)
        threading.Thread(target=proxy.serve_forever,daemon=True).start()
        thread=threading.Thread(target=watch,daemon=True);thread.start()
        url=f'http://127.0.0.1:{proxy.server_port}/notes'
        baseline=get(url)
        require(baseline['replica']=='app1' and baseline['notes']==NOTES,'Initial baseline incorrect.')
        print('Client URL (unchanged):',url,flush=True)
        print('Baseline: app1 and app2 healthy; initial route=app1; acknowledged=s1,s2,s3',flush=True)
        start=time.monotonic();print('Failure-command start:',datetime.now().astimezone().isoformat(),flush=True)
        processes[0].terminate();processes[0].join(timeout=2)
        require(not processes[0].is_alive(),'Failed app1 still running.')
        consecutive=0;stable_start=None;recovery=None;rows=[]
        # Five-second observation: later errors reset proof, rather than stopping at first HTTP 200.
        while time.monotonic()-start < 5:
            elapsed=time.monotonic()-start
            try:
                response=get(url)
                require(response['replica']=='app2' and response['notes']==NOTES,'Survivor/data mismatch.')
                if consecutive==0: stable_start=elapsed
                consecutive+=1
                if consecutive>=5 and recovery is None: recovery=stable_start
                status='200 app2 exact_notes=True'
            except (OSError,URLError,HTTPError,ValueError) as exc:
                consecutive=0;stable_start=None;recovery=None;status='ERROR '+str(exc)
            rows.append(dict(elapsed_seconds=round(elapsed,4),status=status))
            print(f'+{elapsed:.3f}s {status}',flush=True)
            time.sleep(0.5)
        require(recovery is not None and consecutive>=5 and recovery<=10,'Stable recovery not proved within 10s target.')
        require(processes[1].is_alive() and not processes[0].is_alive(),'Failure scope changed.')
        result=dict(client_url=url, recovery_seconds=recovery, rto_target_seconds=10,
                    rpo_target_seconds=0,acknowledged_notes_lost=0,exact_contents=True,
                    app1_down=True,app2_alive=True,observation_seconds=5,probes=rows,
                    scope='app1 process only; app2/proxy/memory baseline remain available')
        out=ROOT/'evidence';out.mkdir(exist_ok=True)
        (out/'failover-result.json').write_text(json.dumps(result,indent=2))
        print(f'FAILOVER PASS recovery_seconds={recovery:.4f} lost_acknowledged_notes=0 app1_down=True',flush=True)
        print('Local replicas use preseeded identical read-only data, NOT database replication or regional DR.',flush=True)
        return result
    finally:
        stop.set()
        if thread:thread.join(timeout=2)
        if proxy:proxy.shutdown();proxy.server_close()
        for proc in processes:
            if proc.is_alive():proc.terminate()
            proc.join(timeout=2)


if __name__=='__main__':
    from support import main
    raise SystemExit(main(dict(failover=failover,restore=restore)))
