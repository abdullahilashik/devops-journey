# Chapter 4.4 — Namespaces and resource quotas

> **Section:** 4 — Configuration · **Lesson time:** ~40 min · **Video length:** ~18 min
> **Prerequisites:** Chapter 4.3 (Resource requests and limits)
> **Tested:** ✅ Docker Desktop Kubernetes v1.36.1 on Windows 11, 2026-12-07

## What you'll build / learn

- Understand what a namespace separates — and what it does **not**.
- Know the built-in namespaces and work in any namespace with `-n`.
- Learn how to change the default namespace of your kubectl context.
- Put a **ResourceQuota** (a budget) and a **LimitRange** (default sizes) on a namespace, and watch Kubernetes enforce them.

## Key terms

| Term | Meaning |
|---|---|
| Namespace | A named group inside one cluster. Most objects (pods, services, ConfigMaps, ...) live in exactly one namespace. |
| Namespaced object | An object that belongs to a namespace (Pod, Deployment, Service, Secret, ...). |
| Cluster-scoped object | An object that belongs to the whole cluster, not a namespace (Node, PersistentVolume, Namespace itself, ClusterRole, StorageClass). |
| `-n` / `--namespace` | kubectl flag to run a command in a given namespace. `-A` / `--all-namespaces` means all of them. |
| kubeconfig | The file (`%USERPROFILE%\.kube\config`) where kubectl keeps clusters, users and contexts. |
| Context | A named combination of cluster + user + default namespace in kubeconfig. Ours is `docker-desktop`. |
| ResourceQuota | A per-namespace budget: total CPU, memory, number of pods, etc. that all objects in the namespace may use together. |
| LimitRange | Per-namespace rules for **each** container: default requests/limits and min/max values. |
| Admission | The step in the API server, after you send an object and before it is saved, where rules like quotas are checked. |

## Concepts

### What a namespace isolates — and what it doesn't

Think of a cluster as an office building and namespaces as rooms. Teams or environments (`dev`, `test`, `team-a`) each get a room.

```
                     cluster
 +------------------------------------------------------+
 |  namespace: dev            namespace: test           |
 |  +-----------------+       +-----------------+       |
 |  | deploy: web     |       | deploy: web     |  <- same name OK
 |  | svc: web        |       | svc: web        |       |
 |  | quota: small    |       | quota: bigger   |       |
 |  +-----------------+       +-----------------+       |
 |                                                      |
 |  cluster-scoped: nodes, PersistentVolumes,           |
 |  StorageClasses, namespaces, ClusterRoles            |
 +------------------------------------------------------+
```

**Namespaces DO give you:**
- **Names**: two objects can have the same name in different namespaces.
- **Scope for policies**: ResourceQuota, LimitRange, RBAC permissions (Chapter 7.1) and Pod Security labels (Chapter 7.2) apply per namespace.
- **Easy cleanup**: deleting a namespace deletes everything in it.

**Namespaces do NOT give you:**
- **Network isolation**: by default a pod in `dev` can still reach a service in `test` using its DNS name `web.test.svc.cluster.local` (Chapter 3.3). Blocking that needs NetworkPolicies.
- **Node isolation**: pods from all namespaces share the same nodes, CPU and memory (unless you add quotas).
- **Isolation of cluster-scoped objects**: nodes, PersistentVolumes, StorageClasses are shared by everyone.

A namespace is an organising and policy boundary, not a security wall by itself.

### Built-in namespaces

| Namespace | What lives there |
|---|---|
| `default` | Where your objects go when you don't say a namespace. |
| `kube-system` | Kubernetes' own components (DNS, kube-proxy, API server, ...). Don't touch. |
| `kube-public` | Readable by everyone, even unauthenticated users. Almost empty. |
| `kube-node-lease` | Small "heartbeat" objects that show each node is alive. |

Docker Desktop also adds `local-path-storage` (the storage provisioner from Chapter 6.3).

### ResourceQuota vs LimitRange

| | ResourceQuota | LimitRange |
|---|---|---|
| Applies to | the **total** of the namespace | **each** container (or pod) |
| Example | "this namespace may use at most 500m CPU requests and 3 pods in total" | "each container gets 100m CPU by default and may not ask for more than 500m" |
| When a rule is broken | the new object is **rejected** | the new object is **rejected**, or defaults are **filled in** |

They work best together: a quota on CPU/memory forces every pod to declare requests/limits, and a LimitRange fills those in for pods that forget.

## Hands-on

Use a new chapter folder or the same one as before.

### Step 1 — Look at the namespaces you already have

```powershell
kubectl get namespaces
kubectl get pods -n kube-system
```

@@NS1@@

Every command so far ran in `default`, because we never said otherwise. `kube-system` holds the cluster's own components.

Is an object namespaced or not? Ask the API:

```powershell
kubectl api-resources --namespaced=false
```

@@APIRES@@

### Step 2 — Create a namespace and work in it with `-n`

```powershell
kubectl create namespace dev
kubectl create deployment web --image=nginx:1.27-alpine -n dev
kubectl get deployments
kubectl get deployments -n dev
kubectl get deployments -A
```

@@NS2@@

`kubectl get deployments` without `-n` looks in `default` and finds nothing. With `-n dev` it finds `web`. `-A` lists every namespace.

You can also write the namespace inside a YAML file under `metadata.namespace: dev`. If you don't, `kubectl apply -f file.yaml -n dev` puts it in `dev`.

### Step 3 — Switch your default namespace (know the command)

Typing `-n dev` every time gets old. You can change the **default namespace of your current context**:

```powershell
kubectl config set-context --current --namespace=dev
kubectl config view --minify -o jsonpath="{..namespace}"
```

What this does: it edits your kubeconfig file and sets `namespace: dev` on the `docker-desktop` context. From now on, every kubectl command without `-n` uses `dev`. The second command prints the namespace currently set (`dev`). To go back:

```powershell
kubectl config set-context --current --namespace=default
```

Be careful: forgetting which namespace you are in is a classic mistake ("where did my pods go?"). In this course we keep `default` as the default and use `-n`, so the commands in every chapter work as written. (This step was not run on the lab cluster, because the cluster was shared during testing; the command is the standard documented one.)

### Step 4 — Put a ResourceQuota on the namespace

Create `quota.yaml`:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: dev-quota
spec:
  hard:
    pods: "3"                 # at most 3 pods in the namespace
    requests.cpu: "500m"      # sum of all CPU requests
    requests.memory: "256Mi"
    limits.cpu: "1"           # sum of all CPU limits
    limits.memory: "512Mi"
```

```powershell
kubectl apply -f quota.yaml -n dev
kubectl describe resourcequota dev-quota -n dev
```

@@Q1@@

`Used` is 0 even though `web` is running. Look at why in the next step.

### Step 5 — See the quota block a pod without resources

The quota limits CPU and memory, so Kubernetes now **requires** every new pod in `dev` to declare requests and limits. Our `web` pod has none. Ask the Deployment to make a new pod and see what happens:

```powershell
kubectl rollout restart deployment/web -n dev
kubectl get pods -n dev
kubectl get events -n dev --field-selector reason=FailedCreate
```

@@Q2@@

The old pod keeps running (it existed before the quota), but the new pod is **rejected at admission**: `must specify limits.cpu ... requests.memory`. The Deployment is stuck until we fix it.

### Step 6 — Add a LimitRange to fill in defaults

Create `limitrange.yaml`:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: dev-defaults
spec:
  limits:
    - type: Container
      defaultRequest:         # used when a container has no requests
        cpu: "100m"
        memory: "64Mi"
      default:                # used when a container has no limits
        cpu: "200m"
        memory: "128Mi"
      max:                    # no container may ask for more
        cpu: "500m"
        memory: "256Mi"
```

```powershell
kubectl apply -f limitrange.yaml -n dev
kubectl rollout restart deployment/web -n dev
kubectl rollout status deployment/web -n dev
kubectl get pods -n dev
kubectl get pod -n dev -l app=web -o jsonpath="{.items[0].spec.containers[0].resources}"
```

@@LR1@@

The pod spec in the Deployment still has no resources, but the LimitRange **filled them in** at admission. A rollout restart was needed because the ReplicaSet controller had backed off after the failures.

### Step 7 — Hit the quota

Scale to 5 replicas. The quota allows 3 pods and 500m CPU requests (5 × 100m = 500m would fit CPU, but not the pod count):

```powershell
kubectl scale deployment web --replicas=5 -n dev
kubectl get pods -n dev
kubectl describe resourcequota dev-quota -n dev
kubectl get events -n dev --field-selector reason=FailedCreate
```

@@Q3@@

Only 3 pods exist. The quota shows `pods 3/3`, and the ReplicaSet reports `exceeded quota`. The Deployment shows `3/5` ready and keeps trying; if you delete the quota or raise it, the missing pods are created.

Also try the LimitRange `max`. Create `greedy-pod.yaml`, a pod that asks for a 2-CPU limit:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: greedy
spec:
  containers:
    - name: app
      image: nginx:1.27-alpine
      resources:
        limits:
          cpu: "2"
```

```powershell
kubectl apply -f greedy-pod.yaml -n dev
```

@@LR2@@

## How it works

1. Every create or update goes through the API server's **admission** step before it is saved.
2. The **LimitRanger** admission plugin runs first: it fills in default requests/limits from the namespace's LimitRange and rejects containers outside min/max.
3. The **ResourceQuota** admission plugin then adds the new pod's requests/limits to the namespace's current `Used` and rejects the pod if any `hard` value would be exceeded.
4. A rejected pod is never stored, so it never shows up in `kubectl get pods` — the error is in the events of the object that tried to create it (the ReplicaSet).
5. Existing pods are not touched when you add a quota or LimitRange; the rules apply to new objects only.
6. Deleting a namespace deletes every namespaced object inside it, then the namespace itself (status `Terminating` for a moment).

## Common errors and fixes

| Symptom | Cause | Fix |
|---|---|---|
| "My pods disappeared!" | You're looking in the wrong namespace. | `kubectl get pods -A`, or check `kubectl config view --minify` for the context's namespace. |
| `forbidden: failed quota: ... must specify limits.cpu ...` | Namespace has a CPU/memory quota and the pod has no requests/limits. | Add `resources` to the pod, or add a LimitRange with defaults. |
| Deployment shows fewer ready pods than replicas, events say `exceeded quota` | Namespace budget used up. | Lower replicas/requests or raise the quota. |
| `maximum cpu usage per Container is 500m, but limit is 2` | LimitRange `max` exceeded. | Ask for less, or change the LimitRange. |
| Namespace stuck in `Terminating` | Some object inside has a finalizer that cannot finish. | `kubectl get all -n <ns>` and check what is left; wait or fix that object. |
| Pod in `dev` can still reach a service in `test` | Namespaces don't isolate the network. | Use NetworkPolicies (outside this course's scope). |

## Cleanup

Deleting the namespace removes the Deployment, pods, quota and LimitRange in one go:

```powershell
kubectl delete namespace dev
kubectl get namespaces
```

@@CLEAN@@

If you ran Step 3, make sure your context is back on `default`:

```powershell
kubectl config set-context --current --namespace=default
```

## Recap

- A namespace groups objects: same names allowed in different namespaces, and policies apply per namespace.
- Namespaces do not isolate the network, the nodes, or cluster-scoped objects.
- Built-in: `default`, `kube-system`, `kube-public`, `kube-node-lease`.
- Use `-n <ns>` for one command, `-A` for all; `kubectl config set-context --current --namespace=<ns>` changes your default.
- ResourceQuota = total budget per namespace; LimitRange = defaults and min/max per container.
- With a CPU/memory quota, pods must declare resources — a LimitRange can fill them in.
- `kubectl delete namespace` removes everything inside it.

## Practice

1. Create namespace `test`, deploy `web` there too, and prove the two `web` Deployments are separate objects.
2. Write a ResourceQuota that allows at most 2 Services and 5 ConfigMaps in a namespace (hint: `services`, `configmaps`).
3. A pod in namespace `dev` wants to call service `api` in namespace `test`. What DNS name does it use, and does the namespace block it?

<details><summary>Answers</summary>

1. `kubectl create namespace test`, `kubectl create deployment web --image=nginx:1.27-alpine -n test`, then `kubectl get deployments -A` shows `web` twice, once per namespace.
2. `spec.hard: {services: "2", configmaps: "5"}` in a `kind: ResourceQuota`.
3. `api.test` (or `api.test.svc.cluster.local`). No — namespaces do not block network traffic by default.

</details>

---

⬅️ Previous: [Chapter 4.3 — Resource requests and limits](03-resource-requests-and-limits.md) · ➡️ Next: [Chapter 5.1 — Liveness, readiness and startup probes](../05-health-and-autoscaling/01-liveness-readiness-startup-probes.md)

---

## 🎬 Recording script

**Target length:** ~18 min · **Format:** screen recording (terminal + VS Code), optional face-cam in intro/outro

### Before you record
- [ ] `kubectl get namespaces` shows no `dev` namespace (run Cleanup if needed).
- [ ] `kubectl config current-context` shows `docker-desktop`, and `kubectl config view --minify -o jsonpath="{..namespace}"` prints nothing or `default`.
- [ ] `quota.yaml`, `limitrange.yaml` and `greedy-pod.yaml` ready in VS Code.
- [ ] Terminal font size 18 or more, notifications off.

### Scene 1 — Hook (0:00–1:00)
**On screen:** face-cam.
**Say:** "Until now we've put everything into one big shared space. In a real company, many teams and environments share one cluster. How do you keep the dev team's experiments from clashing with production — and stop one team from eating all the CPU? The answer is namespaces, plus two guard rails: resource quotas and limit ranges. Let's set them up and watch Kubernetes enforce them."

### Scene 2 — What a namespace is (1:00–3:30)
**On screen:** the namespace diagram.
**Say:** "A namespace is a named group inside a cluster. Think of the cluster as an office building, and namespaces as rooms. Inside a room, names must be unique, but two rooms can both have a Deployment called web. Policies — quotas, permissions, security rules — are attached to rooms. And deleting a room throws away everything in it. But be clear about what a namespace does not do. It does not block network traffic: a pod in dev can call a service in test. It does not give you separate machines. And some objects, like nodes and PersistentVolumes, belong to the whole building — we call those cluster-scoped."

### Scene 3 — Built-in namespaces and -n (3:30–6:30)
**On screen:** terminal.
**Do:** `kubectl get namespaces`, `kubectl get pods -n kube-system`
**Say:** "default is where everything went so far. kube-system holds Kubernetes' own parts — look but don't touch. kube-public and kube-node-lease are small helpers."
**Do:** `kubectl api-resources --namespaced=false`
**Say:** "This lists the cluster-scoped kinds. Now let's make our own room."
**Do:** `kubectl create namespace dev`, `kubectl create deployment web --image=nginx:1.27-alpine -n dev`, `kubectl get deployments`, `kubectl get deployments -n dev`, `kubectl get deployments -A`
**Say:** "Without dash n, kubectl looks in default and finds nothing. With dash n dev, there's our web. Dash capital A shows all namespaces."

### Scene 4 — Switching the default namespace (6:30–8:00)
**On screen:** terminal.
**Say:** "If you work in one namespace all day, you can make it your default. Your kubeconfig file stores contexts — a context is a cluster, a user and a default namespace together. This command sets the namespace on your current context."
**Do:** `kubectl config set-context --current --namespace=dev`, `kubectl config view --minify -o jsonpath="{..namespace}"`, `kubectl get deployments`, then `kubectl config set-context --current --namespace=default`
**Say:** "Now plain get deployments shows web. Handy — but it's also the number one cause of 'where did my pods go'. I'll switch back to default, and in this course we'll stay explicit with dash n."

### Scene 5 — ResourceQuota (8:00–11:30)
**On screen:** `quota.yaml`, then terminal.
**Say:** "A ResourceQuota is a budget for the whole namespace. This one says: at most three pods, half a CPU of requests, 256 mebibytes of memory requests, and some limits."
**Do:** `kubectl apply -f quota.yaml -n dev`, `kubectl describe resourcequota dev-quota -n dev`
**Say:** "Used is zero, even though web is running. That pod has no requests, so it counts as nothing. Watch what happens when the Deployment needs a new pod."
**Do:** `kubectl rollout restart deployment/web -n dev`, `kubectl get pods -n dev`, the events command.
**Say:** "Rejected: must specify limits and requests. Once a namespace has a CPU or memory quota, every new pod must declare its resources. The rejection happens at admission — the check inside the API server before an object is saved — so the pod never exists. The error lives in the events of the ReplicaSet."

### Scene 6 — LimitRange (11:30–14:00)
**On screen:** `limitrange.yaml`, then terminal.
**Say:** "Instead of fixing every manifest, we give the namespace defaults with a LimitRange. It works per container: defaultRequest and default fill in what's missing, and max sets a ceiling."
**Do:** apply it, `kubectl rollout restart deployment/web -n dev`, `kubectl rollout status ...`, `kubectl get pods -n dev`, the jsonpath resources command.
**Say:** "Our YAML still has no resources, but the pod got 100m and 64 mebibytes requested, filled in at admission."

### Scene 7 — Hitting the budget (14:00–16:30)
**On screen:** terminal.
**Do:** `kubectl scale deployment web --replicas=5 -n dev`, `kubectl get pods -n dev`, `kubectl describe resourcequota dev-quota -n dev`, the events command.
**Say:** "I asked for five. I got three. The quota says pods three of three, and the events say exceeded quota. The Deployment keeps trying, and the moment budget frees up, the rest are created. And the LimitRange max works too —"
**Do:** show `greedy-pod.yaml`, then `kubectl apply -f greedy-pod.yaml -n dev`.
**Say:** "— a container asking for two CPUs is refused, because max is 500m."

### Scene 8 — Cleanup (16:30–17:15)
**Do:** `kubectl delete namespace dev`, `kubectl get namespaces`
**Say:** "One command deletes the namespace and everything in it: Deployment, pods, quota, limit range."

### Final scene — Recap & next chapter (17:15–18:00)
**Say:** "Recap. Namespaces group objects and carry policies, but they don't isolate the network. Use dash n, or set your context's default namespace. A ResourceQuota is the namespace's total budget. A LimitRange sets defaults and limits per container. That wraps up Section 4 on configuration. In Section 5 we keep apps healthy, starting with Chapter 5.1: liveness, readiness and startup probes."

### Editing notes
- Zoom on the `must specify limits.cpu ...` event (Scene 5) and the `exceeded quota` event (Scene 7).
- Highlight `Used` vs `Hard` columns in the quota describe output.
- Add a caption in Scene 4: "Remember to switch back!".
- Cut the wait in `kubectl delete namespace`.
