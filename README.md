# hipot

A tiny Python checker: crit header for JSON Web Tokens, readable in one sitting.

Crit header checks for JSON Web Tokens (python, single file, no dependencies)


## Documentation

- [Usage guide](./USAGE.md): commands, flags and exit codes
- [Design notes](./DESIGN.md): scope and the decisions behind the output format
- [FAQ](./FAQ.md): common questions about crit header
- [Changelog](./CHANGELOG.md): what changed in each release
- [Examples](./EXAMPLES.md): sample inputs and the reports they produce
- [Releases](https://github.com/tahuq/hipot/releases) and [wiki](https://github.com/tahuq/hipot/wiki)

## Quick start

```sh
python3 src/main.py tokens.jwt
```

From code:

```python
from main import run

code = run(["--apply", "sample.jwt"])
raise SystemExit(code)
```

Returns 0 if nothing was found, 1 if any check failed, 2 if the input could not be read.

## The problem

Edge cases drive this project. The `crit` header parameter of a JSON Web Token says "do not accept this token unless you understand these extension parameters". It is easy to get wrong in ways that quietly defeat its purpose: an empty list, a name that is not in the header, or a registered name such as `alg` that can never be an extension.

hipot reads tokens, decodes only the header (it never looks at claims or signatures), and checks `crit` along with two other things that go wrong at the same layer: `alg: none` and base64url padding.

## Setup

```sh
pip install git+https://github.com/tahuq/hipot
```

Zero dependencies; requires Python 3.10 or newer. The tool is the single file `src/main.py`.

## Input

One compact token per line, three dot-separated parts. Blank lines and lines starting with `#` are skipped; the rest are numbered from 1 as `token=N`. A file like this (shortened here, the real lines are full tokens):

```text
# sample tokens
<header {"alg":"HS256","typ":"JWT"}>.e30.c2ln
<header {"alg":"HS256","crit":["exp"],"exp":1}>.e30.c2ln
<header {"alg":"HS256","crit":["x-missing"]}>.e30.c2ln
<header {"alg":"HS256","crit":[]}>.e30.c2ln
<header {"alg":"none"}>.e30.c2ln
<header {"alg":"HS25"}, with = padding>.e30.c2ln
only.two
```

```sh
python3 src/main.py tokens.jwt
```

```text
[OK] hipot token=1 eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.e30.c2ln
[OK] hipot token=2 eyJhbGciOiJIUzI1NiIsImNyaXQiOlsiZXhwIl0sImV4cCI6MX0.e30.c2ln
[WARN] hipot token=3 eyJhbGciOiJIUzI1NiIsImNyaXQiOlsieC1taXNzaW5nIl19.e30.c2ln
[WARN] hipot token=4 eyJhbGciOiJIUzI1NiIsImNyaXQiOltdfQ.e30.c2ln
[WARN] hipot token=5 eyJhbGciOiJub25lIn0.e30.c2ln
[FIXABLE] hipot token=6 eyJhbGciOiJIUzI1In0=.e30.c2ln
[WARN] hipot token=7 only.two
```

The exit status is 1. Only the first 70 characters of each token are printed.

## Checks

- `OK`: the header decodes to a JSON object, `alg` is not `none`, and `crit` is absent or valid. Valid means a non-empty list of unique strings, each present as a key in the header and none a registered header name (`alg`, `kid`, `typ`, `jku`, `jwk`, `x5u`, `x5c`, `x5t`, `x5t#S256`, `cty`, `crit`, `enc`, `zip`).
- `FIXABLE`: everything is valid, but some segment ends in `=` padding. JWT segments are base64url without padding, and strict decoders reject padded ones. `--apply` strips it.
- `WARN`: the token does not have exactly three parts, the header is not valid base64url JSON, the header is not an object, `alg` is `none` (any case), or `crit` is invalid.

Note that 5-part encrypted tokens (JWE) are reported as `WARN` because of the part count.

## What each sample token's header says

Decoding the header of each sample token with the Python standard library shows why they got their statuses:

```text
1 {"alg":"HS256","typ":"JWT"}
2 {"alg":"HS256","crit":["exp"],"exp":1}
3 {"alg":"HS256","crit":["x-missing"]}
4 {"alg":"HS256","crit":[]}
5 {"alg":"none"}
6 {"alg":"HS25"}
```

Token 2 is the only one with a valid `crit`: it lists `exp` and the header contains an `exp` key. Token 3 lists `x-missing`, which the header does not contain; token 4 lists nothing, which RFC 7515 forbids; token 5 is unsigned.

## Command-line options

| Option | Effect |
|---|---|
| `--from-stdin` | take input on standard input |
| `--json` | emit a JSON array of findings |
| `--no-output` | only the exit status matters |
| `--apply` | write fixes to a new file |

An unknown `--` option exits with 2. `--apply` is also used in the code example above.

### JSON output

```sh
python3 src/main.py --json clean.jwt
```

```text
[{"token": 1, "status": "OK", "text": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.e30.c2ln"}]
```

The array has one object per token with `token`, `status` and `text`, and replaces the per-line report.

### Applying fixes

```sh
python3 src/main.py --apply --no-output tokens.jwt
sed -n 7p tokens.jwt.fixed | cut -c1-40; sed -n 7p tokens.jwt | cut -c1-40
```

```text
eyJhbGciOiJIUzI1In0.e30.c2ln
eyJhbGciOiJIUzI1In0=.e30.c2ln
```

The first line is the repaired token, the second the original. The `.fixed` file contains every token, with padding removed from `FIXABLE` ones and everything else unchanged; comments are dropped. The original file is never modified.

## Reading from standard input

```sh
cat pipe.jwt | python3 src/main.py --from-stdin
```

```text
[WARN] hipot token=1 eyJhbGciOiJub25lIn0.e30.c2ln
```

`--apply` has no effect for standard input.

## Using it from code

`check(token)` returns the status and the token after fixing; `run(argv)` returns the exit status without exiting.

```python
from main import check

status, fixed = check("only.two")
print(status)
```

```text
WARN
```

## In CI

```sh
python3 src/main.py --no-output fixtures/tokens.jwt || { echo "token fixtures failed" >&2; exit 1; }
```

A file of good tokens:

```text
[OK] hipot token=1 eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.e30.c2ln
```

## Edge cases

- Header names in `crit` are compared exactly, so `Exp` does not satisfy a header key `exp`.
- A duplicate name in `crit` (`["exp","exp"]`) is a `WARN`.
- `alg` is compared without regard to case, so `None` and `NONE` are caught too.
- A header that decodes to JSON but is not an object, such as a list or a string, is a `WARN`.
- An empty file, or one with only comments, prints nothing and returns 0.
- A padded segment is accepted by the decoder, but marked `FIXABLE` so that strict consumers do not fail later.
- Only the header is decoded, so the payload and signature parts may hold anything.

## Not supported

Pathological inputs may be slow; correctness wins. hipot does not verify signatures, check expiry or any claim, decode JWE tokens, or recognise extension parameters: it cannot tell whether a verifier understands a name listed in `crit`, only that the list is well formed.

## Troubleshooting

An unreadable input is reported on standard error with return code 2:

```text
hipot: cannot read input: [Errno 2] No such file or directory: 'nothing.jwt'
```

If a good token is reported as `WARN`, check for a stray space or line break inside it; each token must be on a single line. A token with `Bearer ` in front is also rejected.

## Common questions

**Why not a full framework?**
This is meant to be dropped into a script without adding a dependency tree.

**Does it modify my tokens?**
Never. Fixes, if requested, go to a new file.

**Why is `alg: none` a warning here and not only in a verifier?**
A fixture or log line containing an unsigned token is worth knowing about, whatever consumes it later.

## Return codes

| Code | Meaning |
|---|---|
| 0 | nothing was found |
| 1 | at least one token is `WARN` or `FIXABLE` |
| 2 | the input could not be read, or an option is unknown |

## How it is tested

The file has doctests that build tokens on the fly:

```sh
python3 -m doctest src/main.py
```

No output means they passed.

## Reporting issues

Open an issue with the smallest token that shows the problem.

## Principles

Unclear input is flagged rather than interpreted. Fails closed; options open it up. Everything is a command-line option.

## Releases

- 0.1.0 published as a GitHub release.
