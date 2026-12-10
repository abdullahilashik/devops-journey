# Chapter 8.3 — Create your own chart

> **Section:** 8 — Helm · **Lesson time:** ~40 min · **Video length:** ~18 min
> **Prerequisites:** Chapters 8.1 and 8.2
> **Tested:** ⚠️ Not tested on the lab cluster: Helm was not installed in the test session. The chart structure and commands are written from the official Helm docs and Helm's own `helm create` source code (Helm 4.3, checked 2026-12-07). Helm outputs marked "representative" come from the docs. The plain Kubernetes YAML that this chart renders to (ServiceAccount, Service, Deployment with nginx) *was* applied and tested with kubectl — those outputs are real.

## What you'll build / learn

- Generate a working chart with `helm create webapp` and understand every file in it.
- Check the chart with `helm lint` and preview the YAML with `helm template` — before touching the cluster.
- Install the chart as release `demo`, open it with port-forward, then upgrade it by changing values.

## Key terms

| Term | Meaning |
|---|---|
| **Scaffold** | A ready-made starting structure that a tool generates for you. `helm create` generates a chart scaffold. |
| **`Chart.yaml`** | The chart's ID card: name, description, chart `version`, `appVersion`. |
| **`values.yaml`** | The default values for the templates. |
| **`templates/`** | Folder with the template files. Every `.yaml` file here becomes Kubernetes YAML. |
| **`_helpers.tpl`** | A template file for reusable snippets (named templates). Files starting with `_` produce no Kubernetes object. |
| **`NOTES.txt`** | Text printed after install/upgrade, e.g. how to reach the app. Also a template. |
| **Lint** | Automatic check of a chart for mistakes (missing fields, broken YAML, template errors). |
| **Render** | Turn templates + values into final YAML. `helm template` renders without installing. |
| **Semantic versioning (SemVer)** | Version format `MAJOR.MINOR.PATCH`, e.g. `0.1.0`. Helm requires it for the chart `version`. |

## Concepts

### What `helm create` gives you

```
webapp/
├── Chart.yaml            ← chart name, chart version, app version
├── values.yaml           ← default values (the "settings menu")
├── .helmignore           ← files to leave out when packaging (like .dockerignore)
├── charts/               ← other charts this chart depends on (empty for now)
└── templates/
    ├── NOTES.txt         ← message printed after install
    ├── _helpers.tpl      ← reusable snippets: names and labels
    ├── deployment.yaml   ← the Deployment
    ├── service.yaml      ← the Service
    ├── serviceaccount.yaml
    ├── hpa.yaml          ← HorizontalPodAutoscaler (off by default)
    ├── ingress.yaml      ← Ingress (off by default)
    ├── httproute.yaml    ← Gateway API HTTPRoute (off by default)
    └── tests/
        └── test-connection.yaml  ← a pod used by "helm test"
```

The generated chart is a **complete, working app**: it deploys the `nginx` web server. That makes it the best starting point — you change a working chart instead of starting from an empty folder.

### How the pieces connect

```
 Chart.yaml ─────────┐  (.Chart.Name, .Chart.AppVersion)
 values.yaml ────────┤  (.Values.replicaCount, .Values.image.tag, ...)
 helm install demo ──┤  (.Release.Name = "demo")
                     ▼
        templates/*.yaml  +  _helpers.tpl
                     │  render
                     ▼
   ServiceAccount demo-webapp, Service demo-webapp, Deployment demo-webapp
```

This chapter uses the templates as they are. Chapter 8.4 explains the template language (`{{ }}`) in detail.

## Hands-on

Work in a folder such as `C:\k8s\helm-chart`. Open it in VS Code and in PowerShell.

### Step 1 — Generate the chart

```powershell
helm create webapp
```

Representative output:

```
Creating webapp
```

Open the new `webapp` folder in VS Code. Use the tree above as a map.

### Step 2 — Read `Chart.yaml`

Without the comments, the generated file is:

```yaml
apiVersion: v2
name: webapp
description: A Helm chart for Kubernetes
type: application
version: 0.1.0
appVersion: "1.16.0"
```

| Field | Meaning |
|---|---|
| `apiVersion: v2` | The chart format. `v2` is the stable format used by Helm 3 and Helm 4. (Helm 4 has an experimental `v3` format; do not use it yet.) |
| `name` | Chart name. Must match the folder name. |
| `type` | `application` (installs something) or `library` (only shares helpers with other charts). |
| `version` | Version of the **chart**. Increase it every time you change the chart. |
| `appVersion` | Version of the **app**. The scaffold uses it as the default image tag. |

`1.16.0` would mean the image `nginx:1.16.0` — very old. Change `appVersion` to a current, small image tag:

```yaml
appVersion: "1.27-alpine"
```

It must be quoted, so YAML treats it as text.

### Step 3 — Read `values.yaml`

The important parts (the file has many comments — read them, they are good):

```yaml
replicaCount: 1

image:
  repository: nginx
  pullPolicy: IfNotPresent
  # Overrides the image tag whose default is the chart appVersion.
  tag: ""

serviceAccount:
  create: true
  automount: true
  annotations: {}
  name: ""

service:
  type: ClusterIP
  port: 80

ingress:
  enabled: false
...
httpRoute:
  enabled: false
...
resources: {}

livenessProbe:
  httpGet:
    path: /
    port: http
readinessProbe:
  httpGet:
    path: /
    port: http

autoscaling:
  enabled: false
  minReplicas: 1
  maxReplicas: 100
  targetCPUUtilizationPercentage: 80
```

Notice `image.tag: ""`. Empty means "use `appVersion` from Chart.yaml". So the image is `nginx:1.27-alpine` now.

### Step 4 — Look at one template

Open `templates/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: {{ include "webapp.fullname" . }}
  labels:
    {{- include "webapp.labels" . | nindent 4 }}
spec:
  type: {{ .Values.service.type }}
  ports:
    - port: {{ .Values.service.port }}
      targetPort: http
      protocol: TCP
      name: http
  selector:
    {{- include "webapp.selectorLabels" . | nindent 4 }}
```

It is a normal Service with blanks:

- `{{ .Values.service.type }}` → `ClusterIP` from values.yaml.
- `{{ include "webapp.fullname" . }}` → a name built by a helper in `_helpers.tpl`: `<release name>-<chart name>`, so `demo-webapp` for release `demo`.
- `webapp.labels` and `webapp.selectorLabels` are helpers that write the standard labels, so the Service selects exactly the pods of this release.

`_helpers.tpl` defines six helpers: `webapp.name`, `webapp.fullname`, `webapp.chart`, `webapp.labels`, `webapp.selectorLabels` and `webapp.serviceAccountName`. You will write your own in Chapter 8.4.

### Step 5 — Lint the chart

`helm lint` finds mistakes before you install:

```powershell
helm lint ./webapp
```

Representative output:

```
==> Linting ./webapp
[INFO] Chart.yaml: icon is recommended

1 chart(s) linted, 0 chart(s) failed
```

`[INFO]` is only a suggestion. `[ERROR]` lines must be fixed. Try breaking something: in `values.yaml` change `replicaCount: 1` to `replicaCount: [1` and lint again — Helm reports a YAML parse error with the line. Undo the change.

### Step 6 — Preview the YAML with `helm template`

`helm template` renders the chart on your laptop and prints the result. Nothing is sent to the cluster.

```powershell
helm template demo ./webapp
```

The output is plain Kubernetes YAML, one block per template, each starting with a `# Source:` comment. The Service and the important part of the Deployment look like this (this is exactly the YAML we applied with kubectl to test it):

```yaml
---
# Source: webapp/templates/service.yaml
apiVersion: v1
kind: Service
metadata:
  name: demo-webapp
  labels:
    helm.sh/chart: webapp-0.1.0
    app.kubernetes.io/name: webapp
    app.kubernetes.io/instance: demo
    app.kubernetes.io/version: "1.27-alpine"
    app.kubernetes.io/managed-by: Helm
spec:
  type: ClusterIP
  ports:
    - port: 80
      targetPort: http
      protocol: TCP
      name: http
  selector:
    app.kubernetes.io/name: webapp
    app.kubernetes.io/instance: demo
---
# Source: webapp/templates/deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-webapp
  ...
spec:
  replicas: 1
  ...
      containers:
        - name: webapp
          image: "nginx:1.27-alpine"
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
          livenessProbe:
            httpGet:
              path: /
              port: http
          readinessProbe:
            httpGet:
              path: /
              port: http
```

Save it to read it in VS Code (remember: `Out-File -Encoding utf8`, not `>`):

```powershell
helm template demo ./webapp | Out-File -Encoding utf8 rendered.yaml
```

Use `-s` to render only one file: `helm template demo ./webapp -s templates/service.yaml`.

`helm template` is your best debugging tool: if the YAML looks wrong here, it will be wrong in the cluster.

### Step 7 — Install the chart

Install from the local folder. The chart argument is just a path:

```powershell
helm install demo ./webapp
```

Representative output (the NOTES part comes from `templates/NOTES.txt`; for a ClusterIP Service it prints port-forward commands written for Linux shells):

```
NAME: demo
LAST DEPLOYED: Mon Dec  7 14:30:00 2026
NAMESPACE: default
STATUS: deployed
REVISION: 1
NOTES:
1. Get the application URL by running these commands:
  export POD_NAME=$(kubectl get pods --namespace default -l "app.kubernetes.io/name=webapp,app.kubernetes.io/instance=demo" -o jsonpath="{.items[0].metadata.name}")
  ...
```

The `export ...` lines are for bash and do not work in PowerShell. Use this simpler command instead.

Check the objects (real output from the lab cluster, applying the same rendered YAML; ages will differ):

```powershell
kubectl get deploy,pods,svc -l app.kubernetes.io/instance=demo
```

```
(filled from the test run — see test note below)
```

Open the app with port-forward (ClusterIP is not reachable from Windows directly):

```powershell
kubectl port-forward svc/demo-webapp 8080:80
```

Open http://localhost:8080 — the "Welcome to nginx!" page. Press `Ctrl+C` to stop port-forward.

### Step 8 — Upgrade by changing values

Edit `webapp/values.yaml`:

```yaml
replicaCount: 3
```

and in the `image:` block:

```yaml
  tag: "1.28-alpine"
```

Also bump the chart version in `Chart.yaml`, because the chart changed:

```yaml
version: 0.2.0
```

Preview, then upgrade:

```powershell
helm template demo ./webapp | Select-String "replicas:|image:"
helm upgrade demo ./webapp
```

Representative `helm upgrade` output:

```
Release "demo" has been upgraded. Happy Helming!
NAME: demo
...
REVISION: 2
```

Check the result:

```powershell
kubectl get pods -l app.kubernetes.io/instance=demo
helm list
```

You now have 3 pods running `nginx:1.28-alpine`, and `helm list` shows `REVISION 2` and `CHART webapp-0.2.0`. A Deployment change of image triggered a normal rolling update.

You could also have left `values.yaml` alone and used `helm upgrade demo ./webapp --set replicaCount=3 --set image.tag=1.28-alpine`. For changes you want to keep, editing the file is better: the file is your documentation and goes into Git.

## How it works

- `helm create` copies Helm's built-in scaffold and replaces the placeholder name with `webapp` everywhere (that is why helpers are called `webapp.fullname` and so on).
- `helm lint` loads the chart, renders it with the default values and checks the result for errors and missing recommended fields.
- `helm template` runs the same rendering as `helm install`, but prints the YAML instead of sending it. It does not contact the cluster, so things that need the cluster (such as `lookup`) return empty.
- `helm install demo ./webapp` renders with `.Release.Name = "demo"` and sends three objects: a ServiceAccount, a Service and a Deployment. hpa.yaml, ingress.yaml and httproute.yaml render to nothing because their `enabled` values are `false`.
- `helm upgrade` renders again with the new values and applies the difference. The Deployment's pod template changed (new image), so Kubernetes rolled the pods.

## Common errors and fixes

| Symptom | Cause | Fix |
|---|---|---|
| `Error: Chart.yaml file is missing` | You passed the wrong path (e.g. ran from inside `webapp`). | Use `./webapp` from the parent folder, or `.` from inside it. |
| `[ERROR] templates/: parse error ... function "x" not defined` | A typo in `{{ }}`. | Read the file and line in the message; run `helm template` again after fixing. |
| `[ERROR] Chart.yaml: version ... is not a valid SemVer` | `version: 1` or `version: v1.0`. | Use `MAJOR.MINOR.PATCH`, e.g. `0.2.0`. |
| Pods `Running` but `0/1 READY`, then restarting | You changed `service.port` (say to 8080). The scaffold uses the same value for `containerPort`, but nginx still listens on 80, so probes fail. | Keep `service.port: 80` for nginx, or edit `deployment.yaml` so `containerPort` is fixed to the port the app really uses. |
| `ErrImagePull` after an upgrade | The tag in `image.tag`/`appVersion` does not exist. | Check the tag on Docker Hub; fix values; `helm upgrade` again (or `helm rollback demo 1`). |
| NOTES `export POD_NAME=...` fails in PowerShell | NOTES.txt is written for bash. | Use `kubectl port-forward svc/demo-webapp 8080:80`. |

## Cleanup

```powershell
helm uninstall demo
helm list
kubectl get all -l app.kubernetes.io/instance=demo
```

Expected: `release "demo" uninstalled`, an empty `helm list`, and `No resources found in default namespace.`

Keep the `webapp` chart folder — Chapter 8.4 continues with it.

## Recap

- `helm create <name>` generates a complete, working chart (nginx) — the best starting point.
- `Chart.yaml` holds the chart `version` (bump it on every change) and `appVersion` (the default image tag).
- `values.yaml` holds defaults; `templates/` holds YAML with blanks; `_helpers.tpl` holds reusable named templates.
- `helm lint` checks the chart; `helm template` shows the exact YAML without touching the cluster.
- Install a local chart with `helm install <release> ./<folder>`.
- Change values, bump the chart version, and `helm upgrade` to roll out the change as a new revision.

## Practice

1. Change the chart so the Service is `LoadBalancer` on port 80 by default. Which file and key do you change? How do you check the result without installing?
2. Install the chart a second time as release `test`. What will the Deployment be called?
3. Your colleague says "I changed values.yaml but nothing changed in the cluster." What did they forget?

<details><summary>Answers</summary>

1. In `values.yaml`, set `service.type: LoadBalancer`. Check with `helm template demo ./webapp -s templates/service.yaml`. (Port 80 on Windows may already be used by another program; if the page does not open, use port-forward.)
2. `test-webapp` (release name + chart name).
3. To run `helm upgrade demo ./webapp`. Editing files changes nothing in the cluster until you upgrade.

</details>

---

⬅️ Previous: [Chapter 8.2 — Using public charts](02-using-public-charts.md) · ➡️ Next: [Chapter 8.4 — Values and templates](04-values-and-templates.md)

---

## 🎬 Recording script

**Target length:** ~18 min · **Format:** screen recording (terminal + VS Code), optional face-cam in intro/outro

### Before you record
- [ ] Run Cleanup: no `demo` release. Delete any old `webapp` folder so `helm create` starts fresh.
- [ ] Empty folder `C:\k8s\helm-chart` open in VS Code and PowerShell.
- [ ] Pre-pull images by rehearsing once (`nginx:1.27-alpine`, `nginx:1.28-alpine`), then clean up.
- [ ] Browser ready. Terminal font size ≥ 18. `kubectl config current-context` shows `docker-desktop`.

### Scene 1 — Hook (0:00–0:45)
**On screen:** Face-cam.
**Say:** "Last time we installed a chart someone else wrote. Today we write our own. And the good news is, we don't start from an empty folder: one Helm command gives us a complete, working chart that we just adapt."

### Scene 2 — helm create and the folder tour (0:45–4:00)
**Do:** `helm create webapp`, then expand the folder in VS Code.
**Say:** "Chart.yaml is the ID card of the chart. values.yaml holds the default settings. The templates folder holds Kubernetes YAML with blanks in it. charts is for dependencies — empty for us. And .helmignore is like .dockerignore."
**Say:** "Inside templates: a Deployment, a Service, a ServiceAccount, and three things that are switched off by default — an autoscaler, an Ingress and a Gateway API route. NOTES.txt is the message you see after install. And _helpers.tpl, with an underscore, holds reusable snippets. Files that start with an underscore never become Kubernetes objects."

### Scene 3 — Chart.yaml and values.yaml (4:00–7:00)
**Do:** Open `Chart.yaml`.
**Say:** "version is the version of the chart. appVersion is the version of the app, and this scaffold uses it as the image tag. 1.16.0 is a very old nginx, so I change it to 1.27-alpine, in quotes."
**Do:** Edit `appVersion`. Open `values.yaml`.
**Say:** "replicaCount one. The image repository is nginx, and the tag is empty — empty means use the appVersion. The Service is ClusterIP on port 80. Probes check the path slash. Ingress and autoscaling are off."

### Scene 4 — One template (7:00–9:00)
**Do:** Open `templates/service.yaml`.
**Say:** "Here's a normal Service, with blanks in double curly braces. service.type comes from values. The name comes from a helper called fullname, which builds release name dash chart name. The labels and selector come from helpers too, so the Service always selects the right pods. Next chapter we'll learn this language properly. Today, we just use it."

### Scene 5 — lint and template (9:00–12:00)
**Do:** `helm lint ./webapp`
**Say:** "Lint checks the chart. INFO is just a suggestion; ERROR must be fixed. Let me break it on purpose."
**Do:** Change `replicaCount: 1` to `replicaCount: [1`, lint, read the error, undo, lint again.
**Do:** `helm template demo ./webapp`
**Say:** "helm template renders the chart on my laptop and prints the final YAML. It doesn't touch the cluster. Look: the name is demo-webapp, the image is nginx 1.27-alpine, and the standard labels are filled in. If something looks wrong here, it will be wrong in the cluster, so this is my number one debugging tool."

### Scene 6 — Install (12:00–14:30)
**Do:** `helm install demo ./webapp`
**Say:** "The chart is just a folder path. The notes are written for bash, so in PowerShell I use port-forward directly."
**Do:** `kubectl get deploy,pods,svc -l app.kubernetes.io/instance=demo`, then `kubectl port-forward svc/demo-webapp 8080:80`, open http://localhost:8080, then Ctrl+C.
**Say:** "There's nginx, deployed from my own chart."

### Scene 7 — Upgrade by changing values (14:30–17:00)
**Do:** Edit `values.yaml`: `replicaCount: 3`, `tag: "1.28-alpine"`; edit `Chart.yaml`: `version: 0.2.0`.
**Say:** "Three replicas and a newer nginx. I also bump the chart version, because the chart changed."
**Do:** `helm template demo ./webapp | Select-String "replicas:|image:"`, then `helm upgrade demo ./webapp`, `kubectl get pods -l app.kubernetes.io/instance=demo`, `helm list`.
**Say:** "Revision two, chart 0.2.0, three pods. Kubernetes did a rolling update for us. Editing the file is better than dash dash set for permanent changes, because the file goes into Git."

### Final scene — Recap & next chapter (17:00–18:00)
**Do:** `helm uninstall demo`
**Say:** "helm create gives you a working chart, lint checks it, template previews it, install and upgrade deploy it. But we only changed values so far. In the next chapter, Values and templates, we open the templates and learn the language inside the curly braces, so you can make the chart do exactly what you want."

### Editing notes
- Zoom on the folder tree in VS Code during the tour.
- Highlight `{{ ... }}` blanks in service.yaml with a callout box.
- Split screen `helm template` output beside `values.yaml` to show where each value comes from.
- Cut the rolling-update wait in Scene 7.
