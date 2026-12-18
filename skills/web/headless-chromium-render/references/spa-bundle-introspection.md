# SPA Bundle Introspection: roles, permissions, routes

Use when the question is about an app's *internal* feature surface ("list the features for
role X", "what can a navigator do", "what's admin-only"). Login-gated dashboards never render
for an anonymous visitor, but their role model is compiled into the public JS bundle.

## 1. Find and fetch the chunks

```python
import re, gzip, urllib.request

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0",
                                              "Accept-Encoding": "gzip"})
    r = urllib.request.urlopen(req, timeout=60)
    d = r.read()
    if r.headers.get("Content-Encoding") == "gzip":
        d = gzip.decompress(d)
    return d.decode("utf-8", "replace")

html = get("https://app.example.com/")
srcs = re.findall(r'src="([^"]+\.js)"', html)   # CRA / webpack entry points
```

Fetch every local chunk, not just `main.*.js` — vendor and route-split chunks carry route
tables. Skip CDN libraries (plotly, moment, etc.); they are noise.

## 2. Role permission arrays

Minified code usually keeps the property names because they are object keys, so roles are
findable verbatim:

```python
def arr(js, name):
    m = re.search(name + r'\s*:\s*\[', js)
    s = m.start(); e = js.find(']', s)
    return re.findall(r'"([^"]+)"', js[s:e])

nav  = arr(js, 'NAVIGATOR')
adm  = arr(js, 'ADMIN')
sup  = arr(js, 'SUPER_ADMIN')
print(sorted(set(nav) - set(adm)))   # navigator-only
print(sorted(set(adm) - set(nav)))   # admin-only = the role boundary
```

The array values are permission names (`viewPatient`, `createTreatment`, `viewWorkboard`,
`viewEdiInsights`, ...). The **difference sets** answer "what can this role not do" — more
useful to a product owner than the positive list alone.

Role enum definitions appear as assignments, e.g.
`{A.SuperAdmin="SUPER_ADMIN",A.Admin="ADMIN",A.Navigator="NAVIGATOR",A.User="USER"}` —
grep the `="` pattern if the array name is not obvious.

## 3. Route table: path → permission → label

```python
for m in re.finditer(r'path:\s*"([^"]{2,80})"[^}]{0,400}?keyPermission:\s*"([^"]{2,60})"', js):
    seg = m.group(0)
    lab = re.search(r'label:\s*"([^"]{2,80})"', seg)
    print(m.group(1), m.group(2), lab.group(1) if lab else '')
```

Also dump every path literal to catch routes with no `keyPermission` (public or
permission-by-parent): `sorted(set(re.findall(r'path:\s*"([^"]{2,80})"', js)))`.

## 4. Menu items (human labels for permissions)

```python
for m in re.finditer(r'title:\s*"([^"]{2,60})",url:\s*"([^"]{2,60})".{0,40}?role:\s*"([^"]{2,40})"', js):
    print(f"{m.group(1):40s} {m.group(2):40s} {m.group(3)}")
```

These give the product's own vocabulary for each area ("Patient Dashboard", "Workboard",
"My Treatment Modules", "Order Lookups") — use the product's words, not invented ones.

## 5. Workflow verbs in mutation names

GraphQL mutation names are the write actions and are highly descriptive:

```python
print(sorted(set(re.findall(r'mutation\s+([A-Za-z]+)\(', js))))
```

Yields capabilities such as `createSurveyResultByNavigator`, `addTaskPD`, `updateTaskPD`,
`ShareMultiTreatmentToPatient`, `addNotePD`, `BillingRecordPD`, `inactivatePatient` — the
concrete actions behind a coarse permission like `viewPatient`.

## Pitfalls

- **Marketing copy is not the feature list.** The public site describes intent ("simplifies
  management for navigators"); the permission array describes the shipped surface. State which
  one you are quoting.
- **A role array may be a partial override, not a complete grant.** If a role lacks a
  permission a lower role has, check whether the app composes roles (inheritance) before
  reporting it as a gap.
- **Do not infer a feature from a route alone.** A route with no permission entry and no menu
  entry may be dead code or an internal page. Ground each claim in the permission array or the
  menu table.
- **Bundle hashes change on deploy.** Resolve script URLs from the HTML each time; never
  hard-code `main.<hash>.chunk.js`.
- Keep the extraction script on disk (`write_file`) and `ast.parse` it before running — see the
  heredoc guard in the parent skill.
