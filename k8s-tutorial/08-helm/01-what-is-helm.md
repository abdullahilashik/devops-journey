# Chapter 8.1 — What is Helm?

> **Section:** 8 — Helm · **Lesson time:** ~25 min · **Video length:** ~12 min
> **Prerequisites:** Chapters 1.1–4.4 (you can write Deployments, Services and ConfigMaps in YAML)
> **Tested:** ⚠️ Not tested on the lab cluster: Helm was not installed in the test session. Commands and outputs are written from the official Helm documentation (helm.sh, Helm 4.3, checked 2026-12-07). Outputs marked "representative" come from the docs, not from a real run.

## What you'll build / learn

- Why a real application quickly becomes "too many YAML files", and the four problems Helm solves.
- The four Helm words you will use every day: **chart**, **release**, **repository** and **values**.
- How to install Helm on Windows with one command and check it with `helm version`.

## Key terms

| Term | Meaning |
|---|---|
| **Helm** | The package manager for Kubernetes. It installs, upgrades and removes whole applications (many Kubernetes objects at once) with one command. |
| **Package manager** | A tool that installs software from ready-made packages. Examples you may know: `winget` on Windows, `apt` on Ubuntu, `npm` for Node.js. |
| **Chart** | A Helm package: a folder of YAML *templates* plus a file of default settings. One chart describes one application. |
| **Template** | A YAML file with blanks in it, such as `replicas: {{ .Values.replicaCount }}`. Helm fills the blanks before sending the YAML to Kubernetes. |
| **Values** | The settings that fill the blanks in the templates (image tag, number of replicas, port…). Defaults live in `values.yaml`; you can override them. |
| **Release** | One installed copy of a chart in your cluster, with a name you choose. Install the same chart twice and you get two releases. |
| **Revision** | A numbered version of a release. Every install, upgrade or rollback creates a new revision (1, 2, 3…). |
| **Repository (repo)** | A web server or registry that stores charts so people can download them, like Docker Hub stores images. |
| **OCI registry** | A container image registry (Docker Hub, GitHub Container Registry…) that can also store Helm charts. OCI = Open Container Initiative, the standard image format. |
| **Rollback** | Going back to an earlier revision of a release. |

## Concepts

### The problem: an app is many YAML files

Look at what you have built so far in this course. A small web app needs at least:

```
deployment.yaml     ← the pods
service.yaml        ← the network address
configmap.yaml      ← the settings
secret.yaml         ← the passwords
ingress.yaml        ← the URL (optional)
hpa.yaml            ← autoscaling (optional)
```

With plain `kubectl` this works, but four problems appear as soon as the app becomes real:

1. **Many files to manage.** You must apply them in a sensible order and remember to delete all of them later. Forget one and you leave rubbish in the cluster.
2. **Per-environment differences.** In "dev" you want 1 replica and a small memory limit. In "prod" you want 3 replicas and more memory. With plain YAML you copy the whole folder and edit by hand, and the copies drift apart.
3. **No version history of the app as a whole.** `kubectl rollout undo` (Chapter 2.5) can roll back *one* Deployment. It cannot roll back the Deployment, the ConfigMap and the Service together.
4. **Sharing is hard.** If you want to give your app to another team, you send them a zip of YAML files and a page of "change line 14 to your domain" instructions.

### The solution: Helm

Helm turns the folder of YAML files into a **chart**: templates with blanks, plus one `values.yaml` file with the default answers.

```
            values.yaml  (replicaCount: 1, image.tag: "1.27-alpine")
                 │
                 ▼
  templates/ ──► HELM (fills the blanks) ──► plain Kubernetes YAML ──► API server
  deployment.yaml                                                       │
  service.yaml                                                          ▼
                                                        release "shop" revision 1
```

How each problem is solved:

| Problem | Helm's answer |
|---|---|
| Many files | `helm install` creates all objects of the chart at once; `helm uninstall` removes all of them. |
| Per-environment values | Same chart, different values: `-f values-dev.yaml` or `-f values-prod.yaml`. |
| Versioned releases | Every install/upgrade is saved as a numbered **revision**. `helm history` lists them. |
| Rollback | `helm rollback shop 1` puts *every* object of the release back to revision 1. |
| Sharing | Publish the chart to a **repository**; others install it with one command and their own values. |

### Chart, release, repository, values — in one picture

```
 REPOSITORY (on the internet)          YOUR CLUSTER
 ┌─────────────────────────┐           ┌──────────────────────────────────┐
 │ chart: podinfo 6.17.0   │  install  │ release "frontend"  (revision 2) │
 │ chart: nginx ...        │ ────────► │ release "backend"   (revision 1) │
 └─────────────────────────┘  + your   └──────────────────────────────────┘
                              values
```

- A **chart** is like a Docker **image**: a reusable package.
- A **release** is like a **container**: one running copy of the package, with a name.
- A **repository** is like **Docker Hub**: where packages are stored.
- **Values** are like the `-e` and `-p` options of `docker run`: they customise one copy.

### Where does Helm keep its history?

Helm has no server part in the cluster. The `helm` program on your laptop talks to the Kubernetes API server with your kubeconfig (the same credentials `kubectl` uses). It stores each revision of a release as a **Secret** in the release's namespace, named like `sh.helm.release.v1.<release>.v<revision>`. That is how `helm history` and `helm rollback` know what was installed before.

### Which Helm version?

Helm 4 was released in November 2025 (v4.0.0, at KubeCon). On 2026-12-07 the latest release is **v4.3.3**. This course uses Helm 4. If you read older blog posts written for Helm 3, almost all commands are the same. Two flag names changed in Helm 4:

| Helm 3 flag | Helm 4 flag |
|---|---|
| `--atomic` | `--rollback-on-failure` |
| `--force` | `--force-replace` |

The old names still work in Helm 4 but print a deprecation warning. Helm 4 also uses **server-side apply** by default for new installs (the API server, not Helm, merges the changes). You do not need to do anything about this as a beginner.

## Hands-on

### Step 1 — Install Helm on Windows

Helm is a single program (`helm.exe`). The easiest way to install it on Windows is `winget`, the Windows package manager that comes with Windows 10/11. Open **PowerShell** and run:

```powershell
winget install Helm.Helm
```

`winget` downloads Helm and adds it to your PATH (the list of folders Windows searches for programs).

**Important:** close PowerShell and open a new window after the install. An already open window does not see the new PATH.

Other options from the official install page, if you prefer them: `choco install kubernetes-helm` (Chocolatey) or `scoop install helm` (Scoop).

### Step 2 — Check the version

```powershell
helm version
```

Representative output (format from the Helm docs; your commit and Go version will differ):

```
version.BuildInfo{Version:"v4.3.3", GitCommit:"...", GitTreeState:"clean", GoVersion:"go1..."}
```

What to check: `Version` starts with `v4`. If you see `v3.x`, an old Helm is first in your PATH; remove it, or follow this course anyway (the commands are almost the same).

For just the number, use:

```powershell
helm version --short
```

### Step 3 — Check that Helm sees your cluster

Helm uses the same kubeconfig and the same **current context** as kubectl. Make sure it is the lab cluster:

```powershell
kubectl config current-context
```

Expected output:

```
docker-desktop
```

Now list releases. You have none yet:

```powershell
helm list
```

Representative output (from the docs) — only the header line:

```
NAME	NAMESPACE	REVISION	UPDATED	STATUS	CHART	APP VERSION
```

If this command shows an error such as `Kubernetes cluster unreachable`, Docker Desktop's Kubernetes is not running. Start it and try again.

### Step 4 — Explore the built-in help

Helm has good built-in help. Try:

```powershell
helm --help
helm install --help
```

You will use these commands in the next chapters:

| Command | What it does |
|---|---|
| `helm repo add / update` | Add a chart repository / refresh its list of charts |
| `helm search repo` | Search the repositories you added |
| `helm show values` | Print a chart's default values |
| `helm install` | Create a new release |
| `helm list` | List releases |
| `helm upgrade` | Change a release (new chart version or new values) |
| `helm history` | List the revisions of a release |
| `helm rollback` | Go back to an earlier revision |
| `helm uninstall` | Delete a release and all its objects |
| `helm create / lint / template` | Make, check and preview your own chart |

## How it works

When you run `helm install`, Helm:

1. Reads the chart (from a folder, a `.tgz` file, a repository or an OCI registry).
2. Merges the values: chart defaults from `values.yaml`, then your `-f` files, then your `--set` options.
3. Renders the templates — fills every blank — into plain Kubernetes YAML.
4. Sends that YAML to the Kubernetes API server, exactly as `kubectl apply` would.
5. Saves the release (chart + values + rendered YAML) as revision 1 in a Secret in the namespace.

Kubernetes itself does not know about Helm. It only sees normal Deployments, Services and so on. Helm adds labels such as `app.kubernetes.io/managed-by: Helm` so you can recognise the objects it manages.

## Common errors and fixes

| Symptom | Cause | Fix |
|---|---|---|
| `helm : The term 'helm' is not recognized...` | PowerShell was open before the install, so PATH is old. | Close all PowerShell windows and open a new one. |
| `winget : The term 'winget' is not recognized` | Old Windows or the "App Installer" app is missing. | Install "App Installer" from the Microsoft Store, or use `choco install kubernetes-helm`. |
| `Error: Kubernetes cluster unreachable` | Kubernetes in Docker Desktop is stopped, or kubectl points at another cluster. | Start Docker Desktop's Kubernetes; check `kubectl config current-context` shows `docker-desktop`. |
| `helm version` shows `v3.x` | An old Helm installed earlier comes first in PATH. | `winget upgrade Helm.Helm`, or remove the old `helm.exe`. |
| Warning about `--atomic` being deprecated | You copied a Helm 3 command. | Use `--rollback-on-failure` instead. |

## Cleanup

This chapter installed only the Helm program; it created nothing in the cluster. Confirm:

```powershell
helm list --all-namespaces
```

Only the header line should be printed. Keep Helm installed — the next chapters need it. (To remove it some day: `winget uninstall Helm.Helm`.)

## Recap

- A real app is many YAML files; plain kubectl gives no per-environment settings, no app-wide history and no easy rollback.
- Helm is the package manager for Kubernetes.
- A **chart** is the package (templates + default values); a **release** is one installed copy; a **repository** stores charts; **values** customise a release.
- Every install, upgrade and rollback creates a numbered **revision**, saved as a Secret in the namespace.
- Install on Windows with `winget install Helm.Helm`, then open a new PowerShell window and run `helm version`.
- Helm 4 is current (v4.3.3 on 2026-12-07). `--atomic` became `--rollback-on-failure` and `--force` became `--force-replace`.

## Practice

1. In your own words, what is the difference between a chart and a release?
2. You install the same chart twice, with names `blog-dev` and `blog-test`. How many releases exist?
3. You upgrade `blog-dev` twice and roll it back once. What is its revision number now?
4. Which kubectl command would show you where Helm stores release history?

<details><summary>Answers</summary>

1. A chart is the package (like an image). A release is one installed copy of it in the cluster, with a name (like a container).
2. Two releases.
3. Revision 4: install = 1, upgrade = 2, upgrade = 3, rollback = 4. A rollback creates a new revision; it does not delete the newer ones.
4. `kubectl get secrets` in the release's namespace — look for names starting with `sh.helm.release.v1.`.

</details>

---

⬅️ Previous: [Chapter 7.2 — Security context](../07-security/02-security-context.md) · ➡️ Next: [Chapter 8.2 — Using public charts](02-using-public-charts.md)

---

## 🎬 Recording script

**Target length:** ~12 min · **Format:** screen recording (terminal + VS Code), optional face-cam in intro/outro

### Before you record
- [ ] Helm already installed and working (`helm version` shows v4). For the install scene, either record on a machine without Helm, or uninstall it first with `winget uninstall Helm.Helm`.
- [ ] `kubectl config current-context` shows `docker-desktop`.
- [ ] `helm list --all-namespaces` shows no releases.
- [ ] VS Code open with a folder that contains the YAML files from an earlier chapter (Deployment, Service, ConfigMap) to show "many files".
- [ ] Terminal font size ≥ 18, notifications off.

### Scene 1 — Hook (0:00–0:45)
**On screen:** Face-cam, then VS Code with five YAML files in the explorer.
**Say:** "Look at this folder. Deployment, Service, ConfigMap, Secret, Ingress. That's one small web app. Now imagine you need it in dev, in test and in production, each with slightly different settings. And imagine production breaks after an update and you need everything back the way it was, right now. With kubectl alone, that hurts. In this chapter I'll show you the tool that fixes it: Helm."

### Scene 2 — The four problems (0:45–3:00)
**On screen:** VS Code, open `deployment.yaml`, highlight `replicas:` and `image:`.
**Say:** "Problem one: many files. You apply them one by one, and when you delete the app you must remember every one of them. Problem two: environments. In dev I want one replica, in production three. With plain YAML I copy the folder and edit it, and after a month the copies don't match anymore. Problem three: history. kubectl rollout undo can roll back one Deployment, but not the Deployment plus the ConfigMap plus the Service together. Problem four: sharing. If another team wants my app, I send them a zip and a page of instructions like 'change line fourteen'."
**Do:** Point at the lines as you speak.

### Scene 3 — What Helm is (3:00–6:00)
**On screen:** The "values.yaml → templates → Helm → YAML → API server" diagram from the lesson, then the chart/release/repository picture.
**Say:** "Helm is the package manager for Kubernetes. Think winget or apt, but for whole Kubernetes applications. Helm packages your YAML files as templates, YAML with blanks in it, plus one file called values.yaml with the default answers. That package is called a chart. When you install a chart, Helm fills in the blanks, sends plain YAML to Kubernetes, and gives the result a name. That installed copy is called a release. Every install and every upgrade gets a number, a revision, and Helm remembers each one, so you can roll back the whole app with one command. Charts are shared through repositories, just like images are shared through Docker Hub. If you know Docker, here's the easy mapping: chart is like an image, release is like a container, repository is like Docker Hub, and values are like the options you pass to docker run."
**Say:** "One more thing. Helm doesn't run anything inside the cluster. It's just a program on your laptop that uses the same kubeconfig as kubectl. It saves the history of each release as a Secret in the namespace."

### Scene 4 — Helm 4 (6:00–7:00)
**On screen:** helm.sh in the browser showing the version selector, then the flag table from the lesson.
**Say:** "Helm 4 came out in November 2025, and that's what we use in this course. If you find older tutorials for Helm 3, nearly everything is the same. Two flags were renamed: atomic is now rollback-on-failure, and force is now force-replace. The old names still work, but you get a warning."

### Scene 5 — Install Helm (7:00–9:30)
**On screen:** PowerShell.
**Say:** "Let's install it. On Windows, the easiest way is winget."
**Do:** `winget install Helm.Helm`
**Say:** "When it's finished, close this window and open a new one. That's important: the old window doesn't know about the new program yet."
**Do:** Close and reopen PowerShell. `helm version`
**Say:** "Here I can see Version v4 — that's what I want. For just the number, add dash dash short."
**Do:** `helm version --short`

### Scene 6 — Helm sees the cluster (9:30–11:00)
**On screen:** PowerShell.
**Say:** "Helm uses the same cluster as kubectl. Let me confirm we're on docker-desktop, then list releases."
**Do:** `kubectl config current-context` then `helm list`
**Say:** "Just the header line. No releases yet, which is exactly right. If you get 'cluster unreachable' here, start Kubernetes in Docker Desktop first."
**Do:** `helm --help` and scroll briefly.
**Say:** "The built-in help is very good. Any time you forget a flag, add dash dash help."

### Final scene — Recap & next chapter (11:00–12:00)
**On screen:** Face-cam or recap bullets.
**Say:** "So: Helm is the package manager for Kubernetes. A chart is the package, a release is an installed copy, a repository stores charts, and values customise each release. Every change is a numbered revision you can roll back to. In the next chapter, Using public charts, we'll install a real application from the internet with a single command, change its settings, upgrade it, and roll it back."

### Editing notes
- Cut the `winget` download wait; keep the final "Successfully installed" line.
- Add a caption "Open a NEW PowerShell window!" when you reopen the terminal.
- Show the chart = image / release = container mapping as a full-screen graphic for ~5 seconds.
- Zoom on `Version:"v4...` in the `helm version` output.
