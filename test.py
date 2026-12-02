import json, os, subprocess, tempfile, time, urllib.request, urllib.error

APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "server.py")
d = tempfile.mkdtemp()
env = {**os.environ, "ARTIFACTS_DATA": d, "PORT": "8799"}
srv = subprocess.Popen(["python3", APP], env=env, stdout=subprocess.DEVNULL)
try:
    time.sleep(1)
    tok = open(d + "/token").read()

    def req(method, path, body=None, auth=True):
        r = urllib.request.Request("http://localhost:8799" + path, method=method,
                                   data=json.dumps(body).encode() if body is not None else None)
        if auth:
            r.add_header("Authorization", "Bearer " + tok)
        try:
            with urllib.request.urlopen(r) as res:
                return res.status, res.read().decode(), res.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode(), e.headers

    assert req("POST", "/api/artifacts", {"content": "x"}, auth=False)[0] == 401
    s, b, _ = req("POST", "/api/artifacts", {"content": "<!DOCTYPE html><h1>oi</h1>", "title": "<t>"})
    assert s == 200, b
    slug = json.loads(b)["slug"]
    assert req("PUT", f"/api/artifacts/{slug}", {"content": "y", "base_version": 9})[0] == 409
    assert req("PUT", f"/api/artifacts/{slug}", {"content": "<h1>v2</h1>", "base_version": 1})[0] == 200
    s, b, h = req("GET", f"/raw/{slug}?v=1", auth=False)
    assert "oi" in b and h["Content-Security-Policy"].startswith("sandbox")
    assert "&lt;t&gt;" in req("GET", f"/a/{slug}", auth=False)[1]
    assert req("GET", "/raw/..%2Ftoken", auth=False)[0] == 404
    call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "edit_artifact",
            "arguments": {"slug": slug, "base_version": 2, "old_text": "v2", "new_text": "v3"}}}
    s, b, _ = req("POST", "/mcp", call)
    assert s == 200 and not json.loads(b)["result"]["isError"], b
    assert req("POST", "/mcp", call, auth=False)[0] == 401
    msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}]
    out = subprocess.run(["python3", APP, "mcp"], env=env, text=True, capture_output=True,
                         input="".join(json.dumps(m) + "\n" for m in msgs)).stdout.splitlines()
    assert len(out) == 2 and len(json.loads(out[1])["result"]["tools"]) == 4
    print("TODOS OS TESTES PASSARAM")
finally:
    srv.terminate()
