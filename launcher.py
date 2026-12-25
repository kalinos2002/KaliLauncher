# KaliLauncher - jeden plik. Interfejs: Qt Quick (ui/*.qml). Logika: pobieranie, import, eksport, uruchamianie.
# Uruchomienie: python launcher.py      (obok folder ui/ z plikami QML)
# python launcher.py -log : zapis logów do logs/latest.log
# python launcher.py -download : osobny log pobierania (skąd i jaki plik) do logs/downloads.log
# pip install PySide6 minecraft-launcher-lib==8.0 requests pillow
import base64, hashlib, html as html_lib, io, json, os, re, shutil, subprocess, sys, threading, time, uuid, zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import requests
from PIL import Image, ImageDraw, ImageFilter
import minecraft_launcher_lib as mll
# Windows w maszynie wirtualnej (VirtualBox): QtWebEngine bez GPU pokazywał czarne okno.
# Wyłączamy akcelerację tylko dla WebEngine; ustawione przez użytkownika flagi mają pierwszeństwo.
if os.name == "nt":
    os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu --disable-gpu-compositing --use-angle=swiftshader")
from PySide6.QtCore import QObject, Signal, Slot, Property, QUrl, QTimer, Qt
from PySide6.QtGui import QCursor, QDesktopServices, QIcon, QImage
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QInputDialog, QMenu, QMessageBox, QVBoxLayout, QLabel, QPushButton, QWidget
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEngineProfile, QWebEnginePage, QWebEngineDownloadRequest
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle


FROZEN = getattr(sys, "frozen", False)  # True w zbudowanym programie
USER_DATA = FROZEN or os.environ.get("KALI_INSTALLED") == "1"  # dane w Dokumentach: EXE i pakiet Linuksa
BASE = Path(sys.executable if FROZEN else __file__).resolve().parent
RES = Path(sys._MEIPASS) if FROZEN else BASE  # ui/ i lang/ są w paczce EXE

LOG_ON = "-log" in sys.argv


_log_lock = threading.Lock()


def log(text):
    if not LOG_ON:
        return
    line = f"{datetime.now().strftime('%H:%M:%S.%f')[:-3]}  {text}"
    with _log_lock:
        print(line, flush=True)
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(line + "\n")

# -download: osobny log tylko z pobieraniem (skąd i jaki plik), bez reszty logów
DL_ON = "-download" in sys.argv


def dllog(text):
    if not DL_ON:
        return
    line = f"{datetime.now().strftime('%H:%M:%S')}  {text}"
    with _log_lock:
        print(line, flush=True)
        with DL_FILE.open("a", encoding="utf-8") as f:
            f.write(line + "\n")

ROOT = BASE / "run"

OFFICIAL, STATE = ROOT / "minecraft", ROOT / "state.json"

API = "https://api.modrinth.com/v2"

def _documents_dir():
    """Folder Dokumenty (Windows), także gdy jest przeniesiony np. na OneDrive."""
    try:
        import ctypes
        class GUID(ctypes.Structure):
            _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]
        # FOLDERID_Documents
        fid = GUID(0xFDD39AD0, 0x238F, 0x46AF, (ctypes.c_ubyte * 8)(0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7))
        buf = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(fid), 0, None, ctypes.byref(buf)) == 0:
            path = Path(buf.value)
            ctypes.windll.ole32.CoTaskMemFree(buf)
            return path
    except Exception:
        pass
    return _xdg_documents()

def _xdg_documents():
    """Linux: folder dokumentów z ~/.config/user-dirs.dirs (np. Dokumenty), inaczej ~/Documents."""
    try:
        for line in (Path.home() / ".config" / "user-dirs.dirs").read_text("utf-8").splitlines():
            if line.startswith("XDG_DOCUMENTS_DIR="):
                val = line.split("=", 1)[1].strip().strip('"').replace("$HOME", str(Path.home()))
                if val:
                    return Path(val)
    except Exception:
        pass
    return Path.home() / "Documents"

# wersja EXE: config w Dokumentach/KaliLauncher/config; uruchomienie ze źródeł: obok launcher.py
CONFIG = (_documents_dir() / "KaliLauncher" / "config") if USER_DATA else BASE / "config"
# logi: w EXE/pakiecie w Dokumentach/KaliLauncher/logs (też minecraft.log), ze źródeł obok launcher.py
LOGS = (_documents_dir() / "KaliLauncher" / "logs") if USER_DATA else BASE / "logs"
LOG_FILE = LOGS / "latest.log"
DL_FILE = LOGS / "downloads.log"
if LOG_ON:
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    LOG_FILE.write_text("", "utf-8")
if DL_ON:
    DL_FILE.parent.mkdir(parents=True, exist_ok=True)
    DL_FILE.write_text("", "utf-8")
# domyślne pliki wbudowane w EXE (tylko ikonki frakcji); kopiowane przy pierwszym uruchomieniu
CONFIG_DEFAULTS = Path(getattr(sys, "_MEIPASS", BASE)) / "config_default"
if USER_DATA and CONFIG_DEFAULTS.is_dir():
    for src in CONFIG_DEFAULTS.rglob("*"):
        if src.is_file():
            dst = CONFIG / src.relative_to(CONFIG_DEFAULTS)
            if not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)

THEMES = {"orange": ("#f16436", "#ff7a4d", "#7a341b"), "green": ("#1f9d55", "#2cbc6a", "#14522e"),
          "blue": ("#2f7de1", "#4a95f5", "#173d6e"), "purple": ("#8b5cf6", "#a379ff", "#432b7a"),
          "red": ("#d7373f", "#ee5058", "#6e1c20")}

SETTINGS = {"language": "en", "theme": "orange", "source": "curseforge"}

try:
    SETTINGS.update(json.loads((CONFIG / "settings.json").read_text("utf-8")))
except (OSError, ValueError):
    pass

ACCENT, HOVER, DARK = THEMES.get(SETTINGS["theme"], THEMES["orange"])

BG, CARD = "#141414", "#242424"

LOADERS = ["fabric", "quilt", "forge", "neoforge", "legacyfabric"]

LEGACY_META = "https://meta.legacyfabric.net/v2/versions"

LEGACY_MAVEN = "https://maven.legacyfabric.net/"

def maven_path(name):
    """'grupa:artefakt:wersja' -> ścieżka w Maven."""
    parts = name.split(":")
    group, artifact, version = parts[0], parts[1], parts[2]
    classifier = f"-{parts[3]}" if len(parts) > 3 else ""
    return f"{group.replace('.', '/')}/{artifact}/{version}/{artifact}-{version}{classifier}.jar"

def mr_loaders(loader):
    """Nazwy loadera w Modrinth (Legacy Fabric ma własny tag)."""
    if loader == "quilt":
        return ["quilt", "fabric"]
    if loader == "legacyfabric":
        return ["legacy-fabric"]
    return [loader]

class LegacyFabric:
    """Legacy Fabric: loader dla starych wersji Minecrafta. Ten sam interfejs co mll.mod_loader."""

    def _get(self, url):
        r = HTTP.get(url, timeout=30)
        r.raise_for_status()
        return r.json()

    def get_minecraft_versions(self, snapshot=False):
        return [g["version"] for g in self._get(f"{LEGACY_META}/game") if snapshot or g.get("stable", True)]

    def get_loader_versions(self, mc, stable=False):
        out = []
        for x in self._get(f"{LEGACY_META}/loader/{mc}"):
            if not stable or x.get("loader", {}).get("stable", True):
                out.append(x["loader"]["version"])
        return out

    def get_latest_loader_version(self, mc):
        found = self.get_loader_versions(mc)
        return found[0] if found else None

    def install(self, mc, mc_dir, loader_version=None, callback=None, java=None):
        """Zapisuje profil wersji (jak w Fabric) i pobiera jego biblioteki. Zwraca id wersji."""
        status = (callback or {}).get("setStatus", lambda s: None)
        lv = loader_version or self.get_latest_loader_version(mc)
        profile = self._get(f"{LEGACY_META}/loader/{mc}/{lv}/profile/json")
        vid = profile.get("id") if isinstance(profile, dict) else None
        if not vid or "libraries" not in profile:
            log(f"legacy fabric {mc}/{lv}: nieoczekiwana odpowiedź: {str(profile)[:400]}")
            raise RuntimeError(tr_status("err.legacyProfile", mc=mc, lv=lv))
        vdir = Path(mc_dir) / "versions" / vid
        vdir.mkdir(parents=True, exist_ok=True)
        (vdir / f"{vid}.json").write_text(json.dumps(profile, indent=2), "utf-8")
        libs = profile.get("libraries", [])
        for i, lib in enumerate(libs, 1):
            path = maven_path(lib["name"])
            target = Path(mc_dir) / "libraries" / path
            if target.is_file():
                continue
            status(tr_status("st.libraries", i=i, n=len(libs)))
            target.parent.mkdir(parents=True, exist_ok=True)
            base = (lib.get("url") or LEGACY_MAVEN).rstrip("/")
            r = HTTP.get(f"{base}/{path}", timeout=120)
            r.raise_for_status()
            target.write_bytes(r.content)
        return vid

LEGACY = LegacyFabric()

def get_loader(name):
    """Loader po nazwie: Legacy Fabric z własnej klasy, reszta z minecraft_launcher_lib."""
    if name == "legacyfabric":
        return LEGACY
    return mll.mod_loader.get_mod_loader(name)

HTTP = requests.Session()

HTTP.headers["User-Agent"] = "KaliLauncher/0.3"

LOADER_ICONS = {"fabric": "https://fabricmc.net/assets/favicon.png",
                "forge": "https://files.minecraftforge.net/static/images/favicon.ico",
                "neoforge": "https://neoforged.net/favicon.ico"}

def get(url, **params):
    r = HTTP.get(url, params=params, timeout=120)
    r.raise_for_status()
    return r

def api(path, **params):
    return get(API + path, **params).json()

CANCEL, ACTIVE = threading.Event(), {}
INSTALLING = set()  # foldery profili w trakcie instalacji (nie pokazujemy ich jako gotowych)

DOWNLOAD_TRIES = 4  # tyle prób, gdy plik się nie pobierze albo suma kontrolna się nie zgadza

def source_name(url):
    """Z którego serwisu idzie plik (po adresie): CurseForge, Modrinth, GitHub albo inny host."""
    host = (re.match(r"https?://([^/]+)", url or "") or [None, "?"])[1]
    if "forgecdn" in host or "curseforge" in host:
        return f"CurseForge ({host})"
    if "modrinth" in host:
        return f"Modrinth ({host})"
    if "github" in host:
        return f"GitHub ({host})"
    return f"inny host ({host})"

def download(url, dest, sha1=None, tries=DOWNLOAD_TRIES):
    """Strumieniowo do .part. Sprawdza SHA-1, jeśli znamy sumę. Przy złej sumie pobiera od nowa, do 4 prób."""
    log(f"POBIERANIE {dest.name} ze źródła: {source_name(url)}")
    dllog(f"START {dest.name} <- {source_name(url)} | {url}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name.replace(".jar", "_jar") + ".part")  # nie łapie się na *.jar*
    try:
        for attempt in range(1, tries + 1):
            try:
                digest, got = hashlib.sha1(), 0
                auth = {}  # CDN CurseForge też przyjmuje klucz
                if ".forgecdn.net/" in url and has_cf_key():
                    auth["x-api-key"] = cf_key()
                with HTTP.get(url, stream=True, timeout=30, headers=auth) as r, open(part, "wb") as out:
                    r.raise_for_status()
                    total = int(r.headers.get("Content-Length") or 0)
                    for chunk in r.iter_content(65536):
                        if CANCEL.is_set():
                            raise RuntimeError(tr_status("err.cancelled"))
                        out.write(chunk); digest.update(chunk); got += len(chunk)
                        ACTIVE[dest.name] = (got, total)
                if sha1 and digest.hexdigest() != sha1:
                    log(f"Suma SHA-1 nie zgadza się dla {dest.name} (próba {attempt}/{tries}), pobieram ponownie")
                    raise OSError(tr_status("err.corrupted", name=dest.name))
                result = part.replace(dest)
                dllog(f"OK {dest.name} <- {source_name(url)} (SHA-1 {'zgodna' if sha1 else 'nie sprawdzana'})")
                return result
            except (OSError, requests.RequestException) as e:
                dllog(f"BŁĄD {dest.name} <- {source_name(url)} (próba {attempt}/{tries}): {type(e).__name__}: {e}")
                if attempt == tries or CANCEL.wait(attempt):
                    raise
    finally:
        ACTIVE.pop(dest.name, None)
        part.unlink(missing_ok=True)

def set_fullscreen(folder, on):
    """Ustawia fullscreen w options.txt folderu gry (Minecraft czyta go przy starcie)."""
    f = folder / "options.txt"
    lines = f.read_text("utf-8", "replace").splitlines() if f.is_file() else []
    value = f"fullscreen:{'true' if on else 'false'}"
    for i, line in enumerate(lines):
        if line.startswith("fullscreen:"):
            lines[i] = value
            break
    else:
        lines.append(value)
    f.write_text("\n".join(lines) + "\n", "utf-8")


def game_popen(args, **kw):
    """Start gry odłączony od konsoli: zamknięcie okna launchera nie zabija Minecrafta.
    Wyjście gry trafia do logs/minecraft.log, a nie do konsoli."""
    LOGS.mkdir(parents=True, exist_ok=True)
    out = open(LOGS / "minecraft.log", "a", encoding="utf-8")
    out.write(f"\n--- start {datetime.now():%Y-%m-%d %H:%M:%S} ---\n"); out.flush()
    if os.name == "nt":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        return subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=out, stderr=out,
                                creationflags=flags, close_fds=True, **kw)
    return subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=out, stderr=out,
                            start_new_session=True, **kw)


def ensure_java(mc_version, mc_dir, callback=None):
    """Zwraca ścieżkę do Javy dla wersji MC; dogrywa runtime z Mojanga, jeśli go nie ma.
    None gdy wersja nie podaje runtime (wtedy zostaje java z systemu)."""
    info = mll.runtime.get_version_runtime_information(mc_version, mc_dir)
    if not info:
        return None
    path = mll.runtime.get_executable_path(info["name"], mc_dir)
    if not path or not Path(path).exists():
        mll.runtime.install_jvm_runtime(info["name"], mc_dir, callback=callback)
        path = mll.runtime.get_executable_path(info["name"], mc_dir)
    return path


def direct_launch(p, version, mc_dir, folder):
    """Linux/macOS: uruchamia Javę bezpośrednio, bez oficjalnego launchera."""
    options = {
        "username": settings().get("nick") or "Player",
        "uuid": p.get("uuid") or uuid.uuid4().hex,
        "token": "",
        "gameDirectory": str(folder),
        "jvmArguments": [f"-Xmx{p.get('ram', 4)}G"] + p.get("args", "").split(),
    }
    java = ensure_java(p.get("mc") or version, mc_dir)
    if java:
        options["executablePath"] = java
    command = mll.command.get_minecraft_command(version, mc_dir, options)
    game_popen(command, cwd=str(folder))

class Launcher:
    """Logika instalacji i uruchamiania bez okna; Qt woła ją przez Adapter."""

    def install_mod(self, name, pid, seen, version_id=None):
        if pid in seen:
            return
        seen.add(pid)
        if pid.startswith("cf:"):
            return self.install_cf_mod(name, pid, seen)
        p = self.data["profiles"][name]
        loader = p.get("loader", "fabric")
        loaders = mr_loaders(loader)
        project = api(f"/project/{pid}")
        title = project["title"]
        versions = [api(f"/version/{version_id}")] if version_id else api(
            f"/project/{pid}/version", loaders=json.dumps(loaders), game_versions=json.dumps([p["mc"]]))
        if not versions:
            raise RuntimeError(tr_status("err.noVersionFor", title=title, loader=loader, mc=p['mc']))
        v = next((x for x in versions if x["version_type"] == "release"), versions[0])
        f = next((x for x in v["files"] if x["primary"]), v["files"][0])
        filename, mods = Path(f["filename"]).name, self.folder(name) / "mods"
        old = p["mods"].get(pid)
        disabled = bool(old) and (mods / (old["file"] + ".disabled")).is_file()
        target = mods / (filename + (".disabled" if disabled else ""))
        if not old or old["version"] != v["id"] or not target.is_file():
            self.pending[(name, pid)] = title
            self.after(0, self.show_mods)
            try:
                self.say(tr_status("st.downloading", title=title))
                try:
                    download(f["url"], target, f["hashes"]["sha1"])
                except Exception as e:
                    if CANCEL.is_set():
                        raise
                    print(f"Modrinth: {type(e).__name__}: {e}; szukam w CurseForge, potem na GitHubie")
                    found = None
                    cf_mods = attempts(lambda: cf_search(title, alt=filename.split("-")[0])) or []
                    if cf_mods and p["mc"]:
                        found = cf_pick(cf_mods, p["mc"], loader, filename)
                    if not found:
                        srcs = [project.get("source_url")] + [m.get("links", {}).get("sourceUrl") for m in cf_mods]
                        found = github_any(srcs, filename)
                    if not found:
                        raise
                    filename = found[2]
                    target = mods / (filename + (".disabled" if disabled else ""))
                    download(found[0], target, found[1])
            finally:
                self.pending.pop((name, pid), None)
            if old and old["file"] != filename:
                for stale in (old["file"], old["file"] + ".disabled"):
                    (mods / stale).unlink(missing_ok=True)
        register_mod(p, pid, {"title": title, "version": v["id"], "number": v["version_number"],
                              "file": filename, "icon": project.get("icon_url")})
        self.save()
        for d in v["dependencies"]:
            if d["dependency_type"] == "required" and d["project_id"]:
                self.install_mod(name, d["project_id"], seen)

    def install_cf_mod(self, name, pid, seen, version_id=None):
        p, mods = self.data["profiles"][name], self.folder(name) / "mods"
        project = cf("GET", f"/mods/{pid[3:]}")
        title, loader = project["name"], p.get("loader", "fabric")
        if version_id:  # wybrana wersja z listy: bez szukania po wersji gry
            files = [cf("GET", f"/mods/{pid[3:]}/files/{version_id}")]
        for kind in ([] if version_id else (["quilt", "fabric"] if loader == "quilt" else [loader])):
            files = cf("GET", f"/mods/{pid[3:]}/files",
                       params={"gameVersion": p["mc"], "modLoaderType": CF_LOADERS[kind], "pageSize": 50})
            if files:
                break
        if not files:
            raise RuntimeError(tr_status("err.noVersionFor", title=title, loader=loader, mc=p['mc']))
        files.sort(key=lambda f: f["fileDate"], reverse=True)
        f = next((x for x in files if x["releaseType"] == 1), files[0])
        if f.get("downloadUrl"):
            url, sha = f["downloadUrl"], next((h["value"] for h in f["hashes"] if h["algo"] == 1), None)
            filename = Path(f["fileName"]).name
        else:  # autor blokuje pobieranie: ten sam mod szukamy na Modrinth
            alt = re.split(r"[-_]\d", f["fileName"])[0]
            log(f"CurseForge blokuje {f['fileName']} (brak downloadUrl): szukam na Modrinth")
            dllog(f"CF ZABLOKOWANY {f['fileName']} (mod: {project['name']}): szukam na Modrinth, potem GitHub")
            found = attempts(lambda: modrinth_find(title, p["mc"], loader, want=f["fileName"], alt=alt, exact_only=True))
            if not found:
                found = github_any([project["links"].get("sourceUrl"), mr_source(title)], f["fileName"])
            if not found:  # nie da się pobrać automatycznie: zostaje na liście brakujących profilu
                p.setdefault("missing", []).append(missing_entry(f, project, title, p["mc"], loader))
                self.save()
                self.backend.profilesChanged.emit()  # odznaka na kafelku od razu
                self.say(tr_status("st.missingSaved", title=title))
                dllog(f"NIE POBRANO {f['fileName']}: brak na CurseForge, Modrinth i GitHub, trafia na listę brakujących")
                return
            url, sha, filename = found
        old = p["mods"].get(pid)
        disabled = bool(old) and (mods / (old["file"] + ".disabled")).is_file()
        target = mods / (filename + (".disabled" if disabled else ""))
        if not old or old["version"] != str(f["id"]) or not target.is_file():
            self.pending[(name, pid)] = title
            self.after(0, self.show_mods)
            try:
                if url:
                    download(url, target, sha)
            finally:
                self.pending.pop((name, pid), None)
            if old and old["file"] != filename:
                for stale in (old["file"], old["file"] + ".disabled"):
                    (mods / stale).unlink(missing_ok=True)
        register_mod(p, pid, {"title": title, "version": str(f["id"]), "number": f["displayName"],
                              "file": filename, "icon": (project.get("logo") or {}).get("thumbnailUrl")})
        self.save()
        for d in f.get("dependencies", []):
            if d["relationType"] == 3:  # wymagana zależność
                self.install_mod(name, f"cf:{d['modId']}", seen)

    def play_job(self, name):
        def job():
            p, mc_dir = self.data["profiles"][name], str(OFFICIAL)
            loader, cb = p.get("loader", "fabric"), {"setStatus": self.say}
            OFFICIAL.mkdir(parents=True, exist_ok=True)
            file = OFFICIAL / "launcher_profiles.json"
            if not file.exists():
                file.write_text('{"profiles": {}}', "utf-8")
            if "fullscreen" in p:  # profil ma ustawienie z okna: wpisujemy je do options.txt
                set_fullscreen(self.folder(name), p["fullscreen"])
            mll.install.install_minecraft_version(p["mc"], mc_dir, callback=cb)
            version = p["mc"]
            java = ensure_java(p["mc"], mc_dir, callback=cb)  # Java z Mojanga, bez instalowania w systemie
            if loader != "vanilla":
                ml = get_loader(loader)
                p["loader_version"] = p.get("loader_version") or ml.get_latest_loader_version(p["mc"])
                self.save()
                version = ml.install(p["mc"], mc_dir, loader_version=p["loader_version"], callback=cb, java=java)
            data = json.loads(file.read_text("utf-8"))
            old = "1970-01-02T00:00:00.000Z"
            now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
            data["profiles"] = {
                k: {"name": "", "type": t, "created": old, "lastUsed": old, "lastVersionId": t}
                for k, t in (("release", "latest-release"), ("snapshot", "latest-snapshot"))}
            data["profiles"]["my-" + p["dir"]] = {
                "name": name, "type": "custom", "created": now, "lastUsed": now,
                "lastVersionId": version, "gameDir": str(self.folder(name)),
                "javaArgs": " ".join([f"-Xmx{p.get('ram', 4)}G"] + [
                    a for a in p.get("args", "").split() if not a.startswith("-Xmx")])}
            data.setdefault("settings", {})["enableSnapshots"] = False
            if os.name == "nt" and not settings().get("offline"):  # offline: bez oficjalnego launchera, jak na Linuksie
                file.write_text(json.dumps(data, indent=2), "utf-8")
                game_popen([str(get_launcher(self.say)), "--workDir", mc_dir])
            else:
                direct_launch(p, version, mc_dir, self.folder(name))
        return job

def fits(m, mc, loaders):
    """Czy projekt ma plik dla tej wersji i loadera; brak danych o loaderze nie odrzuca."""
    pairs = [(x.get("gameVersion"), x.get("modLoader")) for x in m.get("latestFilesIndexes") or []]
    for f in m.get("latestFiles") or []:
        tags = f.get("gameVersions") or []
        used = [n for l, n in CF_LOADERS.items() if l in [t.lower() for t in tags]] or [None]
        pairs += [(v, n) for v in tags for n in used if v[:1].isdigit()]
    return not pairs or any((not mc or v == mc) and (not loaders or n is None or n in loaders) for v, n in pairs)

class Feed:
    """Polecane z CurseForge zbierane raz w tle i trzymane w config/cf_cache.json."""
    def __init__(self):
        self.items, self.running, self.done, self.lock = {}, False, False, threading.Lock()
        try:
            self.items = {m["id"]: m for m in json.loads((CONFIG / "cf_cache.json").read_text("utf-8"))}
        except (OSError, ValueError, KeyError):
            pass

    def snapshot(self):
        with self.lock:
            return list(self.items.values())

    def save(self):
        CONFIG.mkdir(exist_ok=True)
        temp = CONFIG / "cf_cache.tmp"
        temp.write_text(json.dumps(self.snapshot()), "utf-8")
        temp.replace(CONFIG / "cf_cache.json")

    def start(self, key):
        if self.running or self.done:
            return
        self.running = True
        threading.Thread(target=self.crawl, args=(key,), daemon=True).start()

    def crawl(self, key):
        """Osobny łańcuch zapytań dla każdej wersji gry, 6 naraz."""
        def chain(version_type):
            seen = set()
            body = {"gameId": 432} if version_type is None else {"gameId": 432, "gameVersionTypeId": version_type}
            try:
                for i in range(40):
                    r = HTTP.post(CF_API + "/mods/featured", headers={"x-api-key": key}, timeout=60,
                                  json={**body, "excludedModIds": sorted(seen)})
                    if r.status_code == 429:  # za szybko: czekamy
                        time.sleep(5)
                        continue
                    r.raise_for_status()
                    fresh = {m["id"]: m for part in r.json()["data"].values() for m in part if m["id"] not in seen}
                    if not fresh:
                        break
                    seen.update(fresh)
                    with self.lock:
                        self.items.update(fresh)
            except Exception as e:
                print(f"CurseForge featured ({version_type}): {type(e).__name__}: {e}")
        try:
            types = []
            try:
                r = HTTP.get(CF_API + "/minecraft/version", headers={"x-api-key": key}, timeout=60)
                r.raise_for_status()
                types = sorted({v["gameVersionTypeId"] for v in r.json()["data"]}, reverse=True)[:15]
            except Exception as e:
                print(f"CurseForge wersje: {type(e).__name__}: {e}")
            with ThreadPoolExecutor(6) as pool:
                for _ in pool.map(chain, [None] + types):
                    self.save()
            self.done = True
        finally:
            self.running = False
            self.save()

FEED = Feed()

def rounded_icon(src):
    """Zaokrąglona kopia ikonki loadera (PNG z przezroczystymi rogami): bez warstw w QML, więc nie skacze przy najechaniu."""
    dst = src.with_name(src.stem + "_round.png")
    try:
        if dst.is_file() and dst.stat().st_mtime >= src.stat().st_mtime:
            return dst
        img = Image.open(src).convert("RGBA").resize((40, 40), Image.LANCZOS)
        mask = Image.new("L", (40, 40), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, 39, 39), radius=10, fill=255)
        img.putalpha(mask)
        img.save(dst)
        return dst
    except Exception as e:
        print(f"Zaokrąglenie ikonki: {type(e).__name__}: {e}")
        return src

def ask_dialog(req):
    """Ładne okno wyboru: tytuł, opis i przyciski. Zamknięcie bez wyboru = None."""
    dlg = QDialog()
    dlg.setWindowTitle("KALI")
    dlg.setModal(True)
    dlg.setMinimumWidth(480)
    dlg.setStyleSheet("""
        QDialog { background: #181818; border: 1px solid #2e2e2e; }
        QLabel#title { color: #ffffff; font-size: 16px; font-weight: bold; }
        QLabel#text { color: #b5b5b5; font-size: 13px; }
        QPushButton { background: #242424; color: #eeeeee; border: 1px solid #2e2e2e; border-radius: 8px;
                      padding: 10px 14px; font-size: 13px; text-align: left; }
        QPushButton:hover { background: #2c2c2c; }
        QPushButton#primary { background: #2e7d4f; border-color: #2e7d4f; color: #ffffff; font-weight: bold; }
        QPushButton#primary:hover { background: #37935c; }
        QPushButton#cancel { color: #888888; background: transparent; border: none; }
    """)
    lay = QVBoxLayout(dlg)
    lay.setContentsMargins(24, 22, 24, 18)
    lay.setSpacing(12)
    title = QLabel(req["title"])
    title.setObjectName("title")
    text = QLabel(req["text"])
    text.setObjectName("text")
    text.setWordWrap(True)
    lay.addWidget(title)
    lay.addWidget(text)
    for key, label in req["buttons"]:
        b = QPushButton(label)
        b.setCursor(Qt.PointingHandCursor)
        b.setMinimumHeight(44)
        if key == "browser":
            b.setObjectName("primary")  # wyróżniony: okno przeglądarki
        b.clicked.connect(lambda _=False, k=key: (req.__setitem__("answer", k), dlg.accept()))
        lay.addWidget(b)
    cancel = QPushButton(tr_status("common.cancel"))
    cancel.setObjectName("cancel")
    cancel.setCursor(Qt.PointingHandCursor)
    cancel.clicked.connect(dlg.reject)
    lay.addWidget(cancel, alignment=Qt.AlignRight)
    dlg.exec()

class ManualBroker(QObject):
    """Most: wątek pobierania prosi o okno, a okno tworzy się w wątku GUI (sygnał w kolejce)."""
    request = Signal(object)

    def __init__(self):
        super().__init__()
        self.windows = []
        self.request.connect(self._show)

    @Slot(object)
    def _show(self, req):
        if req.get("ask"):  # pytanie w ciemnym stylu launchera; wynik trafia do req["answer"]
            ask_dialog(req)
            req["event"].set()
            return
        w = ManualDownloadWindow(req)
        self.windows.append(w)
        w.destroyed.connect(lambda *_: self.windows.remove(w) if w in self.windows else None)
        w.show()

MANUAL = None  # ustawiane w Backend.__init__

class ManualDownloadWindow(QWidget):
    """Wbudowana przeglądarka na stronie pliku CurseForge. Użytkownik klika Download,
    launcher sprawdza SHA-1 i przenosi plik do profilu. Pobieranie idzie do folderu roboczego,
    więc nie zmienia ustawień przeglądarki użytkownika."""

    def __init__(self, req):
        super().__init__()
        self.req = req
        self.setWindowTitle(f"KALI – {req['filename']}")
        self.resize(1100, 780)
        lay = QVBoxLayout(self)
        self.info = QLabel(f"Kliknij Download przy pliku {req['filename']}. "
                           "Launcher sprawdzi go i przeniesie do profilu.")
        self.info.setWordWrap(True)
        # instrukcja ma być dobrze widoczna: duży, pogrubiony tekst na żółtym pasku
        accent = THEMES.get(settings().get("theme", "orange"), THEMES["orange"])[0]  # kolor motywu z ustawień
        self.info.setStyleSheet(f"font-size: 16px; font-weight: bold; color: #111111; "
                                f"background: {accent}; padding: 10px 12px; border-radius: 6px;")
        self.view = QWebEngineView(self)
        self.profile = QWebEngineProfile(self)  # profil poza sesją, nie zapisuje nic trwale
        self.profile.downloadRequested.connect(self._on_download)
        self.view.setPage(QWebEnginePage(self.profile, self.view))
        self.view.load(QUrl(req["url"]))
        cancel = QPushButton("Anuluj")
        cancel.clicked.connect(self.close)
        lay.addWidget(self.info)
        lay.addWidget(self.view, 1)
        lay.addWidget(cancel)

    def _on_download(self, item):
        tmp = self.req["tmp"]
        tmp.mkdir(parents=True, exist_ok=True)
        item.setDownloadDirectory(str(tmp))
        item.setDownloadFileName(self.req["filename"])
        item.stateChanged.connect(lambda st, it=item: self._on_state(it, st))
        item.accept()

    def _on_state(self, item, state):
        if state == QWebEngineDownloadRequest.DownloadState.DownloadCompleted:
            self._finish(Path(item.downloadDirectory()) / item.downloadFileName())
        elif state == QWebEngineDownloadRequest.DownloadState.DownloadInterrupted:
            self.info.setText("Pobieranie przerwane. Kliknij Download jeszcze raz.")

    def _finish(self, path):
        if not path.is_file():
            return
        digest = hashlib.sha1(path.read_bytes()).hexdigest()
        if digest != self.req["sha1"]:
            self.info.setText("Ten plik ma inną sumę SHA-1 niż na CurseForge. To nie jest wersja z paczki. "
                              "Pobierz właściwy plik.")
            path.unlink(missing_ok=True)
            return
        self.req["dest"].parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), str(self.req["dest"]))
        self.req["ok"] = True
        self.req["event"].set()
        self.close()

    def closeEvent(self, e):
        self.req["event"].set()  # zamknięcie bez pliku = wynik False
        if MANUAL is not None and self in MANUAL.windows:
            MANUAL.windows.remove(self)  # okno nie zostaje w pamięci po zamknięciu
        super().closeEvent(e)

def manual_download(info, dest, website):
    """Gdy nic nie działa automatycznie: pokazuje okno z przeglądarką i czeka, aż użytkownik pobierze plik.
    Zwraca True, jeśli plik został sprawdzony i przeniesiony do dest."""
    sha1 = next((h["value"] for h in info.get("hashes", []) if h.get("algo") == 1), None)
    if MANUAL is None or not sha1 or not website:
        return False
    req = {"url": f"{website}/files/{info['id']}", "filename": Path(info["fileName"]).name,
           "sha1": sha1, "dest": dest, "tmp": dest.parent / ".manual", "ok": False,
           "event": threading.Event()}
    log(f"RĘCZNIE: {req['filename']} – otwieram przeglądarkę: {req['url']}")
    dllog(f"RĘCZNIE {req['filename']} <- przeglądarka (CurseForge) | {req['url']}")
    MANUAL.request.emit(req)
    req["event"].wait(timeout=3600)
    if req["ok"]:
        log(f"RĘCZNIE: {req['filename']} sprawdzony i przeniesiony do {dest}")
    return req["ok"]

def pack_short(v):
    """Sama wersja modpacka do kafelka: „RLCraft 1.12.2 - Release v2.9.3.zip” -> „v2.9.3”."""
    v = (v or "").removesuffix(".zip").strip()
    found = re.findall(r"v?\d+(?:\.\d+)+[\w.\-]*", v)
    return found[-1] if found else v[:12]

def short(n):
    return f"{n / 1e6:.1f}M" if n >= 1e6 else f"{n / 1e3:.1f}K" if n >= 1e3 else str(n)

SORTS = {"Pobrania": ("downloads", 6, "downloadCount", True),
         "Ostatnio aktualizowane": ("updated", 3, "dateModified", True),
         "Najnowsze": ("newest", 11, "dateReleased", True),
         "Popularność": ("follows", 2, "thumbsUpCount", True),
         "Trafność": ("relevance", 2, "downloadCount", True)}

DEPS = {"fabric": "fabric-loader", "quilt": "quilt-loader", "forge": "forge", "neoforge": "neoforge"}

CF_API, CF_KEY = "https://api.curseforge.com/v1", CONFIG / "cf_key.txt"

if (ROOT / "cf_key.txt").is_file() and not CF_KEY.is_file():  # przenosimy stary klucz do config/
    CONFIG.mkdir(exist_ok=True)
    (ROOT / "cf_key.txt").replace(CF_KEY)

CF_LOADERS = {"forge": 1, "fabric": 4, "quilt": 5, "neoforge": 6, "legacyfabric": 4}

def cf_key():
    """Klucz CurseForge z ustawień (settings.json). Stary plik cf_key.txt tylko awaryjnie."""
    key = (settings().get("cf_key") or "").strip()
    if not key and CF_KEY.is_file():
        key = CF_KEY.read_text("utf-8-sig").strip().strip('"\'').strip()
    return key

def has_cf_key():
    return bool(cf_key())

def cf(method, path, **kw):
    r = HTTP.request(method, CF_API + path, headers={"x-api-key": cf_key()},
                     timeout=60, **kw)
    if r.status_code == 403:
        raise RuntimeError(tr_status("err.cfForbidden", path=path))
    r.raise_for_status()
    return r.json()["data"]

def fingerprint(content):
    """MurmurHash2 bez białych znaków, tak identyfikuje pliki CurseForge."""
    d = content.translate(None, b"\t\n\r ")
    m, mask = 0x5BD1E995, 0xFFFFFFFF
    h = (1 ^ len(d)) & mask
    end = len(d) - len(d) % 4
    for i in range(0, end, 4):
        k = (int.from_bytes(d[i:i + 4], "little") * m) & mask
        k = ((k ^ (k >> 24)) * m) & mask
        h = ((h * m) & mask) ^ k
    if d[end:]:
        h = ((h ^ int.from_bytes(d[end:], "little")) * m) & mask
    h = ((h ^ (h >> 13)) * m) & mask
    return h ^ (h >> 15)

def on_modrinth(hashes):
    if not hashes:
        return {}
    r = HTTP.post(API + "/version_files", json={"hashes": hashes, "algorithm": "sha1"}, timeout=60)
    r.raise_for_status()
    return r.json()

def on_curseforge(files):
    if not files or not has_cf_key():
        return {}
    prints = {f: fingerprint(f.read_bytes()) for f in files}
    found = cf("POST", "/fingerprints/432", json={"fingerprints": list(prints.values())})["exactMatches"]
    by_print = {x["file"]["fileFingerprint"]: x["file"] for x in found}
    return {f: by_print[n] for f, n in prints.items() if n in by_print}

def export_pack(app, name, kind, out, extra=None):
    p, folder = app.data["profiles"][name], app.folder(name)
    loader, mc = p.get("loader", "fabric"), p["mc"]
    lv = p.get("loader_version")
    if loader != "vanilla" and not lv:
        lv = get_loader(loader).get_latest_loader_version(mc)
    files = [f for f in sorted((folder / "mods").glob("*.jar*"))
             if kind == "own" or not f.name.endswith(".disabled")]
    app.say(tr_status("st.checkingSources"))
    hashes = {f: hashlib.sha1(f.read_bytes()).hexdigest() for f in files}
    mr = on_modrinth(list(hashes.values())) if kind != "curseforge" else {}
    curse = on_curseforge([f for f in files if hashes[f] not in mr]) if kind != "modrinth" else {}
    listed, links, refs, pack = [], [], [], []
    for f in files:
        entry = {"file": f.name.removesuffix(".disabled"), "disabled": f.name.endswith(".disabled")}
        version, hit = mr.get(hashes[f]), curse.get(f)
        if version:
            remote = next(x for x in version["files"] if x["hashes"]["sha1"] == hashes[f])
            entry.update(source="modrinth", project=version["project_id"], version=version["id"])
            links.append({"path": f"mods/{entry['file']}", "hashes": remote["hashes"],
                          "downloads": [remote["url"]], "fileSize": remote["size"]})
        elif hit and (kind == "curseforge" or hit.get("downloadUrl")):
            entry.update(source="curseforge", project=hit["modId"], file_id=hit["id"])
            refs.append({"projectID": hit["modId"], "fileID": hit["id"], "required": True})
        else:
            entry["source"] = "local"
            pack.append(f)
        listed.append(entry)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        if kind == "own":
            manifest, data = "pack.json", {"name": name, "mc": mc, "loader": loader, "loader_version": lv,
                                           "ram": p.get("ram", 4), "args": p.get("args", ""), "mods": listed,
                                           **{k: p[k] for k in ("pack_version", "pack_author", "pack_project") if k in p}}
        elif kind == "modrinth":
            deps = {"minecraft": mc, **({DEPS[loader]: lv} if loader != "vanilla" else {})}
            manifest, data = "modrinth.index.json", {"formatVersion": 1, "game": "minecraft", "versionId": "1.0",
                                                     "name": name, "files": links, "dependencies": deps}
        else:
            loaders = [{"id": f"{loader}-{lv}", "primary": True}] if loader != "vanilla" else []
            manifest, data = "manifest.json", {
                "minecraft": {"version": mc, "modLoaders": loaders}, "manifestType": "minecraftModpack",
                "manifestVersion": 1, "name": name, "version": "1.0", "author": "",
                "files": refs, "overrides": "overrides"}
        z.writestr(manifest, json.dumps(data, indent=2))
        for f in pack:
            z.write(f, f"overrides/mods/{f.name}")
        for f in (folder / "config").rglob("*"):
            if f.is_file():
                z.write(f, f"overrides/{f.relative_to(folder).as_posix()}")
        # dodatkowe pliki wybrane w oknie eksportu (resourcepacks, shaderpacks, scripts, options.txt...)
        done = set()
        for rel in extra or []:
            if rel in ("cprofile", "mods", "config"):
                continue  # zarządzane przez launcher albo już w paczce
            src = safe_path(folder, rel)
            items = [f for f in src.rglob("*") if f.is_file()] if src.is_dir() else ([src] if src.is_file() else [])
            for f in items:
                arc = f.relative_to(folder).as_posix()
                if arc.startswith(("mods/", "config/")) or arc == "cprofile" or arc in done:
                    continue  # mody i config są już w paczce
                done.add(arc)
                z.write(f, f"overrides/{arc}")
    note = tr_status("exp.done", links=len(listed) - len(pack), files=len(pack))
    if kind != "modrinth" and not has_cf_key():
        note += "\n" + tr_status("exp.noKey")
    app.after(0, lambda: messagebox.showinfo(tr_status("dlg.export"), note))

def safe_path(folder, rel):
    """Paczka nie może zapisać niczego poza folderem profilu."""
    dest = (folder / rel).resolve()
    if not dest.is_relative_to(folder.resolve()) or dest.name.lower() == "cprofile":
        raise RuntimeError(tr_status("err.badPath", path=rel))
    return dest

def new_profile(app, name, **settings):
    base, i = name, 2
    while name in app.data["profiles"]:
        name, i = f"{base} {i}", i + 1
    folder = profiles_dir() / uuid.uuid4().hex[:8]
    (folder / "mods").mkdir(parents=True)
    app.data["profiles"][name] = {"dir": folder.name, "mods": {}, "ram": recommended_ram(), **settings}
    app.save()
    return name, folder

def register_mod(p, key, entry):
    """Zapisuje mod w rejestrze profilu. Ten sam plik ma tylko jeden wpis (bez względu na źródło)."""
    mods = p.setdefault("mods", {})
    file = entry["file"].removesuffix(".disabled")
    for old in [k for k, m in mods.items() if m.get("file", "").removesuffix(".disabled") == file]:
        del mods[old]
    mods[key] = {**entry, "file": file}

def recognise(app, name, folder):
    """Rozpoznaje mody po sumie kontrolnej, żeby dało się je aktualizować."""
    files = {hashlib.sha1(f.read_bytes()).hexdigest(): f.name.removesuffix(".disabled")
             for f in (folder / "mods").glob("*.jar*")}
    found = on_modrinth(list(files))
    if not found:
        return
    info = {x["id"]: x for x in api("/projects", ids=json.dumps([v["project_id"] for v in found.values()]))}
    for h, v in found.items():
        project = info[v["project_id"]]
        register_mod(app.data["profiles"][name], project["id"], {
            "title": project["title"], "icon": project.get("icon_url"), "file": files[h],
            "version": v["id"], "number": v["version_number"]})

def mr_source(title):
    """Link do źródła (source_url) z Modrinth, dla projektu o dokładnie tej nazwie."""
    try:
        hits = api("/search", query=title, limit=5, facets=json.dumps([["project_type:mod"]]))["hits"]
        hit = next((h for h in hits if h["title"].lower() == title.lower()), None)
        return api(f"/project/{hit['project_id']}").get("source_url") if hit else None
    except Exception as e:
        print(f"Modrinth source: {type(e).__name__}: {e}")
        return None

def cf_search(title, alt=None):
    """Mody w CurseForge pasujące do nazwy (z kluczem API)."""
    if not has_cf_key():
        return []
    out = []
    for query in dict.fromkeys(q for q in (title, alt) if q):
        try:
            out += cf("GET", "/mods/search", params={"gameId": 432, "classId": 6, "searchFilter": query, "pageSize": 5}) or []
        except Exception as e:
            print(f"CurseForge search: {type(e).__name__}: {e}")
    return out

def cf_pick(mods, mc, loader, want):
    """Plik z CurseForge dla wybranej wersji gry i loadera: (url, sha1, nazwa) albo None."""
    for mod in mods:
        try:
            params = {"gameVersion": mc, "pageSize": 50}
            if CF_LOADERS.get(loader):
                params["modLoaderType"] = CF_LOADERS[loader]
            files = [f for f in cf("GET", f"/mods/{mod['id']}/files", params=params) or [] if f.get("downloadUrl")]
        except Exception as e:
            print(f"CurseForge files: {type(e).__name__}: {e}")
            continue
        exact = [f for f in files if f["fileName"] == want]
        # bez wydania release bierzemy najnowszy plik (beta/alpha), zamiast pomijać mod
        f = exact[0] if exact else next((x for x in files if x["releaseType"] == 1), files[0] if files else None)
        if f:
            return f["downloadUrl"], next((h["value"] for h in f["hashes"] if h["algo"] == 1), None), Path(f["fileName"]).name
    return None

def github_any(sources, want):
    """Pierwszy link do repozytorium, z którego da się wziąć plik."""
    for src in sources:
        found = github_find(src, want)
        if found:
            return found
    return None

def github_find(source, want):
    """Autor zablokował CurseForge: szukamy pliku w wydaniach repozytorium z sourceUrl projektu.
    Zwraca (url, None, nazwa) albo None. Suma kontrolna z CurseForge nie pasuje do pliku z GitHuba, więc jej nie sprawdzamy."""
    m = re.match(r"https?://github\.com/([^/]+)/([^/#?]+)", source or "")
    if not m:
        return None
    owner, repo = m.group(1), m.group(2).removesuffix(".git")
    log(f"GitHub: szukam {want} w wydaniach {owner}/{repo}")
    try:
        r = HTTP.get(f"https://api.github.com/repos/{owner}/{repo}/releases", timeout=30,
                     params={"per_page": 30}, headers={"Accept": "application/vnd.github+json"})
        r.raise_for_status()
        releases = r.json()
    except Exception as e:
        print(f"GitHub: {type(e).__name__}: {e}")
        return None
    base = re.split(r"[-_]\d", want)[0].lower()            # RTG-1.12.2-3.0.jar -> rtg
    nums = re.findall(r"\d+(?:\.\d+)+", want)              # ["1.12.2", "3.5"]: wszystkie muszą się zgadzać
    fuzzy = None
    for rel in releases:                                    # od najnowszego wydania
        for a in rel.get("assets", []):
            n = a["name"]
            if n == want:                                   # dokładnie ten sam plik
                return a["browser_download_url"], None, n
            if fuzzy is None and n.lower().endswith(".jar") and base and base in n.lower() \
                    and nums and all(x in n for x in nums):
                fuzzy = (a["browser_download_url"], None, n)
    return fuzzy

def fetch(app, url, dest, sha1=None):
    app.say(tr_status("st.downloadingFile", name=dest.name))
    download(url, dest, sha1)

def cdn_get(url):
    """Obrazki z CurseForge CDN też wymagają klucza API."""
    headers = {"x-api-key": cf_key()} if ".forgecdn.net/" in url and has_cf_key() else {}
    r = HTTP.get(url, timeout=120, headers=headers)
    r.raise_for_status()
    return r

def attempts(fn, tries=5):
    """Próbuje do 5 razy z rosnącą przerwą; anulowanie przerywa od razu."""
    for n in range(1, tries + 1):
        try:
            return fn()
        except Exception:
            if n == tries or CANCEL.is_set():
                raise
            CANCEL.wait(n)

def _ver_tuple(text):
    """'1.9.11' -> (1, 9, 11). Brak liczb -> ()."""
    nums = re.findall(r"\d+", text or "")
    return tuple(int(n) for n in nums)

def _wanted_version(filename):
    """Numer wersji moda z nazwy pliku CurseForge: SRParasites-1.12.2v1.9.11.jar -> (1, 9, 11)."""
    found = re.findall(r"\d+(?:\.\d+)+", Path(filename).stem)
    return _ver_tuple(found[-1]) if found else ()

def pick_version(versions, wanted_file, exact_only=False):
    """Wybiera wersję moda z Modrinth dla pliku z CurseForge.
    1. Dokładnie ta sama wersja (numer albo nazwa pliku).
    2. Najbliższa WYŻSZA wersja.
    3. Jeśli nie ma wyższej: najbliższa NIŻSZA.
    Przy remisie preferowany jest release. Zwraca (wersja, opis) albo None."""
    if not versions:
        return None
    wv = _wanted_version(wanted_file)
    fname = Path(wanted_file).name.lower()
    def rank(x):
        return 0 if x["version_type"] == "release" else 1
    if wv:
        exact = [x for x in versions if _ver_tuple(x["version_number"]) == wv
                 or fname in [Path(f["filename"]).name.lower() for f in x["files"]]]
        if exact:
            return min(exact, key=rank), "dokładnie ta wersja"
        if exact_only:
            return None
        higher = [x for x in versions if _ver_tuple(x["version_number"]) > wv]
        if higher:
            best = min(_ver_tuple(x["version_number"]) for x in higher)
            cand = [x for x in higher if _ver_tuple(x["version_number"]) == best]
            return min(cand, key=rank), "najbliższa wyższa"
        lower = [x for x in versions if _ver_tuple(x["version_number"]) < wv]
        if lower:
            best = max(_ver_tuple(x["version_number"]) for x in lower)
            cand = [x for x in lower if _ver_tuple(x["version_number"]) == best]
            return min(cand, key=rank), "najbliższa niższa"
    if exact_only:
        return None
    # nie umiemy odczytać wersji z nazwy: jak dotąd, release
    return next((x, "release") for x in versions if x["version_type"] == "release") if any(
        x["version_type"] == "release" for x in versions) else (versions[0], "pierwsza")

def modrinth_find(title, mc, loader, kind="mod", want=None, alt=None, exact_only=False):
    """Szuka moda albo modpacka na Modrinth; zwraca (url, sha1, nazwa pliku) albo None.
    want: nazwa pliku z CurseForge. Najpierw szukamy dokładnie tej wersji, potem release,
    a na końcu bety/alfy, bo niektóre mody mają tylko takie. alt: krótsza nazwa do wyszukiwania."""
    loaders = mr_loaders(loader)
    facets = [[f"project_type:{kind}"]] + ([[f"versions:{mc}"]] if mc else [])
    params = {"loaders": json.dumps(loaders), "game_versions": json.dumps([mc])} if kind == "mod" else {}
    wanted = want.lower() if want else ""
    for query in dict.fromkeys(q for q in (title, alt) if q):
        hits = api("/search", query=query, limit=5, facets=json.dumps(facets))["hits"]
        hits.sort(key=lambda h: h["title"].lower() != query.lower())  # dokładna nazwa na początku
        for hit in hits:
            versions = api(f"/project/{hit['project_id']}/version", **params)
            if not versions:
                continue
            picked = pick_version(versions, want, exact_only) if wanted else None
            if exact_only and not picked:
                continue  # nie ma dokładnej wersji: nie szukamy innej w tym trybie
            v, how = picked if picked else (versions[0], "pierwsza")
            if want and how != "dokładnie ta wersja":
                log(f"Modrinth: {title}: brak wersji {Path(want).name}, wybrano {v['version_number']} ({how})")
            f = next((x for x in v["files"] if x["primary"]), v["files"][0])
            return f["url"], f["hashes"]["sha1"], Path(f["filename"]).name
    return None

def kali_search(q="", type_="", mc="", loader=""):
    """Szuka w sklepie KALI (api.php). Zwraca listę pozycji albo [] gdy adres nie jest ustawiony lub sklep nie odpowiada."""
    base = (settings().get("store_url") or "").rstrip("/")  # czytane za każdym razem: działa od razu po zapisie
    if not base:
        return []
    params = {k: v for k, v in {"q": q, "type": type_, "mc": mc, "loader": loader}.items() if v}
    try:
        r = HTTP.get(f"{base}/api.php", params=params, timeout=15)
        r.raise_for_status()
        return r.json().get("items", [])
    except Exception as e:
        log(f"KALI: {type(e).__name__}: {e}")
        return []

def missing_entry(f, project, title, mc, loader):
    """Wpis na listę brakujących modów profilu (zapisywany w cprofile, obsługiwany w ekranie 'Brakujące')."""
    sha1 = next((h["value"] for h in f.get("hashes", []) if h.get("algo") == 1), None)
    return {"file": Path(f["fileName"]).name, "fileId": f["id"], "project": project["id"],
            "page": (project.get("links") or {}).get("websiteUrl") or "", "sha1": sha1,
            "title": title, "mc": mc, "loader": loader,
            "alt": re.split(r"[-_]\d", f["fileName"])[0]}

def cf_fetch(app, folder, project, file_id, missing, mc=None, loader="fabric"):
    if not has_cf_key():
        raise RuntimeError(tr_status("err.needKey"))
    info = cf("GET", f"/mods/{project}/files/{file_id}")
    sub = "resourcepacks" if info["fileName"].endswith(".zip") else "mods"
    dest = safe_path(folder, f"{sub}/{info['fileName']}")
    if info.get("downloadUrl"):
        return fetch(app, info["downloadUrl"], dest)
    # autor blokuje pobieranie: próbujemy ten sam mod na Modrinth
    proj = cf("GET", f"/mods/{project}")
    title = proj["name"]
    alt = re.split(r"[-_]\d", info["fileName"])[0]  # RTG-1.12.2-... -> RTG
    found = attempts(lambda: modrinth_find(title, mc, loader, want=info["fileName"], alt=alt, exact_only=True)) if mc else None
    if not found:
        found = github_any([proj["links"].get("sourceUrl"), mr_source(title)], info["fileName"])
    if not found:  # nie da się pobrać automatycznie: zostaje na liście brakujących profilu
        return missing.append(missing_entry(info, proj, title, mc, loader))
    url, sha, _ = found
    attempts(lambda: fetch(app, url, dest, sha))

def recognise_cf(app, name, folder, files):
    """Mody z paczki CurseForge dostają nazwę i ikonkę z CurseForge (Modrinth ich często nie zna)."""
    found = []
    for i in range(0, len(files), 50):
        ids = [f["fileID"] for f in files[i:i + 50]]
        found += cf("POST", "/mods/files", json={"fileIds": ids})
    found = [f for f in found if (folder / "mods" / f["fileName"]).is_file()]
    mod_ids = sorted({f["modId"] for f in found})
    info = {}
    for i in range(0, len(mod_ids), 50):
        for m in cf("POST", "/mods", json={"modIds": mod_ids[i:i + 50]}):
            info[m["id"]] = m
    for f in found:
        m = info.get(f["modId"], {})
        register_mod(app.data["profiles"][name], f"cf:{f['modId']}", {
            "title": m.get("name", f["fileName"]),
            "icon": (m.get("logo") or {}).get("thumbnailUrl"),
            "file": f["fileName"], "version": str(f["id"]), "number": f.get("displayName", "")})

def import_pack(app, path, icon=None, into=None, title=None):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        kind = next((k for k in ("pack.json", "modrinth.index.json", "manifest.json") if k in names), None)
        if not kind:
            raise RuntimeError(tr_status("err.unknownPack"))
        index = json.loads(z.read(kind))
        if kind == "pack.json":
            meta = {k: index[k] for k in ("mc", "loader", "loader_version", "ram", "args",
                                          "pack_version", "pack_author", "pack_project") if k in index}
        elif kind == "modrinth.index.json":
            deps = index["dependencies"]
            loader = next((l for l, key in DEPS.items() if key in deps), "vanilla")
            meta = {"mc": deps["minecraft"], "loader": loader, "loader_version": deps.get(DEPS.get(loader))}
        else:
            game = index["minecraft"]
            ids = [x["id"] for x in game.get("modLoaders", [])]
            loader, _, lv = ids[0].partition("-") if ids else ("vanilla", "", None)
            meta = {"mc": game["version"], "loader": loader, "loader_version": lv}
        if into:
            name, folder = into, app.folder(into)
            before = dict(app.data["profiles"][name])
            backup = folder / f"backup-{datetime.now():%Y%m%d-%H%M%S}"
            backup.mkdir()
            if (folder / "config").is_dir():
                shutil.copytree(folder / "config", backup / "config")
            (folder / "mods").rename(backup / "mods")
            (folder / "mods").mkdir()
            app.data["profiles"][name].update(meta, mods={})
        else:
            name, folder = new_profile(app, title or index["name"], **meta)
            INSTALLING.add(folder.name)
        added = []  # pliki, których przed aktualizacją nie było
        try:
            prefixes = ["overrides/", "client-overrides/"]
            if kind == "manifest.json":
                prefixes = [index.get("overrides", "overrides") + "/"]
            for prefix in prefixes:
                for item in names:
                    if item.startswith(prefix) and not item.endswith("/"):
                        dest = safe_path(folder, item[len(prefix):])
                        keep = item[len(prefix):].split("/")[0] in ("options.txt", "servers.dat", "saves")
                        if into and keep and dest.exists():
                            continue  # ustawień i światów gracza nie nadpisujemy
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        if into and not dest.exists():
                            added.append(dest)
                        dest.write_bytes(z.read(item))
            missing = []
            if kind == "pack.json":
                for e in index["mods"]:
                    mod = safe_path(folder, "mods/" + e["file"])
                    if e["source"] == "modrinth":
                        version = api(f"/version/{e['version']}")
                        f = next((x for x in version["files"] if x["filename"] == e["file"]), version["files"][0])
                        fetch(app, f["url"], mod, f["hashes"]["sha1"])
                    elif e["source"] == "curseforge":
                        cf_fetch(app, folder, e["project"], e["file_id"], missing, meta["mc"], meta["loader"])
                    if e["disabled"] and mod.is_file():
                        mod.rename(mod.with_name(mod.name + ".disabled"))
            elif kind == "modrinth.index.json":
                todo = []  # najpierw sprawdzamy wszystko, potem pobieramy po 6 naraz
                for f in index["files"]:
                    if f.get("env", {}).get("client") == "unsupported":
                        continue
                    url = f["downloads"][0]
                    if not url.startswith(("https://cdn.modrinth.com/", "https://github.com/",
                                           "https://raw.githubusercontent.com/", "https://gitlab.com/")):
                        raise RuntimeError(tr_status("err.untrusted", url=url))
                    todo.append((url, safe_path(folder, f["path"]), f["hashes"]["sha1"]))
                if into:
                    added += [x[1] for x in todo if not x[1].exists()]
                with ThreadPoolExecutor(6) as pool:
                    list(pool.map(lambda x: fetch(app, *x), todo))
            else:
                with ThreadPoolExecutor(6) as pool:
                    list(pool.map(lambda f: cf_fetch(app, folder, f["projectID"], f["fileID"], missing, meta["mc"], meta["loader"]),
                                  index["files"]))
            if kind == "manifest.json":
                try:
                    recognise_cf(app, name, folder, index["files"])
                except Exception as e:
                    print(f"Nazwy modów z CurseForge: {type(e).__name__}: {e}")
            recognise(app, name, folder)
            if CANCEL.is_set():  # część błędów wyżej jest łapana po drodze
                raise RuntimeError(tr_status("err.cancelled"))
        except Exception:
            INSTALLING.discard(folder.name)
            if into:  # przywracamy poprzednią wersję
                shutil.rmtree(folder / "mods", ignore_errors=True)
                (backup / "mods").rename(folder / "mods")
                if (backup / "config").is_dir():
                    if CANCEL.is_set():
                        shutil.rmtree(folder / "config", ignore_errors=True)
                    shutil.copytree(backup / "config", folder / "config", dirs_exist_ok=True)
                app.data["profiles"][name] = before
                if CANCEL.is_set():
                    for f in added:
                        f.unlink(missing_ok=True)
                    shutil.rmtree(backup, ignore_errors=True)
                app.save()
            else:
                shutil.rmtree(folder, ignore_errors=True)  # nie zostawiamy połowy profilu
                app.data["profiles"].pop(name, None)
            raise
    if icon:
        try:  # ikonka to ozdoba: jej brak nie może przerwać importu
            Image.open(io.BytesIO(cdn_get(icon).content)).convert("RGBA").resize((128, 128)).save(folder / "icon.png")
        except Exception as e:
            print(f"Ikonka paczki: {type(e).__name__}: {e}")
    INSTALLING.discard(folder.name)
    app.save()
    if missing:
        app.data["profiles"][name]["missing"] = missing
        app.save()
    return name

def install_pack(app, pid, version_id=None, into=None, title=None):
    versions = [api(f"/version/{version_id}")] if version_id else api(f"/project/{pid}/version")
    v = next((x for x in versions if x["version_type"] == "release"), versions[0])
    f = next((x for x in v["files"] if x["primary"]), v["files"][0])
    temp = ROOT / "download.mrpack"
    app.pack_meta({"pid": pid, "version": v["version_number"],
                   "loader": next((l for l in v["loaders"] if l in ("fabric", "forge", "neoforge", "quilt")), ""),
                   "mc": next((g for g in v["game_versions"] if g[:1].isdigit()), "")})
    app.say(tr_status("st.downloadingModpack"))
    download(f["url"], temp, f["hashes"]["sha1"])
    name = import_pack(app, temp, None if into else api(f"/project/{pid}").get("icon_url"), into, title)
    members = api(f"/project/{pid}/members")
    owner = next((m for m in members if m["role"] == "Owner"), members[0] if members else None)
    app.data["profiles"][name].update(pack_version=v["version_number"], pack_project=pid,
                                      pack_author=owner["user"]["username"] if owner else "Modrinth")
    app.save()
    temp.unlink()
    return name

def chosen_gv(f):
    return f.get("gameVersions") or []

def install_cf_pack(app, pid, file_id=None, into=None, title=None):
    mod = cf("GET", f"/mods/{pid[3:]}")
    files = cf("GET", f"/mods/{mod['id']}/files", params={"pageSize": 50})
    files = sorted((f for f in files if not f.get("isServerPack")), key=lambda f: f["fileDate"], reverse=True)
    if not files:
        raise RuntimeError(tr_status("err.noFiles"))
    if file_id:  # wybrana wersja z listy
        f = cf("GET", f"/mods/{mod['id']}/files/{file_id}")
        others = []
    else:
        f = next((x for x in files if x["releaseType"] == 1), files[0])
        others = [x for x in files if x["id"] != f["id"]][:5]
    icon = (mod.get("logo") or {}).get("thumbnailUrl")
    # najpierw CurseForge: wybrane wydanie, potem kolejne (od najnowszego), aż któreś się pobierze
    temp, chosen, errors = ROOT / "download.zip", None, []
    for cand in [f] + others:
        if CANCEL.is_set():
            raise RuntimeError(tr_status("err.cancelled"))
        sha = next((h["value"] for h in cand.get("hashes", []) if h["algo"] == 1), None)
        url = cand.get("downloadUrl")
        if not url:  # autor wyłączył pobieranie z zewnątrz: nie próbujemy dalej tego pliku
            errors.append(tr_status("err.blockedFile", name=cand['displayName']))
            continue
        gv = [g.lower() for g in chosen_gv(cand)]
        app.pack_meta({"pid": pid, "version": cand["displayName"],
                       "loader": next((l for l in gv if l in ("fabric", "forge", "neoforge", "quilt")), ""),
                       "mc": next((g for g in chosen_gv(cand) if g[:1].isdigit()), "")})
        try:
            download(url, temp, sha)
            chosen = cand
            break
        except Exception as e:
            errors.append(f"{cand['displayName']}: {type(e).__name__}")
            log(f"CurseForge paczka {cand['displayName']}: {type(e).__name__}: {e}")
    if chosen:
        f = chosen
    else:
        # żadne wydanie nie chce się pobrać z CurseForge: ta sama paczka z Modrinth, w tej samej wersji gry
        mc = next((g for g in f.get("gameVersions", []) if g[:1].isdigit()), None)
        found = attempts(lambda: modrinth_find(mod["name"], mc, None, "modpack", want=f["fileName"]))
        if not found:
            raise RuntimeError(tr_status("err.packBlocked", url=mod['links']['websiteUrl']))
        url, sha, _ = found
        temp = ROOT / "download.mrpack"
        attempts(lambda: download(url, temp, sha))
    name = import_pack(app, temp, icon, into, title)
    app.data["profiles"][name].update(pack_version=f["displayName"],
                                      pack_author=mod["authors"][0]["name"] if mod["authors"] else "CurseForge")
    app.save()
    temp.unlink()
    return name

def import_instance(app, src, kind):
    """Kopiuje instancję z CurseForge albo Prism/MultiMC do nowego profilu."""
    game = src
    if kind == "curseforge":
        file = src / "minecraftinstance.json"
        if not file.is_file():
            raise RuntimeError(tr_status("err.noInFolder", name="minecraftinstance.json"))
        data = json.loads(file.read_text("utf-8"))
        title, mc = data.get("name") or src.name, data["gameVersion"]
        loader, _, lv = ((data.get("baseModLoader") or {}).get("name") or "vanilla").partition("-")
        lv = lv.removesuffix(f"-{mc}") or None
    else:
        file = src / "mmc-pack.json"
        if not file.is_file():
            raise RuntimeError(tr_status("err.noInFolder", name="mmc-pack.json"))
        parts = {c["uid"]: c.get("version") for c in json.loads(file.read_text("utf-8"))["components"]}
        title, mc, loader, lv = src.name, parts["net.minecraft"], "vanilla", None
        cfg = src / "instance.cfg"
        if cfg.is_file():
            found = re.search(r"^name=(.+)$", cfg.read_text("utf-8", "replace"), re.M)
            title = found[1].strip() if found else title
        for uid, key in [("net.fabricmc.fabric-loader", "fabric"), ("org.quiltmc.quilt-loader", "quilt"),
                         ("net.minecraftforge", "forge"), ("net.neoforged", "neoforge")]:
            if uid in parts:
                loader, lv = key, parts[uid]
        game = next((src / d for d in (".minecraft", "minecraft") if (src / d).is_dir()), src)
    name, folder = new_profile(app, title, mc=mc, loader=loader, loader_version=lv)
    try:
        for item in ("mods", "config", "resourcepacks", "shaderpacks", "saves", "options.txt", "servers.dat"):
            source = game / item
            app.say(tr_status("st.copying", item=item))
            if source.is_dir():
                shutil.copytree(source, folder / item, dirs_exist_ok=True)
            elif source.is_file():
                shutil.copy2(source, folder / item)
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        app.data["profiles"].pop(name, None)
        raise
    try:
        recognise(app, name, folder)
    except requests.RequestException:
        pass  # offline: mody zostają jako ręcznie dodane
    app.save()

def get_launcher(say):
    dest = ROOT / "launcher"
    exe = next(dest.rglob("MinecraftLauncher.exe"), None)
    if exe:
        return exe
    say(tr_status("st.officialLauncher"))
    dest.mkdir(parents=True, exist_ok=True)
    msi = ROOT / "MinecraftInstaller.msi"
    msi.write_bytes(get("https://launcher.mojang.com/download/MinecraftInstaller.msi").content)
    subprocess.run(f'msiexec /a "{msi}" /qn TARGETDIR="{dest}"', check=True)
    exe = next(dest.rglob("MinecraftLauncher.exe"), None)
    if not exe:
        raise RuntimeError(tr_status("err.noLauncher"))
    return exe


# ---- pomocnicze z dawnego launcher.py (bez okien Tk) ----
NOTIFY = lambda text: None  # Backend podpina tu pasek statusu


class messagebox:
    """Zastępuje okienka Tk: komunikat trafia w pasek statusu."""
    @staticmethod
    def showerror(title, text, **kw):
        NOTIFY(f"{title}: {text}")
    showinfo = showwarning = showerror


def migrate_old_state():
    """Profile ze starego state.json dostają plik cprofile (jednorazowo)."""
    if not STATE.exists():
        return
    for name, p in json.loads(STATE.read_text("utf-8"))["profiles"].items():
        folder = profiles_dir() / p["dir"]
        if folder.is_dir() and not (folder / "cprofile").exists():
            (folder / "cprofile").write_text(json.dumps({"name": name, **p}), "utf-8")
    STATE.rename(STATE.with_suffix(".old"))


def fetch_loader_icons():
    """Pobiera brakujące ikonki loaderów do config/loaders jako PNG 64x64. True, gdy coś pobrano."""
    folder, changed = CONFIG / "loaders", False
    for name, url in LOADER_ICONS.items():
        if (folder / f"{name}.png").is_file():
            continue
        try:
            folder.mkdir(parents=True, exist_ok=True)
            img = Image.open(io.BytesIO(cdn_get(url).content)).convert("RGBA")
            img.resize((64, 64), Image.LANCZOS).save(folder / f"{name}.png")
            changed = True
        except Exception as e:
            log(f"ikonka {name}: {type(e).__name__}: {e}")
    return changed


def default_profiles():
    """Domyślny folder profili: w EXE Dokumenty/KaliLauncher/profiles, przy uruchomieniu ze źródeł obok launchera."""
    return (_documents_dir() / "KaliLauncher" / "profiles") if USER_DATA else BASE / "profiles"

def run_root():
    """Folder run/ (gra, pobierane pliki): w EXE obok folderu profili (Dokumenty/KaliLauncher/run
    albo obok wybranego folderu profili), przy uruchomieniu ze źródeł obok launchera."""
    return profiles_dir().parent / "run" if USER_DATA else BASE / "run"

def profiles_dir():
    """Folder profili: wybrany w ustawieniach, a gdy go nie ma, domyślny."""
    custom = (settings().get("profiles_dir") or "").strip()
    return Path(custom) if custom else default_profiles()
CF_KEY = CONFIG / "cf_key.txt"
ICON_CACHE = {}  # url -> obrazek jako data:, znika po zamknięciu programu


def loader_match(profile_loader, loaders):
    """Czy loader profilu jest na liście loaderów wersji (Legacy Fabric ma w Modrinth własną nazwę)."""
    names = L.mr_loaders(profile_loader) if L else [profile_loader]
    if profile_loader == "legacyfabric":
        names = names + ["fabric"]  # mody z CurseForge oznaczone jako Fabric
    return any(n in loaders for n in names)
ASSET_DIRS = {"resourcepack": "resourcepacks", "shader": "shaderpacks", "datapack": "datapacks"}
CF_CLASSES = {"mod": 6, "modpack": 4471, "resourcepack": 12, "shader": 6552, "datapack": 6945}
THEMES = {"orange": ("#f16436", "#ff7a4d", "#7a341b"), "green": ("#1f9d55", "#2cbc6a", "#14522e"),
          "blue": ("#2f7de1", "#4a95f5", "#173d6e"), "purple": ("#8b5cf6", "#a379ff", "#432b7a"),
          "red": ("#d7373f", "#ee5058", "#6e1c20")}

L = sys.modules[__name__]  # logika jest w tym samym pliku
LOAD_ERROR = ""


def total_ram_gb():
    """Ile RAM ma komputer (GB). Windows: GlobalMemoryStatusEx, Linux/macOS: sysconf. 0 gdy nieznane."""
    try:
        if os.name == "nt":
            import ctypes
            class MemoryStatus(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            st = MemoryStatus()
            st.dwLength = ctypes.sizeof(MemoryStatus)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))
            return st.ullTotalPhys / 2**30
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    except Exception:
        return 0


def recommended_ram():
    """Zalecany przydział RAM (GB): RAM komputera minus 4 GB, najwyżej 8 GB."""
    total = total_ram_gb()
    cap = max(2, int(total - 4)) if total else 4
    return min(cap, 8)


def settings():
    try:
        return json.loads((CONFIG / "settings.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}


# po starcie ustawiamy run/ względem folderu profili z ustawień (zmiana folderu = restart)
ROOT = run_root()
OFFICIAL, STATE = ROOT / "minecraft", ROOT / "state.json"

def html_to_text(raw):
    """Opis z CurseForge (HTML) na zwykły tekst z podziałem na akapity."""
    text = re.sub(r"(?i)<br\s*/?>|</p>|</h\d>|</div>", "\n", raw or "")
    text = re.sub(r"(?i)<li[^>]*>", "- ", text)
    text = re.sub(r"<img[^>]*>", "", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = html_lib.unescape(text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def clean_md(text):
    """Opis z Modrinth do QML: usuwa obrazki, odznaki i przypisy [1], zostawia nagłówki, listy i pogrubienia."""
    text = re.sub(r"\[!\[[^\]]*\]\([^)]*\)\]\([^)]*\)", "", text)  # odznaki [![alt](img)](link)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)                   # zwykłe obrazki
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)              # [tekst](link) -> tekst
    text = re.sub(r"\[([^\]]+)\]\[\d+\]", r"\1", text)              # [tekst][1] -> tekst
    text = re.sub(r"\[(\d+)\]", "", text)                               # pozostałe przypisy [1]
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def sha(text):
    return hashlib.sha1(text.encode()).hexdigest()


class Adapter:
    """Zastępuje okno Tk dla funkcji z launcher.py (instalacja modów i paczek)."""
    def __init__(self, backend):
        self.backend = backend
        self.pending = {}

    @property
    def data(self):
        return {"profiles": self.backend._raw}

    def folder(self, name):
        return profiles_dir() / self.backend._raw[name]["dir"]

    def save(self):
        self.backend.save_all()

    def say(self, text):
        self.backend.set_status(text)

    def after(self, ms, fn, *args):
        try:
            fn(*args)
        except Exception:
            pass  # okienka Tk nie istnieją; komunikat trafia w pasek statusu

    def show_mods(self):
        pass

    def notify(self, text):
        self.backend.set_status(text)

    def pack_meta(self, info):
        self.backend.packInfoReady.emit(json.dumps(info))

    def install_mod(self, name, pid, seen, version_id=None):
        return L.Launcher.install_mod(self, name, pid, seen, version_id)

    def install_cf_mod(self, name, pid, seen, version_id=None):
        return L.Launcher.install_cf_mod(self, name, pid, seen, version_id)


LANGUAGES = [("en", "English"), ("pl", "Polski"), ("de", "Deutsch"), ("es", "Español"), ("fr", "Français"),
              ("pt", "Português"), ("ru", "Русский"), ("uk", "Українська"), ("zh", "简体中文"), ("ja", "日本語")]


def _read_lang(code):
    try:
        return json.loads((RES / "lang" / f"{code}.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}


TEXTS = {}  # teksty aktualnie wybranego języka (wypełnia load_strings)


def load_strings(code):
    """Teksty wybranego języka; brakujące klucze dopełniane angielskim, a potem samym kluczem."""
    strings = _read_lang("en")
    if code != "en":
        strings.update(_read_lang(code))
    TEXTS.clear()
    TEXTS.update(strings)
    return strings


def tr_status(key, **kw):
    """Komunikat statusu w wybranym języku: tr_status("st.downloading", title=...)."""
    s = TEXTS.get(key, key)
    for k, v in kw.items():
        s = s.replace("{" + k + "}", str(v))
    return s


# Tryb jasny/ciemny. Każdy kolor z ciemnego trybu ma odpowiednik jasny (HEX_LIGHT).
# W ciemnym trybie wartości są takie same jak dotąd, w jasnym kolory dostają srebrny odcień.
HEX_LIGHT = {
    "#141414": "#c9cdd3", "#0d0d0d": "#b5bac1", "#181818": "#bfc4cb", "#242424": "#d8dce1",
    "#1e1e1e": "#d8dce1", "#1d1d1d": "#d0d4d9", "#1f1f1f": "#d0d4d9", "#1b1b1b": "#c3c8ce",
    "#1c1c1c": "#a9aeb6", "#2e2e2e": "#b6bbc2", "#2c2c2c": "#cdd2d8", "#3a3a3a": "#b0b5bc",
    "#333333": "#aab0b7", "#333": "#aab0b7", "#444444": "#9ea3aa", "#4a4a4a": "#9ea3aa",
    "#555555": "#8e939a", "#5a5a5a": "#8e939a", "#eeeeee": "#1a1a1a", "#eee": "#1a1a1a",
    "#f2f2f2": "#1a1a1a", "#dddddd": "#2a2a2a", "#ccc": "#2a2a2a", "#aaaaaa": "#4a4f55",
    "#aaa": "#4a4f55", "#9a9a9a": "#4a4f55", "#999999": "#4a4f55", "#999": "#4a4f55",
    "#888888": "#62676e", "#888": "#62676e", "#777777": "#62676e",
}
DARK_NAMED = {"window": "#141414", "side": "#0d0d0d", "header": "#181818", "card": "#242424", "text": "#eeeeee",
              "nav": "#1c1c1c", "navText": "#ffffff", "hover": "#2c2c2c", "cardDim": "#1b1b1b", "row": "#1e1e1e"}
LIGHT_NAMED = {k: HEX_LIGHT[v] for k, v in DARK_NAMED.items() if v in HEX_LIGHT}
LIGHT_NAMED["navText"] = "#1a1a1a"
PALETTES = {"dark": DARK_NAMED, "light": LIGHT_NAMED}
HEXMAP = {"dark": {h: h for h in HEX_LIGHT}, "light": HEX_LIGHT}
BG_FILE = CONFIG / "bg_blurred.jpg"  # własne tło: rozmyte i lekko powiększone

def _mix(a, b, t):
    pa = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    pb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(pa, pb))

def accent_colors():
    """Akcent: własny kolor z color pickera, a gdy go nie ma, kolor wybranego motywu."""
    s = settings()
    custom = (s.get("accent_custom") or "").strip()
    if re.fullmatch(r"#[0-9a-fA-F]{6}", custom):
        return [custom, _mix(custom, "#ffffff", 0.2), _mix(custom, "#000000", 0.45)]
    return list(THEMES.get(s.get("theme", "orange"), THEMES["orange"]))

def look_state():
    """Tryb, tryb tła i adres obrazka tła (z numerem wersji, żeby QML przeładował zmieniony plik)."""
    s = settings()
    mode = s.get("mode") if s.get("mode") in PALETTES else "dark"
    url = ""
    if s.get("bg_mode") == "image" and BG_FILE.is_file():
        url = QUrl.fromLocalFile(str(BG_FILE)).toString() + f"?v={int(BG_FILE.stat().st_mtime)}"
    return mode, s.get("bg_mode", "ambient"), url

def make_background(src):
    img = Image.open(src).convert("RGB")
    img.thumbnail((2560, 1440))
    w, h = img.size
    zoom = img.crop((int(w * 0.05), int(h * 0.05), int(w * 0.95), int(h * 0.95))).resize((w, h), Image.LANCZOS)
    CONFIG.mkdir(parents=True, exist_ok=True)
    zoom.filter(ImageFilter.GaussianBlur(14)).save(BG_FILE, quality=90)

class Backend(QObject):
    screenChanged = Signal()
    modsChanged = Signal()
    statusChanged = Signal()
    profilesChanged = Signal()
    iconsReady = Signal()
    resultsChanged = Signal()
    storeChanged = Signal()
    resultsReady = Signal(object)
    installDone = Signal(object)
    projectReady = Signal(object)
    projectChanged = Signal()
    versionsReady = Signal(str)        # JSON: QML wczytuje go przez JSON.parse
    loaderVersionsReady = Signal(str)
    profileDone = Signal(str)
    settingsDone = Signal(str)
    downloadsChanged = Signal()
    mcVersionsReady = Signal()
    assetsChanged = Signal()
    targetsReady = Signal(str)
    updatesReady = Signal(str)
    packInfoReady = Signal(str)
    exportRequested = Signal(str)
    profileDialogRequested = Signal(str, str)
    loaderIconsReady = Signal()
    themeChanged = Signal()

    def __init__(self):
        super().__init__()
        self._profiles, self._raw, self._status = [], {}, ""
        self._screen, self._current, self._mods = "home", "", []
        self._mode, self._browse_for = "profile", ""
        self._results, self._gen, self._offset = [], 0, 0
        self._seen, self._loading, self._can_more = set(), False, False
        self._default_source = L.SETTINGS["source"] if L else settings().get("source", "curseforge")
        self._accent = accent_colors()
        self._look, self._bg_mode, self._bg_image = look_state()
        self._strings = load_strings(settings().get("language", "en"))
        self._status = tr_status("st.ready")
        self._adapter = Adapter(self) if L else None
        global NOTIFY
        NOTIFY = self.set_status
        self.iconsReady.connect(self._build_mods)
        self.resultsReady.connect(self._on_results)
        self.installDone.connect(self._on_installed)
        self.projectReady.connect(self._on_project)
        self._project, self._project_open, self._project_loading = {}, False, False
        self._jobs = 0  # zadania pobierania w toku (blokują usuwanie profilu, jak w Tk)
        self._store_ok = False
        global MANUAL
        MANUAL = ManualBroker()  # most do okna przeglądarki (tworzony w wątku GUI)
        threading.Thread(target=self._check_store, daemon=True).start()
        self._dl_rows, self._dl_json, self._dl_prog = [], "[]", 0.0
        self._pending = {}  # paczki w trakcie pobierania: pid -> dane kafelka
        self.packInfoReady.connect(self._on_pack_info)
        self._mc_versions = []
        self._assets = {}
        self._updates = set()  # pid modów, które mają nowszą wersję
        self.updatesReady.connect(self._on_updates)
        threading.Thread(target=self._load_mc_versions, daemon=True).start()
        # postęp pobierania odświeżany co 250 ms z L.ACTIVE (ten sam słownik co w Tk)
        self._dl_timer = QTimer(self)
        self._dl_timer.timeout.connect(self._tick_downloads)
        self._dl_timer.start(250)
        migrate_old_state()
        self.scan()
        self.loaderIconsReady.connect(self.scan)
        threading.Thread(target=self._loader_icons_worker, daemon=True).start()

    def _loader_icons_worker(self):
        if fetch_loader_icons():
            self.loaderIconsReady.emit()

    @Slot(str, result=str)
    def tr(self, key):
        """Tłumaczenie tekstu dla QML: backend.tr("nav.home")."""
        return self._strings.get(key, key)

    # ---- właściwości dla QML ----
    @Property("QVariantList", notify=profilesChanged)
    def profiles(self):
        return self._profiles

    @Property(str, notify=statusChanged)
    def status(self):
        return self._status

    @Property("QVariantList", notify=themeChanged)
    def accent(self):
        return self._accent

    @Property("QVariantMap", notify=themeChanged)
    def pal(self):
        return {**PALETTES[self._look], **HEXMAP[self._look]}

    @Property(str, notify=themeChanged)
    def bgMode(self):
        return self._bg_mode

    @Property(str, notify=themeChanged)
    def bgImage(self):
        return self._bg_image

    @Slot()
    def applyTheme(self):
        self._accent = accent_colors()
        self._look, self._bg_mode, self._bg_image = look_state()
        self.themeChanged.emit()

    def _patch_settings(self, **kw):
        current = settings()
        current.update(kw)
        CONFIG.mkdir(parents=True, exist_ok=True)
        (CONFIG / "settings.json").write_text(json.dumps(current, indent=2), "utf-8")

    @Slot(str)
    def setBackground(self, path):
        try:
            make_background(path)
        except Exception as e:
            return self.set_status(tr_status("st.error", err=f"{type(e).__name__}: {e}"))
        self._patch_settings(bg_mode="image")
        self.applyTheme()

    @Slot()
    def clearBackground(self):
        BG_FILE.unlink(missing_ok=True)
        self._patch_settings(bg_mode="ambient")
        self.applyTheme()

    @Property(str, constant=True)
    def source(self):
        return self._default_source

    @Property(str, notify=screenChanged)
    def screen(self):
        return self._screen

    @Property(str, notify=screenChanged)
    def currentName(self):
        return self._current

    @Property(str, notify=screenChanged)
    def currentMc(self):
        p = self._raw.get(self._current, {})
        return f"MC {p.get('mc', '')}  |  {p.get('loader', '')}"

    @Property(str, notify=screenChanged)
    def browseTitle(self):
        if self._mode == "browse":
            return tr_status("nav.browse")
        if self._mode == "packs":
            return tr_status("browser.kind.modpacks")
        p = self._raw.get(self._browse_for, {})
        return f"{self._browse_for}   |   {p.get('loader', '')} {p.get('mc', '')}"

    @Property("QVariantList", notify=modsChanged)
    def mods(self):
        return self._mods

    @Property(bool, notify=storeChanged)
    def storeOk(self):
        """Czy adres sklepu KALI odpowiedział poprawnie (przycisk KALI pojawia się tylko wtedy)."""
        return self._store_ok

    @Property("QVariantList", notify=resultsChanged)
    def results(self):
        return self._results

    @Property(bool, notify=resultsChanged)
    def loading(self):
        return self._loading

    @Property(bool, notify=resultsChanged)
    def canMore(self):
        return self._can_more

    @Property("QVariantMap", notify=projectChanged)
    def project(self):
        return self._project

    @Property(bool, notify=projectChanged)
    def projectOpen(self):
        return self._project_open

    @Property(bool, constant=True)
    def glintOn(self):
        """Poświata enchantu: w każdym motywie, gdy włączona w ustawieniach."""
        return bool(settings().get("glint", True))

    @Property(bool, constant=True)
    def hasVscode(self):
        return bool(self._code_path())

    @Property(bool, notify=projectChanged)
    def projectLoading(self):
        return self._project_loading

    # ---- dane profili ----
    def scan(self):
        """Ten sam format co w launcher.py: profiles/<dir>/cprofile."""
        found, self._raw = [], {}
        for file in sorted(profiles_dir().glob("*/cprofile")):
            try:
                p = json.loads(file.read_text("utf-8") or "{}")
            except ValueError:
                continue
            if "mc" not in p:
                continue
            name = p.get("name") or file.parent.name
            if p.get("loader") == "legacy-fabric":  # nazwa z Modrinth -> nazwa loadera w launcherze
                p["loader"] = "legacyfabric"
            p["dir"] = file.parent.name
            seen = {}
            for k, m in p.get("mods", {}).items():
                seen.setdefault(m.get("file", "").removesuffix(".disabled"), (k, m))
            p["mods"] = {k: m for k, m in seen.values()}
            self._raw[name] = p
            loader = p.get("loader", "fabric")
            icon = file.parent / "icon.png"
            custom = CONFIG / "loaders" / f"{loader}.png"
            if file.parent.name in L.INSTALLING:
                continue
            found.append({
                "name": name, "mc": p["mc"], "loader": loader,
                "pack": pack_short(p.get("pack_version")),
                "icon": QUrl.fromLocalFile(str(icon)).toString() if icon.is_file() else "",
                "loaderIcon": QUrl.fromLocalFile(str(rounded_icon(custom))).toString() if custom.is_file() else "",
                "loading": False, "pid": "", "missing": len(p.get("missing", [])),
            })
        for pid, pe in self._pending.items():
            custom = CONFIG / "loaders" / f"{pe['loader']}.png"
            found.append({
                "name": pe["title"], "mc": pe["mc"], "loader": pe["loader"] or "",
                "pack": pe["version"].removesuffix(".zip"), "icon": pe["icon"],
                "loaderIcon": QUrl.fromLocalFile(str(rounded_icon(custom))).toString() if custom.is_file() else "",
                "loading": True, "pid": pid, "missing": 0,
            })
        self._profiles = found
        self.profilesChanged.emit()

    def _code_path(self):
        local = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Microsoft VS Code/Code.exe"
        return shutil.which("code") or (str(local) if local.is_file() else None)

    @Slot(str)
    def openFolder(self, name):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._folder(name))))

    @Slot()
    def openCfGuide(self):
        """Poradnik: skąd wziąć klucz API CurseForge (stały adres, nie z QML)."""
        QDesktopServices.openUrl(QUrl("https://console.curseforge.com/"))

    @Slot(str)
    def openInCode(self, name):
        code = self._code_path()
        if code:
            subprocess.Popen([code, str(self._folder(name))], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    @Slot(str)
    def deleteProfile(self, name):
        if self._jobs:
            return self.set_status(tr_status("st.waitDownloads"))
        if name not in self._raw:
            return
        shutil.rmtree(self._folder(name), ignore_errors=True)
        self._screen, self._current = "home", ""
        self.scan()
        self.screenChanged.emit()
        self.set_status(tr_status("st.profileDeleted", name=name))

    def _folder(self, name=None):
        return profiles_dir() / self._raw[name or self._current]["dir"]

    def _save(self, name):
        p = self._raw[name]
        data = {k: v for k, v in p.items() if k != "dir"}
        (profiles_dir() / p["dir"] / "cprofile").write_text(json.dumps({"name": name, **data}, indent=2), "utf-8")

    def save_all(self):
        for name in self._raw:
            self._save(name)

    def set_status(self, text):
        self._status = text
        self.statusChanged.emit()

    # ---- ikonki (tylko w pamięci, nic nie trafia na dysk) ----
    def _local(self, url):
        return ICON_CACHE.get(url, "")

    def _fetch_icons(self, urls):
        """Pobiera brakujące ikonki do pamięci. Zwraca True, jeśli coś pobrano."""
        changed = False
        for url in set(u for u in urls if u):
            if url in ICON_CACHE:
                continue
            try:
                raw = cdn_get(url).content
                img = Image.open(io.BytesIO(raw)).convert("RGBA")
                img.thumbnail((128, 128))
                buf = io.BytesIO()
                img.save(buf, "PNG")
                ICON_CACHE[url] = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
                changed = True
            except Exception:
                pass  # brak ikonki nie jest problemem
        return changed

    def _icons_async(self, urls):
        if self._fetch_icons(urls):
            self.iconsReady.emit()

    # ---- mody profilu ----
    def _build_mods(self):
        """Lista modów profilu: zarejestrowane i ręcznie dodane pliki .jar."""
        if not self._current or self._current not in self._raw:
            self._mods = []
            return self.modsChanged.emit()
        p = self._raw[self._current]
        folder = self._folder() / "mods"
        folder.mkdir(exist_ok=True)
        registered = p.get("mods", {})
        known = {m["file"].removesuffix(".disabled") for m in registered.values()}
        entries = [(pid, m.get("title", m["file"]), m["file"], m.get("number", ""), m.get("icon"))
                   for pid, m in registered.items()]
        for f in sorted({x.name.removesuffix(".disabled") for x in folder.glob("*.jar*")
                         if x.suffix in (".jar", ".disabled")} - known):
            entries.append((f"file:{f}", f, f, "", None))
        rows, urls = [], []
        for pid, title, file, number, icon in entries:
            on, off = folder / file, folder / (file + ".disabled")
            if icon:
                urls.append(icon)
            rows.append({"pid": pid, "title": title, "file": file, "number": number, "iconUrl": icon or "",
                         "icon": self._local(icon), "enabled": on.is_file(),
                         "present": on.is_file() or off.is_file(), "update": pid in self._updates})
        self._mods = rows
        self.modsChanged.emit()
        if urls:
            threading.Thread(target=self._icons_async, args=(urls,), daemon=True).start()

    # ---- ekrany ----
    @Slot(str)
    @Slot(str)
    def openMissing(self, name):
        """Ekran 'Brakujące mody' dla profilu (z odznaki na kafelku)."""
        L.log(f"Ekran brakujących modów: {name}")
        self.open(name)
        self._screen = "missing"
        self.screenChanged.emit()

    @Slot(str)
    def backFromMissing(self, name):
        """Przycisk Wróć z ekranu brakujących: wraca do listy profili."""
        L.log(f"Ekran brakujących modów: powrót do listy profili (z {name})")
        self.home()

    @Slot(str, result=str)
    def missingJson(self, name):
        p = self._raw.get(name, {})
        return json.dumps([{"i": i, "file": m["file"], "title": m["title"]}
                           for i, m in enumerate(p.get("missing", []))], ensure_ascii=False)

    @Slot(str, int, str)
    def missingAction(self, name, idx, action):
        """Akcja na brakującym modzie: browser (okno przeglądarki), other (inna wersja), skip (pomiń)."""
        threading.Thread(target=self._missing_worker, args=(name, idx, action), daemon=True).start()

    def _missing_worker(self, name, idx, action):
        p = self._raw.get(name)
        items = p.get("missing", []) if p else []
        if not (0 <= idx < len(items)):
            return
        m = items[idx]
        folder = self._adapter.folder(name)
        dest = folder / "mods" / m["file"]
        try:
            if action == "browser":
                info = {"id": m["fileId"], "fileName": m["file"], "hashes": [{"algo": 1, "value": m["sha1"]}]}
                if not L.manual_download(info, dest, m["page"]):
                    return
            elif action == "other":
                # kolejność: Modrinth (najbliższa wyższa wersja, potem niższa) -> GitHub -> przeglądarka
                found = L.attempts(lambda: L.modrinth_find(m["title"], m["mc"], m["loader"], want=m["file"], alt=m["alt"]))
                if not found:
                    found = L.github_any([m["page"], L.mr_source(m["title"])], m["file"])
                if found:
                    url, sha, fname = found
                    dest = folder / "mods" / fname
                    L.download(url, dest, sha)
                else:
                    self.set_status(tr_status("st.missingNotFound", title=m["title"]))
                    info = {"id": m["fileId"], "fileName": m["file"], "hashes": [{"algo": 1, "value": m["sha1"]}]}
                    if not L.manual_download(info, dest, m["page"]):
                        return
            elif action != "skip":
                return
            if action != "skip":
                L.register_mod(p, f"cf:{m['project']}", {"title": m["title"], "version": str(m["fileId"]),
                                                          "number": "", "file": dest.name, "icon": None})
            p["missing"] = [x for x in p.get("missing", []) if x is not m]
            self._save(name)
            self.scan()  # przebudowa kafelków: licznik brakujących i przycisk Akcje muszą się zaktualizować
        except Exception as e:
            L.log(f"Brakujący mod {m['file']}: {type(e).__name__}: {e}")
            self.set_status(tr_status("st.error", err=f"{type(e).__name__}: {e}"))

    @Slot(str)
    def open(self, name):
        self._current, self._screen = name, "profile"
        self.screenChanged.emit()
        self._build_mods()

    @Slot()
    def home(self):
        self._screen, self._current = "home", ""
        self.screenChanged.emit()

    @Slot(str, str)
    def openBrowser(self, mode, name):
        self._mode, self._browse_for = mode, name
        if mode == "profile":
            self._current = name
        self._screen = "browser"
        self._results, self._offset, self._seen = [], 0, set()
        self.screenChanged.emit()
        self.resultsChanged.emit()

    @Slot()
    def back(self):
        # Wróć zawsze wraca do listy profili (My profiles), nie do konkretnego profilu
        self.home()

    @Slot(str)
    def toggle(self, pid):
        row = next((r for r in self._mods if r["pid"] == pid), None)
        if not row:
            return
        folder = self._folder() / "mods"
        on, off = folder / row["file"], folder / (row["file"] + ".disabled")
        try:
            off.rename(on) if off.is_file() else on.rename(off)
        except OSError as e:
            self.set_status(tr_status("st.closeGame", err=e))
        self._build_mods()

    @Slot(str)
    def removeMods(self, json_list):
        pids = json.loads(json_list)
        registered = self._raw[self._current].setdefault("mods", {})
        folder = self._folder() / "mods"
        for pid in pids:
            m = registered.pop(pid, None)
            file = m["file"] if m else pid.removeprefix("file:")
            for f in (file, file + ".disabled"):
                (folder / f).unlink(missing_ok=True)
        self._save(self._current)
        self._build_mods()
        self.set_status(tr_status("st.removedCount", n=len(pids)))

    def _menu_qss(self):
        """Wygląd zwykłych menu Qt (import paczki) zgodny z trybem i akcentem."""
        p, hexes = PALETTES[self._look], HEXMAP[self._look]
        text = hexes["#eeeeee"]
        return (f"QMenu {{ background: {p['card']}; color: {text}; border: 1px solid {self._accent[0]}; padding: 4px; }}"
                f" QMenu::item {{ padding: 6px 18px; background: transparent; }}"
                f" QMenu::item:selected {{ background: {p['hover']}; color: {self._accent[0]}; }}")

    @Slot()
    def openImportMenu(self):
        """Importuj paczkę: te same sześć pozycji co w starym launcherze."""
        menu = QMenu()
        menu.setStyleSheet(self._menu_qss())
        menu.addAction(tr_status("imp.own"), lambda: self._pick_pack(tr_status("dlg.packs") + " (*.zip)"))
        menu.addAction(tr_status("imp.cfPack"), lambda: self._pick_pack(tr_status("dlg.packs") + " (*.zip)"))
        menu.addAction("CurseForge – Project ID", self._cf_by_id)
        menu.addAction(tr_status("imp.cfFolder"), lambda: self._import_folder("curseforge"))
        menu.addAction(tr_status("imp.mrPack"), lambda: self._pick_pack(tr_status("dlg.packs") + " (*.mrpack)"))
        menu.addAction(tr_status("imp.prism"), lambda: self._import_folder("prism"))
        menu.exec(QCursor.pos())

    def _run_job(self, fn, ok_text):
        """Praca w tle z licznikiem zadań (blokuje usuwanie profilu, jak w Tk)."""
        if not L:
            return self.set_status(LOAD_ERROR)
        L.CANCEL.clear()
        self._jobs += 1
        self.set_status(tr_status("st.importing"))
        threading.Thread(target=self._job_worker, args=(fn, ok_text), daemon=True).start()

    def _job_worker(self, fn, ok_text):
        try:
            fn()
            self.set_status(ok_text)
        except Exception as e:
            L.log(f"import błąd: {type(e).__name__}: {e}")
            self.set_status(tr_status("st.errorImport", err=f"{type(e).__name__}: {e}"))
        self.installDone.emit(None)

    def _pick_pack(self, filt):
        path, _ = QFileDialog.getOpenFileName(None, tr_status("dlg.pack"), "", filt)
        if path:
            self._run_job(lambda: L.import_pack(self._adapter, path), tr_status("st.packImported"))

    def _cf_by_id(self):
        if not has_cf_key():
            return self.set_status(tr_status("st.needKey"))
        text, ok = QInputDialog.getText(None, "CurseForge", tr_status("dlg.projectId"))
        text = text.strip()
        if not ok or not text:
            return
        if not text.isdigit():
            return self.set_status(tr_status("st.projectId"))
        if self._mode == "profile" and self._browse_for in self._raw:  # w profilu instalujemy mod
            name = self._browse_for
            return self._run_job(lambda: self._adapter.install_cf_mod(name, f"cf:{text}", set()),
                                 tr_status("st.cfModInstalled"))
        self._run_job(lambda: L.install_cf_pack(self._adapter, f"cf:{text}"), tr_status("st.cfPackInstalled"))

    def _import_folder(self, kind):
        path = QFileDialog.getExistingDirectory(None, tr_status("dlg.instance"))
        if path:
            self._run_job(lambda: L.import_instance(self._adapter, Path(path), kind), tr_status("st.instanceImported"))

    def _recognise_worker(self, name, folder, count):
        try:
            L.recognise(self._adapter, name, folder)  # żeby dało się je potem aktualizować
            self.save_all()
            self.set_status(tr_status("st.added", n=count))
        except Exception as e:
            L.log(f"rozpoznawanie modów: {type(e).__name__}: {e}")
            self.set_status(tr_status("st.addedNoRecog", n=count, err=type(e).__name__))
        self.installDone.emit(None)

    @Slot()
    def importJars(self):
        paths, _ = QFileDialog.getOpenFileNames(None, tr_status("p.tabMods"), "", tr_status("p.tabMods") + " (*.jar)")
        if not paths:
            return
        folder = self._folder() / "mods"
        for path in paths:
            shutil.copy2(path, folder / Path(path).name)
        self._build_mods()
        self._jobs += 1
        self.set_status(tr_status("st.recognising", n=len(paths)))
        threading.Thread(target=self._recognise_worker, args=(self._current, folder, len(paths)),
                         daemon=True).start()

    # ---- przeglądarka: wyszukiwanie jak w starym launcherze ----
    def _pack_profile(self, pid, title=""):
        """Profil z tą paczką. Stare paczki CurseForge nie mają pack_project, więc dopasowujemy po nazwie."""
        for name, p in self._raw.items():
            if p.get("pack_project") == pid:
                return name
            if not p.get("pack_project") and p.get("pack_version") and title and name == title:
                return name
        return None

    def _title_of(self, pid):
        return next((r["title"] for r in self._results if r["pid"] == pid), "")

    def _installed(self, pid):
        if self._mode == "profile":
            return pid in self._raw.get(self._browse_for, {}).get("mods", {})
        return self._pack_profile(pid, self._title_of(pid)) is not None

    def _refresh_installed(self):
        for r in self._results:
            r["installed"] = self._installed(r["pid"])

    def _mr_row(self, h):
        versions = h.get("versions") or []
        mc = self._raw.get(self._browse_for, {}).get("mc") if self._mode == "profile" else None
        game = mc or (versions[-1] if versions else "?")
        loaders = [c for c in h.get("categories", []) if c in L.LOADERS]
        return {"pid": h["project_id"], "title": h["title"], "author": h["author"], "desc": h["description"],
                "downloads": L.short(h["downloads"]), "iconUrl": h.get("icon_url") or "", "icon": "",
                "installed": False, "mc": versions,
                "stats": {"date": h["date_modified"][:10], "game": game,
                          "more": max(len(versions) - 1, 0), "loaders": ", ".join(loaders)}}

    def _cf_row(self, m):
        files = m.get("latestFilesIndexes") or []
        game = files[0].get("gameVersion", "?") if files else "?"
        loaders = sorted({k for k, v in L.CF_LOADERS.items() if any(f.get("modLoader") == v for f in files)})
        return {"pid": f"cf:{m['id']}", "title": m["name"],
                "author": m["authors"][0]["name"] if m["authors"] else "?", "desc": m["summary"],
                "downloads": L.short(int(m["downloadCount"])),
                "iconUrl": (m.get("logo") or {}).get("thumbnailUrl") or "", "icon": "", "installed": False,
                "mc": [f.get("gameVersion") for f in files if f.get("gameVersion")],
                "stats": {"date": str(m.get("dateModified", ""))[:10], "game": game,
                          "more": 0, "loaders": ", ".join(loaders)}}

    def _featured(self, query, mc, chosen, sort, profile):
        """Gdy klucz CurseForge nie ma wyszukiwarki: polecane z pamięci (FEED), po jednej stronie."""
        L.FEED.start(L.cf_key())
        wanted = 6 if profile else 4471
        _, _, field, desc = L.SORTS[sort]
        found = []
        for _ in range(12):  # maksymalnie ~3 s, zwykle od razu z pamięci
            found = [m for m in L.FEED.snapshot() if m["id"] not in self._seen and m.get("classId") == wanted
                     and query.lower() in m["name"].lower() and L.fits(m, mc, chosen)]
            if found or not L.FEED.running:
                break
            time.sleep(0.25)
        found.sort(key=lambda m: str(m.get(field, "")).lower() if field.startswith(("date", "name"))
                   else m.get(field) or 0, reverse=desc)
        page = found[:20]
        self._seen.update(m["id"] for m in page)
        can_more = L.FEED.running or len(found) > 20
        return [self._cf_row(m) for m in page], can_more

    def _legacy_versions(self):
        """Wersje Minecrafta obsługiwane przez Legacy Fabric (z meta). Gdy się nie uda: pusty zbiór, bez filtrowania."""
        if getattr(self, "_legacy_mc", None) is None:
            try:
                self._legacy_mc = set(L.LEGACY.get_minecraft_versions(True))
            except Exception as e:
                L.log(f"lista wersji Legacy Fabric: {type(e).__name__}: {e}")
                return set()
        return self._legacy_mc

    @Slot()
    def checkStore(self):
        threading.Thread(target=self._check_store, daemon=True).start()

    def _check_store(self):
        """Pyta api.php: przycisk KALI pojawia się tylko, gdy sklep faktycznie odpowiada poprawnym JSON-em."""
        ok = False
        base = (settings().get("store_url") or "").rstrip("/")
        if base:
            try:
                r = L.HTTP.get(f"{base}/api.php", timeout=8)
                r.raise_for_status()
                ok = isinstance(r.json().get("items"), list)
            except Exception as e:
                L.log(f"KALI sprawdzenie: {type(e).__name__}: {e}")
        self._store_ok = ok
        self.storeChanged.emit()

    def _kali_row(self, x, base):
        return {"pid": "kali:" + x["file"], "title": x["title"], "icon": "", "iconUrl": "",
                "desc": x.get("description", ""), "author": "KALI", "downloads": "", "installed": False,
                "stats": {"game": (x.get("mc") or [""])[0], "loaders": x.get("loader") or ""},
                "url": f"{base}/{x['url']}" if x.get("url") else "",
                "parts": [f"{base}/{p}" for p in (x.get("parts") or [])],
                "sha256": x.get("sha256"),
                "file": x["file"], "type": x["type"], "mc": x.get("mc") or []}

    @Slot(str)
    def installKali(self, pid):
        """Instaluje pozycję ze sklepu KALI: mod do profilu, modpack jako nowy profil."""
        if not L:
            return
        item = next((r for r in self._results if r["pid"] == pid), None)
        if not item:
            return
        self._jobs += 1
        self.set_status(tr_status("st.downloading", title=item["title"]))
        threading.Thread(target=self._kali_worker, args=(item, self._browse_for, self._mode), daemon=True).start()

    def _kali_fetch(self, item, dest):
        """Pobiera plik z KALI. Jeśli jest podzielony, składa części i sprawdza SHA-256; przy złej sumie od nowa, do 4 prób."""
        if not item.get("parts"):
            L.download(item["url"], dest)
            return
        for attempt in range(1, L.DOWNLOAD_TRIES + 1):
            try:
                self._kali_join(item, dest)
                return
            except (OSError, requests.RequestException) as e:
                L.log(f"KALI {dest.name}: próba {attempt}/{L.DOWNLOAD_TRIES}: {e}")
                if attempt == L.DOWNLOAD_TRIES or L.CANCEL.is_set():
                    raise
                L.CANCEL.wait(attempt)

    def _kali_join(self, item, dest):
        L.log(f"POBIERANIE {dest.name} ze źródła: KALI ({len(item['parts'])} części)")
        joined = dest.with_name(dest.name + ".joined")
        digest = hashlib.sha256()
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            with joined.open("wb") as out:
                for url in item["parts"]:
                    if L.CANCEL.is_set():
                        raise RuntimeError(tr_status("err.cancelled"))
                    with L.HTTP.get(url, stream=True, timeout=60) as r:
                        r.raise_for_status()
                        for chunk in r.iter_content(65536):
                            digest.update(chunk)
                            out.write(chunk)
            if item.get("sha256") and digest.hexdigest() != item["sha256"]:
                raise OSError("SHA-256 nie zgadza się, plik uszkodzony")
            joined.replace(dest)
        finally:
            joined.unlink(missing_ok=True)

    def _kali_worker(self, item, browse_for, mode):
        try:
            if item["type"] == "modpack":
                temp = L.ROOT / ("download" + Path(item["file"]).suffix)
                self._kali_fetch(item, temp)
                L.import_pack(self._adapter, temp, None, None, item["title"])
            else:
                if mode != "profile" or browse_for not in self._raw:
                    raise RuntimeError(tr_status("st.noProfile"))
                name, p = browse_for, self._raw[browse_for]
                folder = self._adapter.folder(name)
                if item["type"] == "mod":
                    dest = folder / "mods" / Path(item["file"]).name
                    self._kali_fetch(item, dest)
                    L.register_mod(p, item["pid"], {"title": item["title"], "version": item["file"], "number": "",
                                                    "file": dest.name, "icon": None})
                    self._save(name)
                else:
                    sub = L.ASSET_DIRS.get(item["type"], "resourcepacks")
                    self._kali_fetch(item, folder / sub / Path(item["file"]).name)
            self.set_status(tr_status("st.doneTitle", title=item["title"]))
        except Exception as e:
            L.log(f"KALI instalacja: {type(e).__name__}: {e}")
            self.set_status(tr_status("st.error", err=f"{type(e).__name__}: {e}"))
        self.installDone.emit(None)

    def _search_worker(self, gen, query, source, loaders, sort, offset, versions, kind):
        rows, can_more, error = [], False, ""
        try:
            profile = self._mode == "profile"
            mc = self._raw[self._browse_for]["mc"] if profile and self._browse_for in self._raw else None
            versions = versions or ([mc] if mc else [])  # bez wyboru: wersja profilu, jak dotąd
            if source == "modrinth":
                facets = [[f"project_type:{kind}"]]
                if versions:
                    facets.append([f"versions:{v}" for v in versions])  # w grupie: dowolna z wybranych
                if loaders and kind in ("mod", "modpack"):
                    facets.append([f"categories:{m}" for l in loaders for m in L.mr_loaders(l)])
                res = L.api("/search", query=query, facets=json.dumps(facets), limit=20, offset=offset,
                            index=L.SORTS[sort][0])
                rows = [self._mr_row(h) for h in res["hits"]]
                can_more = offset + len(res["hits"]) < res["total_hits"]
            elif source == "kali":
                base = (settings().get("store_url") or "").rstrip("/")
                found = L.kali_search(query, kind, versions[0] if versions else "", loaders[0] if loaders else "")
                rows = [self._kali_row(x, base) for x in found]
                can_more = False
            else:
                if not has_cf_key():
                    raise RuntimeError(tr_status("err.noKey"))
                key = L.cf_key()
                params = {"gameId": 432, "classId": CF_CLASSES[kind], "searchFilter": query,
                          "sortField": L.SORTS[sort][1], "sortOrder": "desc" if L.SORTS[sort][3] else "asc",
                          "pageSize": 20, "index": offset}
                if versions:
                    params["gameVersion"] = versions[0]  # CurseForge przyjmuje jedną wersję
                chosen = [L.CF_LOADERS[l] for l in loaders] if kind in ("mod", "modpack") else []
                if chosen:
                    params["modLoaderTypes"] = json.dumps(chosen)
                r = L.HTTP.get(L.CF_API + "/mods/search", params=params, headers={"x-api-key": key}, timeout=60)
                if r.status_code == 403 and kind in ("mod", "modpack"):  # brak wyszukiwarki: polecane z pamięci
                    rows, can_more = self._featured(query, mc, chosen, sort, profile)
                elif r.status_code == 403:
                    raise RuntimeError(tr_status("err.searchKey"))
                else:
                    r.raise_for_status()
                    data = r.json()["data"]
                    rows = [self._cf_row(m) for m in data]
                    can_more = len(data) == 20
            if "legacyfabric" in loaders and kind in ("mod", "modpack"):
                legacy = self._legacy_versions()
                if legacy:
                    rows = [x for x in rows if set(x.get("mc") or []) & legacy]
            self._icons_async([x["iconUrl"] for x in rows])
            for x in rows:
                x["icon"] = self._local(x["iconUrl"])
        except Exception as e:
            error = f"{type(e).__name__}: {e}"
        self.resultsReady.emit({"gen": gen, "rows": rows, "can_more": can_more, "error": error, "offset": offset})

    @Slot(str, str, str, str, int, str, str)
    def search(self, query, source, loaders_json, sort, offset, versions_json, kind):
        if not L:
            return self.set_status(LOAD_ERROR)
        self._gen += 1
        if offset == 0:
            self._results, self._seen = [], set()
            self.resultsChanged.emit()
        self._loading = True
        self.resultsChanged.emit()
        loaders = json.loads(loaders_json)
        versions = json.loads(versions_json or "[]")
        threading.Thread(target=self._search_worker,
                         args=(self._gen, query, source, loaders, sort, offset, versions, kind),
                         daemon=True).start()

    @Slot(object)
    def _on_results(self, payload):
        if payload["gen"] != self._gen:
            return  # odpowiedź na stare zapytanie
        self._loading = False
        if payload["error"]:
            self.set_status(payload["error"])
        else:
            rows = payload["rows"]
            self._results = (self._results + rows) if payload["offset"] else rows
            self._can_more = payload["can_more"]
            self._refresh_installed()
        self.resultsChanged.emit()

    @Slot(str, str)
    def openProject(self, pid, source):
        row = next((r for r in self._results if r["pid"] == pid), {})
        has_pack = self._mode == "packs" and self._pack_profile(pid, row.get("title", "")) is not None
        self._project = {"pid": pid, "source": source, "title": row.get("title", ""), "hasPack": has_pack,
                         "stats": row.get("stats", {}), "author": row.get("author", ""),
                         "desc": row.get("desc", ""), "body": "", "downloads": row.get("downloads", ""),
                         "icon": row.get("icon", ""), "installed": bool(row.get("installed")),
                         "versions": [], "error": ""}
        self._project_open, self._project_loading = True, True
        self.projectChanged.emit()
        threading.Thread(target=self._project_worker, args=(pid, source), daemon=True).start()

    def _version_flags(self, pid, v):
        """Czy wersja pasuje do profilu i czy jest już zainstalowana."""
        if self._mode == "profile":
            p = self._raw.get(self._browse_for, {})
            loader = p.get("loader", "fabric")
            ok_loader = loader_match(loader, v["loaders"])
            ok = p.get("mc") in v["game_versions"] and ok_loader
            return ok, p.get("mods", {}).get(pid, {}).get("version") == v["id"]
        installed = any(p.get("pack_version") == v["version_number"] for p in self._raw.values()
                        if p.get("pack_project") == pid)
        return True, installed

    def _project_worker(self, pid, source):
        data = {"pid": pid, "error": ""}
        try:
            if source == "modrinth":
                p = L.api(f"/project/{pid}")
                vs = L.api(f"/project/{pid}/version")
                data.update(title=p["title"], desc=p["description"], body=clean_md(p.get("body") or "") or tr_status("browser.noDesc"),
                            downloads=L.short(p["downloads"]))
                data["versions"] = []
                for v in vs[:80]:
                    ok, installed = self._version_flags(pid, v)
                    data["versions"].append({
                        "id": v["id"], "name": v["name"], "number": v["version_number"],
                        "date": v["date_published"][:10],
                        "game": ", ".join(v["game_versions"][:3]) + (" …" if len(v["game_versions"]) > 3 else ""),
                        "gv": [g for g in v["game_versions"] if g[:1].isdigit()],
                        "loaders": ", ".join(v["loaders"]), "type": v["version_type"],
                        "ok": ok, "installed": installed})
            else:
                n = pid[3:]
                p = L.cf("GET", f"/mods/{n}")
                desc_html = L.cf("GET", f"/mods/{n}/description")
                data.update(title=p["name"], desc=p.get("summary", ""),
                            body=html_to_text(desc_html) or tr_status("browser.noDesc"),
                            downloads=L.short(p.get("downloadCount", 0)))
                files = L.cf("GET", f"/mods/{n}/files", params={"pageSize": 50})
                data["versions"] = []
                for f in files:
                    gv = f.get("gameVersions") or []
                    flat = {"id": f["id"], "version_number": f["displayName"],
                            "game_versions": [g for g in gv if g[:1].isdigit()],
                            "loaders": [g.lower() for g in gv if g.lower() in ("fabric", "forge", "neoforge", "quilt")]}
                    ok, installed = self._version_flags(pid, flat)
                    data["versions"].append({
                        "id": f["id"], "name": f["displayName"], "number": f["displayName"],
                        "date": (f.get("fileDate") or "")[:10],
                        "game": ", ".join(flat["game_versions"][:3]) + (" …" if len(flat["game_versions"]) > 3 else ""),
                        "gv": flat["game_versions"],
                        "loaders": ", ".join(flat["loaders"]),
                        "type": {1: "release", 2: "beta", 3: "alpha"}.get(f.get("releaseType"), ""),
                        "ok": ok, "installed": installed})
        except Exception as e:
            data["error"] = f"{type(e).__name__}: {e}"
        self.projectReady.emit(data)

    @Slot(object)
    def _on_project(self, data):
        if data.get("pid") != self._project.get("pid"):
            return  # odpowiedź po zamknięciu albo na inny projekt
        self._project_loading = False
        merged = dict(self._project)
        for k, v in data.items():
            if v or k in ("versions", "error"):
                merged[k] = v
        self._project = merged
        self.projectChanged.emit()

    @Slot()
    def closeProject(self):
        self._project_open = False
        self.projectChanged.emit()

    def _install_asset(self, pid, title, kind):
        if L:
            L.CANCEL.clear()
        self._jobs += 1
        self.set_status(tr_status("st.downloading", title=title))
        threading.Thread(target=self._asset_worker, args=(pid, title, self._browse_for, kind), daemon=True).start()

    def _asset_worker(self, pid, title, name, kind):
        try:
            if pid.startswith("cf:"):
                raise RuntimeError(tr_status("err.cfType"))
            mc = self._raw[name]["mc"]
            vs = L.api(f"/project/{pid}/version", game_versions=json.dumps([mc]))
            if not vs:
                raise RuntimeError(tr_status("err.noMcVersion", mc=mc))
            f = next((x for x in vs[0]["files"] if x.get("primary")), vs[0]["files"][0])
            dest = self._folder(name) / ASSET_DIRS[kind]
            dest.mkdir(parents=True, exist_ok=True)
            L.download(f["url"], dest / Path(f["filename"]).name, f["hashes"]["sha1"])
            self.set_status(tr_status("st.added", n=title))
        except Exception as e:
            L.log(f"dodawanie {title} błąd: {type(e).__name__}: {e}")
            self.set_status(tr_status("st.error", err=f"{type(e).__name__}: {e}"))
        self.installDone.emit(None)

    @Slot(str, str, str)
    def install(self, pid, title, kind):
        if self._mode == "profile" and kind in ASSET_DIRS:
            return self._install_asset(pid, title, kind)
        if self._mode == "browse" and kind != "modpack":
            return self._find_targets(pid, title, kind)  # najpierw: który profil
        if L:
            L.CANCEL.clear()
        pack_flow = self._mode == "packs" or (self._mode == "browse" and kind == "modpack")
        into = new_name = None
        if pack_flow:
            existing = self._pack_profile(pid, title)
            if existing:
                choice = self._ask_pack(existing, title)
                if choice is None:
                    return
                if choice[0] == "update":
                    into = existing
                else:
                    new_name = choice[1]
        if pack_flow and not into:  # kafelek z anulowaniem w profilach, dla obu serwisów
            self._add_pending(pid, title)
        self._jobs += 1
        self.set_status(tr_status("st.downloading", title=title))
        threading.Thread(target=self._install_worker,
                         args=(pid, title, "packs" if pack_flow else self._mode, into, new_name), daemon=True).start()

    def _ask_pack(self, existing, title):
        """Modpack jest już w profilu: aktualizować go czy utworzyć nowy (z nazwą)?"""
        box = QMessageBox(QMessageBox.Icon.Question, tr_status("pack.existsTitle"),
                          tr_status("pack.exists").replace("{name}", existing))
        upd = box.addButton(tr_status("pack.update").replace("{name}", existing), QMessageBox.ButtonRole.AcceptRole)
        new = box.addButton(tr_status("pack.new"), QMessageBox.ButtonRole.ActionRole)
        box.addButton(tr_status("common.cancel"), QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is upd:
            return ("update", existing)
        if box.clickedButton() is new:
            text, ok = QInputDialog.getText(None, tr_status("pack.new"), tr_status("pack.nameNew"), text=title)
            text = text.strip()
            if not ok or not text:
                return None
            if text in self._raw:
                self.set_status(tr_status("err.nameTaken"))
                return None
            return ("new", text)
        return None

    # ---- przeglądaj: zgodne profile dla modów, resourcepacków, datapacków i shaderów ----
    def _find_targets(self, pid, title, kind):
        if not L:
            return self.set_status(LOAD_ERROR)
        if pid.startswith("cf:") and not has_cf_key():
            return self.set_status(tr_status("st.needKey"))
        self.set_status(tr_status("st.checkingTargets"))
        threading.Thread(target=self._targets_worker, args=(pid, title, kind), daemon=True).start()

    def _project_compat(self, pid):
        """Wersje gry (od najnowszej) i loadery, które obsługuje projekt."""
        mcs, loaders = [], []
        if pid.startswith("cf:"):
            files = L.cf("GET", f"/mods/{pid[3:]}/files", params={"pageSize": 50})
            for f in files:
                gv = f.get("gameVersions") or []
                for g in gv:
                    if g[:1].isdigit() and g not in mcs:
                        mcs.append(g)
                for g in gv:
                    if g.lower() in ("fabric", "forge", "neoforge", "quilt") and g.lower() not in loaders:
                        loaders.append(g.lower())
        else:
            for v in L.api(f"/project/{pid}/version"):
                for g in reversed(v["game_versions"]):
                    if g not in mcs:
                        mcs.append(g)
                for l in v["loaders"]:
                    if l not in loaders:
                        loaders.append(l)
        return mcs, loaders

    def _targets_worker(self, pid, title, kind):
        try:
            mcs, loaders = self._project_compat(pid)
            is_mod = kind == "mod"
            profiles = []
            for name, p in self._raw.items():
                if p.get("mc") not in mcs:
                    continue
                pl = p.get("loader", "fabric")
                if is_mod and not loader_match(pl, loaders):
                    continue
                profiles.append({"name": name, "mc": p.get("mc", ""), "loader": pl})
            installed = []  # mody zawsze nadpisują poprzednią wersję w wybranym profilu
            new_mc = mcs[0] if mcs else ""
            new_loader = "fabric"
            if is_mod and loaders:
                new_loader = next((l for l in ("fabric", "neoforge", "forge", "quilt") if l in loaders), loaders[0])
            if new_loader == "legacy-fabric":
                new_loader = "legacyfabric"
            self._send(self.targetsReady, {"pid": pid, "title": title, "kind": kind, "profiles": profiles,
                                           "newMc": new_mc, "newLoader": new_loader, "mod": is_mod, "error": "",
                                           "installed": installed})
        except Exception as e:
            L.log(f"zgodność profili: {type(e).__name__}: {e}")
            self._send(self.targetsReady, {"pid": pid, "title": title, "kind": kind, "profiles": [],
                                           "newMc": "", "newLoader": "", "mod": kind == "mod",
                                           "error": f"{type(e).__name__}: {e}"})

    # ---- aktualizacje modów (Modrinth) ----
    @Slot()
    def checkUpdates(self):
        if not L or self._current not in self._raw:
            return self.set_status(tr_status("st.openProfileFirst"))
        p = self._raw[self._current]
        if not self._updates_allowed():
            return self.set_status(tr_status("st.locked"))
        self.set_status(tr_status("st.checkingUpdates"))
        threading.Thread(target=self._updates_worker,
                         args=(dict(p.get("mods", {})), p.get("mc", ""), p.get("loader", "fabric")),
                         daemon=True).start()

    def _updates_worker(self, mods, mc, loader):
        found = []
        try:
            for pid, m in mods.items():
                if pid.startswith(("cf:", "file:")):
                    continue  # tylko Modrinth: po ID z listy plików
                vs = L.api(f"/project/{pid}/version", loaders=json.dumps([loader]), game_versions=json.dumps([mc]))
                if vs and vs[0]["id"] != m.get("version"):
                    found.append(pid)
            self.set_status(tr_status("st.updatesAvailable", n=len(found)) if found else tr_status("st.allUpToDate"))
        except Exception as e:
            L.log(f"sprawdzanie aktualizacji: {type(e).__name__}: {e}")
            self.set_status(tr_status("st.errorCheck", err=f"{type(e).__name__}: {e}"))
        self._send(self.updatesReady, found)

    def _updates_allowed(self, name=None):
        """Paczka (modpack) blokuje aktualizacje modów, dopóki użytkownik ich nie odblokuje."""
        p = self._raw.get(name or self._current, {})
        is_pack = bool(p.get("pack_project") or p.get("pack_version"))
        return not is_pack or bool(p.get("updates_unlocked"))

    @Slot(str)
    def toggleUpdatesUnlock(self, name):
        """Odblokowanie wymaga potwierdzenia; ponowne zablokowanie jest od razu."""
        p = self._raw.get(name)
        if not p:
            return
        if p.get("updates_unlocked"):
            p["updates_unlocked"] = False
            self._save(name)
            self._updates = set()
            self._build_mods()
            return self.set_status(tr_status("st.updatesBlocked"))
        answer = QMessageBox.question(
            None, tr_status("unlock.title"),
            tr_status("unlock.text", name=name))
        if answer != QMessageBox.StandardButton.Yes:
            return
        p["updates_unlocked"] = True
        self._save(name)
        self.set_status(tr_status("st.updatesUnblocked"))

    def _on_updates(self, text):
        self._updates = set(json.loads(text)) if self._updates_allowed() else set()
        self._build_mods()

    @Slot(str)
    def updateMod(self, pid):
        """Aktualizuje jeden mod do najnowszej wersji dla profilu."""
        if not L or self._current not in self._raw:
            return
        if not self._updates_allowed():
            return self.set_status(tr_status("st.locked"))
        L.CANCEL.clear()
        self._jobs += 1
        self.set_status(tr_status("st.updatingMod"))
        threading.Thread(target=self._update_one_worker, args=(self._current, pid), daemon=True).start()

    def _update_one_worker(self, name, pid):
        try:
            self._adapter.install_mod(name, pid, set())
            self._updates.discard(pid)
            self.set_status(tr_status("st.modUpdated"))
        except Exception as e:
            L.log(f"aktualizacja moda: {type(e).__name__}: {e}")
            self.set_status(tr_status("st.error", err=f"{type(e).__name__}: {e}"))
        self.installDone.emit(None)

    @Slot(str, str, str, str, str, str)
    @Slot(str, str, str, str, str, str, str)
    def installTo(self, pid, title, kind, profile, mc, loader, newName=""):
        """Dodaje do istniejącego profilu albo tworzy nowy (wtedy z podaną wersją, loaderem i nazwą)."""
        if not L:
            return
        created_new = not profile
        if not profile:
            name = (newName or "").strip()
            if not name:
                return self.set_status(tr_status("err.required"))
            if name in self._raw:
                return self.set_status(tr_status("err.nameTaken"))
            err = self._apply_profile({"name": name, "mc": mc, "loader": loader, "ram": 4, "args": "", "lver": ""}, True)
            if err:
                return self.set_status(tr_status("st.error", err=err))
            profile = name
            self.scan()
        if L:
            L.CANCEL.clear()
        if created_new:
            self._add_pending(pid, title, {"icon": "", "stats": {"game": mc, "loaders": loader}}, name=profile)
        self._jobs += 1
        self.set_status(tr_status("st.addingTo", title=title, profile=profile))
        threading.Thread(target=self._install_to_worker, args=(pid, title, profile, kind, created_new), daemon=True).start()

    def _install_to_worker(self, pid, title, name, kind, created_new=False):
        if kind in ASSET_DIRS:
            return self._asset_worker(pid, title, name, kind)  # sam wywoła installDone
        try:
            (self._adapter.install_cf_mod if pid.startswith("cf:") else self._adapter.install_mod)(name, pid, set())
            self.set_status(tr_status("st.doneTitle", title=title))
        except Exception as e:
            L.log(f"dodawanie do profilu: {type(e).__name__}: {e}")
            self.set_status(tr_status("st.error", err=f"{type(e).__name__}: {e}"))
        self._pending.pop(pid, None)
        if created_new and name in self._raw:
            L.INSTALLING.discard(self._raw[name]["dir"])
        if L.CANCEL.is_set():
            if created_new:
                self._undo_pack(name)
            self.set_status(tr_status("st.cancelled", title=title))
        self.installDone.emit(None)

    def _add_pending(self, pid, title, row=None, name=None):
        """Kafelek „Ładuję…” od razu po kliknięciu, z danymi z listy wyników."""
        row = row or next((r for r in self._results if r["pid"] == pid), {})
        st = row.get("stats") or {}
        loaders = [x.strip() for x in (st.get("loaders") or "").split(",") if x.strip()]
        self._pending[pid] = {"title": title, "icon": row.get("icon", ""), "mc": st.get("game", ""),
                              "loader": loaders[0] if loaders else "", "version": "", "cancelled": False}
        if name and name in self._raw:  # profil już istnieje, ale ma być widoczny tylko jako kafelek w trakcie
            L.INSTALLING.add(self._raw[name]["dir"])
        self.scan()

    @Slot(str)
    def cancelPack(self, pid):
        """Anuluje całą paczkę: flaga przerywa pobieranie, a po zakończeniu sprzątamy profil i pliki."""
        pe = self._pending.get(pid)
        if not pe:
            return
        pe["cancelled"] = True
        if L:
            L.CANCEL.set()
        self.set_status(tr_status("st.cancelling", title=pe['title']))

    def _on_pack_info(self, text):
        info = json.loads(text)
        pe = self._pending.get(info.get("pid"))
        if pe:
            pe["version"] = info.get("version", "")
            pe["loader"] = info.get("loader") or pe["loader"]
            pe["mc"] = info.get("mc") or pe["mc"]
            self.scan()

    def _undo_pack(self, name):
        """Po anulowaniu usuwa nowy profil (jeśli zdążył powstać w całości) i pliki tymczasowe."""
        p = self._raw.pop(name, {}) if name else {}
        if p.get("dir"):
            shutil.rmtree(profiles_dir() / p["dir"], ignore_errors=True)
        for f in ("download.zip", "download.zip.part", "download.mrpack", "download.mrpack.part"):
            (L.ROOT / f).unlink(missing_ok=True)

    def _install_worker(self, pid, title, mode, into=None, new_name=None):
        ad, name, created = self._adapter, self._browse_for, None
        try:
            if mode == "profile":
                (ad.install_cf_mod if pid.startswith("cf:") else ad.install_mod)(name, pid, set())
            else:
                created = (L.install_cf_pack if pid.startswith("cf:") else L.install_pack)(ad, pid, None, into, new_name)
            self.set_status(tr_status("st.doneTitle", title=title))
        except Exception as e:
            self.set_status(tr_status("st.error", err=f"{type(e).__name__}: {e}"))
        self._pending.pop(pid, None)
        if L.CANCEL.is_set():  # kafelek (Modrinth) albo "Anuluj bieżące" (CurseForge)
            if mode != "profile" and not into:  # przy aktualizacji stary profil zostaje
                self._undo_pack(created)
            self.set_status(tr_status("st.cancelled", title=title))
        self.installDone.emit(None)

    @Slot(object)
    def _on_installed(self, _):
        self._jobs = max(0, self._jobs - 1)
        self.scan()
        self.loadAssets()
        if self._project_open and self._project.get("source") == "modrinth" and self._project.get("pid"):
            threading.Thread(target=self._project_worker, args=(self._project["pid"], "modrinth"), daemon=True).start()
        if self._screen == "profile" or self._mode == "profile":
            self._build_mods()
        self._refresh_installed()
        self.resultsChanged.emit()

    # ---- dialog profilu: nowy i edycja (logika jak ProfileDialog w launcher.py) ----
    @Property("QVariantList", constant=True)
    def loaderChoices(self):
        return ["vanilla"] + list(L.LOADERS) if L else ["fabric"]

    @staticmethod
    def _send(signal, payload):
        signal.emit(json.dumps(payload))

    # ---- pasek pobierania ----
    def _load_mc_versions(self):
        if not L:
            return
        try:
            self._mc_versions = [v["id"] for v in L.mll.utils.get_version_list() if v["type"] == "release"]
            self.mcVersionsReady.emit()
        except Exception as e:
            L.log(f"lista wersji MC: {type(e).__name__}: {e}")

    # ---- zawartość profilu: datapacki, resourcepacki, shadery, światy (zakładki jak w CurseForge App) ----
    @Property("QVariantMap", notify=assetsChanged)
    def assets(self):
        return self._assets

    @Slot()
    def loadAssets(self):
        self._assets = self._scan_assets(self._current) if self._current in self._raw else {}
        self.assetsChanged.emit()

    def _scan_assets(self, name):
        folder = self._folder(name)
        out = {}
        for kind in ("datapacks", "resourcepacks", "shaderpacks", "saves"):
            d = folder / kind
            items = []
            if d.is_dir():
                for f in sorted(d.iterdir(), key=lambda p: p.name.lower()):
                    if f.name.startswith("."):
                        continue
                    size = f"{f.stat().st_size / 1048576:.1f} MB" if f.is_file() else ""
                    items.append({"file": f.name, "size": size})
            out[kind] = items
        return out

    @Slot(str, str)
    def deleteAsset(self, kind, file):
        if kind not in ("datapacks", "resourcepacks", "shaderpacks", "saves") or self._current not in self._raw:
            return
        p = self._folder(self._current) / kind / file
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
        else:
            p.unlink(missing_ok=True)
        self.set_status(tr_status("st.deleted", name=file))
        self.loadAssets()

    @Property(bool, notify=screenChanged)
    def browseMode(self):
        return self._mode == "browse"

    @Property("QVariantList", notify=mcVersionsReady)
    def mcVersions(self):
        return self._mc_versions

    @Property(bool, notify=screenChanged)
    def profileMode(self):
        return self._mode == "profile"

    def _progress(self):
        """Postęp 0–1 wszystkich aktywnych pobrań (kafelek pokazuje ten sam pasek co panel)."""
        if not L:
            return 0.0
        got = sum(g for g, t in L.ACTIVE.values())
        total = sum(t for g, t in L.ACTIVE.values() if t)
        return min(1.0, got / total) if total else 0.0

    def _tick_downloads(self):
        if not L:
            return
        prog = round(self._progress(), 3)
        if prog != self._dl_prog:  # tylko pasek postępu, bez przebudowy listy kafelków
            self._dl_prog = prog
            self.downloadsChanged.emit()
        rows = [{"name": n[:60], "mb": got / 1048576, "pct": int(100 * got / total) if total else 0}
                for n, (got, total) in list(L.ACTIVE.items())[:4]]
        data = json.dumps({"rows": rows, "jobs": self._jobs})
        if data != self._dl_json:
            self._dl_json, self._dl_rows = data, rows
            self.downloadsChanged.emit()

    @Property(float, notify=downloadsChanged)
    def dlProgress(self):
        return self._dl_prog

    @Property("QVariantList", notify=downloadsChanged)
    def downloads(self):
        return self._dl_rows

    @Property(int, notify=downloadsChanged)
    def jobsCount(self):
        return self._jobs

    @Property(bool, notify=profilesChanged)
    def hasPendingTiles(self):
        return bool(self._pending)

    @Slot()
    def cancelCurrent(self):
        if L:
            L.CANCEL.set()
            self.set_status(tr_status("st.cancelledCurrent"))

    # ---- ustawienia launchera (ten sam zapis co w launcher.py) ----
    @Slot(result="QVariantMap")
    def settingsData(self):
        s = settings()
        key = cf_key()
        return {"theme": s.get("theme", "orange"), "source": s.get("source", "curseforge"),
                "themes": list(THEMES), "key": key,
                "nick": s.get("nick", ""), "offline": bool(s.get("offline")), "glint": s.get("glint", True),
                "storeUrl": s.get("store_url", ""),
                "profilesDir": s.get("profiles_dir", ""), "profilesDefault": str(default_profiles()),
                "mode": s.get("mode", "dark"), "accent": s.get("accent_custom", ""), "bgMode": s.get("bg_mode", "ambient"),
                "language": s.get("language", "en"), "languages": [{"code": c, "name": n} for c, n in LANGUAGES]}

    @Slot(str)
    def saveSettings(self, text):
        if self._jobs:
            return self._send(self.settingsDone, {"ok": False, "error": tr_status("st.waitDownloads"), "restart": False})
        d = json.loads(text)
        current = settings()
        old_theme = current.get("theme", "orange")
        old_lang = current.get("language", "en")
        old_glint = current.get("glint", True)
        old_profiles = (current.get("profiles_dir") or "").strip()
        current.update(theme=d["theme"], language=d.get("language", "en"), source=d["source"], nick=(d.get("nick") or "").strip(),
                       offline=bool(d.get("offline")), glint=bool(d.get("glint", True)),
                       store_url=(d.get("storeUrl") or "").strip().rstrip("/"),
                       mode=d.get("mode") if d.get("mode") in PALETTES else "dark",
                       accent_custom=(d.get("accent") or "").strip(),
                       profiles_dir=(d.get("profilesDir") or "").strip(),
                       cf_key=(d.get("key") or "").strip())
        if (d.get("profilesDir") or "").strip():
            Path(d["profilesDir"].strip()).mkdir(parents=True, exist_ok=True)
        CONFIG.mkdir(parents=True, exist_ok=True)
        (CONFIG / "settings.json").write_text(json.dumps(current, indent=2), "utf-8")
        CF_KEY.unlink(missing_ok=True)  # klucz jest w settings.json; stary plik usuwamy
        self.checkStore()
        self.applyTheme()  # motyw, tryb i akcent działają od razu, bez restartu
        self.scan()  # lista profili z nowego folderu (stare profile zostają w starym miejscu)
        self._send(self.settingsDone, {"ok": True, "error": "", "restart": d.get("language", "en") != old_lang or bool(d.get("glint", True)) != old_glint
                                        or (d.get("profilesDir") or "").strip() != old_profiles})

    @Slot()
    def restartApp(self):
        """Ponowne uruchomienie z tymi samymi argumentami (np. -log)."""
        script = [] if FROZEN else [str(Path(__file__).resolve())]
        subprocess.Popen([sys.executable, *script, *sys.argv[1:]],
                         env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})
        QApplication.instance().quit()

    @Property("QVariantMap", constant=True)
    def ramInfo(self):
        """RAM komputera i największy zalecany przydział dla gry (RAM minus 4 GB)."""
        total = total_ram_gb()
        cap = max(2, int(total - 4)) if total else 4  # zostawiamy systemowi 4 GB
        return {"total": round(total, 1), "cap": cap, "rec": recommended_ram()}

    @Slot(str, result="QVariantMap")
    def profileData(self, name):
        p = self._raw.get(name, {})
        return {"name": name, "mc": p.get("mc", ""), "loader": p.get("loader", "fabric"),
                "lver": p.get("loader_version") or "", "ram": p.get("ram", 4), "args": p.get("args", ""),
                "fullscreen": bool(p.get("fullscreen")),
                "isPack": bool(p.get("pack_project") or p.get("pack_version")),
                "updatesUnlocked": bool(p.get("updates_unlocked"))}

    @Slot(str, str)
    def openProfileDialog(self, mode, name):
        self.profileDialogRequested.emit(mode, name)

    @Slot(str)
    def requestVersions(self, loader):
        if not L:  # launcher.py się nie wczytał: dialog musi to pokazać, a nie czekać w nieskończoność
            return self._send(self.versionsReady, {"loader": loader, "versions": [], "error": LOAD_ERROR})
        def work():
            error = ""
            try:
                found = [v["id"] for v in L.mll.utils.get_version_list() if v["type"] == "release"]
                if loader != "vanilla":
                    ok = set(L.get_loader(loader).get_minecraft_versions(True))
                    found = [v for v in found if v in ok]
            except Exception as e:
                error = f"{type(e).__name__}: {e}"
                L.log(f"lista wersji ({loader}): {error}")
                found = []
            self._send(self.versionsReady, {"loader": loader, "versions": found, "error": error})
        threading.Thread(target=work, daemon=True).start()

    @Slot(str, str)
    def requestLoaderVersions(self, loader, mc):
        base = {"loader": loader, "mc": mc}
        if not L:
            return self._send(self.loaderVersionsReady, {**base, "found": [], "latest": "", "error": LOAD_ERROR})
        if loader == "vanilla" or not mc[:1].isdigit():
            return self._send(self.loaderVersionsReady, {**base, "found": [], "latest": "", "error": ""})
        def work():
            error = ""
            try:
                ml = L.get_loader(loader)
                found = sorted(ml.get_loader_versions(mc, False), reverse=True,
                               key=lambda v: [int(x) for x in re.findall(r"\d+", v)])
                latest = ml.get_latest_loader_version(mc)
            except Exception as e:
                error = f"{type(e).__name__}: {e}"
                L.log(f"wersje loadera ({loader} {mc}): {error}")
                found, latest = [], ""
            self._send(self.loaderVersionsReady, {**base, "found": found, "latest": latest, "error": error})
        threading.Thread(target=work, daemon=True).start()

    def _apply_profile(self, d, new):
        """Zwraca komunikat błędu albo pusty tekst, gdy zapisano. Edycja może też zmienić nazwę."""
        ram = str(d.get("ram", "")).strip()
        name = (d.get("name") or "").strip()
        if not ram.isdigit() or int(ram) < 1:
            return tr_status("err.ram")
        if new:
            if not name or name in self._raw or not d.get("mc") or not d.get("loader"):
                return tr_status("err.required")
            self._raw[name] = {"dir": uuid.uuid4().hex[:8], "mc": d["mc"], "loader": d["loader"], "mods": {}}
            (self._folder(name) / "mods").mkdir(parents=True, exist_ok=True)
        else:
            old = (d.get("old") or name).strip()
            if old not in self._raw:
                return tr_status("st.noProfile")
            if name != old:
                if not name or name in self._raw:
                    return tr_status("err.nameTaken")
                self._raw[name] = self._raw.pop(old)
                if self._current == old:
                    self._current = name
                if self._browse_for == old:
                    self._browse_for = name
        p = self._raw[name]
        p.update(ram=int(ram), args=(d.get("args") or "").strip(), loader_version=d.get("lver") or None,
                 fullscreen=bool(d.get("fullscreen")))
        self._save(name)
        self.scan()
        return ""

    @Slot(str)
    def createProfile(self, text):
        d = json.loads(text)
        err = self._apply_profile(d, True)
        if not err:
            self.set_status(tr_status("st.profileCreated", name=d['name'].strip()))
        self._send(self.profileDone, {"ok": not err, "error": err})

    @Slot(str)
    def editProfile(self, text):
        d = json.loads(text)
        err = self._apply_profile(d, False)
        if not err:
            self.set_status(tr_status("st.profileSaved", name=d['name']))
            self.screenChanged.emit()
        self._send(self.profileDone, {"ok": not err, "error": err})

    @Slot(str)
    def installVersion(self, vid):
        """Instaluje wybraną wersję z zakładki Wersje (tak jak „Zainstaluj” przy wersji w starym launcherze)."""
        pr = self._project
        pid = pr.get("pid", "")
        if self._mode == "profile":
            name, pack = self._browse_for, False
        else:
            name = self._pack_profile(pid, pr.get("title", ""))
            pack = True
        if L:
            L.CANCEL.clear()
        self._jobs += 1
        self.set_status(tr_status("st.installingVersion"))
        if pack and not name:  # nowy profil: kafelek od razu
            v = next((x for x in pr.get("versions", []) if x["id"] == vid), {})
            self._add_pending(pid, pr.get("title", ""), {"icon": pr.get("icon", ""), "stats": {
                "game": (v.get("gv") or [""])[-1], "loaders": v.get("loaders", "")}})
        threading.Thread(target=self._version_worker, args=(pid, vid, name, pack), daemon=True).start()

    def _version_worker(self, pid, vid, name, pack):
        ad, created = self._adapter, None
        try:
            if pack and pid.startswith("cf:"):
                created = L.install_cf_pack(ad, pid, vid)  # CurseForge: zawsze nowy profil
            elif pack:
                created = L.install_pack(ad, pid, vid, name)  # name=None: nowy profil
            elif pid.startswith("cf:"):
                ad.install_cf_mod(name, pid, set(), vid)
            else:
                ad.install_mod(name, pid, set(), vid)
            self.set_status(tr_status("st.ready"))
        except Exception as e:
            self.set_status(tr_status("st.error", err=f"{type(e).__name__}: {e}"))
        self._pending.pop(pid, None)
        if L.CANCEL.is_set():
            if pack:
                self._undo_pack(None if name else created)
            self.set_status(tr_status("st.cancelled", title=self._project.get("title", "")))
        self.installDone.emit(None)

    @Slot(str)
    def changeIcon(self, name):
        """Ikonka profilu: obrazek skalowany do 128×128 i zapisany jako icon.png (jak w starym launcherze)."""
        if name not in self._raw:
            return
        path, _ = QFileDialog.getOpenFileName(None, tr_status("dlg.icon"), "", tr_status("dlg.images") + " (*.png *.jpg *.jpeg *.webp)")
        if not path:
            return
        img = QImage(path)
        if img.isNull():
            return self.set_status(tr_status("st.iconFailed"))
        img.scaled(128, 128, Qt.IgnoreAspectRatio, Qt.SmoothTransformation).save(
            str(self._folder(name) / "icon.png"), "PNG")
        self.scan()
        self.set_status(tr_status("st.iconChanged", name=name))

    @Slot(str)
    def openExport(self, name):
        self.exportRequested.emit(name)

    @Slot(str, result=str)
    def profileItems(self, name):
        """Pliki i foldery profilu do wyboru przy eksporcie (bez modów i rzeczy zarządzanych przez launcher)."""
        if name not in self._raw:
            return "[]"
        out = []
        for f in sorted(self._folder(name).iterdir(), key=lambda x: (x.is_file(), x.name.lower())):
            if f.name in ("mods", "config", "cprofile", "icon.png") or f.name.startswith("backup-"):
                continue
            out.append({"name": f.name, "isDir": f.is_dir()})
        return json.dumps(out)

    @Slot(str, str)
    def exportProfile(self, name, kind):
        self.exportProfileWith(name, kind, "[]")

    @Slot(str, str, str)
    def exportProfileWith(self, name, kind, extraJson):
        """Eksport paczki: wybór pliku w oknie zapisu, potem praca w tle (jak w starym launcherze)."""
        if not L or name not in self._raw:
            return self.set_status(tr_status("st.noProfile"))
        try:
            extra = [str(x) for x in json.loads(extraJson or "[]")]
        except ValueError:
            extra = []
        ext = ".mrpack" if kind == "modrinth" else ".zip"
        labels = {"own": "KaliLauncher (*.zip)", "modrinth": "Modrinth (*.mrpack)", "curseforge": "CurseForge (*.zip)"}
        out, _ = QFileDialog.getSaveFileName(None, tr_status("dlg.export"), name + ext, labels[kind] + ";;" + tr_status("dlg.allFiles") + " (*)")
        if not out:
            return
        if not out.lower().endswith(ext):
            out += ext
        self._jobs += 1
        self.set_status(tr_status("st.exporting", name=name))
        threading.Thread(target=self._export_worker, args=(name, kind, out, extra), daemon=True).start()

    def _export_worker(self, name, kind, out, extra=None):
        try:
            L.export_pack(self._adapter, name, kind, out, extra)
        except Exception as e:
            L.log(f"eksport błąd: {type(e).__name__}: {e}")
            self.set_status(tr_status("st.errorExport", err=f"{type(e).__name__}: {e}"))
        self.installDone.emit(None)

    @Slot()
    def updateMods(self):
        """Aktualizuj: ta sama logika co Launcher.update_mods, w wątku w tle."""
        if not L or self._current not in self._raw:
            return self.set_status(tr_status("st.openProfileFirst"))
        if L:
            L.CANCEL.clear()
        if not self._updates_allowed():
            return self.set_status(tr_status("st.locked"))
        self._jobs += 1
        self.set_status(tr_status("st.updatingMods", name=self._current))
        threading.Thread(target=self._update_worker, args=(self._current,), daemon=True).start()

    def _update_worker(self, name):
        try:
            seen = set()
            for pid in list(self._raw[name].get("mods", {})):
                self._adapter.install_mod(name, pid, seen)
            self.set_status(tr_status("st.modsUpdated", name=name))
        except Exception as e:
            L.log(f"aktualizacja błąd: {type(e).__name__}: {e}")
            self.set_status(tr_status("st.error", err=f"{type(e).__name__}: {e}"))
        self.installDone.emit(None)

    @Slot(str)
    def play(self, name):
        """Ta sama logika co Launcher.play w launcher.py, w wątku w tle."""
        if not L:
            return self.set_status(LOAD_ERROR)
        self.set_status(tr_status("st.launching", name=name))
        L.log(f"play (Qt): {name}")
        def work():
            try:
                L.Launcher.play_job(self._adapter, name)()
                self.set_status(tr_status("st.launched", name=name))
            except Exception as e:
                L.log(f"play błąd: {type(e).__name__}: {e}")
                self.set_status(tr_status("st.error", err=f"{type(e).__name__}: {e}"))
        threading.Thread(target=work, daemon=True).start()

    @Slot(str)
    def placeholder(self, section):
        self.set_status(tr_status("st.comingSoon", section=section))

    @Slot()
    def refresh(self):
        self.scan()
        self.set_status(tr_status("st.refreshed"))


def main():
    if FROZEN and sys.platform.startswith("linux"):
        orig = os.environ.get("LD_LIBRARY_PATH_ORIG")
        if orig is None:
            os.environ.pop("LD_LIBRARY_PATH", None)
        else:
            os.environ["LD_LIBRARY_PATH"] = orig
    L.log("start KaliLauncher")
    shutil.rmtree(CONFIG / "icons", ignore_errors=True)  # stara pamięć ikonek z dysku
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(str(RES / "ui" / "app_icon.png")))  # ikona okna i paska zadań
    QQuickStyle.setStyle("Basic")  # natywny styl Windows nie pozwala zmieniać tła przycisków
    engine = QQmlApplicationEngine()
    backend = Backend()
    engine.rootContext().setContextProperty("backend", backend)
    engine.load(QUrl.fromLocalFile(str(RES / "ui" / "Home.qml")))
    if not engine.rootObjects():
        sys.exit(1)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
