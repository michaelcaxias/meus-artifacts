#!/usr/bin/env python3
"""Meus Artifacts: publica HTML gerado por qualquer IA e devolve um link com preview.

  python3 server.py        servidor web + API REST + MCP via HTTP
  python3 server.py mcp    MCP via stdio (Claude Code, Codex, Cursor...)
"""
import fcntl, hmac, html, json, os, re, secrets, sys, threading, time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("ARTIFACTS_DATA", ROOT / "data"))
PORT = int(os.environ.get("PORT", 8787))
BASE_URL = f"http://localhost:{PORT}"
MAX_BYTES = 16 * 1024 * 1024
SLUG = re.compile(r"^[0-9a-f]{32}$")
# Sem allow-same-origin: o HTML da IA roda numa origem isolada e não alcança a API.
SANDBOX = "allow-scripts allow-forms allow-modals allow-popups"


class Erro(Exception):
    def __init__(self, status, msg):
        super().__init__(msg)
        self.status = status


def token():
    DATA.mkdir(parents=True, exist_ok=True)
    path = DATA / "token"
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(secrets.token_urlsafe(32))
    except FileExistsError:
        pass
    return path.read_text().strip()


@contextmanager
def lock():
    """Trava entre processos (o modo stdio e o web podem escrever juntos)."""
    DATA.mkdir(parents=True, exist_ok=True)
    with open(DATA / ".lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def folder(slug):
    if not isinstance(slug, str):
        raise Erro(400, "slug inválido")
    slug = slug.rstrip("/").split("/")[-1]  # aceita o link inteiro
    if not SLUG.match(slug) or not (DATA / slug / "meta.json").exists():
        raise Erro(404, "artifact não encontrado")
    return DATA / slug


def meta(slug):
    return json.loads((folder(slug) / "meta.json").read_text())


def save(m, content):
    if not isinstance(content, str) or not content.strip():
        raise Erro(400, "content vazio")
    if len(content.encode()) > MAX_BYTES:
        raise Erro(413, "content maior que 16 MiB")
    d = DATA / m["slug"]
    d.mkdir(parents=True, exist_ok=True)
    (d / f"v{m['version']}.html").write_text(content)
    m["updated"] = int(time.time())
    tmp = d / "meta.tmp"
    tmp.write_text(json.dumps(m, ensure_ascii=False))
    tmp.replace(d / "meta.json")
    return {**m, "url": f"{BASE_URL}/a/{m['slug']}"}


def publish(content, title=None, slug=None, base_version=None):
    with lock():
        if not slug:
            return save({"slug": secrets.token_hex(16), "title": title or "Sem título", "version": 1}, content)
        m = meta(slug)
        if base_version != m["version"]:
            raise Erro(409, f"conflito: a versão atual é {m['version']}; leia de novo e repita")
        m["version"] += 1
        m["title"] = title or m["title"]
        return save(m, content)


def read(slug, version=None):
    m = meta(slug)
    v = m["version"] if version is None else int(version)
    path = folder(slug) / f"v{v}.html"
    if not path.exists():
        raise Erro(404, "versão não encontrada")
    return {**m, "version_read": v, "url": f"{BASE_URL}/a/{m['slug']}", "content": path.read_text()}


def edit(slug, base_version, old_text, new_text):
    content = read(slug)["content"]
    if not old_text or content.count(old_text) != 1:
        raise Erro(400, "old_text precisa aparecer exatamente uma vez")
    # publish confere base_version, então uma escrita no meio vira conflito.
    return publish(content.replace(old_text, new_text), slug=slug, base_version=base_version)


def listing():
    items = [meta(p.parent.name) for p in DATA.glob("*/meta.json")]
    items.sort(key=lambda m: m["updated"], reverse=True)
    return [{**m, "url": f"{BASE_URL}/a/{m['slug']}"} for m in items]


# ---------- MCP ----------
S, I = {"type": "string"}, {"type": "integer"}


def tool(name, desc, props, required, fn):
    return name, {"fn": fn, "spec": {"name": name, "description": desc,
                  "inputSchema": {"type": "object", "properties": props, "required": required}}}


TOOLS = dict([
    tool("publish_artifact",
         "Publica um documento HTML completo e devolve a URL de preview. Sem slug cria um novo; "
         "com slug cria nova versão e exige base_version.",
         {"content": S, "title": S, "slug": S, "base_version": I}, ["content"], publish),
    tool("edit_artifact", "Troca um trecho único do HTML e publica nova versão.",
         {"slug": S, "base_version": I, "old_text": S, "new_text": S},
         ["slug", "base_version", "old_text", "new_text"], edit),
    tool("read_artifact", "Lê o HTML e a versão de um artifact.", {"slug": S, "version": I}, ["slug"], read),
    tool("list_artifacts", "Lista os artifacts publicados.", {}, [], listing),
])


def rpc(msg):
    """Trata uma mensagem JSON-RPC. Notificações não têm resposta."""
    if not isinstance(msg, dict):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "requisição inválida"}}
    if "id" not in msg:
        return None
    method, p = msg.get("method"), msg.get("params") or {}
    out = {"jsonrpc": "2.0", "id": msg["id"]}
    if method == "initialize":
        out["result"] = {"protocolVersion": p.get("protocolVersion", "2025-06-18"),
                         "capabilities": {"tools": {}},
                         "serverInfo": {"name": "meus-artifacts", "version": "1.0.0"}}
    elif method == "ping":
        out["result"] = {}
    elif method == "tools/list":
        out["result"] = {"tools": [t["spec"] for t in TOOLS.values()]}
    elif method == "tools/call" and p.get("name") in TOOLS:
        try:
            res, failed = TOOLS[p["name"]]["fn"](**(p.get("arguments") or {})), False
            text = json.dumps(res, ensure_ascii=False)
        except (Erro, TypeError, ValueError) as e:
            text, failed = str(e), True
        out["result"] = {"content": [{"type": "text", "text": text}], "isError": failed}
    else:
        out["error"] = {"code": -32601, "message": "método ou ferramenta desconhecida"}
    return out


def web():
    token()
    return ThreadingHTTPServer(("127.0.0.1", PORT), Handler)


def stdio():
    # Sobe o preview junto; se a porta já está em uso, outro processo está servindo.
    try:
        threading.Thread(target=web().serve_forever, daemon=True).start()
    except OSError:
        pass
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            res = rpc(json.loads(line))
        except json.JSONDecodeError:
            res = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON inválido"}}
        if res:
            print(json.dumps(res), flush=True)


# ---------- Web ----------
VIEWER = """<!DOCTYPE html><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>__TITLE__</title>
<style>body{margin:0;height:100vh;display:flex;flex-direction:column;font:14px system-ui;background:#161618;color:#eee}
header{display:flex;gap:12px;align-items:center;padding:8px 14px}b{flex:1}iframe{flex:1;border:0;background:#fff}</style>
<header><b>__TITLE__</b><select id="v"></select></header><iframe id="f" sandbox="__SANDBOX__"></iframe>
<script>
const slug="__SLUG__";let last=0;
const show=n=>f.src=`/raw/${slug}?v=${n}`;
v.onchange=()=>show(v.value);
async function poll(){
  const m=await(await fetch(`/meta/${slug}`)).json();
  if(m.version!==last){
    const follow=!last||+v.value===last;const keep=v.value;last=m.version;
    v.replaceChildren(...Array.from({length:last},(_,i)=>new Option("versão "+(last-i),last-i)));
    if(follow)show(last);else v.value=keep;
  }
}
poll();setInterval(poll,3000);
</script>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # silencioso: no modo stdio o terminal é do cliente MCP
        pass

    def send(self, status, body=b"", kind="application/json", extra=()):
        if not isinstance(body, (str, bytes)):
            body = json.dumps(body, ensure_ascii=False)
        body = body.encode() if isinstance(body, str) else body
        self.send_response(status)
        for k, val in (("Content-Type", f"{kind}; charset=utf-8"), ("Content-Length", str(len(body))),
                       ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"),
                       ("Cache-Control", "no-store"), *extra):
            self.send_header(k, val)
        self.end_headers()
        self.wfile.write(body)

    def authorized(self):
        given = self.headers.get("Authorization", "").removeprefix("Bearer ")
        return hmac.compare_digest(given.encode(), token().encode())

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not 0 <= n <= MAX_BYTES * 2:
            raise Erro(413, "requisição grande demais")
        data = json.loads(self.rfile.read(n) or b"{}")
        if not isinstance(data, (dict, list)):
            raise Erro(400, "JSON inválido")
        return data

    def handle_any(self):
        url = urlparse(self.path)
        parts = url.path.strip("/").split("/")
        method = self.command
        try:
            # Públicas: quem tem o link (slug aleatório de 128 bits) consegue ver.
            if method == "GET" and len(parts) == 2 and parts[0] in ("a", "meta", "raw"):
                kind, slug = parts
                if not SLUG.match(slug):
                    raise Erro(404, "não encontrado")
                m = meta(slug)
                if kind == "meta":
                    return self.send(200, m)
                if kind == "raw":
                    v = parse_qs(url.query).get("v", [None])[0]
                    return self.send(200, read(slug, v)["content"], "text/html",
                                     [("Content-Security-Policy", f"sandbox {SANDBOX}")])
                page = (VIEWER.replace("__SLUG__", slug).replace("__SANDBOX__", SANDBOX)
                        .replace("__TITLE__", html.escape(str(m["title"]))))
                return self.send(200, page, "text/html")
            if parts == ["mcp"]:
                if not self.authorized():
                    return self.send(401, {"error": "token inválido"})
                if method != "POST":
                    return self.send(405, {"error": "use POST"})
                msg = self.body()
                res = [r for r in map(rpc, msg) if r] if isinstance(msg, list) else rpc(msg)
                return self.send(200, res) if res else self.send(202)
            if parts[:2] == ["api", "artifacts"] and len(parts) <= 3:
                if not self.authorized():
                    return self.send(401, {"error": "token inválido"})
                slug = parts[2] if len(parts) == 3 else None
                if method == "GET":
                    return self.send(200, read(slug) if slug else listing())
                if (method == "POST" and not slug) or (method == "PUT" and slug):
                    b = self.body()
                    return self.send(200, publish(b.get("content"), b.get("title"), slug, b.get("base_version")))
            self.send(404, {"error": "não encontrado"})
        except Erro as e:
            self.send(e.status, {"error": str(e)})
        except (ValueError, TypeError, AttributeError):
            self.send(400, {"error": "requisição inválida"})

    do_GET = do_POST = do_PUT = handle_any


if __name__ == "__main__":
    if sys.argv[1:] == ["mcp"]:
        stdio()
    else:
        server = web()
        print(f"Meus Artifacts em {BASE_URL}  (token em {DATA / 'token'})", flush=True)
        server.serve_forever()
