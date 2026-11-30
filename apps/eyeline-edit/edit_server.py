# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "soundfile", "imageio-ffmpeg"]
# ///
"""Eyeline Edit: review and fine-tune the cut of an Eyeline project, then export it. macOS and Windows.

    uv run edit_server.py [project folder] [port]      then open http://localhost:5320

Without a project folder it opens the last one, or shows a picker.
"""
import hashlib, math, json, re, subprocess, sys, threading, time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import numpy as np, soundfile as sf

import project as P

ROOT = Path(__file__).resolve().parent
args = [a for a in sys.argv[1:] if not a.isdigit()]
PORT = next((int(a) for a in sys.argv[1:] if a.isdigit()), 5320)

state = {"project": None, "audio": {}, "words": {}}
lock = threading.Lock()


def plan_snapshot(proj):
    path = proj.edit / "plan.json"
    raw = path.read_bytes() if path.exists() else b"[]"
    revision = '"' + hashlib.sha256(str(proj.path).encode() + raw).hexdigest() + '"'
    return raw, revision


def valid_plan(data, proj):
    if not isinstance(data, list):
        return False
    for c in data:
        if not isinstance(c, dict) or c.get("take") not in proj.takes:
            return False
        a, b = c.get("cutIn"), c.get("cutOut")
        if any(not isinstance(v, (float, int)) or isinstance(v, bool) or not math.isfinite(v) for v in (a, b)):
            return False
        if not 0 <= a < b <= sf.info(str(proj.take_audio(c["take"]))).duration + 0.05:
            return False
    return True


def open_project(path):
    proj = P.Project(path)
    audio, words = {}, {}
    for k in proj.takes:
        audio[k] = load16k(proj, k)
        words[k] = proj.words(k)
    with lock:
        state.update(project=proj, audio=audio, words=words)
    return proj


def load16k(proj, take):
    """The take's audio at 16 kHz for waveforms and envelopes, cached on this machine."""
    src = proj.take_audio(take)
    cache = proj.cache / f"{take}.16k.npy"
    if cache.exists() and cache.stat().st_mtime >= src.stat().st_mtime:
        return np.load(cache)
    x, sr = sf.read(src, dtype="float32")
    x = x if x.ndim == 1 else x.mean(1)
    f = max(1, sr // 16000)
    x = x[: len(x) // f * f].reshape(-1, f).mean(1).astype(np.float32)
    np.save(cache, x)
    return x


render_state = {"running": False, "log": "", "out": None, "started": None, "done": None, "error": None}


def runner(script):
    """Run a helper script with this Python if it has what the script needs, else through uv (which installs it)."""
    import importlib.util, shutil
    if script == "edit_transcribe.py" and not (importlib.util.find_spec("mlx_whisper") or importlib.util.find_spec("faster_whisper")):
        uv = shutil.which("uv")
        if uv:
            return [uv, "run", "--script", str(ROOT / script)]
    return [sys.executable, str(ROOT / script)]


transcription_state = {"running": False, "phase": "idle", "error": None, "project": None, "done": None}

def run_transcribe(proj, wav):
    try:
        transcription_state.update(phase="audio", error=None)
        _run_transcribe(proj, wav)
        if render_state["error"]:
            raise RuntimeError(render_state["error"])
        path = wav.with_name(wav.stem + " subtitles.srt")
        from subtitles import validate_srt
        validate_srt(path.read_text(encoding="utf-8"))
        transcription_state.update(phase="done", done=time.time())
    except Exception as e:
        transcription_state.update(phase="error", error=str(e), done=time.time())
        render_state.update(error=str(e), done=time.time())
    finally:
        transcription_state["running"] = False
        render_state["running"] = False

def _run_transcribe(proj, wav):
    """Transcript of the final cut's audio. Exports the audio first when it is missing or older than the cut."""
    if not wav.exists() or wav.stat().st_mtime < (proj.edit / "plan.json").stat().st_mtime:
        run_render(proj, wav, audio_only=True)
        if render_state["error"]:
            return
    render_state.update(running=True, log=render_state["log"] + "\n", out=str(wav.with_suffix("")) + " script.txt", started=time.time(), done=None, error=None)
    transcription_state["phase"] = "transcribing"
    subtitle = wav.with_suffix("").with_name(wav.stem + " subtitles.srt")
    if subtitle.exists():
        P.write_atomic(str(subtitle) + ".bak", subtitle.read_text(encoding="utf-8"))
    p = subprocess.Popen(runner("edit_transcribe.py") + [str(proj.path), str(wav)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=ROOT)
    for line in p.stdout:
        render_state["log"] = (render_state["log"] + line)[-4000:]
    p.wait()
    render_state.update(running=False, done=time.time(), error=None if p.returncode == 0 else f"transcript failed ({p.returncode})")


def run_render(proj, out_path, audio_only=False):
    import editorial
    from export_graphics import compose
    render_state.update(running=True, log="", out=str(out_path), started=time.time(), done=None, error=None)
    try:
        layers=[]
        if not audio_only:
            graphics=editorial.rendered_layers(proj)
            if graphics['status']=='stale':
                raise ValueError('Las capas gr?ficas est?n desactualizadas. Revisa el corte/SRT antes de exportar.')
            layers=graphics['layers']
        plan_path = proj.cache / "plan.render.json"
        P.write_json(plan_path, P.normalize(proj.plan(), proj))
        target = proj.cache / "camera-for-graphics.mp4" if layers else out_path
        cmd = [sys.executable, str(ROOT / "edit_render.py"), str(proj.path), str(plan_path), str(target)] + (["--audio-only"] if audio_only else [])
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=ROOT)
        for line in p.stdout:
            render_state["log"] = (render_state["log"] + line)[-4000:]
        if p.wait()!=0:raise RuntimeError('Fall? la exportaci?n del montaje de c?mara.')
        if layers:
            current=editorial.rendered_layers(proj)
            if current['status']!='ready' or current['layers']!=layers:
                raise ValueError('Las capas cambiaron durante la exportaci?n. Reintenta con el proyecto estable.')
            render_state['log']+='\nIntegrando '+str(len(layers))+' capas gr?ficas...\n'
            compose(target,out_path,layers)
            render_state['log']+='Gr?ficos integrados y decodificaci?n comprobada.\n'
    except Exception as e:
        render_state['error']=str(e)
    finally:
        render_state.update(running=False,done=time.time())


class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(ROOT / "app"), **k)

    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def js(self, obj, status=200, revision=None):
        b = json.dumps(obj).encode()
        self.send_response(status)
        if revision:
            self.send_header("ETag", revision)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def file(self, path, ctype):
        size = path.stat().st_size
        rng = self.headers.get("Range")
        start, end = 0, size - 1
        if rng:
            m = re.fullmatch(r"bytes=(\d*)-(\d*)", rng)
            if not m or not any(m.groups()):
                return self.send_error(416)
            if m.group(1):
                start = int(m.group(1))
                end = min(int(m.group(2)), size - 1) if m.group(2) else size - 1
            else:
                start = max(0, size - int(m.group(2)))
            if start > end or start >= size:
                return self.send_error(416)
        length = end - start + 1
        self.send_response(206 if rng else 200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if rng:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        with open(path, "rb") as f:
            f.seek(start)
            left = length
            try:
                while left > 0:
                    chunk = f.read(min(1 << 20, left))
                    if not chunk: break
                    self.wfile.write(chunk)
                    left -= len(chunk)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

    def subtitle_path(self, proj):
        return proj.renders_dir() / "eyeline-subtitles subtitles.srt"

    def do_GET(self):
        if urlparse("http://" + self.headers.get("Host", "")).hostname not in ("localhost", "127.0.0.1", "::1"):
            return self.send_error(403)
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        proj = state["project"]
        if u.path == "/api/projects":
            return self.js({"current": str(proj.path) if proj else None, "recent": P.config().get("recent", [])})
        if not proj and u.path.startswith(("/api/", "/media/", "/sprites/")):
            return self.js({"error": "no project open"}, 409)
        if u.path.startswith("/media/"):
            f = proj.proxy(Path(unquote(u.path)).stem)
            return self.file(f, "video/mp4") if f.exists() else self.send_error(404)
        if u.path.startswith("/sprites/"):
            parts = unquote(u.path).split("/")[2:]
            f = proj.edit / "sprites" / parts[0] / parts[1] if len(parts) == 2 and ".." not in parts else None
            return self.file(f, "image/jpeg") if f and f.exists() else self.send_error(404)
        if u.path == "/api/plan":
            with lock:
                raw, revision = plan_snapshot(proj)
                return self.js(json.loads(raw), revision=revision)
        if u.path in ("/api/editorial/layers", "/api/editorial/media"):
            import editorial
            try:
                result = editorial.rendered_layers(proj)
                if u.path.endswith("/layers"):
                    return self.js({**result, "layers": [{k:v for k,v in row.items() if k!="path"} for row in result["layers"]]})
                row = next((r for r in result["layers"] if str(r["id"]) == q.get("id")), None)
                if not row: return self.send_error(404)
                mime = "video/webm" if row["type"] == "video" else "image/svg+xml" if row["path"].endswith(".svg") else "image/png"
                return self.file(Path(row["path"]), mime)
            except ValueError as e:
                return self.js({"error":str(e)},400)
        if u.path == "/api/editorial/execution":
            import local_execution
            return self.js(local_execution.status(proj))
        if u.path == "/api/editorial/state":
            import editorial
            return self.js(editorial.workflow(proj))
        if u.path == "/api/editorial":
            import editorial
            return self.js(editorial.read(proj))
        if u.path == "/api/subtitles":
            path = self.subtitle_path(proj)
            return self.js({"text": path.read_text(encoding="utf-8") if path.exists() else ""})
        if u.path == "/api/original":
            return self.js(P.read_json(proj.edit / "plan.original.json", proj.plan()))
        if u.path == "/api/meta":
            plan = proj.plan()
            return self.js({"project": proj.name, "path": str(proj.path), "fps": P.FPS,
                            "takes": {k: len(a) / 16000 for k, a in state["audio"].items()},
                            "previews": [k for k in proj.takes if proj.proxy(k).exists()],
                            "flags": P.read_json(proj.edit / "flags.json", []),
                            "defaultOut": str(proj.renders_dir() / f"{proj.name} - final cut.mp4"),
                            "missingFootage": proj.missing_footage(plan) if plan else [],
                            "messages": len(proj.messages())})
        if u.path == "/api/peaks":
            t = q["take"]; x = state["audio"][t]
            a = max(0.0, float(q["from"])); b = min(len(x) / 16000, float(q["to"])); n = max(1, int(q.get("n", 800)))
            y = x[int(a * 16000):int(b * 16000)]
            if len(y) < n:
                return self.js({"from": a, "to": b, "peaks": []})
            m = len(y) // n; y = y[:m * n].reshape(n, m)
            return self.js({"from": a, "to": b, "peaks": np.round(np.stack([y.min(1), y.max(1)], 1), 4).tolist()})
        if u.path == "/api/words":
            t = q["take"]; a, b = float(q["from"]), float(q["to"])
            return self.js([w for w in state["words"][t] if w[1] >= a and w[0] <= b])
        if u.path == "/api/env":   # loudness envelope for the timeline strip: one byte per 10 ms
            x = state["audio"][q["take"]]; n = len(x) // 160
            e = np.abs(x[:n * 160].reshape(n, 160)).max(1)
            e = np.sqrt(e / (np.percentile(e, 99.5) + 1e-9)).clip(0, 1)
            b = (e * 255).astype(np.uint8).tobytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
            return
        if u.path == "/api/messages":
            return self.js(proj.messages())
        if u.path == "/api/transcribe":
            return self.js(transcription_state)
        if u.path == "/api/render":
            return self.js({**render_state, "running": render_state["running"] or transcription_state["running"]})
        return super().do_GET()

    def do_POST(self):
        if urlparse("http://" + self.headers.get("Host", "")).hostname not in ("localhost", "127.0.0.1", "::1"):
            return self.send_error(403)
        origin = self.headers.get("Origin")
        if origin and origin != "http://" + self.headers.get("Host", ""):
            return self.js({"error": "cross-origin writes disabled"}, 403)
        u = urlparse(self.path)
        if u.path == "/api/import-video":
            import uuid
            if render_state["running"] or transcription_state["running"]:
                return self.js({"error": "Espera a que termine la tarea actual."}, 409)
            name = Path(unquote(self.headers.get("X-Filename", "video.mp4"))).name
            if Path(name).suffix.lower() not in (".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"):
                return self.js({"error": "Formato de video no admitido."}, 400)
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 20 * 1024**3:
                return self.js({"error": "Archivo vac?o o mayor que 20 GB."}, 400)
            folder = ROOT.parent.parent / ".local" / "imported-videos" / uuid.uuid4().hex
            source = folder / "camera" / name
            source.parent.mkdir(parents=True)
            render_state.update(running=True, error=None, log="Importando video...")
            try:
                with source.open("wb") as output:
                    remaining = size
                    while remaining:
                        chunk = self.rfile.read(min(1024*1024, remaining))
                        if not chunk:
                            raise ValueError("Carga incompleta.")
                        output.write(chunk)
                        remaining -= len(chunk)
                from import_video import prepare
                prepare(folder, source)
                open_project(folder)
                return self.js({"ok": True, "project": str(folder)})
            except Exception as e:
                render_state["error"] = str(e)
                return self.js({"error": "No se pudo importar. El video debe incluir audio. " + str(e)}, 400)
            finally:
                render_state["running"] = False
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0)
        try:
            data = json.loads(body or b"{}")
        except ValueError:
            return self.js({"error": "invalid JSON"}, 400)
        if u.path == "/api/open":
            try:
                proj = open_project(data["path"])
            except (KeyError, ValueError, OSError) as e:
                return self.js({"error": str(e)}, 400)
            return self.js({"ok": True, "project": proj.name})
        proj = state["project"]
        if not proj:
            return self.js({"error": "no project open"}, 409)
        if u.path == "/api/editorial/execute":
            import editorial, local_execution
            try:
                work=P.read_json(proj.edit/'codex-editorial/work-request.json',{})
                if work.get('signature')!=editorial.context(proj)[1]:raise ValueError('Prepara trabajo vigente antes de ejecutar.')
                saved=editorial.read(proj)
                approved=[p['id'] for p in saved.get('proposals',[]) if p['status']=='approved']
                if [p['id'] for p in work.get('approvedProposals',[])]!=approved:raise ValueError('Las aprobaciones cambiaron.')
                return self.js(local_execution.start(proj,work))
            except ValueError as e:return self.js({'error':str(e)},409)
        if u.path in ("/api/editorial", "/api/editorial/review", "/api/editorial/load", "/api/editorial/approve-all", "/api/editorial/work"):
            import editorial
            try:
                with lock:
                    action = {"/api/editorial":"prepare", "/api/editorial/load":"load", "/api/editorial/approve-all":"approveAll", "/api/editorial/work":"work"}.get(u.path)
                    if action and not editorial.workflow(proj)['actions'][action]:
                        return self.js({"error": editorial.workflow(proj)['message']},409)
                    result = editorial.approve_all(proj) if u.path.endswith("/approve-all") else editorial.prepare_work(proj) if u.path.endswith("/work") else editorial.generate(proj) if u.path == "/api/editorial" else editorial.load_codex(proj) if u.path == "/api/editorial/load" else editorial.review(proj, str(data.get("id")), data.get("status"))
                if u.path == "/api/editorial/work":
                    import local_execution
                    result=local_execution.start(proj,P.read_json(proj.edit/'codex-editorial/work-request.json'))
                return self.js(result)
            except ValueError as e:
                return self.js({"error": str(e)}, 400)
        if u.path == "/api/subtitles":
            if render_state["running"] or transcription_state["running"]:
                return self.js({"error": "Espera a que termine la transcripci?n/exportaci?n."}, 409)
            text = data.get("text")
            if not isinstance(text, str) or len(text) > 2000000:
                return self.js({"error": "Subt?tulos inv?lidos."}, 400)
            try:
                from subtitles import validate_srt
                validate_srt(text)
            except ValueError as e:
                return self.js({"error": str(e)}, 400)
            path = self.subtitle_path(proj)
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists():
                P.write_atomic(str(path) + ".bak", path.read_text(encoding="utf-8"))
            P.write_atomic(path, text)
            return self.js({"ok": True})
        if u.path == "/api/plan":
            if not valid_plan(data, proj):
                return self.js({"error": "invalid source intervals or take"}, 400)
            with lock:
                if state["project"] is not proj or self.headers.get("If-Match") != plan_snapshot(proj)[1]:
                    return self.js({"error": "Plan changed elsewhere. Reload before editing; your changes were not saved."}, 409)
                saved = proj.save_plan(data)
                return self.js({"ok": True, "plan": saved}, revision=plan_snapshot(proj)[1])
        if u.path == "/api/relink":
            found = proj.relink(data.get("folder", ""))
            return self.js({"found": found, "missing": proj.missing_footage(proj.plan())})
        if u.path == "/api/render":
            import local_execution
            if local_execution.is_active(proj):
                return self.js({"error":"Espera a que termine la generaci?n local de gr?ficos antes de exportar."},409)
            if render_state["running"] or transcription_state["running"]:
                return self.js({"error": "already exporting"}, 409)
            missing = proj.missing_footage(proj.plan())
            if missing and not data.get("audioOnly"):
                return self.js({"error": "Camera files not found on this computer: " + ", ".join(missing)}, 409)
            out = Path(data.get("out") or (proj.renders_dir() / f"{proj.name} - final cut.mp4")).expanduser()
            threading.Thread(target=run_render, args=(proj, out, bool(data.get("audioOnly"))), daemon=True).start()
            return self.js({"ok": True, "out": str(out)})
        if u.path == "/api/transcribe":
            if render_state["running"] or transcription_state["running"]:
                return self.js({"error": "already exporting"}, 409)
            base = proj.renders_dir() / "eyeline-subtitles.mp4"
            wav = base.with_suffix(".wav")
            with lock:
                if transcription_state["running"] or render_state["running"]:
                    return self.js({"error": "Otra tarea est? en curso."}, 409)
                transcription_state.update(running=True, phase="audio", error=None, done=None, project=str(proj.path))
                render_state.update(running=True, error=None, done=None)
            threading.Thread(target=run_transcribe, args=(proj, wav), daemon=True).start()
            return self.js({"ok": True, "wav": str(wav)})
        if u.path == "/api/message":
            mid = proj.send_message(data.get("type", "note"), data.get("to", "recording"), data.get("title", "Note"),
                                    data.get("body", ""), **({"lines": data["lines"]} if data.get("lines") else {}))
            return self.js({"ok": True, "id": mid})
        if u.path == "/api/reveal":
            P.reveal(data.get("path") or proj.path)
            return self.js({"ok": True})
        self.send_error(404)


if __name__ == "__main__":
    start = args[0] if args else next((p for p in P.config().get("recent", []) if Path(p, "takes").is_dir()), None)
    if start:
        try:
            print("Opening", open_project(start).path)
        except ValueError as e:
            print(e)
    print(f"Eyeline Edit: http://localhost:{PORT}")
    ThreadingHTTPServer.daemon_threads = True
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
