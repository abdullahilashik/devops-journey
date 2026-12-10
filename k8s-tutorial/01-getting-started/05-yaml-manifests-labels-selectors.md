# Chapter 1.5 — YAML manifests, labels and selectors

> **Section:** 1 — Getting Started · **Lesson time:** ~40 min · **Video length:** ~16 min
> **Prerequisites:** Chapters 1.1–1.4
> **Tested:** ✅ Docker Desktop Kubernetes v1.36.1 on Windows 11, 2026-12-07

## What you'll build / learn

- Read and write YAML without fear: indentation, maps, lists, strings and numbers.
- The four top-level fields of every Kubernetes manifest — `apiVersion`, `kind`, `metadata`, `spec` — and the fifth one Kubernetes adds: `status`.
- Put **labels** on objects and select them with **selectors** (`-l`).
- Attach extra information with **annotations**, and know when to use a label vs an annotation.

## Key terms

| Term | Meaning |
|---|---|
| YAML | "YAML Ain't Markup Language": a text format for data that uses indentation instead of brackets. Kubernetes files are written in YAML. |
| Manifest | A YAML (or JSON) file that describes one or more Kubernetes objects — your desired state on paper. |
| Object | Something stored in the cluster: a Pod, a Deployment, a Service, ... |
| Map (dictionary) | A set of `key: value` pairs. |
| List (sequence) | An ordered set of items, each starting with `- `. |
| Scalar | A single value: a string (`nginx`), a number (`80`), a boolean (`true`). |
| apiVersion | Which version of the Kubernetes API (and which API group) defines this kind of object, e.g. `v1` or `apps/v1`. |
| kind | The type of object: `Pod`, `Deployment`, `Service`, ... |
| metadata | Data *about* the object: its name, namespace, labels, annotations. |
| spec | "Specification": the desired state you write. |
| status | The current state, written by Kubernetes. You never write it. |
| Label | A short `key: value` tag on an object, used to **find and group** objects. |
| Selector | A filter that picks objects by their labels, e.g. `app=web`. |
| Annotation | A `key: value` note on an object for people and tools. **Not** used for selecting. |

## Concepts

### YAML in 5 minutes

YAML has only a few rules.

**1. Maps: `key: value`.** A space after the colon is required.

```yaml
name: web
replicas: 3
```

**2. Nesting is done with indentation — spaces only, never tabs.** Use 2 spaces per level (the Kubernetes convention). Items at the same level must line up exactly.

```yaml
metadata:
  name: web          # "name" belongs to "metadata"
  labels:
    app: web         # "app" belongs to "labels"
```

**3. Lists: each item starts with `- `.**

```yaml
ports:
  - 80
  - 443
```

**4. A list of maps** — the most common shape in Kubernetes. The `-` starts a new item; the keys under it belong to that item:

```yaml
containers:
  - name: nginx            # item 1 starts
    image: nginx:1.27-alpine
  - name: helper           # item 2 starts
    image: busybox:1.37
```

**5. Strings, numbers, booleans.** Quotes are usually optional. Use quotes when a value could be misread: `"true"`, `"8080"`, `"1.10"` (without quotes `1.10` becomes the number 1.1), or text containing `:` or `#`.

**6. Comments** start with `#`. **Several objects in one file** are separated by a line with `---`.

**Inline style** also exists — `command: ["sleep", "3600"]` is the same as a two-item list. Use it only for short lists.

Tip: in VS Code, install the **YAML** extension by Red Hat. It shows indentation errors and, for Kubernetes files, suggests field names.

### The anatomy of a manifest

```yaml
apiVersion: v1            # 1. which API defines this kind
kind: Pod                 # 2. what type of object
metadata:                 # 3. who it is: name, labels, annotations
  name: web-dev
  labels:
    app: web
spec:                     # 4. what you want (desired state)
  containers:
    - name: nginx
      image: nginx:1.27-alpine
# status:                 # 5. added by Kubernetes (current state) — never write it
```

| Field | Who writes it | Example values |
|---|---|---|
| `apiVersion` | You | `v1` (Pod, Service, ConfigMap), `apps/v1` (Deployment), `batch/v1` (Job) |
| `kind` | You | `Pod`, `Deployment`, `Service` |
| `metadata` | You (Kubernetes adds more: uid, creationTimestamp, ...) | `name`, `namespace`, `labels`, `annotations` |
| `spec` | You | different for each kind |
| `status` | Kubernetes only | `phase: Running`, `podIP`, conditions |

`spec` vs `status` is the desired-state idea from Chapter 1.1, written down: `spec` = what you want, `status` = what is. Not sure which `apiVersion` a kind uses? `kubectl explain <kind>` prints it at the top (Chapter 1.4).

### Labels and selectors

A label is a tag you choose, like a sticky note on each object:

```
 web-dev                web-prod               cache-dev
 app=web                app=web                app=cache
 env=dev                env=prod               env=dev
 tier=frontend          tier=frontend          tier=backend
```

A **selector** picks objects by their labels:

| Selector | Picks |
|---|---|
| `app=web` | web-dev, web-prod |
| `env=dev` | web-dev, cache-dev |
| `app=web,env=dev` (comma = AND) | web-dev |
| `env!=prod` | web-dev, cache-dev |
| `env in (dev,prod)` | all three |
| `tier` (key exists) | all three |

Why this matters so much: Kubernetes objects find each other **through labels**, not names. A Deployment finds "its" Pods with a selector (Chapter 2.3), and a Service sends traffic to every Pod that matches its selector (Chapter 3.1). If the labels don't match, nothing connects.

Label rules: keys and values are short (values up to 63 characters), use letters, numbers, `-`, `_`, `.`. Common keys: `app`, `env`, `tier`, `version`, and the recommended `app.kubernetes.io/name`.

### Annotations

Annotations look like labels but have a different job:

| | Labels | Annotations |
|---|---|---|
| Purpose | Identify and **select** objects | Attach **information** for people and tools |
| Used by selectors | Yes | No |
| Values | Short, restricted characters | Any text, can be long |
| Examples | `app: web`, `env: prod` | `owner: "team-blue@example.com"`, a description, a Git commit, tool settings |

Rule of thumb: if you will ever **filter or connect** by it → label. Otherwise → annotation.

## Hands-on

Create a folder `ch15` and open it in VS Code. Create the files below exactly (use spaces, not tabs).

### Step 1 — Write your first manifest

`web-dev.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-dev
  labels:
    app: web
    env: dev
    tier: frontend
  annotations:
    owner: "team-blue@example.com"
    description: "Demo pod for Chapter 1.5"
spec:
  containers:
    - name: nginx
      image: nginx:1.27-alpine
      ports:
        - containerPort: 80
```

Before applying, let kubectl check it without creating anything:

```powershell
kubectl apply -f web-dev.yaml --dry-run=client
```

<<DRYRUN>>

Now create it:

```powershell
kubectl apply -f web-dev.yaml
```

<<APPLY1>>

### Step 2 — See `spec` and `status` side by side

```powershell
kubectl get pod web-dev -o yaml
```

Trimmed output (your values will differ):

<<GETYAML>>

What to notice:

- `metadata` now has extra fields Kubernetes added: `uid`, `creationTimestamp`, `namespace`, and the annotation `kubectl.kubernetes.io/last-applied-configuration` that `kubectl apply` uses to remember your file.
- `spec` contains your fields plus many **defaults** Kubernetes filled in (`imagePullPolicy`, `restartPolicy`, ...).
- `status` was written entirely by Kubernetes: `phase: Running`, the Pod IP, and more.

### Step 3 — Two more Pods, then labels in action

`web-prod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-prod
  labels:
    app: web
    env: prod
    tier: frontend
spec:
  containers:
    - name: nginx
      image: nginx:1.27-alpine
```

`cache-dev.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: cache-dev
  labels:
    app: cache
    env: dev
    tier: backend
spec:
  containers:
    - name: busybox
      image: busybox:1.37
      command: ["sleep", "3600"]
```

`command: ["sleep", "3600"]` keeps the busybox container alive for an hour (busybox has no long-running program of its own).

Apply the whole folder at once — `-f .` means "every YAML file in this folder":

```powershell
kubectl apply -f .
```

<<APPLYDOT>>

`unchanged` — `web-dev` already matched the file, so nothing happened. That is declarative apply.

Show all labels:

```powershell
kubectl get pods --show-labels
```

<<SHOWLABELS>>

Show chosen labels as columns (`-L`, capital L):

```powershell
kubectl get pods -L app,env
```

<<COLUMNS>>

### Step 4 — Select with `-l`

```powershell
kubectl get pods -l app=web
```

<<SEL1>>

```powershell
kubectl get pods -l app=web,env=dev
```

<<SEL2>>

```powershell
kubectl get pods -l "env!=prod"
```

<<SEL3>>

```powershell
kubectl get pods -l "env in (dev,prod)"
```

<<SEL4>>

Put selectors with `!`, spaces or brackets in double quotes so PowerShell passes them unchanged.

Selectors work with other commands too — for example, delete or show logs for everything that matches. Try:

```powershell
kubectl get pods -l tier=frontend -o name
```

<<SEL5>>

### Step 5 — Change labels from the command line

Add a label:

```powershell
kubectl label pod web-dev version=1.0
```

<<LABELADD>>

Change an existing label (needs `--overwrite`, so you never change one by accident):

```powershell
kubectl label pod web-dev env=staging
kubectl label pod web-dev env=staging --overwrite
```

<<LABELOVER>>

Remove a label (key followed by `-`):

```powershell
kubectl label pod web-dev version-
kubectl get pod web-dev --show-labels
```

<<LABELREM>>

Note: these commands change the live object only. Your `web-dev.yaml` still says `env: dev`. The next `kubectl apply -f web-dev.yaml` puts `env: dev` back. In real work, change the YAML file and apply it, so the file stays the truth.

### Step 6 — Annotations

```powershell
kubectl annotate pod web-dev note="checked by Ashik"
kubectl describe pod web-dev | Select-String -Pattern "Labels|Annotations" -Context 0,4
```

<<ANNOTATE>>

Try selecting by an annotation — it does not work, because selectors only look at labels:

```powershell
kubectl get pods -l owner
```

<<ANNSEL>>

## How it works

- `kubectl apply -f` sends your manifest to the API server. The API server uses `apiVersion` + `kind` to know which schema to validate against, stores `metadata` + `spec` in etcd, and fills in defaults.
- Controllers and the kubelet then work to make the real world match `spec`, and write what they see into `status`.
- Labels are stored in `metadata.labels`. The API server can filter on them very quickly, which is why `-l` works on thousands of objects and why Deployments and Services use label selectors to find Pods.
- Annotations are stored in `metadata.annotations`. The API server stores them but never filters on them. Tools (including kubectl itself, with `last-applied-configuration`) read them.

## Common errors and fixes

| Symptom | Cause | Fix |
|---|---|---|
| `error converting YAML to JSON: yaml: line N: mapping values are not allowed in this context` | Wrong indentation or a missing space after `:` | Check line N and the line above; use 2 spaces; `key: value` with a space |
| `yaml: line N: found character that cannot start any token` | A **tab** character in the file | Replace tabs with spaces (VS Code: bottom bar → "Spaces: 2") |
| `Error from server (BadRequest): ... unknown field "spec.container"` | Typo in a field name (`container` instead of `containers`) | Fix the spelling; check with `kubectl explain pod.spec` |
| `no matches for kind "Deployment" in version "v1"` | Wrong `apiVersion` for that kind | Deployments use `apps/v1`; check with `kubectl explain deployment` |
| `error: 'env' already has a value (dev), and --overwrite is false` | Changing an existing label without `--overwrite` | Add `--overwrite` |
| `-l` returns `No resources found` but the Pods exist | Label typo or case difference (`App` ≠ `app`) | `kubectl get pods --show-labels` and compare |
| A label value like `1.10` or `true` is rejected | YAML turned it into a number/boolean; label values must be strings | Quote it: `version: "1.10"` |

## Cleanup

Delete everything with one selector — every Pod you made has an `env` label:

```powershell
kubectl delete pods -l env
kubectl get pods
```

<<CLEANUP>>

You can also delete the `ch15` folder.

## Recap

- YAML = maps (`key: value`), lists (`- item`) and indentation with **spaces** (2 per level, no tabs).
- Every manifest has `apiVersion`, `kind`, `metadata`, `spec`; Kubernetes adds `status`.
- `spec` = desired state (you), `status` = current state (Kubernetes).
- Labels tag objects; selectors (`-l app=web,env=dev`, `!=`, `in (...)`) pick them. Kubernetes objects connect to each other through labels.
- `kubectl label` adds/changes (`--overwrite`)/removes (`key-`) labels; keep your YAML file as the source of truth.
- Annotations hold extra information for people and tools and cannot be used in selectors.

## Practice

1. Find the YAML mistakes:
   ```yaml
   apiVersion: v1
   kind: pod
   metadata:
   name: test
     labels:
       app:web
   ```
2. Write a selector that picks the Pods that are `tier=frontend` but **not** `env=prod`.
3. Add the label `team=blue` to both `app=web` Pods with **one** command.
4. Should a Git commit hash for a release be a label or an annotation? What about `env=prod`?

<details><summary>Answers</summary>

1. `kind: pod` must be `Pod` (kinds are case-sensitive); `name: test` must be indented under `metadata`; `labels` must be at the same level as `name`; `app:web` needs a space: `app: web`.
2. `kubectl get pods -l "tier=frontend,env!=prod"`
3. `kubectl label pods -l app=web team=blue`
4. The commit hash: an annotation (information, you will not select by it). `env=prod`: a label (you filter and connect by it).

</details>

---

⬅️ Previous: [Chapter 1.4 — kubectl essentials](04-kubectl-essentials.md) · ➡️ Next: [Chapter 2.1 — Pods](../02-workloads/01-pods.md)

---

## 🎬 Recording script

**Target length:** ~16 min · **Format:** screen recording (VS Code + terminal side by side), optional face-cam in intro/outro

### Before you record
- [ ] Clean state: run Cleanup; `kubectl get pods` shows `No resources found in default namespace.`
- [ ] `kubectl config current-context` shows `docker-desktop`.
- [ ] Images pulled in advance: `docker pull nginx:1.27-alpine` and `docker pull busybox:1.37`.
- [ ] Empty folder `ch15` open in VS Code, Red Hat YAML extension installed, "Spaces: 2" in the status bar.
- [ ] A slide/whiteboard with the three labelled "sticky notes" (web-dev, web-prod, cache-dev).
- [ ] Font size ≥ 18 in VS Code and terminal; notifications off.

### Scene 1 — Hook (0:00–0:45)
**On screen:** Face-cam or title card.
**Say:** "Everything you build in Kubernetes is described in YAML files. And everything in Kubernetes finds everything else through labels. If you get YAML and labels right, the rest of the course becomes easy. In this video you will write your first manifest, see the desired and current state inside one object, and learn to tag and select objects with labels."

### Scene 2 — YAML basics (0:45–4:00)
**On screen:** VS Code, a scratch file.
**Say:** "YAML has only a few rules. One: key, colon, space, value. Two: nesting is done with indentation, spaces only, never tabs, two spaces per level. Three: list items start with a dash and a space. Four, the most common shape in Kubernetes: a list of maps. Each dash starts a new item, and the keys under it belong to that item. Five: quotes are usually optional, but quote values that could be misread, like true, or 1.10, which would otherwise become the number 1.1. Comments start with a hash, and three dashes separate several objects in one file."
**Do:** Type the small examples from the lesson; show the YAML extension underlining a wrong indentation.

### Scene 3 — Anatomy of a manifest (4:00–6:30)
**On screen:** `web-dev.yaml` in VS Code.
**Say:** "Every manifest has four top-level fields. apiVersion says which API defines this kind; Pods are in v1, Deployments in apps slash v1. kind is the type of object. metadata says who it is: the name, labels and annotations. And spec is what you want, the desired state. There is a fifth field, status, but you never write it; Kubernetes does."
**Do:** `kubectl apply -f web-dev.yaml --dry-run=client`, then `kubectl apply -f web-dev.yaml`.
**Say:** "Dry run client checks the file without creating anything. Looks good, so now I apply it for real."

### Scene 4 — spec vs status (6:30–8:30)
**Do:** `kubectl get pod web-dev -o yaml`
**Say:** "Here is the object as the cluster stores it. Metadata has new fields Kubernetes added, like the uid and creation time, plus an annotation that kubectl apply uses to remember my file. spec has my fields plus defaults Kubernetes filled in, like the image pull policy. And at the bottom, status: phase Running, the Pod IP. spec is what I want; status is what is. That is the desired state idea from Chapter 1.1, written down."

### Scene 5 — Labels and selectors (8:30–12:00)
**On screen:** The sticky-notes slide, then VS Code with the two new files, then terminal.
**Say:** "Labels are tags you choose. Here are three Pods with labels for app, environment and tier. A selector picks objects by their labels. Why does this matter? A Deployment finds its Pods by labels, and a Service sends traffic to Pods by labels. No matching labels, no connection."
**Do:** Create `web-prod.yaml` and `cache-dev.yaml`; `kubectl apply -f .`; `kubectl get pods --show-labels`; `kubectl get pods -L app,env`.
**Say:** "Apply dot applies every file in the folder. web-dev says unchanged, because it already matches its file. Show labels lists all labels; capital L shows chosen labels as columns."
**Do:** `kubectl get pods -l app=web`, `-l app=web,env=dev`, `-l "env!=prod"`, `-l "env in (dev,prod)"`.
**Say:** "Lower-case l selects. A comma means AND. Not-equal and in work too. In PowerShell, put these in double quotes."

### Scene 6 — Changing labels and annotations (12:00–14:30)
**Do:** `kubectl label pod web-dev version=1.0`; `kubectl label pod web-dev env=staging` (error); again with `--overwrite`; `kubectl label pod web-dev version-`; `kubectl get pod web-dev --show-labels`.
**Say:** "kubectl label adds a label. Changing an existing one fails on purpose, unless I add dash dash overwrite. A key with a minus at the end removes it. Remember, this only changes the live object; my YAML file still says env dev. In real work, change the file and apply it."
**Do:** `kubectl annotate pod web-dev note="checked by Ashik"`; the `describe ... Select-String` command; `kubectl get pods -l owner`.
**Say:** "Annotations are notes for people and tools: an owner, a description, a commit hash. They can be long, but you cannot select by them. Selecting by owner finds nothing, because owner is an annotation, not a label. Rule of thumb: if you will ever filter or connect by it, it is a label."

### Scene 7 — Cleanup (14:30–15:15)
**Do:** `kubectl delete pods -l env`, `kubectl get pods`.
**Say:** "Selectors are great for cleanup too: delete every Pod that has an env label. Clean."

### Final scene — Recap & next chapter (15:15–16:00)
**Say:** "Recap: YAML is maps, lists and indentation with spaces. Every manifest has apiVersion, kind, metadata and spec, and Kubernetes adds status. Labels tag objects, selectors pick them, and annotations hold notes. That completes Section 1. In the next section we start with workloads, and the first chapter is Pods: the smallest thing Kubernetes runs. See you there."

### Editing notes
- Zoom on the indentation in VS Code; consider showing whitespace (View → Render Whitespace) in Scene 2.
- In Scene 4, split-screen the YAML file and the `-o yaml` output; highlight `spec` in one color and `status` in another.
- Show the sticky-notes slide again next to each selector result.
- Cut image pull waiting time.
