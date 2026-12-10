In Step 24, you troubleshot problems **after** you noticed them, using `kubectl top` for a live snapshot.

Production needs more:
* **History:** "What was the memory usage at 3 a.m. last Tuesday, when the crash happened?"
* **Dashboards:** A shared screen where the whole team sees the health of every service.
* **Alerts:** The system tells **you** something is wrong, before users do.

The industry standard for Kubernetes is **Prometheus** (collects and stores metrics) + **Grafana** (draws dashboards).

This is **Step 25: Monitoring with Prometheus & Grafana**.

---

### Key Concepts

* **Metric**: A number measured over time, with labels. Example: `container_memory_working_set_bytes{pod="web-abc", namespace="default"} = 52428800`.
* **Time series**: All the values of one metric + label combination over time.
* **Scrape**: Prometheus **pulls** metrics by sending an HTTP request to each target's `/metrics` endpoint every few seconds. (Apps don't push to Prometheus; Prometheus fetches.)
* **Exporter**: A helper that exposes metrics for something that doesn't do it natively (e.g., **node-exporter** for machine CPU/disk, **kube-state-metrics** for Kubernetes object states like "how many replicas are ready").
* **PromQL**: Prometheus Query Language, used to ask questions of the data.

```text
 [your app /metrics]  [node-exporter]  [kube-state-metrics]  [kubelet/cAdvisor]
          \                  |                   |                  /
           └──────────── scraped every 15–30s by ────────────────┘
                                   v
                            [ Prometheus ]  ──> [ Alertmanager ] ──> email/Slack
                                   ^
                                   │ queries (PromQL)
                              [ Grafana ]  <── you, in the browser
```

---

### Step 25.1: Install kube-prometheus-stack

Installing all those pieces by hand would take days. The **kube-prometheus-stack** Helm chart installs everything together, pre-configured: Prometheus, Grafana, Alertmanager, node-exporter, kube-state-metrics, ready-made dashboards and alert rules.

> **Resources:** This stack needs real memory. In Docker Desktop → Settings → Resources, give Docker at least **6 GB of RAM**. (Your kind cluster runs inside Docker, so the same applies.)

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm install monitoring prometheus-community/kube-prometheus-stack \
  -n monitoring --create-namespace \
  --set prometheus-node-exporter.hostRootFsMount.enabled=false
```

* **`monitoring`**: The release name. It becomes a prefix of every object name.
* **`hostRootFsMount.enabled=false`**: node-exporter normally mounts the node's whole root filesystem. On Docker Desktop and kind that mount fails ("not a shared or slave mount"), so we disable it for the lab. On real servers, leave the default.

Watch the components start (2–4 minutes):

```bash
kubectl get pods -n monitoring -w
```

You'll see Pods for `alertmanager`, `grafana`, `kube-state-metrics`, `operator`, `prometheus-node-exporter` (a **DaemonSet**, one per node, as in Step 17) and `prometheus` (a **StatefulSet**, as in Step 16).

---

### Step 25.2: Open Grafana

Get the admin password (stored in a Secret created by the chart):

**Git Bash / macOS / Linux:**
```bash
kubectl get secret monitoring-grafana -n monitoring -o jsonpath="{.data.admin-password}" | base64 --decode
```

**PowerShell:**
```powershell
$p = kubectl get secret monitoring-grafana -n monitoring -o jsonpath="{.data.admin-password}"
[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($p))
```

Port-forward to Grafana:

```bash
kubectl port-forward svc/monitoring-grafana 3000:80 -n monitoring
```

Open `http://localhost:3000` and log in with user `admin` and that password.

Go to **Dashboards** and open:
* **Kubernetes / Compute Resources / Cluster**: CPU and memory of the whole cluster.
* **Kubernetes / Compute Resources / Namespace (Pods)**: Choose a namespace; see every Pod's usage vs. its requests and limits.
* **Node Exporter / Nodes**: Each node's CPU, memory, disk and network.

These dashboards came for free with the chart. Leave this port-forward running and open a second terminal.

---

### Step 25.3: Query Prometheus Directly (PromQL Basics)

```bash
kubectl port-forward svc/monitoring-kube-prometheus-prometheus 9090:9090 -n monitoring
```

Open `http://localhost:9090` and try these queries in the **Query** box (click **Execute**, then the **Graph** tab):

**1. Is everything being scraped?**
```promql
up
```
Each target returns `1` (reachable) or `0` (down).

**2. CPU usage per Pod in a namespace** (in CPU cores):
```promql
sum by (pod) (rate(container_cpu_usage_seconds_total{namespace="monitoring", container!=""}[5m]))
```
* `container_cpu_usage_seconds_total` is a **counter**: it only goes up (total CPU seconds used since start).
* `rate(...[5m])` converts it into "per second, averaged over the last 5 minutes" = cores in use.
* `sum by (pod)` adds up the containers of each Pod.
* `container!=""` removes summary series that would double-count.

**3. Memory per Pod** (bytes):
```promql
sum by (pod) (container_memory_working_set_bytes{namespace="monitoring", container!=""})
```
"Working set" is the memory number that the OOM killer compares against your limit (Step 9).

**4. Which containers restarted recently?**
```promql
increase(kube_pod_container_status_restarts_total[1h]) > 0
```
This one comes from **kube-state-metrics**. Run the Step 24 broken lab again and this query will light up.

---

### Step 25.4: Monitor Your Own App with a ServiceMonitor

Infrastructure is covered. Now let's scrape **your application**. We need an app that exposes `/metrics`; we'll use a small example app made by the Prometheus Operator project.

In `k8s-learning`, create `example-app.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: example-app
spec:
  replicas: 2
  selector:
    matchLabels:
      app: example-app
  template:
    metadata:
      labels:
        app: example-app
    spec:
      containers:
      - name: app
        image: quay.io/brancz/prometheus-example-app:v0.5.0
        ports:
        - name: web
          containerPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: example-app
  labels:
    app: example-app
spec:
  selector:
    app: example-app
  ports:
  - name: web
    port: 8080
    targetPort: 8080
---
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: example-app
  labels:
    release: monitoring
spec:
  selector:
    matchLabels:
      app: example-app
  endpoints:
  - port: web
    path: /metrics
    interval: 15s
```

The new object:
* **`kind: ServiceMonitor`**: A CRD added by the stack. It tells Prometheus: *"Find Services labelled `app: example-app` and scrape their port named `web` at `/metrics` every 15 seconds."* No Prometheus config file editing required.
* **`labels: release: monitoring`**: **Critical.** By default, this Prometheus only picks up ServiceMonitors carrying the label `release: <helm-release-name>`. Forget it, and your ServiceMonitor is silently ignored (the most common mistake with this stack).
* **`port: web`**: Refers to the Service port **by name**, which is why we named it.

```bash
kubectl apply -f example-app.yaml
```

Generate some traffic:

```bash
kubectl port-forward svc/example-app 8087:8080
```

Visit `http://localhost:8087` a few times, then open `http://localhost:8087/metrics` to see the raw text format Prometheus scrapes.

In Prometheus (`http://localhost:9090`), go to **Status → Targets** (called *Target health* in newer versions). After about 30 seconds you'll see `serviceMonitor/default/example-app/0` with 2 endpoints **UP**. Query:

```promql
up{job="example-app"}
```
```promql
http_requests_total{job="example-app"}
```

---

### Step 25.5: Your First Alert Rule

Create `example-alert.yaml`:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: example-app-rules
  labels:
    release: monitoring
spec:
  groups:
  - name: example-app
    rules:
    - alert: ExampleAppDown
      expr: absent(up{job="example-app"} == 1)
      for: 1m
      labels:
        severity: critical
      annotations:
        summary: "No healthy example-app instance is being scraped"
```

* **`kind: PrometheusRule`**: Another CRD; holds alert rules. It needs the same `release: monitoring` label.
* **`expr`**: The condition. `absent(up{...} == 1)` is true when **no** instance reports `up == 1`. (If all Pods disappear, `up` series disappear too, so a simple `up == 0` would never fire. `absent()` catches that.)
* **`for: 1m`**: Must stay true for 1 minute before firing, to avoid alerting on a brief blip.

```bash
kubectl apply -f example-alert.yaml
```

Now break the app:

```bash
kubectl scale deployment example-app --replicas=0
```

In Prometheus, open **Alerts**. `ExampleAppDown` goes **Pending** (condition true, waiting for the 1 minute) → **Firing**. In a real setup, Alertmanager would now send it to Slack, email or PagerDuty.

Fix it:

```bash
kubectl scale deployment example-app --replicas=2
```

The alert resolves.

---

### Step 25.6: Clean Up

Remove the demo app but **keep the monitoring stack** for Step 27:

```bash
kubectl delete -f example-alert.yaml -f example-app.yaml
```

When you no longer need monitoring:

```bash
helm uninstall monitoring -n monitoring
kubectl delete namespace monitoring
```

---

### Your Turn
1. Install kube-prometheus-stack and wait for all Pods to be `Running`.
2. Log in to Grafana and explore the three dashboards.
3. Run the four PromQL queries in Prometheus.
4. Deploy `example-app.yaml`, see it under Targets, and query `http_requests_total`.
5. Create the alert, scale the app to 0, and watch it go Pending → Firing → resolved.

Once you've seen your first alert fire, we will move to **Step 26: GitOps with Argo CD — Git as the Single Source of Truth**.
