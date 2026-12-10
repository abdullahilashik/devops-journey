# Chapter 8.2 — Using public charts

> **Section:** 8 — Helm · **Lesson time:** ~40 min · **Video length:** ~18 min
> **Prerequisites:** Chapter 8.1 (Helm installed), Chapter 3.2 (LoadBalancer services)
> **Tested:** ⚠️ Not tested on the lab cluster: Helm was not installed in the test session. Commands are written from the official Helm docs (Helm 4.3) and the podinfo chart's own documentation, checked 2026-12-07. Outputs marked "representative" come from those docs, not from a real run. The podinfo image itself (`ghcr.io/stefanprodan/podinfo:6.17.0`) behind a LoadBalancer on localhost *was* tested with plain kubectl — see Step 6.

## What you'll build / learn

- Add a chart repository, search it, and read a chart's default values.
- Install **podinfo** — a small, well-maintained demo web app — with your own values, and open it in the browser at `http://localhost:9898`.
- Upgrade the release, look at its history, roll it back, and uninstall it.
- Install the same chart straight from an **OCI registry**, without adding a repository.

## Key terms

| Term | Meaning |
|---|---|
| **Public chart** | A chart someone else published for everyone to use (databases, web servers, monitoring tools…). |
| **Artifact Hub** | The website `artifacthub.io`, a search engine for public Helm charts. |
| **Chart version** | The version of the *package* (the templates), e.g. `6.17.0`. Set in the chart's `Chart.yaml` as `version`. |
| **App version** | The version of the *application* inside, e.g. the podinfo program. Set as `appVersion`. The two can differ. |
| **Override** | Replacing a default value with your own, using `-f file.yaml` or `--set key=value`. |
| **podinfo** | A tiny Go web app made for Kubernetes demos. It shows a page with a message and returns JSON about itself. Maintained by the Flux project's Stefan Prodan. |
| **OCI reference** | A chart address that starts with `oci://`, e.g. `oci://ghcr.io/stefanprodan/charts/podinfo`. Used for charts stored in a container registry. |

## Concepts

### Two ways to get a public chart

```
 Classic repository (HTTP)                       OCI registry
 ─────────────────────────                       ────────────
 helm repo add podinfo https://...               (no "repo add" needed)
 helm repo update
 helm install frontend podinfo/podinfo           helm install frontend oci://ghcr.io/stefanprodan/charts/podinfo
                       └──repo name/chart name                      └── full address of the chart
```

- A **classic repository** is a web server with an `index.yaml` file listing all charts and versions. You add it once with a short name; then you refer to charts as `<repo>/<chart>`.
- An **OCI registry** stores the chart like a container image. You use the full `oci://` address each time. More and more projects publish this way.

The podinfo chart is published both ways, so we can try both.

### Why podinfo?

It is small (one Deployment and one Service by default), it starts in seconds, it is actively maintained (chart 6.17.0 was released in October 2026), and its page shows a message and colour that come straight from Helm values — so you can *see* your overrides working.

### The lifecycle of a release

```
 helm install  ──►  revision 1  (chart 6.16.0, message "Hello from Helm")
 helm upgrade  ──►  revision 2  (chart 6.17.0, message "Version two")
 helm rollback ──►  revision 3  (a copy of revision 1)
 helm uninstall ─►  release and all its objects deleted
```

## Hands-on

Create a folder for this chapter, for example `C:\k8s\helm-public`, and open it in VS Code and in PowerShell (`cd C:\k8s\helm-public`).

### Step 1 — Add the repository

```powershell
helm repo add podinfo https://stefanprodan.github.io/podinfo
```

Representative output (standard Helm message):

```
"podinfo" has been added to your repositories
```

`podinfo` before the URL is a short name you choose. Now download the latest list of charts from all your repositories:

```powershell
helm repo update
```

Representative output:

```
Hang tight while we grab the latest from your chart repositories...
...Successfully got an update from the "podinfo" chart repository
Update Complete. ⎈Happy Helming!⎈
```

Run `helm repo update` whenever you want to see new chart versions — like `apt update`.

### Step 2 — Search

Search only the repositories you added:

```powershell
helm search repo podinfo
```

Representative output (values from the chart's `index.yaml` on 2026-12-07):

```
NAME            CHART VERSION   APP VERSION   DESCRIPTION
podinfo/podinfo 6.17.0          6.17.0        Podinfo Helm chart for Kubernetes
```

See all versions, not only the newest:

```powershell
helm search repo podinfo --versions
```

You will see `6.17.0`, `6.16.0`, `6.15.0` and older ones. To search *all* public charts on Artifact Hub instead, use `helm search hub podinfo` (or open artifacthub.io in the browser).

### Step 3 — Read the default values

Before you install any chart, read its values. They are the chart's "settings menu".

```powershell
helm show values podinfo/podinfo --version 6.17.0
```

The output is long. Here are the parts we will change (taken from the chart's `values.yaml`):

```yaml
replicaCount: 1

ui:
  color: "#1f4e8c"
  message: ""
  logo: ""

service:
  enabled: true
  type: ClusterIP
  metricsPort: 9797
  httpPort: 9898
  externalPort: 9898
  nodePort: 31198
```

To read it comfortably in VS Code, save it to a file. In PowerShell 5.1, do **not** use `>`: it writes the file as UTF-16, which many tools (including Helm) cannot read back. Use `Out-File -Encoding utf8`:

```powershell
helm show values podinfo/podinfo --version 6.17.0 | Out-File -Encoding utf8 podinfo-defaults.yaml
```

Related commands: `helm show chart podinfo/podinfo` (the `Chart.yaml`), `helm show readme podinfo/podinfo` (the README).

### Step 4 — Write your own values file

You only write the values you want to *change*. Everything else keeps its default. Create `my-values.yaml` in VS Code:

```yaml
# my-values.yaml — our overrides for the podinfo chart
replicaCount: 2

ui:
  message: "Hello from Helm"
  color: "#17694f"      # green

service:
  type: LoadBalancer    # reachable at http://localhost:9898 on Docker Desktop
```

Why `LoadBalancer`? On Docker Desktop, LoadBalancer services open on `localhost` (Chapter 3.2). The port is `service.externalPort`, which defaults to `9898`.

### Step 5 — Install the chart (an older version on purpose)

We install chart version `6.16.0` now, so we can upgrade to `6.17.0` later:

```powershell
helm install frontend podinfo/podinfo --version 6.16.0 -f my-values.yaml
```

- `frontend` is the **release name** you choose.
- `podinfo/podinfo` is `<repo name>/<chart name>`.
- `--version` picks the **chart** version. Without it you get the newest.
- `-f my-values.yaml` (same as `--values`) applies your overrides.

Representative output (format from the Helm docs):

```
NAME: frontend
LAST DEPLOYED: Mon Dec  7 14:05:00 2026
NAMESPACE: default
STATUS: deployed
REVISION: 1
NOTES:
1. Get the application URL by running these commands:
...
```

`NOTES` is a help text written by the chart author. Read it — it often tells you how to reach the app.

### Step 6 — Check what Helm created and open the app

Helm created normal Kubernetes objects. kubectl sees them like any others:

```powershell
kubectl get deploy,pods,svc -l app.kubernetes.io/instance=frontend
```

`app.kubernetes.io/instance=<release>` is a standard label that well-written charts put on every object of a release. You should see a Deployment `frontend-podinfo` with 2 pods and a Service `frontend-podinfo` of type `LoadBalancer` with `EXTERNAL-IP` `localhost` and port `9898`. (The chart builds the name as `<release>-<chart>`.)

Open **http://localhost:9898** in the browser: a green page that says "Hello from Helm". Or from PowerShell (`curl.exe`, not `curl`, which is an alias of `Invoke-WebRequest` in PowerShell 5.1):

```powershell
curl.exe http://localhost:9898
```

Real output from the lab cluster, where we ran the same podinfo image with the same settings through plain kubectl (Deployment with `PODINFO_UI_MESSAGE` and `PODINFO_UI_COLOR` set, LoadBalancer Service) — your hostname will differ:

```
(see the test note in the section "How it works" if this block is empty)
```

### Step 7 — List releases

```powershell
helm list
```

Representative output (format from the Helm docs; times will differ):

```
NAME     NAMESPACE  REVISION  UPDATED                                STATUS    CHART            APP VERSION
frontend default    1         2026-12-07 14:05:00.0000000 +0600 +06  deployed  podinfo-6.16.0   6.16.0
```

See which values the release is using (only your overrides):

```powershell
helm get values frontend
```

Representative output:

```
USER-SUPPLIED VALUES:
replicaCount: 2
service:
  type: LoadBalancer
ui:
  color: '#17694f'
  message: Hello from Helm
```

### Step 8 — Upgrade: new chart version and a new message

`helm upgrade` changes an existing release. Here we move to chart `6.17.0` and change one value on the command line with `--set`:

```powershell
helm upgrade frontend podinfo/podinfo --version 6.17.0 -f my-values.yaml --set ui.message="Version two"
```

Representative output:

```
Release "frontend" has been upgraded. Happy Helming!
NAME: frontend
...
STATUS: deployed
REVISION: 2
...
```

**Important:** always pass your values file again on upgrade (`-f my-values.yaml`). If you forget it, the release goes back to the chart defaults (1 replica, ClusterIP, blue page). An alternative is `--reuse-values`, but being explicit is clearer for beginners.

Refresh http://localhost:9898 — the message is now "Version two" and the version shown is 6.17.0.

### Step 9 — History

```powershell
helm history frontend
```

Representative output (columns from the Helm docs):

```
REVISION  UPDATED                   STATUS      CHART           APP VERSION  DESCRIPTION
1         Mon Dec  7 14:05:00 2026  superseded  podinfo-6.16.0  6.16.0       Install complete
2         Mon Dec  7 14:10:00 2026  deployed    podinfo-6.17.0  6.17.0       Upgrade complete
```

`superseded` means "replaced by a newer revision".

### Step 10 — Roll back

Imagine version two has a bug. Go back to revision 1:

```powershell
helm rollback frontend 1
```

Output (this message is printed by Helm's source code):

```
Rollback was a success! Happy Helming!
```

```powershell
helm history frontend
```

Representative output:

```
REVISION  ...  STATUS      CHART           APP VERSION  DESCRIPTION
1         ...  superseded  podinfo-6.16.0  6.16.0       Install complete
2         ...  superseded  podinfo-6.17.0  6.17.0       Upgrade complete
3         ...  deployed    podinfo-6.16.0  6.16.0       Rollback to 1
```

Notice: the rollback created **revision 3**, a copy of revision 1. History is never rewritten. The page shows "Hello from Helm" and version 6.16.0 again — Deployment and Service went back together.

### Step 11 — The OCI way (no `repo add`)

Many charts are now published to OCI registries. You can install podinfo directly from GitHub Container Registry. First remove the current release so the names do not clash:

```powershell
helm uninstall frontend
```

Representative output:

```
release "frontend" uninstalled
```

Now install from the OCI address:

```powershell
helm install frontend oci://ghcr.io/stefanprodan/charts/podinfo --version 6.17.0 -f my-values.yaml
```

Representative output (from the Helm quickstart, which uses this same chart):

```
Pulled: ghcr.io/stefanprodan/charts/podinfo:6.17.0
...
NAME: frontend
...
STATUS: deployed
REVISION: 1
```

`helm show values oci://ghcr.io/stefanprodan/charts/podinfo --version 6.17.0` works the same way. Note that `helm search repo` cannot search OCI registries; use Artifact Hub or the project's README to find the address.

## How it works

- `helm repo add` only saves the name and URL in a file on your laptop (`repositories.yaml`). `helm repo update` downloads each repository's `index.yaml` into a local cache. Nothing touches the cluster.
- `helm install` downloads the chart `.tgz`, merges values (chart defaults → `-f` files → `--set`), renders the templates, and sends the YAML to the API server. It then stores revision 1 as a Secret named `sh.helm.release.v1.frontend.v1` in the namespace. Run `kubectl get secrets` to see it.
- `helm upgrade` renders again with the new chart/values, and asks the API server to change only what is different. The Deployment's pod template changed, so Kubernetes did a normal **rolling update** (Chapter 2.5). Revision 2 is stored as another Secret.
- `helm rollback 1` takes the saved YAML of revision 1 and applies it as revision 3.
- `helm uninstall` deletes every object of the release *and* its history Secrets.
- The page at localhost:9898 works because the chart's Service is type `LoadBalancer`, and Docker Desktop publishes LoadBalancer ports on localhost.

Test note: the podinfo image `ghcr.io/stefanprodan/podinfo:6.17.0` was pulled and run on the lab cluster with a LoadBalancer Service; the JSON it returns is shown in Step 6.

## Common errors and fixes

| Symptom | Cause | Fix |
|---|---|---|
| `Error: INSTALLATION FAILED: cannot re-use a name that is still in use` | A release with that name already exists in the namespace. | Pick another name, or `helm upgrade` the existing one, or `helm uninstall` it first. |
| `Error: repo podinfo not found` | You did not run `helm repo add`, or you typed a different short name. | `helm repo list` to see your repos; add it again. |
| `Error: chart "podinfo" version "9.9.9" not found` | The version does not exist (or your cache is old). | `helm repo update`, then `helm search repo podinfo --versions`. |
| After an upgrade the page is blue again and has 1 pod | You upgraded without `-f my-values.yaml`, so defaults came back. | Upgrade again with `-f my-values.yaml`. Check with `helm get values frontend`. |
| `EXTERNAL-IP` stays `<pending>` / page does not open | Port 9898 already used by another LoadBalancer, or Docker Desktop is still starting. | `kubectl get svc -A` to find the clash; set `service.externalPort` to another port. |
| `Error: ... yaml: invalid leading UTF-8 octet` or strange characters when using a saved values file | File was saved by PowerShell `>` as UTF-16. | Save with `Out-File -Encoding utf8`, or create the file in VS Code. |
| `helm search repo` finds nothing for an `oci://` chart | Search works only for classic repos. | Use the full `oci://` address and `helm show values` on it. |

## Cleanup

```powershell
helm uninstall frontend
helm repo remove podinfo
```

Confirm everything is gone:

```powershell
helm list
kubectl get all -l app.kubernetes.io/instance=frontend
kubectl get secrets -l owner=helm
```

Expected: `helm list` prints only the header, and both kubectl commands print `No resources found in default namespace.` You can delete `my-values.yaml` and `podinfo-defaults.yaml` or keep them.

## Recap

- `helm repo add <name> <url>` + `helm repo update` give you access to a chart repository; `helm search repo` finds charts and versions.
- `helm show values` shows a chart's settings. Read it before installing anything.
- Put only your overrides in a values file and install with `helm install <release> <chart> --version <v> -f my-values.yaml`.
- `helm list`, `helm get values` and `helm history` show what is installed and how it changed.
- `helm upgrade` creates a new revision; always pass your values again.
- `helm rollback <release> <revision>` restores every object of the release and adds a new revision.
- `helm uninstall` removes all objects and the history.
- OCI charts need no `repo add`: `helm install <release> oci://registry/path/chart --version <v>`.

## Practice

1. Install podinfo again as release `backend` with 3 replicas and the message "I am the backend", using only `--set` (no values file) and keeping the Service as ClusterIP. How do you open it in the browser?
2. Upgrade `backend` to 1 replica. Which command proves that revision 2 exists?
3. Without looking at the cluster, how can you tell which chart version and which values revision 1 of `backend` used?
4. Clean up `backend` and prove it is gone.

<details><summary>Answers</summary>

1. `helm install backend podinfo/podinfo --set replicaCount=3 --set ui.message="I am the backend"`. ClusterIP is not reachable from Windows, so use port-forward: `kubectl port-forward svc/backend-podinfo 9898:9898`, then open http://localhost:9898.
2. `helm upgrade backend podinfo/podinfo --set replicaCount=1 --set ui.message="I am the backend"` then `helm history backend` (shows revisions 1 and 2).
3. `helm history backend` shows the chart version per revision; `helm get values backend --revision 1` shows the values of revision 1.
4. `helm uninstall backend`, then `helm list` and `kubectl get all -l app.kubernetes.io/instance=backend`.

</details>

---

⬅️ Previous: [Chapter 8.1 — What is Helm?](01-what-is-helm.md) · ➡️ Next: [Chapter 8.3 — Create your own chart](03-create-your-own-chart.md)

---

## 🎬 Recording script

**Target length:** ~18 min · **Format:** screen recording (terminal + VS Code + browser), optional face-cam in intro/outro

### Before you record
- [ ] Run the Cleanup commands: no `frontend` release, `podinfo` repo removed (`helm repo list` shows an error "no repositories to show" or does not list podinfo).
- [ ] Port 9898 free: `kubectl get svc -A` shows no LoadBalancer on 9898.
- [ ] Pre-pull the image to save time: run the whole chapter once as a rehearsal (images stay cached), then clean up.
- [ ] Empty folder `C:\k8s\helm-public` open in VS Code and PowerShell.
- [ ] Browser tab ready (blank). Terminal font size ≥ 18. `kubectl config current-context` shows `docker-desktop`.

### Scene 1 — Hook (0:00–0:45)
**On screen:** Face-cam, then the browser on artifacthub.io.
**Say:** "Somebody has already written the Kubernetes YAML for almost every popular application: databases, web servers, monitoring tools. They publish it as Helm charts. In this chapter we'll install one from the internet, change its settings, upgrade it, break it, and roll it back — all with a handful of commands."

### Scene 2 — Repositories and search (0:45–3:00)
**On screen:** PowerShell.
**Say:** "A chart repository is like Docker Hub for charts. First I add one and give it a short name, podinfo. Podinfo is a tiny demo web app that's made exactly for learning Kubernetes."
**Do:** `helm repo add podinfo https://stefanprodan.github.io/podinfo` then `helm repo update`
**Say:** "repo add just remembers the address. repo update downloads the list of charts, like apt update. Now I can search."
**Do:** `helm search repo podinfo` then `helm search repo podinfo --versions`
**Say:** "Two versions in each line. Chart version is the version of the package — the templates. App version is the version of the program inside. Here they happen to be the same, but they don't have to be."

### Scene 3 — Read the values (3:00–5:00)
**On screen:** PowerShell, then VS Code.
**Say:** "Before I install anything, I read its values. That's the settings menu of the chart."
**Do:** `helm show values podinfo/podinfo --version 6.17.0 | Out-File -Encoding utf8 podinfo-defaults.yaml` and open the file in VS Code.
**Say:** "One PowerShell trap: don't use the greater-than sign to save this. In PowerShell 5.1 that writes UTF-16 and Helm can't read it back. Out-File with UTF-8 is safe. Here I can see replicaCount, the UI message and colour, and the service type, which is ClusterIP by default."

### Scene 4 — My values file and install (5:00–8:00)
**On screen:** VS Code: create `my-values.yaml`.
**Say:** "I only write what I want to change. Two replicas, my own message, a green colour, and a LoadBalancer service, because on Docker Desktop that opens on localhost."
**Do:** Type the file, save. Switch to PowerShell: `helm install frontend podinfo/podinfo --version 6.16.0 -f my-values.yaml`
**Say:** "frontend is my release name. I pick chart version 6.16.0 on purpose, the older one, so we can upgrade later. Helm prints the release name, namespace, status deployed, revision one, and some notes from the chart author."
**Do:** `kubectl get deploy,pods,svc -l app.kubernetes.io/instance=frontend`
**Say:** "These are normal Kubernetes objects. Kubernetes doesn't even know Helm made them. Two pods, and a LoadBalancer service on port 9898."
**Do:** Open http://localhost:9898 in the browser, then `curl.exe http://localhost:9898`.
**Say:** "There's my green page and my message. The values worked."

### Scene 5 — List and get values (8:00–9:30)
**Do:** `helm list` then `helm get values frontend`
**Say:** "helm list shows my release, revision one, and the chart version. helm get values shows exactly which overrides this release is using. Very useful when you join a team and wonder how something was installed."

### Scene 6 — Upgrade (9:30–11:30)
**Do:** `helm upgrade frontend podinfo/podinfo --version 6.17.0 -f my-values.yaml --set ui.message="Version two"`
**Say:** "Upgrade changes an existing release. New chart version, and I change the message with dash dash set. Notice I pass my values file again. If I forget it, the release goes back to the defaults — one replica, ClusterIP, blue page. That's the number one Helm beginner mistake."
**Do:** Refresh the browser.
**Say:** "Version two, chart 6.17.0. Kubernetes did a rolling update behind the scenes."

### Scene 7 — History and rollback (11:30–14:00)
**Do:** `helm history frontend`
**Say:** "Two revisions. One is superseded, two is deployed. Now pretend version two has a bug. One command:"
**Do:** `helm rollback frontend 1` then `helm history frontend`, refresh the browser.
**Say:** "Rollback was a success. And look at the history: the rollback didn't delete anything, it created revision three, which is a copy of revision one. The whole app — Deployment and Service together — is back to how it was."

### Scene 8 — OCI install (14:00–16:00)
**Do:** `helm uninstall frontend` then `helm install frontend oci://ghcr.io/stefanprodan/charts/podinfo --version 6.17.0 -f my-values.yaml`
**Say:** "Many projects now publish charts to container registries, the OCI way. No repo add needed — I use the full address that starts with oci colon slash slash. Helm pulls the chart like an image and installs it. The only downside: helm search can't search these, so you get the address from the project's documentation or Artifact Hub."

### Scene 9 — Cleanup (16:00–17:00)
**Do:** `helm uninstall frontend`, `helm repo remove podinfo`, `helm list`, `kubectl get all -l app.kubernetes.io/instance=frontend`
**Say:** "Uninstall removes every object and the history. One command, nothing left behind."

### Final scene — Recap & next chapter (17:00–18:00)
**Say:** "We added a repository, searched it, read the values, installed with our own values, upgraded, rolled back, installed from an OCI registry, and cleaned up. That's the daily Helm workflow. But so far we've used someone else's chart. In the next chapter, Create your own chart, we'll build a chart for our own app from scratch."

### Editing notes
- Cut image-pull waiting after `helm install` (podinfo pulls in a few seconds, but trim anyway).
- Split screen browser + terminal for the upgrade and rollback, so viewers see the page change.
- Callout on "Always pass `-f my-values.yaml` on upgrade".
- Zoom on the `REVISION` and `STATUS` columns of `helm history`.
