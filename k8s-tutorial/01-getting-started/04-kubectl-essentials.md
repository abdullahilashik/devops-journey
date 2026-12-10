# Chapter 1.4 — kubectl essentials

> **Section:** 1 — Getting Started · **Lesson time:** ~45 min · **Video length:** ~18 min
> **Prerequisites:** Chapters 1.1–1.3 (lab working, `kubectl get nodes` shows `Ready`)
> **Tested:** ✅ Docker Desktop Kubernetes v1.36.1 on Windows 11, 2026-12-07

## What you'll build / learn

- The kubectl commands you will use every day: `get`, `describe`, `logs`, `exec`, `apply`, `delete`, `explain`.
- Output formats: `-o wide`, `-o yaml`, `-o name`.
- The difference between **imperative** and **declarative** work — and why we mostly use `apply`.
- How to generate a correct YAML file in seconds with `--dry-run=client -o yaml`.
- How kubectl knows which cluster and namespace to use (contexts).

## Key terms

| Term | Meaning |
|---|---|
| kubectl | The command-line client for Kubernetes. Every command is turned into an HTTPS request to the API server. |
| Resource / resource type | A kind of object kubectl can work with: `pods`, `deployments`, `services`, `nodes`, ... |
| Short name | An abbreviation for a resource type: `po` = pods, `deploy` = deployments, `svc` = services, `ns` = namespaces, `no` = nodes. |
| Imperative | You tell kubectl **what to do now**: "create this", "scale that" (`kubectl create`, `kubectl run`, `kubectl scale`). |
| Declarative | You give kubectl a **file describing the result** and it works out what to change (`kubectl apply -f`). |
| Manifest | A YAML file that describes objects (Chapter 1.5 covers the format). |
| Dry run | Run a command without changing the cluster. `--dry-run=client` = kubectl only checks/prints locally. |
| Event | A short message a component writes about an object (`Scheduled`, `Pulled`, `Failed`, ...). |
| Namespace | A named group of objects inside a cluster. Without `-n`, kubectl uses `default` (Chapter 4.4). |
| Context | A saved combination of cluster + user + default namespace in your kubeconfig file (Chapter 1.3). |

## Concepts

### The shape of every kubectl command

```
kubectl  <verb>     <resource type>  [name]   [flags]
kubectl  get        pods             web      -o wide
kubectl  describe   deployment       hello
kubectl  delete     -f web.yaml
kubectl  logs       web              --tail 5
```

The type can be singular, plural or short: `pod`, `pods` and `po` all work. `kubectl get pod/web` (type/name) also works.

### The daily commands

| Command | Question it answers |
|---|---|
| `kubectl get` | What exists, and is it OK? (one line per object) |
| `kubectl describe` | Tell me everything about this one object, **including recent events**. (First stop when something is wrong.) |
| `kubectl logs` | What did the container print? |
| `kubectl exec` | Run a command inside a running container. |
| `kubectl apply -f` | Make the cluster match this file. |
| `kubectl delete` | Remove objects (by name, by file, or by label). |
| `kubectl explain` | What fields does this resource have, and what do they mean? (Built-in documentation.) |

### Imperative vs declarative

| | Imperative | Declarative |
|---|---|---|
| Example | `kubectl create deployment web --image=nginx:1.27-alpine` | `kubectl apply -f web.yaml` |
| You say | "Do this now." | "This is how it should be." |
| Run twice | Error: `already exists` | Fine: `unchanged` |
| Change later | Another command (`scale`, `set image`, ...) | Edit the file, `apply` again |
| History / review | Lost in your shell history | Files can live in Git and be reviewed |
| Good for | Quick tests, learning, generating YAML | Real work, teams, CI/CD (continuous integration / delivery pipelines such as Jenkins) |

The professional habit: **use imperative commands to generate YAML, then work declaratively with the file.** `--dry-run=client -o yaml` is the bridge between the two.

## Hands-on

Create a folder `ch14` and open a PowerShell window in it.

### Step 1 — `get` and output formats

```powershell
kubectl get nodes
kubectl get pods
```

<<GET1>>

Start something to look at, imperatively:

```powershell
kubectl create deployment web --image=nginx:1.27-alpine --replicas=2
kubectl get deployments
kubectl get pods
```

<<GET2>>

More columns with `-o wide` (Pod IP and node):

```powershell
kubectl get pods -o wide
```

<<WIDE>>

Just names with `-o name` (handy in scripts):

```powershell
kubectl get pods -o name
```

<<ONAME>>

The full object with `-o yaml` (long — here trimmed):

```powershell
kubectl get deployment web -o yaml
```

<<OYAML>>

Several types at once, and short names:

```powershell
kubectl get deploy,po
```

<<MULTI>>

Other useful flags: `-A` (all namespaces), `-n kube-system` (one namespace), `--show-labels`, `-w` (watch for changes; press Ctrl+C to stop). `kubectl api-resources` lists every resource type with its short name.

### Step 2 — `describe`: the first stop when something is wrong

Copy one Pod name from your output:

```powershell
kubectl describe pod web-6b79cd5dbf-2xk7q
```

<<DESCRIBE>>

Read it top to bottom: who/where (Node, IP, Labels), what (Containers, Image, State), and at the bottom **Events** — the story of the Pod. When a Pod is not Running, the reason is almost always in Events.

Deliberately break something to see this:

```powershell
kubectl run broken --image=nginx:9.99-doesnotexist
kubectl get pod broken
kubectl describe pod broken | Select-String -Pattern "Warning|Failed" | Select-Object -First 3
```

<<BROKEN>>

`describe` tells you exactly why: the image tag does not exist. Delete it:

```powershell
kubectl delete pod broken
```

### Step 3 — `logs`

```powershell
kubectl logs deployment/web --tail 5
```

<<LOGS>>

`deployment/web` picks one of its Pods for you. Useful flags: `--tail N` (last N lines), `-f` (follow live output; Ctrl+C to stop), `--previous` (logs of the container **before** it last crashed — very useful later), `-c <name>` (choose a container when a Pod has several).

### Step 4 — `exec`: run a command inside a container

One command:

```powershell
kubectl exec deployment/web -- nginx -v
```

<<EXEC1>>

Everything after `--` is the command to run inside the container.

An interactive shell (`-it` = interactive + terminal; Alpine images have `sh`, not `bash`):

```powershell
kubectl exec -it deployment/web -- sh
```

Inside the container, try:

```
/ # hostname
/ # wget -qO- localhost | head -4
/ # exit
```

<<EXEC2>>

The hostname is the Pod name. You are inside the Pod.

### Step 5 — Generate YAML with `--dry-run=client -o yaml`

Writing YAML from scratch is slow and error-prone. Let kubectl write it:

```powershell
kubectl create deployment api --image=nginx:1.27-alpine --replicas=3 --dry-run=client -o yaml
```

<<DRYRUN>>

Nothing was created (`--dry-run=client`); kubectl only printed the YAML. Save it to a file:

```powershell
kubectl create deployment api --image=nginx:1.27-alpine --replicas=3 --dry-run=client -o yaml | Out-File -Encoding ascii api.yaml
```

`Out-File -Encoding ascii` is important in PowerShell 5.1: plain `>` writes UTF-16, which some tools cannot read. (Or copy the output into a new file in VS Code.) You can delete the empty lines `creationTimestamp: null`, `resources: {}`, `strategy: {}` and `status: {}` to keep the file tidy — they are harmless.

The same trick works for other kinds, for example a Pod: `kubectl run test --image=busybox:1.37 --dry-run=client -o yaml`.

### Step 6 — `apply`: declarative work

```powershell
kubectl apply -f api.yaml
```

<<APPLY1>>

Run it again without changes:

```powershell
kubectl apply -f api.yaml
```

<<APPLY2>>

`unchanged` — the cluster already matches the file. Now open `api.yaml` in VS Code, change `replicas: 3` to `replicas: 1`, save, and apply again:

```powershell
kubectl apply -f api.yaml
kubectl get deployment api
```

<<APPLY3>>

Compare with the imperative way:

```powershell
kubectl create deployment web --image=nginx:1.27-alpine
```

<<CREATEAGAIN>>

Imperative `create` refuses to run twice. Declarative `apply` can run any number of times; it only changes what is different. Before applying a changed file you can preview the difference with `kubectl diff -f api.yaml`.

### Step 7 — `explain`: documentation in your terminal

What is the `replicas` field?

```powershell
kubectl explain deployment.spec.replicas
```

<<EXPLAIN1>>

What fields does a container have? Go down the tree with dots:

```powershell
kubectl explain pod.spec.containers.image
```

<<EXPLAIN2>>

`kubectl explain deployment` also prints the correct `apiVersion` (`apps/v1`) at the top. Use `--recursive` to see the whole field tree.

### Step 8 — `delete`

Three ways to delete:

```powershell
kubectl delete -f api.yaml                 # everything defined in the file
kubectl delete deployment web              # by type and name
kubectl get deployments,pods
```

<<DELETE>>

The third way, by label (`kubectl delete pods -l app=web`), comes in Chapter 1.5. Deleting a Deployment also deletes its Pods. Deleting only a Pod of a Deployment does not help — it comes back (Chapter 1.1).

### Step 9 — Contexts and namespaces

```powershell
kubectl config current-context
kubectl config get-contexts
```

<<CONTEXT>>

The `NAMESPACE` column is empty, so kubectl uses the `default` namespace. To look into another namespace for one command, add `-n`:

```powershell
kubectl get pods -n kube-system
```

Good habit: run `kubectl config current-context` before any command that changes or deletes things. At work you may have test **and** production clusters in the same kubeconfig; this one check prevents disasters. Switch with `kubectl config use-context <name>`. (You will see how to change the default namespace of a context in Chapter 4.4.)

## How it works

- kubectl reads your kubeconfig (`C:\Users\<you>\.kube\config`), takes the **current context**, and sends HTTPS requests to that cluster's API server. Add `-v=6` to any command to see the requests, for example `kubectl get pods -v=6`.
- `get`, `describe`, `logs` and `explain` only **read**. `logs` and `exec` go API server → kubelet on the node → container runtime.
- `create` sends "create this object" — it fails if the name exists. `apply` sends your whole desired state; the API server compares it with the stored object and changes only the differences. That is why `apply` can be repeated.
- `--dry-run=client` stops inside kubectl: nothing is sent to be saved.
- `explain` reads the API's own schema from the server, so it always matches your cluster's version.

## Common errors and fixes

| Symptom | Cause | Fix |
|---|---|---|
| `error: the server doesn't have a resource type "pod2"` | Typo in the resource type | `kubectl api-resources` lists valid names |
| `Error from server (NotFound): pods "web" not found` | Wrong name, or the object is in another namespace | `kubectl get pods -A` to search all namespaces |
| `Error from server (AlreadyExists): deployments.apps "web" already exists` | Imperative `create` run twice | Use `kubectl apply -f`, or delete first |
| `error: you must specify at least one command for the container` / exec runs the wrong thing | Missing `--` before the command | `kubectl exec <pod> -- <command>` |
| `exec: "bash": executable file not found` | Small images (Alpine, busybox) have no bash | Use `sh` |
| `error: error parsing api.yaml: ... invalid character` or apply complains about the file encoding | File written with PowerShell `>` (UTF-16) | Write with `Out-File -Encoding ascii` or save the file as UTF-8 in VS Code |
| Pod shows `ErrImagePull` / `ImagePullBackOff` | Image name or tag wrong (or private) | `kubectl describe pod <name>` → Events show the exact reason |
| Command did something on the wrong cluster | Wrong current context | `kubectl config current-context` first, always |

## Cleanup

Step 8 already removed the Deployments. Check:

```powershell
kubectl get all
```

<<CLEANUP>>

Only the built-in `kubernetes` Service is left. Delete the `ch14` folder if you like.

## Recap

- `kubectl <verb> <type> [name] [flags]` — singular, plural and short names all work.
- `get` lists, `describe` explains (read Events!), `logs` shows output, `exec` runs commands inside, `explain` documents fields.
- `-o wide` for more columns, `-o yaml` for the full object, `-o name` for scripts.
- Imperative (`create`, `run`, `scale`) is quick; declarative (`apply -f`) is repeatable and belongs in Git.
- `--dry-run=client -o yaml` generates correct YAML for you.
- `delete` works by name, by file or by label; deleting a Deployment deletes its Pods.
- Always check `kubectl config current-context` before changing things.

## Practice

1. Generate the YAML for a Pod named `tools` using image `busybox:1.37` that runs `sleep 3600`, save it to `tools.yaml`, and apply it. (Hint: `kubectl run ... --dry-run=client -o yaml -- sleep 3600`.)
2. Run `hostname` inside `tools` without opening a shell.
3. Use `kubectl explain` to find what `restartPolicy` of a Pod means and which values it accepts.
4. Delete `tools` using the file.

<details><summary>Answers</summary>

1. `kubectl run tools --image=busybox:1.37 --dry-run=client -o yaml -- sleep 3600 | Out-File -Encoding ascii tools.yaml`, then `kubectl apply -f tools.yaml`.
2. `kubectl exec tools -- hostname` → prints `tools`.
3. `kubectl explain pod.spec.restartPolicy` — it controls what the kubelet does when a container exits; values `Always`, `OnFailure`, `Never` (default `Always`).
4. `kubectl delete -f tools.yaml`.

</details>

---

⬅️ Previous: [Chapter 1.3 — Lab setup: Kubernetes on Docker Desktop](03-lab-setup.md) · ➡️ Next: [Chapter 1.5 — YAML manifests, labels and selectors](05-yaml-manifests-labels-selectors.md)

---

## 🎬 Recording script

**Target length:** ~18 min · **Format:** screen recording (terminal + VS Code), optional face-cam in intro/outro

### Before you record
- [ ] Clean state: `kubectl get all` shows only `service/kubernetes`.
- [ ] `kubectl config current-context` shows `docker-desktop`.
- [ ] `docker pull nginx:1.27-alpine` done beforehand.
- [ ] Empty folder `ch14` open in VS Code and a PowerShell window in that folder.
- [ ] Font size ≥ 18; terminal wide enough for `-o wide`; notifications off.

### Scene 1 — Hook (0:00–0:45)
**On screen:** Face-cam or title card.
**Say:** "kubectl is your remote control for Kubernetes. You will type it hundreds of times a day. The good news: you only need about ten commands to do almost everything. In this video you learn those commands, the trick professionals use to write YAML in seconds, and the one check that saves you from deleting things on the wrong cluster."

### Scene 2 — Command shape and get (0:45–4:00)
**On screen:** Terminal.
**Say:** "Every kubectl command has the same shape: kubectl, a verb, a resource type, maybe a name, and flags. Let me start something to look at."
**Do:** `kubectl create deployment web --image=nginx:1.27-alpine --replicas=2`, `kubectl get deployments`, `kubectl get pods`, `kubectl get pods -o wide`, `kubectl get pods -o name`, `kubectl get deployment web -o yaml`, `kubectl get deploy,po`.
**Say:** "get lists objects, one line each. Dash o wide adds the Pod IP and node. Dash o name gives just names, nice for scripts. Dash o yaml shows the complete object as the cluster stores it. And you can ask for several types at once, with short names: deploy for deployments, po for pods."

### Scene 3 — describe and a broken Pod (4:00–7:00)
**Do:** `kubectl describe pod <one web pod>`
**Say:** "describe tells the whole story of one object. Top: where it runs and its labels. Middle: the containers and their state. Bottom: Events. When something is wrong, the answer is almost always in Events. Let me prove it by breaking something."
**Do:** `kubectl run broken --image=nginx:9.99-doesnotexist`, `kubectl get pod broken`, the `describe ... Select-String` command, `kubectl delete pod broken`.
**Say:** "Status ErrImagePull. describe says exactly why: that image tag does not exist. Always describe first."

### Scene 4 — logs and exec (7:00–9:30)
**Do:** `kubectl logs deployment/web --tail 5`, `kubectl exec deployment/web -- nginx -v`, `kubectl exec -it deployment/web -- sh`, then `hostname`, `wget -qO- localhost | head -4`, `exit`.
**Say:** "logs shows what the container printed. Dash f follows live, dash dash previous shows the logs from before a crash. exec runs a command inside the container; everything after the double dash runs inside. With dash i t I get an interactive shell. Alpine has sh, not bash. The hostname is the Pod name: I am inside the Pod."

### Scene 5 — Imperative vs declarative, and generating YAML (9:30–13:30)
**On screen:** The imperative vs declarative table, then terminal and VS Code.
**Say:** "There are two ways to work. Imperative: you say 'do this now', like kubectl create. Declarative: you hand over a file that says 'this is how it should be', and kubectl apply works out the changes. Real teams work declaratively, with files in Git. But writing YAML by hand is slow. Here is the trick."
**Do:** `kubectl create deployment api --image=nginx:1.27-alpine --replicas=3 --dry-run=client -o yaml`, then the same with `| Out-File -Encoding ascii api.yaml`; open `api.yaml` in VS Code.
**Say:** "Dry run client means nothing is created; kubectl just prints the YAML. I save it with Out-File and encoding ascii, because in Windows PowerShell the normal arrow redirect writes a format some tools cannot read."
**Do:** `kubectl apply -f api.yaml` twice; edit replicas to 1; apply; `kubectl get deployment api`; then `kubectl create deployment web --image=nginx:1.27-alpine`.
**Say:** "Apply creates it. Apply again: unchanged. I change replicas to one in the file and apply: configured, and now one replica. Compare with imperative create: run it twice and it refuses, already exists. That is why we use apply."

### Scene 6 — explain and delete (13:30–15:30)
**Do:** `kubectl explain deployment.spec.replicas`, `kubectl explain pod.spec.containers.image`, `kubectl delete -f api.yaml`, `kubectl delete deployment web`, `kubectl get deployments,pods`.
**Say:** "explain is documentation inside your terminal, always matching your cluster's version. Walk down the fields with dots. To delete, use the same file you applied, or the type and name. Deleting a Deployment deletes its Pods too."

### Scene 7 — Contexts (15:30–17:00)
**Do:** `kubectl config current-context`, `kubectl config get-contexts`, `kubectl get pods -n kube-system`.
**Say:** "Which cluster am I talking to? current-context tells you. At work you may have test and production in the same file. Before you delete anything, check the context. It takes one second and prevents disasters. Without dash n, kubectl uses the default namespace; dash n kube-system looks somewhere else."

### Final scene — Recap & next chapter (17:00–18:00)
**Say:** "Recap: get lists, describe explains, read the Events, logs and exec look inside, explain documents, apply makes the cluster match your file, delete removes. Generate YAML with dry run client dash o yaml, and check your context before changing anything. In the next chapter, YAML manifests, labels and selectors, we read those YAML files line by line and learn how Kubernetes objects find each other with labels. See you there."

### Editing notes
- Show a lower-third with the command shape `kubectl <verb> <type> [name] [flags]` during Scene 2.
- In Scene 3, zoom into the Events section of `describe`; highlight the `Failed` line.
- In Scene 5, split-screen terminal and VS Code when editing `replicas`.
- Cut image pull waiting time.
