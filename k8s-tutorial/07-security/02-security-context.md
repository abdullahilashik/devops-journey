# Chapter 7.2 — Security context

> **Section:** 7 — Security · **Lesson time:** ~40 min · **Video length:** ~16 min
> **Prerequisites:** Chapter 2.1 (Pods), Chapter 4.4 (Namespaces and resource quotas), Chapter 7.1 (ServiceAccounts and RBAC)
> **Tested:** ✅ Docker Desktop Kubernetes v1.36.1 on Windows 11, 2026-12-07

## What you'll build / learn

- See that most containers run as **root** by default — and why that is risky.
- Lock a pod down with a **securityContext**: run as a normal user, read-only filesystem, no privilege escalation, no Linux capabilities.
- Prove each setting works with `id` and a write that fails.
- Turn on **Pod Security Standards** for a namespace with one label, and watch an unsafe pod get rejected.

## Key terms

| Term | Meaning |
|---|---|
| securityContext | Pod or container field with security settings: which user to run as, what the process may do. |
| root / UID 0 | The all-powerful Linux user. A UID (user ID) is the number Linux uses for a user; root is 0. |
| `runAsUser` / `runAsGroup` | Run the container's process as this UID / group ID (GID). |
| `runAsNonRoot` | Refuse to start the container if it would run as UID 0. |
| `readOnlyRootFilesystem` | Make the container's own filesystem read-only. |
| Privilege escalation | A process gaining more rights than its parent (e.g. through `sudo`-like setuid programs). |
| `allowPrivilegeEscalation` | `false` blocks privilege escalation inside the container. |
| Linux capabilities | Root's powers split into small pieces (e.g. `NET_BIND_SERVICE` to use ports below 1024, `CHOWN` to change file owners). |
| `capabilities.drop` | Remove capabilities from the container; `["ALL"]` removes all of them. |
| Container breakout | An attacker escaping from a container to the node. Running as root makes the damage much bigger. |
| Pod Security Standards (PSS) | Three official security levels for pods: `privileged`, `baseline`, `restricted`. |
| Pod Security Admission | The built-in API-server feature that enforces PSS per namespace, controlled by namespace labels. |

## Concepts

### Why bother?

A container is just a Linux process with some walls around it. If the app is hacked, the attacker gets whatever that process has. If it runs as **root** with a **writable** filesystem and all default **capabilities**, the attacker can install tools, change files and has a much better chance of breaking out to the node.

A securityContext removes those powers before anything goes wrong:

```
default container                     hardened container
-----------------                     ------------------
user: root (0)            -->         runAsUser: 1000, runAsNonRoot: true
filesystem: writable      -->         readOnlyRootFilesystem: true (+ a small writable /tmp)
can gain privileges       -->         allowPrivilegeEscalation: false
default capabilities      -->         capabilities: drop ["ALL"]
```

### Pod level vs container level

```yaml
spec:
  securityContext:          # POD level: applies to all containers
    runAsUser: 1000
  containers:
    - name: app
      securityContext:      # CONTAINER level: only this container, wins over pod level
        readOnlyRootFilesystem: true
```

`runAsUser`, `runAsGroup`, `runAsNonRoot` can go at either level. `readOnlyRootFilesystem`, `allowPrivilegeEscalation` and `capabilities` are container-level only.

### Pod Security Standards

Instead of checking every pod by hand, you can tell a namespace which level to require:

| Level | Meaning |
|---|---|
| `privileged` | No restrictions. For system components only. |
| `baseline` | Blocks the obviously dangerous: privileged containers, host network, host paths, ... |
| `restricted` | Hardened best practice: must run as non-root, drop ALL capabilities, no privilege escalation, a seccomp profile. |

You turn it on with a namespace **label** (`pod-security.kubernetes.io/<mode>: <level>`). Modes: `enforce` (reject bad pods), `warn` (accept but warn the user), `audit` (accept but write to the audit log).

## Hands-on

Use your chapter folder (for example `C:\k8s\07-security`).

### Step 1 — By default you are root

Create `root-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: root-pod
spec:
  containers:
    - name: app
      image: busybox:1.37
      command: ["sh", "-c", "sleep 3600"]
```

```powershell
kubectl apply -f root-pod.yaml
kubectl wait --for=condition=Ready pod/root-pod --timeout=60s
kubectl exec root-pod -- id
kubectl exec root-pod -- sh -c "touch /hacked; ls -l /hacked"
```

@@R1@@

UID 0, and it can write anywhere in its filesystem. That is the default for most images.

### Step 2 — A hardened pod

Create `secure-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: secure-pod
spec:
  securityContext:                    # pod level
    runAsUser: 1000
    runAsGroup: 3000
    runAsNonRoot: true
  containers:
    - name: app
      image: busybox:1.37
      command: ["sh", "-c", "sleep 3600"]
      securityContext:                # container level
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: tmp                   # apps often need somewhere to write
          mountPath: /tmp
  volumes:
    - name: tmp
      emptyDir: {}
```

```powershell
kubectl apply -f secure-pod.yaml
kubectl wait --for=condition=Ready pod/secure-pod --timeout=60s
```

@@S2@@

### Step 3 — Prove it: `id`, a failed write, and a working write

```powershell
kubectl exec secure-pod -- id
kubectl exec secure-pod -- touch /hacked
kubectl exec secure-pod -- sh -c "echo ok > /tmp/test.txt; cat /tmp/test.txt"
kubectl exec secure-pod -- grep -E "NoNewPrivs|CapEff" /proc/1/status
```

@@S3@@

What to notice:
- `uid=1000 gid=3000` — not root any more.
- Writing to `/` fails with `Read-only file system`. Even if an attacker gets in, they can't drop files into the container's filesystem.
- `/tmp` still works, because we mounted a separate `emptyDir` volume there (Chapter 6.1). This is the usual pattern: read-only root, plus small writable volumes where the app really needs them.
- `NoNewPrivs: 1` is `allowPrivilegeEscalation: false` at work, and `CapEff: 0000000000000000` means zero effective capabilities.

### Step 4 — `runAsNonRoot` blocks an image that wants root

`nginx:1.27-alpine` starts as root. Create `nonroot-nginx.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: must-not-be-root
spec:
  securityContext:
    runAsNonRoot: true
  containers:
    - name: app
      image: nginx:1.27-alpine
```

```powershell
kubectl apply -f nonroot-nginx.yaml
kubectl get pod must-not-be-root
kubectl describe pod must-not-be-root
```

@@S4@@

The kubelet refused to start it: `CreateContainerConfigError`. `runAsNonRoot` is a safety check — it doesn't change the user, it refuses root. To run such an app, either set `runAsUser` to a non-zero UID (if the app works without root) or use an image built to run as non-root (for nginx: `nginxinc/nginx-unprivileged`, which listens on port 8080).

### Step 5 — Pod Security Standards on a namespace

Create a namespace and label it so that only `restricted` pods are accepted:

```powershell
kubectl create namespace secure-ns
kubectl label namespace secure-ns pod-security.kubernetes.io/enforce=restricted
kubectl get namespace secure-ns --show-labels
```

@@P1@@

Now try to create the plain `root-pod` there:

```powershell
kubectl apply -f root-pod.yaml -n secure-ns
```

@@P2@@

Rejected before it was even stored, with a list of every rule it breaks. Our `secure-pod` is closer, but `restricted` also requires a **seccomp profile** (a filter that limits which Linux system calls the process may use). Add this to the pod-level `securityContext` of `secure-pod.yaml`:

```yaml
    seccompProfile:
      type: RuntimeDefault
```

```powershell
kubectl apply -f secure-pod.yaml -n secure-ns
kubectl get pods -n secure-ns
```

@@P3@@

Tip: before enforcing on an existing namespace, test with `--dry-run=server`; Kubernetes tells you which running pods would break:

```powershell
kubectl label --dry-run=server --overwrite namespace default pod-security.kubernetes.io/enforce=restricted
```

@@P4@@

## How it works

1. The **kubelet** reads the securityContext and passes it to the container runtime (containerd), which starts the process with that UID/GID, the capability set, the `no_new_privs` flag, the seccomp profile, and mounts the root filesystem read-only.
2. For `runAsNonRoot`, the kubelet checks the user the image would run as (from the image metadata or `runAsUser`) and refuses to start it if it is 0.
3. **Pod Security Admission** runs inside the API server. It reads the namespace's `pod-security.kubernetes.io/*` labels and checks each new pod against that level **before** it is stored. `enforce` rejects; `warn` returns a warning to kubectl; `audit` logs.
4. Labels only affect **new** pods. Existing pods keep running — that's why the dry-run check is useful.

## Common errors and fixes

| Symptom | Cause | Fix |
|---|---|---|
| `CreateContainerConfigError`: `container has runAsNonRoot and image will run as root` | Image runs as root, pod requires non-root. | Set `runAsUser` to a non-zero UID or use a non-root image. |
| App crashes with `Read-only file system` | App writes to its own filesystem (cache, pid file, temp files). | Mount an `emptyDir` at the folders it writes to (`/tmp`, `/var/cache/...`). |
| `Permission denied` on a mounted volume | The volume's files belong to root, the process isn't root. | Set `fsGroup` in the pod securityContext so volumes get that group. |
| App can't listen on port 80 | Non-root without `NET_BIND_SERVICE` can't use ports below 1024. | Listen on 8080 instead (best), or add that one capability back. |
| `violates PodSecurity "restricted:latest": ...` | Namespace enforces `restricted`. | Add the listed settings (non-root, drop ALL, no escalation, seccomp RuntimeDefault). |

## Cleanup

```powershell
kubectl delete pod root-pod secure-pod must-not-be-root
kubectl delete namespace secure-ns
kubectl get pods
kubectl get namespace secure-ns
```

@@CLEAN@@

## Recap

- Most containers run as root by default — a big risk if the app is compromised.
- `runAsUser`/`runAsGroup` choose the user; `runAsNonRoot: true` refuses root.
- `readOnlyRootFilesystem: true` plus an `emptyDir` for `/tmp` stops writes to the container filesystem.
- `allowPrivilegeEscalation: false` and `capabilities: drop: ["ALL"]` take away extra powers.
- Check with `id`, a failing write, and `/proc/1/status`.
- Pod Security Standards (`privileged`, `baseline`, `restricted`) are enforced per namespace with the label `pod-security.kubernetes.io/enforce=<level>`.

## Practice

1. Which `id` output do you expect for a pod with `runAsUser: 2000` and no `runAsGroup` in busybox?
2. Your app writes logs to `/var/log/app` and fails with a read-only root filesystem. What do you add?
3. You want users of namespace `team-a` to be **warned** about non-restricted pods, but not blocked yet. Which label?

<details><summary>Answers</summary>

1. `uid=2000 gid=0(root) groups=0(root)` — without `runAsGroup` the primary group is still the image default (0). That's why you set `runAsGroup` too.
2. An `emptyDir` volume and a `volumeMount` with `mountPath: /var/log/app`.
3. `kubectl label namespace team-a pod-security.kubernetes.io/warn=restricted`.

</details>

---

⬅️ Previous: [Chapter 7.1 — ServiceAccounts and RBAC](01-serviceaccounts-and-rbac.md) · ➡️ Next: [Chapter 8.1 — What is Helm?](../08-helm/01-what-is-helm.md)

---

## 🎬 Recording script

**Target length:** ~16 min · **Format:** screen recording (terminal + VS Code), optional face-cam in intro/outro

### Before you record
- [ ] Run Cleanup; no `root-pod`, `secure-pod`, `must-not-be-root`, and no `secure-ns` namespace.
- [ ] `secure-pod.yaml` is in its original form (without `seccompProfile`) so you can add it on camera.
- [ ] `kubectl config current-context` shows `docker-desktop`.
- [ ] Rehearse once so `busybox:1.37` and `nginx:1.27-alpine` are pulled.
- [ ] Terminal font size 18 or more, notifications off.

### Scene 1 — Hook (0:00–1:00)
**On screen:** face-cam.
**Say:** "Quick question: when your container runs in Kubernetes, which user is it? For most images the answer is root — the most powerful user in Linux. If someone hacks your app, they get root inside the container, and a much better chance of escaping to the node. In this video we'll take those powers away with a few lines of YAML, prove that each one works, and then make a whole namespace refuse unsafe pods."

### Scene 2 — Root by default (1:00–3:00)
**On screen:** `root-pod.yaml`, then terminal.
**Do:** apply, wait, `kubectl exec root-pod -- id`, the `touch /hacked` command.
**Say:** "uid zero — that's root. And I can write a file anywhere in the container. That is the default for most images. Let's fix it."

### Scene 3 — The securityContext settings (3:00–6:00)
**On screen:** `secure-pod.yaml` and the before/after diagram.
**Say:** "A securityContext is a set of security settings for a pod or a container. At pod level: runAsUser 1000 and runAsGroup 3000 — the numbers Linux uses for a user and a group. runAsNonRoot true is a safety check: never start as root. At container level: allowPrivilegeEscalation false, so the process can never gain more rights than it started with. readOnlyRootFilesystem true, so the container's own files can't be changed. And capabilities drop ALL. Capabilities are root's powers cut into small pieces — like binding to low ports or changing file owners. We drop every one. Finally, apps usually need somewhere to write, so we give them a small emptyDir volume at slash tmp."
**Do:** apply and wait.

### Scene 4 — Prove it (6:00–8:30)
**On screen:** terminal.
**Do:** `id`, `touch /hacked`, the `/tmp` write, the `/proc/1/status` grep.
**Say:** "uid 1000, gid 3000 — not root. Writing to the root fails: read-only file system. Writing to tmp works, because that's our separate volume. And in the process status, NoNewPrivs is one — no privilege escalation — and the effective capabilities are all zeros. Every setting is really in force."

### Scene 5 — runAsNonRoot in action (8:30–10:30)
**On screen:** `nonroot-nginx.yaml`, then terminal.
**Say:** "What if the image insists on root? nginx alpine starts as root. Let's require non-root."
**Do:** apply, `kubectl get pod must-not-be-root`, `kubectl describe pod must-not-be-root`
**Say:** "CreateContainerConfigError: the image will run as root. runAsNonRoot doesn't change the user, it refuses root. The fix is a non-root user that the app supports, or an image built for it, like nginx-unprivileged."

### Scene 6 — Pod Security Standards (10:30–14:00)
**On screen:** the PSS table, then terminal.
**Say:** "Checking every pod by hand doesn't scale. Kubernetes has three official levels: privileged, baseline and restricted. You choose one per namespace with a label, and the API server enforces it."
**Do:** create `secure-ns`, label it `enforce=restricted`, show labels, then `kubectl apply -f root-pod.yaml -n secure-ns`
**Say:** "Rejected, before it was even saved — and it lists every rule it breaks. Our secure pod is close, but restricted also wants a seccomp profile — a filter on which system calls the process may make. I'll add it."
**Do:** add `seccompProfile: {type: RuntimeDefault}` in VS Code, apply to `secure-ns`, `kubectl get pods -n secure-ns`
**Say:** "Accepted. Before turning this on for a namespace that already has pods, use dry-run equals server — it tells you which existing pods would fail."
**Do:** the `--dry-run=server` label command on `default`.

### Scene 7 — Cleanup (14:00–14:45)
**Do:** the Cleanup commands.

### Final scene — Recap & next chapter (14:45–16:00)
**Say:** "Recap. Containers often run as root by default. With a securityContext you run as a normal user, refuse root, make the filesystem read-only, block privilege escalation, and drop all capabilities. You can prove each one with id, a failed write, and proc status. And Pod Security Standards let a namespace reject unsafe pods with one label. That completes the security section. Next, we start Section 8 with Chapter 8.1: What is Helm — the package manager for Kubernetes."

### Editing notes
- Split screen in Scene 2 vs Scene 4: `id` as root vs `id` as 1000.
- Zoom on `Read-only file system` and `CapEff: 0000000000000000`.
- Zoom on the `violates PodSecurity` message in Scene 6; it is long, consider a caption listing the 4 rules.
- Cut image pull waits.
