Look at your `k8s-learning` folder right now. You have `deployment.yaml`, `service.yaml`, `configmap.yaml`, `secret.yaml`, `ingress.yaml`, `rbac.yaml`...

Now imagine your manager says: *"Deploy this same app for 3 more teams, each with a different replica count, image version and welcome message."* You would copy-paste the whole folder 3 times and hand-edit dozens of lines. One typo and production breaks.

Professional teams solve this with **templating**: write the YAML **once**, with placeholders, and fill in the values per environment.

This is **Step 14: Helm — The Package Manager for Kubernetes**.

---

### What is Helm?

**Helm** is to Kubernetes what `apt` is to Ubuntu or `npm` is to Node.js.

Three words you must know:

| Term | Meaning |
| :--- | :--- |
| **Chart** | A package: a folder of templated YAML files plus default settings. |
| **Values** | The settings that fill in the template placeholders (replica count, image tag, etc.). |
| **Release** | One installed copy of a chart in the cluster. You can install the same chart 5 times as 5 releases with different names. |

```text
   [Chart: templates + values.yaml]      [Your overrides: --set / -f prod.yaml]
                    \                          /
                     v                        v
                  [ helm install / helm upgrade ]
                               |
                               v
               Plain Kubernetes YAML  -->  [Cluster]  (tracked as a "Release")
```

Helm also keeps a **revision history** of every release, so you can roll back the *whole application* (Deployment + Service + ConfigMap together) with one command.

---

### Step 14.1: Install Helm

* **Windows:** `winget install Helm.Helm` (then open a new terminal)
* **macOS:** `brew install helm`
* **Linux:** `curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash`

Verify:

```bash
helm version
```

**Expected output:**
```text
version.BuildInfo{Version:"v3.x.x", ...}
```

---

### Step 14.2: Create the Chart Folder Structure

Many tutorials run `helm create` which generates ~10 files of boilerplate you don't understand yet. We will build a chart **from scratch** so you understand every line.

Inside `k8s-learning`, create this structure:

```text
my-web-chart/
├── Chart.yaml           <-- Chart identity (name, version)
├── values.yaml          <-- Default settings
└── templates/
    ├── _helpers.tpl     <-- Reusable snippets
    ├── configmap.yaml
    ├── deployment.yaml
    └── service.yaml
```

---

### Step 14.3: `Chart.yaml` — The Chart's Identity

```yaml
apiVersion: v2
name: my-web-chart
description: A simple NGINX website packaged with Helm
type: application
version: 0.1.0
appVersion: "1.25.5"
```

* **`apiVersion: v2`**: The chart format for Helm 3.
* **`name`**: The chart name.
* **`version: 0.1.0`**: The version of the **chart itself** (bump it when you change templates).
* **`appVersion`**: The version of the **application** inside (informational).

---

### Step 14.4: `values.yaml` — The Default Settings

```yaml
replicaCount: 2

image:
  repository: nginx
  tag: "1.25.5-alpine"

service:
  type: ClusterIP
  port: 80

message: "Hello from Helm!"

resources:
  requests:
    cpu: 50m
    memory: 64Mi
  limits:
    cpu: 100m
    memory: 128Mi
```

Everything here is a **default**. Anyone installing the chart can override any of these values without touching the templates.

---

### Step 14.5: `templates/_helpers.tpl` — Reusable Snippets

Files starting with an underscore (`_`) are not turned into Kubernetes objects. They hold named snippets we can reuse everywhere.

```yaml
{{- define "my-web-chart.fullname" -}}
{{- printf "%s-web" .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "my-web-chart.labels" -}}
app: {{ include "my-web-chart.fullname" . }}
{{- end -}}
```

* **`{{ ... }}`**: Template actions. Helm replaces them with real values.
* **`{{-` and `-}}`**: The dash trims whitespace/newlines around the action, so the generated YAML stays clean.
* **`.Release.Name`**: A built-in object: the release name you give at install time (e.g., `demo`).
* **`my-web-chart.fullname`**: Produces `demo-web`. `trunc 63` cuts it to 63 characters, because Kubernetes names have length limits.
* **`my-web-chart.labels`**: Produces `app: demo-web`. We will use this for labels **and** selectors, so they can never get out of sync (remember the "3 matching labels" lesson from Step 3).

---

### Step 14.6: `templates/configmap.yaml`

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ include "my-web-chart.fullname" . }}-html
data:
  index.html: |
    <h1>{{ .Values.message }}</h1>
    <p>Release: {{ .Release.Name }} | Replicas: {{ .Values.replicaCount }}</p>
```

* **`.Values.message`**: Reads `message` from `values.yaml` (or from your override).
* **`include "..." .`**: Calls the helper snippet. The final `.` passes the current context (Release, Values, etc.) into it.

---

### Step 14.7: `templates/deployment.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ include "my-web-chart.fullname" . }}
  labels:
    {{- include "my-web-chart.labels" . | nindent 4 }}
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      {{- include "my-web-chart.labels" . | nindent 6 }}
  template:
    metadata:
      labels:
        {{- include "my-web-chart.labels" . | nindent 8 }}
      annotations:
        checksum/config: {{ include (print $.Template.BasePath "/configmap.yaml") . | sha256sum }}
    spec:
      containers:
      - name: web
        image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
        ports:
        - containerPort: 80
        resources:
          {{- toYaml .Values.resources | nindent 10 }}
        volumeMounts:
        - name: html
          mountPath: /usr/share/nginx/html
      volumes:
      - name: html
        configMap:
          name: {{ include "my-web-chart.fullname" . }}-html
```

The three new tools:

* **`| nindent 4`**: The pipe (`|`) passes the result into a function. `nindent 4` adds a **n**ewline and **indents** the text by 4 spaces. YAML is indentation-sensitive, so this is how templates produce correctly nested YAML.
* **`toYaml .Values.resources`**: Converts the whole `resources:` block from `values.yaml` into YAML text. You don't have to template `cpu` and `memory` one by one.
* **`checksum/config` annotation (a senior trick)**: In Step 6, if you changed a ConfigMap, the running Pods did **not** restart automatically. This annotation stores a fingerprint (SHA-256 hash) of the ConfigMap. When the message changes, the hash changes, the Pod template changes, and Kubernetes performs a rolling update automatically.

---

### Step 14.8: `templates/service.yaml`

```yaml
apiVersion: v1
kind: Service
metadata:
  name: {{ include "my-web-chart.fullname" . }}
spec:
  type: {{ .Values.service.type }}
  selector:
    {{- include "my-web-chart.labels" . | nindent 4 }}
  ports:
  - protocol: TCP
    port: {{ .Values.service.port }}
    targetPort: 80
```

---

### Step 14.9: Validate and Preview Before Installing

Always check a chart before it touches a cluster:

```bash
helm lint ./my-web-chart
```
**Expected output:** `1 chart(s) linted, 0 chart(s) failed`

Now render the templates **locally** to see the final YAML (nothing is sent to the cluster):

```bash
helm template demo ./my-web-chart
```

Read the output carefully. Every `{{ }}` has been replaced: names are `demo-web`, labels are `app: demo-web`, replicas are `2`. This is exactly what Helm would apply.

---

### Step 14.10: Install the Release

We install into a new namespace so it doesn't clash with your existing `my-web-app`:

```bash
helm install demo ./my-web-chart -n helm-demo --create-namespace
```

* **`demo`**: The release name.
* **`-n helm-demo --create-namespace`**: Install into `helm-demo` and create the namespace if missing.

Check it:

```bash
helm list -n helm-demo
kubectl get all -n helm-demo
```

Test it (the Service is `ClusterIP`, so we use port-forwarding, which tunnels a local port to the Service):

```bash
kubectl port-forward svc/demo-web 8081:80 -n helm-demo
```

Open `http://localhost:8081`. You will see **Hello from Helm!** and `Release: demo | Replicas: 2`. Press `Ctrl+C` to stop the port-forward when done.

---

### Step 14.11: Upgrade with New Values

Change the replica count and message **without editing any file**:

```bash
helm upgrade demo ./my-web-chart -n helm-demo --set replicaCount=3 --set message="Version two"
```

* **`--set key=value`**: Overrides a single value from `values.yaml`.

Check:

```bash
kubectl get pods -n helm-demo
```

You now have 3 Pods, and because of the checksum annotation, they rolled automatically to show the new message.

For many overrides, use a file instead. Create `values-prod.yaml` (outside the chart folder):

```yaml
replicaCount: 4
message: "Production site"
resources:
  limits:
    cpu: 200m
    memory: 256Mi
```

Apply it with `-f`:

```bash
helm upgrade demo ./my-web-chart -n helm-demo -f values-prod.yaml
```

Helm merges values in this order (later wins): `values.yaml` in the chart → `-f` files → `--set` flags.

---

### Step 14.12: History and Rollback

```bash
helm history demo -n helm-demo
```

**Output:**
```text
REVISION  STATUS      DESCRIPTION
1         superseded  Install complete
2         superseded  Upgrade complete
3         deployed    Upgrade complete
```

Roll the **entire application** back to revision 1:

```bash
helm rollback demo 1 -n helm-demo
```

Compare with Step 5: `kubectl rollout undo` rolled back only one Deployment. `helm rollback` restores the Deployment, Service **and** ConfigMap together, as one unit.

Useful inspection commands:

```bash
helm get values demo -n helm-demo      # Which values did I override?
helm get manifest demo -n helm-demo    # The exact YAML currently deployed
```

---

### Step 14.13: Clean Up

```bash
helm uninstall demo -n helm-demo
kubectl delete namespace helm-demo
```

`helm uninstall` deletes every object the release created. No leftover resources.

---

### The Senior Engineer Insight: Charts You Didn't Write

Most of the time in industry, you will **install** community charts (databases, ingress controllers, monitoring stacks):

```bash
helm repo add <repo-name> <repo-url>
helm repo update
helm install <release> <repo-name>/<chart> -f my-values.yaml
```

Because you just wrote a chart from scratch, you can now open any community chart's `templates/` folder and actually understand what it does before you run it in production.

---

### Your Turn
1. Install Helm and verify with `helm version`.
2. Build the `my-web-chart` folder with all 6 files.
3. Run `helm lint` and `helm template` and read the rendered YAML.
4. Install the release, test it via port-forward, upgrade it with `--set` and with `-f values-prod.yaml`.
5. Run `helm history` and `helm rollback`, then uninstall.

Keep the `my-web-chart` folder; we will reuse it later. Once you've seen the rollback work, we will move to **Step 15: Kustomize — Template-Free Configuration for Dev, Staging and Production**.
