# Chapter 8.4 — Values and templates

> **Section:** 8 — Helm · **Lesson time:** ~45 min · **Video length:** ~20 min
> **Prerequisites:** Chapter 8.3 (you have the `webapp` chart folder)
> **Tested:** ⚠️ Not tested on the lab cluster: Helm was not installed in the test session. The template syntax and commands are written from the official Helm docs (Chart Template Guide, Helm 4.3, checked 2026-12-07). The "expected result" blocks were worked out by hand from the template rules, not captured from a Helm run; the rendered ConfigMaps were applied with kubectl to check they are valid Kubernetes YAML.

## What you'll build / learn

- Read and write Helm's template language: `{{ .Values }}`, `.Release`, `.Chart`, pipelines with `default` and `quote`, `if`/`else`, `range`, and your own helper with `define`/`include`.
- Add a ConfigMap template to the `webapp` chart that changes with the environment.
- Use one chart for two environments: defaults for dev, `-f values-prod.yaml` for prod, and `--set` for one-off changes — and know which one wins.
- Debug a chart with `helm template` and `helm install --dry-run --debug`.

## Key terms

| Term | Meaning |
|---|---|
| **Go template** | The template language Helm uses (from the Go programming language). Everything between `{{` and `}}` is template code; everything else is copied as is. |
| **Action** | One `{{ ... }}` block. |
| **Built-in object** | Data Helm gives every template: `.Values`, `.Release`, `.Chart`, and a few more. |
| **The dot (`.`)** | "The current data". At the top of a template it holds all built-in objects, so `.Values` means "the Values of the current data". |
| **Function** | A small tool that transforms a value, e.g. `quote` puts quotes around it, `default` gives a fallback. |
| **Pipeline (`\|`)** | Sends the result of one thing into a function, like PowerShell or Linux pipes: `{{ .Values.env \| upper \| quote }}`. |
| **Named template (helper)** | A reusable snippet defined with `define` (usually in `_helpers.tpl`) and used with `include`. |
| **Whitespace control (`{{-` / `-}}`)** | A dash next to the braces removes the spaces and newlines on that side. Used to keep YAML tidy. |
| **Dry run** | Run an install without changing anything in the cluster, to see what *would* happen. |

## Concepts

### The built-in objects you will use most

| Object | Example | Value for `helm install demo ./webapp` |
|---|---|---|
| `.Values.<key>` | `.Values.replicaCount` | from values.yaml / `-f` / `--set` |
| `.Release.Name` | | `demo` |
| `.Release.Namespace` | | `default` |
| `.Release.Revision` | | `1` on install, `2` after first upgrade… |
| `.Chart.Name` | | `webapp` (from Chart.yaml) |
| `.Chart.Version` | | `0.2.0` |
| `.Chart.AppVersion` | | `1.27-alpine` |

Names are case-sensitive: `.Values.replicaCount` works, `.values.replicacount` does not. Built-in objects start with a capital letter; your own values keys usually start with a lowercase letter.

### Where values come from, and who wins

```
lowest priority                                                    highest
  values.yaml in the chart  →  -f file1.yaml  →  -f file2.yaml  →  --set key=value
```

- Later sources override earlier ones, **key by key**. Maps (YAML objects) are merged, so a values file only needs the keys it changes.
- With several `-f` files, the right-most file wins. With several `--set`, the right-most wins.
- `--set` always beats `-f` files.

The recommended pattern:

| Use | For |
|---|---|
| `values.yaml` in the chart | Safe defaults (usually "dev") |
| `-f values-prod.yaml` | Per-environment settings you keep in Git |
| `--set key=value` | One-off or secret values in a pipeline (e.g. an image tag built by Jenkins) |

### The template tools in one table

| Syntax | What it does | Example |
|---|---|---|
| `{{ .Values.x }}` | Insert a value | `replicas: {{ .Values.replicaCount }}` |
| `\| default "y"` | Use `"y"` if the value is empty or missing | `{{ .Values.environment \| default "dev" }}` |
| `\| quote` | Wrap in double quotes (keeps `"true"`, `"10"` as text) | `{{ .Values.color \| quote }}` |
| `{{ if }} … {{ else }} … {{ end }}` | Choose a block | debug on/off |
| `{{ range $k, $v := .Values.map }} … {{ end }}` | Repeat a block for each item | one line per setting |
| `{{ define "name" }} … {{ end }}` | Create a helper | in `_helpers.tpl` |
| `{{ include "name" . }}` | Use a helper (pass the dot so it sees your data) | `{{ include "webapp.fullname" . }}` |
| `\| nindent 4` | Newline + indent every line by 4 spaces | for label blocks |
| `{{-` and `-}}` | Trim whitespace before/after | keep YAML clean |

`if` treats these as **false**: `false`, `0`, `""` (empty string), an empty list or map, and a missing value. Everything else is true.

## Hands-on

Continue in `C:\k8s\helm-chart` with the `webapp` chart from Chapter 8.3 (`appVersion: "1.27-alpine"`, `version: 0.2.0`). If you changed `replicaCount` to 3 there, set it back to `1`.

### Step 1 — Add new values

At the end of `webapp/values.yaml`, add:

```yaml
# --- added in Chapter 8.4 ---
environment: dev
debug: false
settings:
  color: blue
  maxItems: 10
```

### Step 2 — Add a helper to `_helpers.tpl`

Open `webapp/templates/_helpers.tpl` and add at the end:

```
{{/*
A greeting line that says which release and environment this is.
*/}}
{{- define "webapp.greeting" -}}
Hello from {{ .Release.Name }} in {{ .Values.environment | default "dev" }}
{{- end }}
```

- `{{/* ... */}}` is a comment; it produces nothing.
- `define "webapp.greeting"` creates the helper. Prefix helper names with the chart name, because helpers are shared with sub-charts and names must be unique.
- `{{-` and `-}}` trim newlines so the helper returns one clean line.

### Step 3 — Write a ConfigMap template

Create `webapp/templates/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ include "webapp.fullname" . }}-config
  labels:
    {{- include "webapp.labels" . | nindent 4 }}
data:
  greeting: {{ include "webapp.greeting" . | quote }}
  environment: {{ .Values.environment | default "dev" | quote }}
  release: {{ .Release.Name | quote }}
  revision: {{ .Release.Revision | quote }}
  chart: "{{ .Chart.Name }}-{{ .Chart.Version }}"
  {{- if .Values.debug }}
  logLevel: "debug"
  {{- else }}
  logLevel: "info"
  {{- end }}
  {{- range $key, $value := .Values.settings }}
  {{ $key }}: {{ $value | quote }}
  {{- end }}
```

Line by line:

- `include "webapp.fullname" .` → `demo-webapp`, so the name is `demo-webapp-config`.
- `include "webapp.labels" . | nindent 4` → the standard labels, each on a new line indented by 4 spaces (under `labels:`). The `{{-` removes the empty line before them.
- `quote` is used on every value under `data:`, because ConfigMap values **must be strings**. Without it, `10` would be a number and `true` a boolean, and Kubernetes would reject the ConfigMap.
- `default "dev"` protects you if someone deletes `environment` from the values.
- `if .Values.debug` chooses the log level.
- `range $key, $value := .Values.settings` writes one line per entry of the `settings` map. Helm loops over map keys in alphabetical order.

### Step 4 — Render only this template

```powershell
helm template demo ./webapp -s templates/configmap.yaml
```

Expected result (worked out from the template rules):

```yaml
---
# Source: webapp/templates/configmap.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-webapp-config
  labels:
    helm.sh/chart: webapp-0.2.0
    app.kubernetes.io/name: webapp
    app.kubernetes.io/instance: demo
    app.kubernetes.io/version: "1.27-alpine"
    app.kubernetes.io/managed-by: Helm
data:
  greeting: "Hello from demo in dev"
  environment: "dev"
  release: "demo"
  revision: "1"
  chart: "webapp-0.2.0"
  logLevel: "info"
  color: "blue"
  maxItems: "10"
```

Compare each line with the template until you can predict the output yourself. That is the skill this chapter teaches.

### Step 5 — Override with `--set`

```powershell
helm template demo ./webapp -s templates/configmap.yaml --set debug=true --set settings.color=red
```

What changes:

```yaml
  logLevel: "debug"
  color: "red"
  maxItems: "10"
```

`settings.color=red` uses a dot to reach a nested key. `maxItems` stays `10`: only the key you set changes.

### Step 6 — A values file for production

Create `webapp/values-prod.yaml` (next to `values.yaml`):

```yaml
# values-prod.yaml — only what differs from the defaults
environment: prod
replicaCount: 3
settings:
  color: green
  maxItems: 50
```

Render with it:

```powershell
helm template demo ./webapp -f webapp/values-prod.yaml -s templates/configmap.yaml
```

Expected `data:` section:

```yaml
data:
  greeting: "Hello from demo in prod"
  environment: "prod"
  release: "demo"
  revision: "1"
  chart: "webapp-0.2.0"
  logLevel: "info"
  color: "green"
  maxItems: "50"
```

And both together — who wins?

```powershell
helm template demo ./webapp -f webapp/values-prod.yaml --set settings.color=red -s templates/configmap.yaml
```

`color: "red"` (from `--set`) and `maxItems: "50"` (from the file). `--set` beats `-f`, which beats `values.yaml`.

Check the Deployment too: `replicas: 3` comes from `values-prod.yaml`:

```powershell
helm template demo ./webapp -f webapp/values-prod.yaml -s templates/deployment.yaml | Select-String "replicas:"
```

### Step 7 — Dry run against the cluster

`helm template` works offline. `helm install --dry-run --debug` goes one step further: it talks to the cluster (checks the release name, the Kubernetes version) but creates nothing.

```powershell
helm install demo ./webapp -f webapp/values-prod.yaml --dry-run --debug
```

Helm prints the release information, the values it used (the values you supplied and the full computed values), and every rendered manifest. Nothing is installed — confirm with `helm list`, which still shows no `demo` release. The Helm docs warn that a dry run prints *all* manifests, including Secrets, so be careful where you paste this output.

When something is wrong, add `--debug` to any Helm command to see more detail.

### Step 8 — Install for real and check the ConfigMap

```powershell
helm install demo ./webapp -f webapp/values-prod.yaml
kubectl get pods -l app.kubernetes.io/instance=demo
kubectl get configmap demo-webapp-config -o yaml
```

You get 3 pods and the ConfigMap with the prod values. Now upgrade with debug on and look at the revision:

```powershell
helm upgrade demo ./webapp -f webapp/values-prod.yaml --set debug=true
kubectl get configmap demo-webapp-config -o jsonpath="{.data}"
```

Expected: `logLevel` is `debug` and `revision` is `2`, because `.Release.Revision` changes on every upgrade.

### Step 9 — Make a mistake on purpose

In `configmap.yaml`, remove `| quote` from the line inside `range` — change

```yaml
  {{ $key }}: {{ $value | quote }}
```

to

```yaml
  {{ $key }}: {{ $value }}
```

Run `helm upgrade demo ./webapp -f webapp/values-prod.yaml`. The upgrade fails, because `maxItems: 50` is a number and ConfigMap data must be strings. Helm shows the API server's error, something like `cannot unmarshal number into Go struct field ConfigMap.data of type string`. Put `| quote` back. Lesson: `helm template` cannot catch everything — only the API server knows the Kubernetes rules. That is why `--dry-run=server` exists: it sends the YAML to the API server for validation without saving it.

## How it works

1. Helm loads `values.yaml`, then merges each `-f` file in order, then each `--set`. The result is `.Values`.
2. It builds `.Release` (name, namespace, revision) and `.Chart` (from Chart.yaml).
3. It loads all files in `templates/`. Files starting with `_` (like `_helpers.tpl`) are only read for their `define` blocks.
4. It runs the Go template engine on each file, with the dot set to all built-in objects. `include` runs a named template and returns its text, so you can pipe it into `quote` or `nindent`.
5. The result must be valid YAML. Helm parses it, sorts the objects (for example, ConfigMaps before Deployments) and sends them to the API server — or, with `helm template`, prints them.

## Common errors and fixes

| Symptom | Cause | Fix |
|---|---|---|
| `nil pointer evaluating interface {}.color` | The parent key is missing (e.g. `settings` deleted from values). | Add the key back, or guard with `{{ if .Values.settings }}` / use `default`. |
| `error converting YAML to JSON: yaml: line N: did not find expected key` | Wrong indentation after rendering (often `indent`/`nindent` with the wrong number). | Run `helm template` and look at line N of the rendered file; fix the number. |
| `cannot unmarshal number into Go struct field ... of type string` | A ConfigMap/env value is a number or boolean. | Add `\| quote`. |
| Empty lines or values glued together in the output | Too few or too many `-` in `{{-`/`-}}`. | Add/remove dashes; check with `helm template`. |
| `error calling include: template: no template "webapp.greting"` | Typo in a helper name. | Match the name in `define` exactly. |
| Value from `values-prod.yaml` ignored | `--set` for the same key overrides it, or the file path is wrong. | Check the order; `helm get values demo` shows what the release used. |
| `--set` with commas or braces breaks in PowerShell | PowerShell treats `{}` and `,` specially. | Wrap the whole option in quotes: `--set "tags={a,b}"`. |

## Cleanup

```powershell
helm uninstall demo
helm list
kubectl get all,configmap -l app.kubernetes.io/instance=demo
```

Expected: `release "demo" uninstalled`, an empty `helm list`, and `No resources found in default namespace.` Keep the `webapp` folder if you like; the capstone (Section 11) builds a new chart in the same way.

## Recap

- Everything inside `{{ }}` is Go template code; the rest is copied as is.
- `.Values`, `.Release` and `.Chart` give you the values, the release name/namespace/revision, and the chart's name/versions.
- Pipelines pass values through functions: `default` for fallbacks, `quote` for strings, `nindent` for indentation.
- `if`/`else` chooses blocks; `range` repeats them; `define` + `include` make reusable helpers in `_helpers.tpl`.
- Priority: `values.yaml` < `-f` files (right-most wins) < `--set`.
- Keep one chart and one values file per environment (`values-prod.yaml`) in Git.
- Debug with `helm template` (offline), `helm install --dry-run --debug` (with the cluster), and `--dry-run=server` (API validation).

## Practice

1. Add a value `team: payments` and make the ConfigMap include `team: "PAYMENTS"` (upper case). Which function do you need?
2. Make the whole ConfigMap optional: only create it when `configMap.enabled` is true.
3. You run `helm install demo ./webapp -f values-prod.yaml -f values-eu.yaml --set replicaCount=5`. Both files set `replicaCount` (3 and 4). How many replicas?

<details><summary>Answers</summary>

1. `team: {{ .Values.team | upper | quote }}` — the `upper` function.
2. Wrap the file: first line `{{- if .Values.configMap.enabled }}`, last line `{{- end }}`, and add `configMap: { enabled: true }` to values.yaml.
3. 5. `--set` beats every `-f` file (without `--set` it would be 4, from the right-most file).

</details>

---

⬅️ Previous: [Chapter 8.3 — Create your own chart](03-create-your-own-chart.md) · ➡️ Next: [Chapter 9.1 — Debugging pods](../09-troubleshooting/01-debugging-pods.md)

---

## 🎬 Recording script

**Target length:** ~20 min · **Format:** screen recording (terminal + VS Code), optional face-cam in intro/outro

### Before you record
- [ ] The `webapp` chart from Chapter 8.3 exists, `replicaCount: 1`, `appVersion: "1.27-alpine"`, `version: 0.2.0`, and does **not** yet contain the Chapter 8.4 changes (keep a copy of the 8.3 state to reset).
- [ ] No `demo` release (`helm list`).
- [ ] VS Code with `values.yaml`, `_helpers.tpl` open; PowerShell in `C:\k8s\helm-chart`.
- [ ] Terminal font size ≥ 18; `kubectl config current-context` shows `docker-desktop`.

### Scene 1 — Hook (0:00–0:45)
**On screen:** Face-cam, then the service.yaml template with all its curly braces.
**Say:** "Double curly braces everywhere. The first time you open a Helm template it looks like noise. In the next twenty minutes I'll show you that it's only a handful of ideas, and by the end you'll read and write templates yourself."

### Scene 2 — Built-in objects and the dot (0:45–3:30)
**On screen:** The built-in objects table.
**Say:** "Everything inside double curly braces is template code, from the Go language. Everything outside is copied as it is. The dot means 'the current data'. At the top of a template, the dot holds everything Helm gives you. Dot Values are your values. Dot Release is the release: its name, namespace and revision number. Dot Chart is Chart.yaml: name, version, app version. Mind the capitals — these names are case-sensitive."

### Scene 3 — New values and a helper (3:30–6:30)
**Do:** Add `environment`, `debug`, `settings` to values.yaml. Add the `webapp.greeting` helper to `_helpers.tpl`.
**Say:** "I add three values: an environment name, a debug switch, and a small map of settings. Then a helper. define creates a named snippet. I prefix it with the chart name so it's unique. The dashes inside the braces trim the newlines, so the helper returns one clean line."

### Scene 4 — The ConfigMap template (6:30–10:00)
**Do:** Create `templates/configmap.yaml`, typing it line by line.
**Say:** "The name uses the fullname helper plus dash config. The labels come from the labels helper, and nindent 4 puts each label on a new line, indented four spaces. Under data, every value goes through quote, because ConfigMap values must be strings. default dev is a safety net. if debug, log level debug, else info. And range loops over the settings map and writes one line per key."
**Do:** `helm template demo ./webapp -s templates/configmap.yaml`
**Say:** "Let's read it together. Greeting: Hello from demo in dev. Revision one. Info, because debug is false. Blue and ten from the settings map, in alphabetical order, and both quoted."

### Scene 5 — --set and values-prod.yaml (10:00–14:00)
**Do:** `helm template demo ./webapp -s templates/configmap.yaml --set debug=true --set settings.color=red`
**Say:** "Dash dash set changes single keys. A dot reaches inside the map. Only the keys I set change; maxItems is still ten."
**Do:** Create `values-prod.yaml`, then render with `-f webapp/values-prod.yaml`, then with both `-f` and `--set settings.color=red`.
**Say:** "A production file only lists what's different. Environment prod, three replicas, green, fifty. And when I use both, set wins. The rule: values.yaml is the floor, dash f files go on top, right-most file wins, and dash dash set goes on top of everything."

### Scene 6 — Dry run (14:00–15:30)
**Do:** `helm install demo ./webapp -f webapp/values-prod.yaml --dry-run --debug`, scroll, then `helm list`.
**Say:** "Dry run plus debug talks to the cluster but changes nothing. I see the values Helm computed and every manifest. helm list — still empty. Careful: this prints Secrets too, so don't paste it in a public chat."

### Scene 7 — Install, upgrade, revision (15:30–17:30)
**Do:** `helm install demo ./webapp -f webapp/values-prod.yaml`, `kubectl get configmap demo-webapp-config -o yaml`, then `helm upgrade demo ./webapp -f webapp/values-prod.yaml --set debug=true`, `kubectl get configmap demo-webapp-config -o jsonpath="{.data}"`.
**Say:** "Three pods, prod values. After the upgrade, log level is debug and the revision is two. Release dot Revision really does change every time."

### Scene 8 — Break it (17:30–19:00)
**Do:** Remove `| quote` from the range line, `helm upgrade ...`, show the error, restore it.
**Say:** "Without quote, fifty is a number, and Kubernetes refuses it. helm template didn't catch this, because only the API server knows Kubernetes' rules. If you want that check without installing, use dry-run equals server."

### Final scene — Recap & next chapter (19:00–20:00)
**Do:** `helm uninstall demo`
**Say:** "Values, Release and Chart; pipelines with default and quote; if, range, define and include; and the order: values.yaml, then dash f, then dash dash set. That's Helm templating. That also ends the Helm section. Next we start Troubleshooting with Chapter 9.1, Debugging pods: we'll break pods in six different ways and fix every one."

### Editing notes
- Split screen: template on the left, rendered output on the right, for Scenes 4 and 5. Highlight matching lines in the same colour.
- Full-screen graphic of the priority arrow `values.yaml → -f → --set` for ~5 seconds.
- Zoom on `revision: "2"` and `logLevel: "debug"` in Scene 7.
- Blur or skip any Secret content in the dry-run output.
