In Step 5, a rolling update replaced Pods one by one. It's zero-downtime, but there's a weakness: **as soon as the new Pods pass their readiness probe, all traffic moves to the new version.** A readiness probe only checks "is the server responding?" It can't catch "the new checkout button throws errors for 30% of users."

Big companies don't release to 100% of users at once. They release to **5%**, watch the metrics, then 25%, then 50%, then everyone, and **automatically roll back** if errors rise.

This is called **progressive delivery**, and the most common technique is a **canary release** (named after the canaries miners carried to detect gas early).

This is **Step 27: Canary Releases with Argo Rollouts**.

---

### Canary vs. Blue/Green

| Strategy | How it works | Trade-off |
| :--- | :--- | :--- |
| **Canary** | Shift traffic to the new version **gradually** (20% → 60% → 100%) with pauses to check. | Problems affect only a small share of users. |
| **Blue/Green** | Run the full new version ("green") beside the old one ("blue"), test it, then switch **all** traffic at once. Switch back instantly if needed. | Instant rollback, but needs double the resources during the release. |

Kubernetes Deployments support neither natively. **Argo Rollouts** adds them through a new object, `Rollout`, which is a drop-in replacement for `Deployment`.

---

### Step 27.1: Install the Argo Rollouts Controller

```bash
kubectl create namespace argo-rollouts
kubectl apply -n argo-rollouts -f https://github.com/argoproj/argo-rollouts/releases/latest/download/install.yaml
```

```bash
kubectl get pods -n argo-rollouts
```

---

### Step 27.2: Install the kubectl Plugin

A **kubectl plugin** is a separate program named `kubectl-<something>` that adds a subcommand: `kubectl argo rollouts ...`.

* **macOS:** `brew install argoproj/tap/kubectl-argo-rollouts`
* **Windows:** From the **Releases** page of `argoproj/argo-rollouts` on GitHub, download `kubectl-argo-rollouts-windows-amd64`, rename it to `kubectl-argo-rollouts.exe`, and put it in a folder on your `PATH`.
* **Linux:** Download `kubectl-argo-rollouts-linux-amd64` from the same page, `chmod +x` it, and move it to `/usr/local/bin/kubectl-argo-rollouts`.

Verify:

```bash
kubectl argo rollouts version
```

---

### Step 27.3: Write the Rollout

We'll use the official demo app, which shows colored boxes in the browser (each box = one request, colored by the version that answered it). That makes the traffic split **visible**.

In `k8s-learning`, create `rollout.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: rollouts-demo
spec:
  replicas: 5
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: rollouts-demo
  template:
    metadata:
      labels:
        app: rollouts-demo
    spec:
      containers:
      - name: rollouts-demo
        image: argoproj/rollouts-demo:blue
        ports:
        - containerPort: 8080
        resources:
          requests:
            cpu: 5m
            memory: 32Mi
  strategy:
    canary:
      steps:
      - setWeight: 20
      - pause: {}
      - setWeight: 60
      - pause: {duration: 30s}
---
apiVersion: v1
kind: Service
metadata:
  name: rollouts-demo
spec:
  selector:
    app: rollouts-demo
  ports:
  - port: 80
    targetPort: 8080
```

---

### Step 27.4: Dissecting the Rollout

Everything above `strategy:` is identical to a Deployment: `replicas`, `selector`, `template`. Only the `apiVersion` and `kind` changed. The new part is **`strategy.canary.steps`**, a release plan executed in order:

1. **`setWeight: 20`**: Send 20% of traffic to the new version.
2. **`pause: {}`**: Pause **indefinitely** until a human runs `promote`. This is your manual checkpoint: look at dashboards, run tests.
3. **`setWeight: 60`**: Move to 60%.
4. **`pause: {duration: 30s}`**: Wait 30 seconds, then continue **automatically**.
5. *(End of steps)*: Go to 100%.

> **How is "20%" achieved?** Without a traffic router (an ingress controller or service mesh), Argo Rollouts approximates the weight using **Pod counts**: with 5 replicas, 20% = 1 new Pod + 4 old Pods behind the same Service. With a traffic router like NGINX Ingress or Istio, the percentage is exact, independent of Pod count.

---

### Step 27.5: Deploy Version 1 (blue)

```bash
kubectl apply -f rollout.yaml
kubectl argo rollouts get rollout rollouts-demo --watch
```

```text
Name:            rollouts-demo
Status:          ✔ Healthy
Strategy:        Canary
Images:          argoproj/rollouts-demo:blue (stable)
Replicas:        Desired: 5  Current: 5  Updated: 5  Ready: 5  Available: 5
```

The first deployment skips the steps (there's nothing to compare against). Keep this watch running in one terminal.

In a second terminal, open the demo UI:

```bash
kubectl port-forward svc/rollouts-demo 8088:80
```

Open `http://localhost:8088`. You'll see a grid filling with **blue** boxes.

---

### Step 27.6: Release Version 2 (yellow) as a Canary

In a third terminal:

```bash
kubectl argo rollouts set image rollouts-demo rollouts-demo=argoproj/rollouts-demo:yellow
```

Watch the first terminal:

```text
Status:          ॥ Paused
Message:         CanaryPauseStep
Images:          argoproj/rollouts-demo:blue (stable)
                 argoproj/rollouts-demo:yellow (canary)
Replicas:        Desired: 5  Current: 5  Updated: 1  Ready: 5
```

In the browser, about **1 in 5** boxes is now **yellow**. 80% of users still get the stable version. In a real release, this is when you check error rates and latency in Grafana (Step 25).

Happy with it? Promote past the manual pause:

```bash
kubectl argo rollouts promote rollouts-demo
```

The canary goes to 60% (3 yellow Pods), waits 30 seconds on its own, then completes at 100%. The browser turns fully yellow, and `yellow` becomes the new **stable**.

---

### Step 27.7: A Bad Release — Abort

Release a new version:

```bash
kubectl argo rollouts set image rollouts-demo rollouts-demo=argoproj/rollouts-demo:red
```

It pauses at 20%, with some **red** boxes. Pretend your dashboards show errors spiking. Abort:

```bash
kubectl argo rollouts abort rollouts-demo
```

Instantly, all traffic goes back to the stable `yellow` Pods, and the red Pods are scaled down. Only 20% of users ever saw the bad version, for a short time.

The Rollout now shows `✖ Degraded`, because its spec still says `red`. Set it back to the stable image to return to Healthy (in a GitOps setup, you'd `git revert` instead):

```bash
kubectl argo rollouts set image rollouts-demo rollouts-demo=argoproj/rollouts-demo:yellow
```

---

### Step 27.8: The Dashboard

The plugin includes a web dashboard:

```bash
kubectl argo rollouts dashboard
```

Open `http://localhost:3100`. You can see each Rollout's steps and revisions, and promote, abort or retry with buttons.

---

### Step 27.9: Automating the Decision with Analysis (Preview)

Manually watching dashboards doesn't scale. Argo Rollouts can **query Prometheus** at each step and roll back automatically if a metric is bad. That's done with an **AnalysisTemplate**. Here is one that checks the new Pods aren't restarting, using the Prometheus you installed in Step 25:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: no-restarts
spec:
  metrics:
  - name: restarts
    interval: 30s
    count: 3
    failureLimit: 1
    successCondition: result[0] == 0
    provider:
      prometheus:
        address: http://monitoring-kube-prometheus-prometheus.monitoring.svc:9090
        query: |
          sum(increase(kube_pod_container_status_restarts_total{namespace="default", pod=~"rollouts-demo-.*"}[2m])) or vector(0)
```

And a step that uses it, added to the Rollout's `steps:` list (for example, right after `setWeight: 20`):

```yaml
      - analysis:
          templates:
          - templateName: no-restarts
```

* **`interval: 30s` / `count: 3`**: Run the query 3 times, 30 seconds apart.
* **`successCondition: result[0] == 0`**: Pass only if there were zero restarts.
* **`failureLimit: 1`**: More than 1 failed measurement = analysis fails = **automatic abort**, exactly like your manual abort in Step 27.7.
* **`or vector(0)`**: Returns `0` instead of "no data" when there are no matching series yet.

In real companies, the query usually checks the **HTTP error rate** or **latency** of the canary. This is how teams release dozens of times a day safely.

---

### Step 27.10: Clean Up

```bash
kubectl delete -f rollout.yaml
```

---

### Your Turn
1. Install the Argo Rollouts controller and the kubectl plugin.
2. Deploy `rollout.yaml` and open the demo UI.
3. Release `yellow`, see the 20% split in the browser, and `promote` it to 100%.
4. Release `red`, then `abort`, and restore the stable image.
5. Read the AnalysisTemplate and explain in your own words when it would abort a release.

Once you've aborted a bad canary, we will move to **Step 28: Infrastructure as Code — A Real Cloud Cluster with Terraform**.
