Up to now, I've mostly shown you things that *work*. In real jobs, a large part of your time is spent on things that **don't**: alerts at 2 a.m., Pods that won't start, users seeing errors.

Junior engineers react by deleting Pods and hoping. Senior engineers follow a **method**: read the status, read the events, read the logs, find the cause, fix it in YAML.

This is **Step 24: Troubleshooting Like a Senior Engineer**.

---

### The Troubleshooting Method (Memorise This)

```text
1. kubectl get pods                    --> What is the STATUS?
2. kubectl describe pod <pod>          --> Read EVENTS at the bottom + "Last State"
3. kubectl logs <pod> [--previous]     --> What did the app say before dying?
4. kubectl get events --sort-by=.lastTimestamp   --> Cluster-wide timeline
```

And the status cheat sheet:

| STATUS | Meaning | First command |
| :--- | :--- | :--- |
| `ImagePullBackOff` / `ErrImagePull` | Can't download the image | `describe` (Events) |
| `CrashLoopBackOff` | Container starts, crashes, restarts, repeat | `logs --previous` |
| `Pending` | No node can accept the Pod | `describe` (Events: `FailedScheduling`) |
| `OOMKilled` (in *Last State*) | Exceeded memory limit | `describe` (Last State, Limits) |
| `Running` but `0/1` READY | Readiness probe failing (Step 8) | `describe` (Events: `Unhealthy`) |
| `Running` but Service doesn't respond | Selector/port mismatch | `get endpoints` |

---

### Step 24.1: Build the Broken Lab

I've prepared five broken applications for you to fix. In `k8s-learning`, create `broken-apps.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: debug-lab
---
# CASE 1
apiVersion: apps/v1
kind: Deployment
metadata:
  name: typo-image
  namespace: debug-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: typo-image
  template:
    metadata:
      labels:
        app: typo-image
    spec:
      containers:
      - name: web
        image: nginx:1.25.5-alpne
---
# CASE 2
apiVersion: apps/v1
kind: Deployment
metadata:
  name: crash-app
  namespace: debug-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: crash-app
  template:
    metadata:
      labels:
        app: crash-app
    spec:
      containers:
      - name: app
        image: busybox:1.36
        command:
        - sh
        - -c
        - |
          echo "Starting app..."
          if [ -z "$DB_HOST" ]; then echo "FATAL: DB_HOST is not set"; exit 1; fi
          echo "Connected to $DB_HOST"; sleep 3600
---
# CASE 3
apiVersion: apps/v1
kind: Deployment
metadata:
  name: greedy-app
  namespace: debug-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: greedy-app
  template:
    metadata:
      labels:
        app: greedy-app
    spec:
      containers:
      - name: app
        image: nginx:1.25.5-alpine
        resources:
          requests:
            cpu: "64"
            memory: 64Mi
---
# CASE 4
apiVersion: apps/v1
kind: Deployment
metadata:
  name: memory-hog
  namespace: debug-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: memory-hog
  template:
    metadata:
      labels:
        app: memory-hog
    spec:
      containers:
      - name: app
        image: polinux/stress
        command: ["stress"]
        args: ["--vm", "1", "--vm-bytes", "150M", "--vm-hang", "1"]
        resources:
          requests:
            memory: 50Mi
          limits:
            memory: 100Mi
---
# CASE 5
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: debug-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
      - name: api
        image: nginx:1.25.5-alpine
        ports:
        - containerPort: 80
---
apiVersion: v1
kind: Service
metadata:
  name: api-service
  namespace: debug-lab
spec:
  selector:
    app: api-server
  ports:
  - port: 80
    targetPort: 80
```

**Don't read the YAML too closely yet.** Pretend a colleague deployed it and went home. Your job is to find the bugs using only `kubectl`.

```bash
kubectl apply -f broken-apps.yaml
kubectl get pods -n debug-lab
```

Wait a minute, then run it again:

```text
NAME                          READY   STATUS             RESTARTS      AGE
api-xxxxxxxxxx-aaaaa          1/1     Running            0             60s
api-xxxxxxxxxx-bbbbb          1/1     Running            0             60s
crash-app-xxxxxxxxxx-ccccc    0/1     CrashLoopBackOff   3 (20s ago)   60s
greedy-app-xxxxxxxxxx-ddddd   0/1     Pending            0             60s
memory-hog-xxxxxxxxxx-eeeee   0/1     CrashLoopBackOff   3 (15s ago)   60s
typo-image-xxxxxxxxxx-fffff   0/1     ImagePullBackOff   0             60s
```

Tip: to avoid typing `-n debug-lab` every time, set it as your default namespace for now:

```bash
kubectl config set-context --current --namespace=debug-lab
```

---

### Case 1: `ImagePullBackOff`

```bash
kubectl describe pod -l app=typo-image
```

**Events:**
```text
Warning  Failed   kubelet  Failed to pull image "nginx:1.25.5-alpne": ... not found
Warning  Failed   kubelet  Error: ErrImagePull
Normal   BackOff  kubelet  Back-off pulling image "nginx:1.25.5-alpne"
```

**Diagnosis:** Typo in the tag (`alpne`). The tag doesn't exist on Docker Hub.

Other causes of the same status: private registry without credentials (needs an `imagePullSecret`), registry down, rate limits.

**Fix:**
```bash
kubectl set image deployment/typo-image web=nginx:1.25.5-alpine
```

---

### Case 2: `CrashLoopBackOff`

`describe` shows only "Back-off restarting failed container", which isn't helpful. The answer is in the **app's own output**. Because the container keeps restarting, use `--previous` to read the logs of the **last crashed** run:

```bash
kubectl logs deploy/crash-app --previous
```

```text
Starting app...
FATAL: DB_HOST is not set
```

**Diagnosis:** A missing environment variable makes the app exit with code 1. Kubernetes restarts it, it crashes again, and the wait between restarts grows (10s, 20s, 40s... up to 5 minutes). That growing wait is the "BackOff" in `CrashLoopBackOff`.

**Fix:**
```bash
kubectl set env deployment/crash-app DB_HOST=postgres
```

---

### Case 3: `Pending`

```bash
kubectl describe pod -l app=greedy-app
```

**Events:**
```text
Warning  FailedScheduling  default-scheduler  0/1 nodes are available: 1 Insufficient cpu.
```

*(On your 3-node kind cluster it reads `0/3 nodes are available`, and also mentions the control-plane taint from Step 20.)*

**Diagnosis:** The Pod **requests** 64 CPU cores (Step 9). No node has that much free, so the scheduler can't place it anywhere. Nothing is broken in the container; it simply never started.

Other `Pending` causes: insufficient memory, a `nodeSelector` that matches no node, an untolerated taint, a PVC that can't bind.

**Fix:**
```bash
kubectl set resources deployment/greedy-app --requests=cpu=100m,memory=64Mi
```

---

### Case 4: `OOMKilled`

The status says `CrashLoopBackOff`, just like Case 2. But the logs show nothing useful. Look at **Last State** in `describe`:

```bash
kubectl describe pod -l app=memory-hog
```

```text
    Last State:     Terminated
      Reason:       OOMKilled
      Exit Code:    137
    Limits:
      memory:  100Mi
```

**Diagnosis:** The app tries to use 150 MB, but the limit is 100Mi. The kernel kills it (Step 9). **Exit code 137** means "killed by signal 9 (SIGKILL)", the signature of an OOM kill.

**Lesson:** Two Pods with the **same STATUS** can have **completely different causes**. Always check *Last State* and *Exit Code*.

**Fix** (raise the limit, or fix the memory leak in the app):
```bash
kubectl set resources deployment/memory-hog --limits=memory=256Mi
```

---

### Case 5: Everything "Running", But the Service Doesn't Work

The `api` Pods are `1/1 Running`. Yet:

```bash
kubectl run curl-test --rm -it --image=busybox:1.36 --restart=Never -- wget -qO- -T 3 http://api-service
```

```text
wget: download timed out
```

Check the Service's endpoints (Step 4):

```bash
kubectl get endpoints api-service
```

```text
NAME          ENDPOINTS   AGE
api-service   <none>      5m
```

`<none>` means the Service's selector matches **no Pods**. Compare both sides:

```bash
kubectl get pods --show-labels -l app=api
kubectl describe service api-service | grep Selector
```
*(On PowerShell, use `findstr Selector` instead of `grep Selector`.)*

```text
Labels:    app=api
Selector:  app=api-server
```

**Diagnosis:** The Service looks for `app=api-server`, the Pods are labelled `app=api`.

**Fix:** In a real incident, fix the **YAML file** (change `app: api-server` to `app: api` in `broken-apps.yaml`) and re-apply, so the fix is permanent and in Git:

```bash
kubectl apply -f broken-apps.yaml
kubectl get endpoints api-service
```

Now the endpoints list two Pod IPs, and the `wget` test returns HTML.

> **Wait, did `kubectl apply` just undo my other fixes?** Yes! Cases 1–4 were fixed with imperative `kubectl set ...` commands, and the file still contains the bugs. This is exactly why senior engineers say: **"quick fix in the cluster to stop the bleeding, then the real fix in the YAML."** Fix all five in `broken-apps.yaml` now and apply once more.

---

### Step 24.2: `kubectl debug` — When the Container Has No Shell

Many production images are **distroless**: they contain only the app, with no shell, no `ls`, no `wget`. You can't `kubectl exec` into them.

`kubectl debug` adds a temporary **ephemeral container** (a debug container added to a running Pod) with your tools, sharing the Pod's network and, with `--target`, its processes:

```bash
kubectl get pods -l app=api
kubectl debug -it <API-POD-NAME> --image=busybox:1.36 --target=api
```

Inside the debug shell:

```bash
ps aux                          # You can see nginx's processes
wget -qO- http://localhost:80   # Same network as the app
exit
```

---

### Step 24.3: `kubectl top` — Live CPU and Memory

`kubectl top` needs **metrics-server**, a small add-on that collects resource usage. Install it with Helm:

```bash
helm repo add metrics-server https://kubernetes-sigs.github.io/metrics-server/
helm repo update
helm upgrade --install metrics-server metrics-server/metrics-server -n kube-system --set "args={--kubelet-insecure-tls}"
```

* **`--kubelet-insecure-tls`**: Local clusters (Docker Desktop, kind) use self-signed certificates on their nodes. This flag tells metrics-server to accept them. **Don't use it on production clusters**, which have proper certificates.

After about a minute:

```bash
kubectl top nodes
kubectl top pods
```

```text
NAME                          CPU(cores)   MEMORY(bytes)
api-xxxxxxxxxx-aaaaa          0m           3Mi
memory-hog-xxxxxxxxxx-eeeee   15m          151Mi
```

Compare the real usage with your requests/limits. This is how you choose sensible values for Step 9.

---

### Step 24.4: The Cluster Timeline

When something odd happens and you don't know where, read all recent events in order:

```bash
kubectl get events --sort-by=.lastTimestamp
```

Events are kept for about one hour by default, so check them early during an incident.

---

### Step 24.5: Clean Up

```bash
kubectl config set-context --current --namespace=default
kubectl delete namespace debug-lab
```

Don't forget the first line, or your next commands will go to a namespace that no longer exists.

---

### Your Turn
1. Apply `broken-apps.yaml` and diagnose all five cases **before** reading my diagnosis.
2. Use `logs --previous` on Case 2 and *Last State* on Case 4: same status, different causes.
3. Fix all five bugs **in the YAML file** and re-apply until every Pod is healthy and `api-service` has endpoints.
4. Try `kubectl debug` on an `api` Pod.
5. Install metrics-server and run `kubectl top pods`.

Once every Pod in `debug-lab` is healthy, we will move to **Step 25: Monitoring with Prometheus & Grafana**.
