"""Build a private candidate database and atomically switch sidra.local after verification."""
import configparser
import ctypes
import fcntl
import getpass
import gzip
import json
import os
import pwd
import re
import secrets
import shutil
import subprocess as sp
import sys
import tempfile
import time
from pathlib import Path
from contextlib import contextmanager, ExitStack

LIVE = Path("/home/frappe/sidra/frappe-bench")
SOURCE = Path("/home/frappe/berjaya-rehearsal-bench")
SITE = "sidra.local"
BASE = "training-rehearsal.berjaya.local"
TARGET = LIVE / "sites" / SITE
ORIGIN = SOURCE / "sites" / BASE
STATE = LIVE.parent / ".berjaya-training-releases"
HERE = Path(__file__).resolve().parent
MARK = "berjaya_dec26_release"
FLAGS = ("sidra_allow_demo_data", "sidra_finance_demo_site", "sidra_allow_finance_demo_vouchers")
ACCOUNT = pwd.getpwnam("frappe")
SQL = shutil.which("mariadb") or "mysql"
DUMP = shutil.which("mariadb-dump") or "mysqldump"


def ensure(ok, message):
    if not ok:
        raise RuntimeError(message)


def read(path):
    return json.loads(path.read_text())


def save(path, obj):
    tmp = path.with_suffix(".pending")
    tmp.write_text(json.dumps(obj, indent=2))
    tmp.replace(path)


def own(path):
    os.chown(path, ACCOUNT.pw_uid, ACCOUNT.pw_gid)


def run(cmd, **kw):
    return sp.run(cmd, check=True, **kw)


def conf(bench, site):
    common = bench / "sites/common_site_config.json"
    return {**(read(common) if common.exists() else {}), **read(bench / "sites" / site / "site_config.json")}


def options(config, name, run_dir):
    path = run_dir / (name + ".cnf")
    entries = {"user":config.get("db_user") or config["db_name"], "password":config["db_password"]}
    if config.get("db_socket"):
        entries.update(protocol="SOCKET", socket=config["db_socket"])
    else:
        ensure(config.get("db_host", "127.0.0.1") in ("localhost","127.0.0.1","::1"), "Expected local MariaDB")
        entries.update(protocol="TCP", host=config.get("db_host") or "127.0.0.1", port=config.get("db_port") or 3306)
    write_options(path, entries)
    return [f"--defaults-file={path}"]


def write_options(path, entries):
    def quote(value):
        s = str(value)
        ensure("\n" not in s and "\r" not in s, "Unsupported multiline database option")
        return '"' + s.replace("\\","\\\\").replace('"','\\"') + '"'
    path.write_text("[client]\n" + "".join(f"{k}={quote(v)}\n" for k,v in entries.items()))
    path.chmod(0o600)


def query(opts, sql, db=None):
    result = run([SQL, *opts, "-BN", *([db] if db else [])], input=sql, text=True, capture_output=True)
    return result.stdout.strip()


def dump(opts, db, path):
    with path.open("wb") as dest:
        with sp.Popen([DUMP, *opts, "--single-transaction", "--quick", "--skip-lock-tables",
                       "--hex-blob", "--no-tablespaces", db], stdout=sp.PIPE) as proc:
            with gzip.GzipFile(fileobj=dest, mode="wb", compresslevel=2) as zipped:
                shutil.copyfileobj(proc.stdout, zipped)
            ensure(proc.wait() == 0, f"Dump failed for {db}")
    with gzip.open(path, "rb") as archive:
        total = 0
        for block in iter(lambda: archive.read(1048576), b""):
            total += len(block)
        ensure(total > 1024, f"Empty SQL backup: {path}")


def restore(opts, db, path):
    with gzip.open(path, "rb") as archive, sp.Popen([SQL,*opts,db], stdin=sp.PIPE) as proc:
        shutil.copyfileobj(archive, proc.stdin)
        proc.stdin.close()
        ensure(proc.wait() == 0, "Candidate database import failed")


def records_match(path, expected):
    return path.is_dir() and not path.is_symlink() and path.resolve() == expected


def interpreter():
    candidates = [LIVE/"env/bin/python", LIVE/".venv/bin/python", LIVE/"venv/bin/python"]
    override = os.environ.get("BERJAYA_BENCH_PYTHON")
    if override:
        candidates.insert(0,Path(override))
    for path in [*candidates, Path("/usr/bin/python3")]:
        if path.is_file():
            result = sp.run(["sudo","-H","-u","frappe","--",str(path),"-c",
                             "import frappe, erpnext, sidra_realestate; print(sidra_realestate.__file__)"],
                            cwd=LIVE/"sites",capture_output=True,text=True)
            if result.returncode == 0 and Path(result.stdout.strip()).resolve().is_relative_to(
                    (LIVE/"apps/sidra_realestate").resolve()):
                return path
    raise RuntimeError("Live Bench Python unavailable. Set BERJAYA_BENCH_PYTHON to its interpreter")


def scoped_services():
    cfg = configparser.RawConfigParser(strict=False)
    cfg.read(LIVE / "config/supervisor.conf")
    groups = [s[6:] for s in cfg.sections() if s.startswith("group:") and s.endswith(("-workers","-web"))]
    ensure(len(groups) == 2, "Could not identify this Bench's Supervisor web and worker groups")
    names = []
    for group in groups:
        expected = [s.strip() for s in cfg["group:"+group]["programs"].split(",")]
        ensure(all(str(LIVE) in cfg.get("program:"+p,"command",fallback="") or
                   str(LIVE) in cfg.get("program:"+p,"directory",fallback="") for p in expected),
               f"Supervisor config does not identify {LIVE} for {group}")
        result = sp.run(["supervisorctl","status",group+":*"], text=True, capture_output=True)
        for line in result.stdout.splitlines():
            parts = line.split()
            if len(parts) > 1 and parts[1] == "RUNNING" and parts[0].startswith(group+":"):
                names.append(parts[0])
    ensure(any("-web:" in p for p in names) and any("-workers:" in p for p in names),
           "Live Supervisor web and worker processes must be running")
    return names


def switch(a, b):
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.renameat2(-100,os.fsencode(a),-100,os.fsencode(b),2) != 0:
        errno = ctypes.get_errno()
        raise OSError(errno, os.strerror(errno))


@contextmanager
def isolated_cache(work):
    # Staging hooks may enqueue background work. Keep those queues away from live workers.
    with tempfile.TemporaryDirectory(prefix="berjaya-rq-", dir="/tmp") as temp:
        own(temp)
        socket = Path(temp)/"redis.sock"
        with sp.Popen(["redis-server","--port","0","--unixsocket",str(socket),"--unixsocketperm","700",
                       "--save","","--appendonly","no"],cwd=work,user=ACCOUNT.pw_uid,group=ACCOUNT.pw_gid,
                      extra_groups=[], stdout=sp.DEVNULL) as process:
            try:
                for _ in range(100):
                    if socket.is_socket():
                        break
                    ensure(process.poll() is None, "Candidate Redis failed to start")
                    time.sleep(0.05)
                ensure(socket.is_socket(), "Candidate Redis socket unavailable")
                yield "unix://"+str(socket)
            finally:
                if process.poll() is None:
                    process.terminate()
                process.wait(timeout=15)


def discard_unpublished(admin, db, work, parked):
    if parked.exists() or read(TARGET/"site_config.json").get("db_name") == db:
        return
    ensure(re.fullmatch(r"bjt26_[0-9a-f]{10}",db), "Unexpected candidate database identifier")
    query(admin,f"drop database `{db}`; drop user if exists '{db}'@'localhost'")
    # Only this run's disposable candidate is removed. Source and live backups are separate.
    if work.parent.parent == STATE and work.name == "work" and work.is_dir():
        shutil.rmtree(work)


def as_frappe(args, **kwargs):
    return run(["sudo","-H","-u","frappe","--", *map(str,args)], cwd=LIVE/"sites", **kwargs)


def health():
    for _ in range(20):
        try:
            def get(route):
                return run(["curl","-fsS","--max-time","5","--noproxy","*","-H","Host: "+SITE,
                            "http://127.0.0.1"+route],capture_output=True,text=True).stdout
            if json.loads(get("/api/method/ping")).get("message") == "pong":
                # Hit the protected route as a guest; some versions redirect to /login.
                page = run(["curl","-sS","--max-time","5","--noproxy","*","-H","Host: "+SITE,
                            "-w","\\n%{http_code} %{redirect_url}","http://127.0.0.1/berjaya"],
                           capture_output=True,text=True).stdout
                body, status = page.rsplit("\n",1)
                code, _, location = status.partition(" ")
                if code in ("301","302","303","307","308") and "/login" in location:
                    body = get("/login")
                elif code != "200":
                    body = ""
                if len(body)>100 and ("berjaya" in body.lower() or "login" in body.lower()):
                    return
        except (sp.CalledProcessError,ValueError):
            pass
        time.sleep(1)
    raise RuntimeError("Live HTTP ping or /berjaya check failed")


def audit_database(opts, db, report):
    result = query(opts, "select count(*),sum(debit),sum(credit) from `tabGL Entry` "
                   "where company='Sidra Homes' and is_cancelled=0", db)
    from decimal import Decimal
    count, debit, credit = result.split()
    ensure(int(count)==report["ledger_rows"] and Decimal(debit)==Decimal(report["debit"]) and
           Decimal(credit)==Decimal(report["credit"]), "Live ledger verification failed")


def start(names):
    # Re-running Supervisor start on an already running program is not portable.
    for name in names:
        state = sp.run(["supervisorctl","status",name],capture_output=True,text=True).stdout.split()
        if len(state) < 2 or state[1] != "RUNNING":
            run(["supervisorctl","start",name])


def restore_previous(statefile):
    journal = read(statefile)
    previous = Path(journal["previous"])
    swapped = read(TARGET/"site_config.json").get(MARK) == journal["id"]
    if swapped:
        ensure(previous.is_dir() and not read(previous/"site_config.json").get(MARK),
               "Previous site directory cannot be identified")
        for name in journal["services"]:
            status = sp.run(["supervisorctl","status",name],capture_output=True,text=True).stdout.split()
            if len(status)>1 and status[1]=="RUNNING":
                run(["supervisorctl","stop",name])
        switch(TARGET,previous)
    start(journal["services"])
    health()
    journal["status"]="rolled-back"
    save(statefile,journal)
    print("Restored previous live site and verified HTTP.")


def deploy():
    ensure(records_match(TARGET,TARGET) and records_match(ORIGIN,ORIGIN), "Unexpected or symlinked site directory")
    statefile = STATE/"transaction.json"
    if statefile.exists():
        old = read(statefile)
        if old["status"] == "published" and read(TARGET/"site_config.json").get(MARK) == old["id"]:
            health()
            print("Already deployed; training progress preserved. Report:",old["report"])
            return
        if old["status"] == "switching":
            restore_previous(statefile)
            raise RuntimeError("Recovered interrupted cutover; run the deployment again to build a fresh candidate")
    ensure(not read(TARGET/"site_config.json").get(MARK), "Live site already carries a different release marker")
    health()
    services = scoped_services()
    site_id = "bjt26-"+secrets.token_hex(5)
    db = site_id.replace("-","_")
    run_dir = STATE/site_id
    run_dir.mkdir(mode=0o710)
    run_dir.chmod(0o710)
    os.chown(run_dir,0,ACCOUNT.pw_gid)
    work = run_dir/"work"
    work.mkdir(mode=0o700)
    own(work)
    shadow = work/site_id
    previous = run_dir/"site-swap"
    ensure(TARGET.stat().st_dev==run_dir.stat().st_dev, "Site directory and rollback location require one filesystem")
    # The executable is staged in a private user-readable path for the Bench Python interpreter.
    script = work/"seed.py"
    shutil.copyfile(HERE/"seed.py",script)
    own(script)
    for name in ("apps.txt","apps.json","assets","common_site_config.json"):
        src = LIVE/"sites"/name
        if src.exists():
            (work/name).symlink_to(src)
    src = conf(SOURCE,BASE)
    live = conf(LIVE,SITE)
    ensure(all(str(src.get(f)) in ("1","True") for f in FLAGS), "Source lacks its rehearsal finance flags")
    ensure(not live.get("db_ssl_ca"), "This release expects local MariaDB without client TLS")
    py = interpreter()
    for binary in (SQL, DUMP, "supervisorctl", "rsync", "curl", "sudo", "redis-server"):
        ensure(shutil.which(binary), f"Missing executable {binary}")
    with tempfile.TemporaryDirectory(prefix="db-", dir=run_dir) as private, ExitStack() as cleanup:
        secrets_dir = Path(private)
        so = options(src,"src",secrets_dir)
        lo = options(live,"live",secrets_dir)
        query(so,"select 1",src["db_name"])
        socket, datadir = query(lo,"select @@socket, @@datadir",live["db_name"]).split("\t")
        ensure(Path(socket).is_socket(), "Live MariaDB socket unavailable")
        ensure((datadir,live["db_name"]) != (query(so,"select @@datadir",src["db_name"]),src["db_name"]),
               "Source and target resolve to the same database")
        admin = ["--protocol=SOCKET",f"--socket={socket}","--user=root"]
        try:
            query(admin,"select 1")
        except sp.CalledProcessError:
            ensure(sys.stdin.isatty(), "MariaDB root password required. Run from an interactive VPS terminal")
            p = secrets_dir/"admin.cnf"
            write_options(p,dict(user="root",password=getpass.getpass("Live MariaDB root password: "),
                                 socket=socket,protocol="SOCKET"))
            admin=[f"--defaults-file={p}"]
            query(admin,"select 1")
        sizes = "select coalesce(sum(data_length+index_length),0) from information_schema.tables where table_schema=database()"
        source_size = int(query(so,sizes,src["db_name"]))
        live_size = int(query(lo,sizes,live["db_name"]))
        ensure(shutil.disk_usage(run_dir).free > 2*(source_size+live_size)+256*1024**2,
               "Insufficient free disk for the database snapshot and rollback")
        ensure(shutil.disk_usage(datadir).free > 2*source_size+256*1024**2,
               "Insufficient free disk on the live MariaDB volume")
        password = secrets.token_hex(32)
        dump(so,src["db_name"],run_dir/"rehearsal.sql.gz")
        query(admin,f"create database `{db}` character set utf8mb4 collate utf8mb4_unicode_ci; "
              f"create user '{db}'@'localhost' identified by '{password}'; "
              f"grant all on `{db}`.* to '{db}'@'localhost'")
        cleanup.callback(discard_unpublished, admin, db, work, previous)
        # Copy site files and the manifest without copying backup archives or network configuration.
        shadow.mkdir(mode=0o700)
        own(shadow)
        run(["rsync","-a","--exclude=/private/backups/","--exclude=/site_config.json",
             "--exclude=/locks/","--exclude=/logs/","--exclude=/private/sessions/", "--no-links",
             str(ORIGIN)+"/",str(shadow)+"/"])
        ensure(not any(p.is_symlink() for subtree in ("private/files","public/files") for p in
                       (shadow/subtree).rglob("*")), "Attachment tree contains an external symlink")
        for directory in ("logs","locks","private/backups","public/files","private/files"):
            path = shadow/directory
            path.mkdir(parents=True,exist_ok=True)
            own(path)
        config = read(TARGET/"site_config.json")
        for key in ("encryption_key","backup_encryption_key"):
            config.pop(key,None)
            if key in src:
                config[key]=src[key]
        config.update(db_name=db, db_user=db, db_password=password, db_socket=socket, pause_scheduler=1,
                      mute_emails=1, maintenance_mode=0, **{f:1 for f in FLAGS}, **{MARK:site_id})
        save(shadow/"site_config.json",config)
        own(shadow/"site_config.json")
        candidate = options(config,"candidate",secrets_dir)
        restore(candidate,db,run_dir/"rehearsal.sql.gz")
        # Drop restored web sessions. The training site keeps outgoing email muted and its scheduler paused.
        query(candidate,"delete from `tabSessions`",db)
        result = work/"training-cases.json"
        with isolated_cache(work) as url:
            staging = dict(config,redis_cache=url,redis_queue=url,redis_socketio=url,use_rq_auth=0)
            save(shadow/"site_config.json",staging)
            own(shadow/"site_config.json")
            as_frappe(["env","FRAPPE_STREAM_LOGGING=1","BERJAYA_CANDIDATE_DB="+db,py,script,site_id,work,result])
            save(shadow/"site_config.json",config)
            own(shadow/"site_config.json")
        report = read(result)
        audit_database(candidate,db,report)
        # Confirm all local attachments survived the snapshot, including Sales evidence and signed contracts.
        urls = query(candidate,"select distinct file_url from tabFile where is_folder=0 and "
                     "(file_url like '/private/files/%' or file_url like '/files/%')",db)
        from urllib.parse import unquote
        for url in urls.splitlines():
            folder = shadow/("private" if url.startswith("/private/") else "public")/"files"
            tail = url.split("/files/",1)[1]
            choices = [folder/tail,folder/unquote(tail)]
            ensure(any(p.resolve().is_relative_to(folder.resolve()) and p.is_file() for p in choices),
                   f"Training attachment missing: {url}")
        os.replace(shadow,previous)
        # Keep secrets private but give nginx the same site-root traversal as the original.
        os.chmod(previous,TARGET.stat().st_mode & 0o777)
        shutil.copyfile(result,run_dir/"training-cases.json")
        journal = dict(id=site_id,status="switching",previous=str(previous),services=services,
                       report=str(run_dir/"training-cases.json"))
        save(statefile,journal)
        try:
            for name in services:
                run(["supervisorctl","stop",name])
            # No work from the retired site may be replayed against the new database.
            check = ("import frappe; frappe.init(site='sidra.local'); frappe.connect(); "
                     "from frappe.utils.background_jobs import get_jobs; "
                     "assert not get_jobs(site='sidra.local'), 'Live jobs remain queued'; frappe.destroy()")
            as_frappe([py,"-c",check])
            dump(lo,live["db_name"],run_dir/"previous-live.sql.gz")
            switch(TARGET,previous)
            active = conf(LIVE,SITE)
            ensure(active["db_name"] == db and active.get(MARK) == site_id, "Active site database mismatch")
            audit_database(options(active,"active",secrets_dir),active["db_name"],report)
            start(services)
            health()
            journal["status"]="published"
            save(statefile,journal)
        except BaseException:
            restore_previous(statefile)
            raise
        print(f"DEPLOYED {SITE}: 30 house invoices, 30 certified jobs (20 posted phase invoices, 10 drafts), "
              f"30 GM approvals pending. Ledger {report['debit']} Dr / {report['credit']} Cr.")
        first = report["cases"][0]
        print(f"Sales ({report['users']['sales']}): open Take payment and search {first['house']}.")
        print(f"Finance ({report['users']['finance']}): open payment notice {first['house_notice']} "
              f"or phase invoice draft {report['cases'][-1]['phase_invoice']}.")
        print(f"GM ({report['users']['gm']}): review agreement {first['gm']}.")
        print("All case IDs and role accounts:",journal["report"])
        print("Previous database retained. Full rollback: sudo python3",STATE/"release.py","rollback")


def main():
    ensure(os.geteuid()==0, "Run as root on the VPS")
    os.umask(0o077)
    STATE.mkdir(mode=0o710,exist_ok=True)
    os.chown(STATE,0,ACCOUNT.pw_gid)
    STATE.chmod(0o710)
    with (STATE/"deploy.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
        if sys.argv[1:] == ["rollback"]:
            statefile = STATE/"transaction.json"
            ensure(statefile.is_file(), "No recorded cutover")
            restore_previous(statefile)
        else:
            ensure(not sys.argv[1:], "Unexpected arguments")
            if HERE != STATE:
                shutil.copyfile(__file__,STATE/"release.py")
            deploy()


if __name__ == "__main__":
    try:
        main()
    except sp.CalledProcessError as err:
        # Keep option file contents and SQL out of logs.
        detail = str(err.stderr or "").strip()
        if "identified by" in detail.lower() or "password=" in detail.lower():
            detail = "MariaDB rejected the credential operation."
        sys.exit(f"STOPPED: {Path(str(err.cmd[0])).name} exited {err.returncode}. {detail}")
    except (RuntimeError,OSError) as err:
        sys.exit(f"STOPPED: {err}")
