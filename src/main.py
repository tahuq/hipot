"""hipot: crit header.

Reads JSON Web Tokens, one per line, and validates the JOSE header's ``crit``
parameter (RFC 7515 section 4.1.11). OK: header decodes and crit, if present,
is a non-empty list of unique names that all appear in the header and are not
registered names (alg, kid, ...). FIXABLE: valid except for ``=`` padding in
a segment (--apply strips it). WARN: not three dot-separated parts, an
undecodable header, ``alg: none``, or a bad crit.

>>> import base64, json
>>> def tok(h): return base64.urlsafe_b64encode(json.dumps(h, separators=(",", ":")).encode()).decode().rstrip("=") + ".e30.sig"
>>> check(tok({"alg": "HS256"}))[0]
'OK'
>>> check(tok({"alg": "HS256", "crit": ["exp"], "exp": 1}))[0]
'OK'
>>> check(tok({"alg": "HS256", "crit": ["x"]}))[0]
'WARN'
>>> check(tok({"alg": "HS256", "crit": []}))[0]
'WARN'
>>> check(tok({"alg": "HS256", "crit": ["alg"]}))[0]
'WARN'
>>> check(tok({"alg": "none"}))[0]
'WARN'
>>> check("a.b")[0], check("!!.e30.s")[0]
('WARN', 'WARN')
>>> padded = base64.urlsafe_b64encode(b'{"alg":"HS25"}').decode() + ".e30.sig"
>>> padded.split(".")[0].endswith("="), check(padded)[1].split(".")[0].endswith("=")
(True, False)
>>> check(padded)[0]
'FIXABLE'
>>> import tempfile, os
>>> p = os.path.join(tempfile.mkdtemp(), "t.jwt")
>>> _ = open(p, "w").write(tok({"alg": "HS256"}) + "\\n" + tok({"alg": "none"}) + "\\n")
>>> run([p])
[OK] hipot token=1 eyJhbGciOiJIUzI1NiJ9.e30.sig
[WARN] hipot token=2 eyJhbGciOiJub25lIn0.e30.sig
1
>>> run(["--json", p])
[{"token": 1, "status": "OK", "text": "eyJhbGciOiJIUzI1NiJ9.e30.sig"}, {"token": 2, "status": "WARN", "text": "eyJhbGciOiJub25lIn0.e30.sig"}]
1
>>> run(["--apply", "--no-output", p])
1
>>> os.path.exists(p + ".fixed")
True
>>> run([])
2
"""
import base64
import binascii
import json
import sys

VERSION = "0.3.6"
USAGE = "usage: hipot [--from-stdin] [--json] [--no-output] [--apply] FILE"
REGISTERED = {"alg", "jku", "jwk", "kid", "x5u", "x5c", "x5t", "x5t#S256", "typ", "cty", "crit", "enc", "zip"}


def _decode(segment):
    pad = "=" * (-len(segment.rstrip("=")) % 4)
    return base64.urlsafe_b64decode(segment.rstrip("=") + pad)


def check(token):
    """Return (status, token_after_fix)."""
    parts = token.split(".")
    if len(parts) != 3:
        return "WARN", token
    try:
        header = json.loads(_decode(parts[0]))
    except (binascii.Error, ValueError):
        return "WARN", token
    if not isinstance(header, dict) or str(header.get("alg", "")).lower() == "none":
        return "WARN", token
    if "crit" in header:
        crit = header["crit"]
        ok = (
            isinstance(crit, list) and crit and all(isinstance(c, str) for c in crit)
            and len(set(crit)) == len(crit)
            and all(c in header and c not in REGISTERED for c in crit)
        )
        if not ok:
            return "WARN", token
    if any("=" in p for p in parts):
        return "FIXABLE", ".".join(p.rstrip("=") for p in parts)
    return "OK", token


def run(argv):
    """Check the inputs named in argv and return an exit code."""
    opts = dict.fromkeys(("--from-stdin", "--json", "--no-output", "--apply"), False)
    paths = []
    for a in argv:
        if a in opts:
            opts[a] = True
        elif a.startswith("--"):
            print("hipot: unknown option " + a, file=sys.stderr)
            return 2
        else:
            paths.append(a)
    if not opts["--from-stdin"] and len(paths) != 1:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        text = sys.stdin.read() if opts["--from-stdin"] else open(paths[0], encoding="utf-8").read()
    except (OSError, UnicodeDecodeError) as exc:
        print("hipot: cannot read input: %s" % exc, file=sys.stderr)
        return 2
    tokens = [l.strip() for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    findings, fixed, failed = [], [], 0
    for n, tok in enumerate(tokens, 1):
        status, new = check(tok)
        fixed.append(new)
        failed += status != "OK"
        findings.append({"token": n, "status": status, "text": tok[:70]})
        if not opts["--json"] and not opts["--no-output"]:
            print("[%s] hipot token=%d %s" % (status, n, tok[:70]))
    if opts["--json"] and not opts["--no-output"]:
        print(json.dumps(findings))
    if opts["--apply"] and not opts["--from-stdin"]:
        with open(paths[0] + ".fixed", "w", encoding="utf-8") as fh:
            fh.write("".join(t + "\n" for t in fixed))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(run(sys.argv[1:]))
