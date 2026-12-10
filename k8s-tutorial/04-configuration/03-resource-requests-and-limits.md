# Chapter 4.3 — Resource requests and limits

> **Section:** 4 — Configuration · **Lesson time:** ~40 min · **Video length:** ~17 min
> **Prerequisites:** Chapter 2.1 (Pods), Chapter 2.4 (Deployments)
> **Tested:** ✅ Docker Desktop Kubernetes v1.36.1 on Windows 11, 2026-12-07

## What you'll build / learn

- Read and write CPU and memory amounts the Kubernetes way (`250m`, `128Mi`, `1Gi`).
- Understand the difference between a **request** (used for scheduling) and a **limit** (enforced while running).
- Watch a container get **OOMKilled** for using more memory than its limit.
- Watch a pod stay **Pending** because it asks for more than the node has.
- Recognise the three **QoS classes**: Guaranteed, Burstable, BestEffort.

## Key terms

| Term | Meaning |
|---|---|
| Resources | What a container consumes from the node: mainly CPU and memory (RAM). |
| CPU unit | `1` = one CPU core. `m` means "milli" (thousandth): `500m` = half a core, `100m` = one tenth. |
| Memory unit | Bytes. `Mi` = mebibyte (1024 × 1024 bytes), `Gi` = gibibyte (1024 Mi). `M`/`G` are powers of 1000 — use `Mi`/`Gi`. |
| Request | The amount a container is **guaranteed**. The scheduler only places a pod on a node with enough unreserved capacity for its requests. |
| Limit | The **maximum** a container may use. The node enforces it while the container runs. |
| Scheduler | The control-plane component that picks a node for each new pod (Chapter 1.2). |
| Allocatable | How much CPU/memory of a node is available for pods (total minus what the system keeps). |
| Throttling | Slowing a container down when it tries to use more CPU than its limit. |
| OOMKilled | "Out Of Memory Killed": the Linux kernel killed the container because it went over its memory limit. Exit code 137. |
| Pending | Pod status meaning "accepted, but not yet running" — often because no node can fit it. |
| QoS class | Quality of Service class. Kubernetes' label for how safe a pod is when the node runs out of memory. |
| Eviction | The kubelet removing pods from a node that is running out of resources. |

## Concepts

### Requests vs limits

```
memory of one container
0 ............ request ................. limit ...........>
|  guaranteed   |  may use if the node   |  over the limit:
|  (reserved    |  has spare memory      |  container is KILLED
|  at schedule) |                        |  (OOMKilled)
```

- A **request** is a reservation. When the scheduler places a pod, it adds up the requests of the pods already on each node and only picks a node where the new pod's requests still fit in the node's **allocatable** capacity. Requests are about **placement**. They do not limit anything at runtime.
- A **limit** is a ceiling, enforced by the node (Linux cgroups — the kernel feature that controls how much a group of processes may use) while the container runs.

CPU and memory behave differently when a limit is reached:

| | over the CPU limit | over the memory limit |
|---|---|---|
| What happens | the container is **throttled** (slowed down) | the container is **killed** (OOMKilled) and restarted per `restartPolicy` |
| Why | CPU time can be shared and taken back | memory cannot be taken back from a process |

If you set a limit but no request, Kubernetes copies the limit into the request.

### QoS classes

Kubernetes sets a QoS class on every pod based on what you wrote. When a node runs out of memory, the kubelet evicts pods in this order: BestEffort first, Guaranteed last.

| QoS class | Rule | Risk |
|---|---|---|
| **Guaranteed** | every container has CPU and memory requests **equal** to limits | evicted last |
| **Burstable** | at least one request or limit set, but not Guaranteed | in the middle |
| **BestEffort** | no requests and no limits at all | evicted first |

## Hands-on

Use your chapter folder (for example `C:\k8s\04-configuration`).

### Step 1 — See what your node has

```powershell
kubectl describe node desktop-control-plane
```

Scroll to these parts (trimmed):

@@NODE@@

`Allocatable` is what pods can use. `Allocated resources` is the sum of **requests** (and limits) of pods already on the node — this is what the scheduler looks at, not the real usage. Your numbers depend on what you gave Docker Desktop.

### Step 2 — A pod with requests and limits

Create `requests-limits.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sized-pod
spec:
  containers:
    - name: app
      image: nginx:1.27-alpine
      resources:
        requests:
          cpu: "100m"       # one tenth of a core, reserved
          memory: "64Mi"
        limits:
          cpu: "250m"       # at most a quarter of a core
          memory: "128Mi"   # killed above this
```

```powershell
kubectl apply -f requests-limits.yaml
kubectl get pod sized-pod
kubectl get pod sized-pod -o jsonpath="{.status.qosClass}"
```

@@SIZED@@

Requests are lower than limits, so the class is **Burstable**.

### Step 3 — Break it on purpose: OOMKilled

This busybox pod has a 50 MiB memory limit, then tries to grab 100 MiB in one go. The `dd` command with `bs=100M` allocates a 100 MiB buffer in memory. Create `oom-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: memory-hog
spec:
  restartPolicy: Never
  containers:
    - name: app
      image: busybox:1.37
      command: ["sh", "-c", "echo 'Trying to use 100 MiB...'; dd if=/dev/zero of=/dev/null bs=100M count=1; echo 'Done'"]
      resources:
        requests:
          memory: "32Mi"
        limits:
          memory: "50Mi"
```

```powershell
kubectl apply -f oom-pod.yaml
kubectl get pod memory-hog
kubectl describe pod memory-hog
```

@@OOM@@

What to notice: `Reason: OOMKilled` and `Exit Code: 137` (137 = 128 + signal 9, the "kill" signal). The container was not asked to stop — the kernel killed it. With `restartPolicy: Never` it stays dead; in a Deployment, the pod would restart and you would see `CrashLoopBackOff` with the same OOMKilled reason. The fix is to raise the limit or make the app use less memory.

### Step 4 — Break it again: a request that is too big

Create `big-request.yaml` — it asks for 64 GiB of memory, more than a laptop node has:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: too-big
spec:
  containers:
    - name: app
      image: nginx:1.27-alpine
      resources:
        requests:
          memory: "64Gi"
```

```powershell
kubectl apply -f big-request.yaml
kubectl get pod too-big
kubectl describe pod too-big
```

@@PENDING@@

What to notice: the pod is not broken — it was never started. `FailedScheduling` with `Insufficient memory` means no node has 64 GiB of unreserved allocatable memory. Kubernetes will keep trying; if a bigger node joined the cluster, the pod would start. The fix is a realistic request.

### Step 5 — Compare QoS classes

Create `qos-guaranteed.yaml` (requests equal to limits):

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: qos-guaranteed
spec:
  containers:
    - name: app
      image: nginx:1.27-alpine
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
```

and `qos-besteffort.yaml` (no resources at all):

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: qos-besteffort
spec:
  containers:
    - name: app
      image: nginx:1.27-alpine
```

```powershell
kubectl apply -f qos-guaranteed.yaml
kubectl apply -f qos-besteffort.yaml
kubectl get pods -o custom-columns="NAME:.metadata.name,QOS:.status.qosClass,STATUS:.status.phase"
```

@@QOS@@

## How it works

1. **Scheduling (requests):** the scheduler filters out nodes where `allocatable − sum of existing requests` is smaller than the new pod's requests, then picks the best of the rest. If none fit, the pod stays `Pending` with a `FailedScheduling` event.
2. **Running (limits):** the kubelet passes the limits to the container runtime (containerd), which writes them into the container's cgroup. The Linux kernel then throttles CPU and kills a process that goes over the memory limit (OOM kill).
3. **Pressure (QoS):** if the whole node runs short of memory, the kubelet evicts pods, BestEffort first, then Burstable pods using more than they requested, Guaranteed last.
4. Real usage (not requests) is measured by metrics-server and shown with `kubectl top` — Chapter 5.2.

Good starting rule for your own apps: always set memory request and limit (equal is simplest), and a CPU request. Many teams leave out the CPU limit to avoid needless throttling — decide per app.

## Common errors and fixes

| Symptom | Cause | Fix |
|---|---|---|
| Pod `Pending`, event `Insufficient cpu` / `Insufficient memory` | Requests larger than any node's free allocatable capacity. | Lower the requests, delete other pods, or add capacity (Docker Desktop: Settings → Resources). |
| Container restarts, `Last State: Terminated, Reason: OOMKilled`, exit code 137 | Memory use went over the limit. | Raise the memory limit or reduce the app's memory use. |
| App is very slow but not crashing | CPU limit too low — the container is throttled. | Raise or remove the CPU limit. |
| `must be less than or equal to cpu limit` on apply | Request bigger than limit. | Request ≤ limit. |
| Wrote `memory: 128m` and pod gets killed instantly | `m` means milli: 0.128 bytes! | Use `128Mi`. |

## Cleanup

```powershell
kubectl delete pod sized-pod memory-hog too-big qos-guaranteed qos-besteffort
kubectl get pods
```

@@CLEAN@@

## Recap

- CPU in cores or millicores (`500m` = half a core); memory in `Mi`/`Gi`.
- Requests = reservation, used by the scheduler to place pods.
- Limits = ceiling, enforced on the node: CPU is throttled, memory over the limit is OOMKilled (exit 137).
- A request bigger than any node can offer leaves the pod `Pending` with `FailedScheduling`.
- QoS: Guaranteed (requests = limits), Burstable (something set), BestEffort (nothing) — BestEffort is evicted first.
- Always set at least memory requests and limits for real workloads.

## Practice

1. How many millicores is 1.5 CPUs? How many MiB is 2Gi?
2. A pod has `requests.memory: 256Mi` and no limit. What is its QoS class?
3. Change `memory-hog` so it succeeds, without changing the command.
4. Your pod is Pending. Which command shows you why?

<details><summary>Answers</summary>

1. `1500m`; `2048Mi`.
2. Burstable (something is set, but not requests = limits for CPU and memory).
3. Raise `limits.memory` above 100 MiB plus a little overhead, e.g. `150Mi` (delete and re-create the pod — resources of a running pod can't simply be edited in a pod manifest).
4. `kubectl describe pod <name>` — read the Events at the bottom.

</details>

---

⬅️ Previous: [Chapter 4.2 — Secrets](02-secrets.md) · ➡️ Next: [Chapter 4.4 — Namespaces and resource quotas](04-namespaces-and-resource-quotas.md)

---

## 🎬 Recording script

**Target length:** ~17 min · **Format:** screen recording (terminal + VS Code), optional face-cam in intro/outro

### Before you record
- [ ] Run the Cleanup commands; `kubectl get pods` shows none of this chapter's pods.
- [ ] `kubectl config current-context` shows `docker-desktop`.
- [ ] All five YAML files ready in VS Code.
- [ ] Rehearse once so `nginx:1.27-alpine` and `busybox:1.37` are already pulled.
- [ ] Terminal font size 18 or more, notifications off.

### Scene 1 — Hook (0:00–1:00)
**On screen:** face-cam.
**Say:** "What happens when one container on your server suddenly eats all the memory? Without rules, it can starve every other app on the machine. Kubernetes gives you two rules for every container: a request and a limit. In this video you'll learn what they mean, and then we'll break things on purpose: we'll watch Kubernetes kill a container that uses too much memory, and we'll create a pod that can never be scheduled."

### Scene 2 — Units (1:00–2:30)
**On screen:** Key terms table.
**Say:** "First, the units. CPU is counted in cores. One means one full core. The letter m means milli, a thousandth, so 500m is half a core and 100m is a tenth. Memory is counted in bytes, and we use Mi and Gi — mebibytes and gibibytes, powers of 1024. Careful: a lowercase m on memory means milli-bytes, which is nonsense. Always write Mi for memory."

### Scene 3 — Requests vs limits (2:30–5:00)
**On screen:** the requests-vs-limits diagram, then the CPU-vs-memory table.
**Say:** "A request is a reservation. The scheduler — the part of the control plane that picks a node for each pod — only puts your pod on a node that still has that much unreserved capacity. A request is about placement. A limit is a ceiling, enforced while the container runs. And CPU and memory react differently. Go over your CPU limit, and the container is just slowed down — throttled. Go over your memory limit, and the container is killed. Memory can't be taken back from a process, so the kernel ends it."
**Do:** `kubectl describe node desktop-control-plane`, scroll to Allocatable and Allocated resources.
**Say:** "Allocatable is what pods can use on this node. Allocated resources is the sum of requests already reserved. That sum is what the scheduler checks — not the real usage."

### Scene 4 — A sized pod (5:00–6:30)
**On screen:** `requests-limits.yaml`.
**Say:** "Here's a normal pod with both. It reserves a tenth of a core and 64 mebibytes, and may grow up to a quarter core and 128."
**Do:** apply it, `kubectl get pod sized-pod`, then the qosClass jsonpath command.
**Say:** "Kubernetes gave it a QoS class: Burstable. Remember that word, we'll come back to it."

### Scene 5 — OOMKilled (6:30–9:30)
**On screen:** `oom-pod.yaml`, then terminal.
**Say:** "Now let's break it. This pod has a memory limit of 50 mebibytes, and its command tries to grab 100 in one go."
**Do:** apply, `kubectl get pod memory-hog` until it shows `OOMKilled`, then `kubectl describe pod memory-hog`.
**Say:** "Status OOMKilled. Out Of Memory Killed. In describe: reason OOMKilled, exit code 137. 137 is 128 plus 9, and signal 9 is the kill signal. The app didn't crash by itself — the kernel killed it. In a Deployment it would restart again and again, and you'd see CrashLoopBackOff. When you see OOMKilled, raise the limit, or fix the app's memory use."

### Scene 6 — Pending (9:30–12:00)
**On screen:** `big-request.yaml`, then terminal.
**Say:** "Second break. This pod asks for 64 gibibytes of memory. My laptop node doesn't have that."
**Do:** apply, `kubectl get pod too-big`, `kubectl describe pod too-big`.
**Say:** "Pending, forever. And the Events say FailedScheduling, Insufficient memory. Notice the difference: the OOM pod ran and was killed — that's a limit. This one never started — that's a request. Requests decide where a pod can go. Limits decide what it may use once it's there."

### Scene 7 — QoS classes (12:00–14:30)
**On screen:** QoS table, then terminal.
**Say:** "Every pod gets a Quality of Service class. If requests equal limits for CPU and memory in every container, it's Guaranteed. If nothing is set, it's BestEffort. Anything in between is Burstable. Why care? When a node runs out of memory, the kubelet evicts BestEffort pods first and Guaranteed pods last."
**Do:** apply both QoS files, then the custom-columns command.
**Say:** "Three pods, three classes. For anything important, don't leave it BestEffort."

### Scene 8 — Cleanup (14:30–15:30)
**Do:** the Cleanup commands.
**Say:** "And a rule of thumb for your own apps: always set a memory request and limit, and a CPU request."

### Final scene — Recap & next chapter (15:30–17:00)
**Say:** "Recap. CPU in millicores, memory in Mi and Gi. Requests reserve space and drive scheduling. Limits are ceilings: CPU gets throttled, memory gets OOMKilled with exit code 137. A request that's too big leaves a pod Pending. And QoS classes decide who gets evicted first. Now, what if you share a cluster with other teams — how do you stop one team from using everything? That's Chapter 4.4: Namespaces and resource quotas."

### Editing notes
- Zoom on `Reason: OOMKilled` and `Exit Code: 137` in Scene 5.
- Zoom on the `FailedScheduling ... Insufficient memory` event line in Scene 6.
- Full-screen the requests-vs-limits diagram in Scene 3.
- Cut any waiting while pods start.
