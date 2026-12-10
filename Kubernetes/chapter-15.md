Helm is powerful, but it has a cost: your YAML becomes full of `{{ }}` template code. Some teams find that hard to read and review.

There is a second, very popular approach built **directly into `kubectl`**: keep plain, valid YAML as a **base**, and describe only the **differences** for each environment as small **overlays** (layers of changes on top).

This is **Step 15: Kustomize — Template-Free Configuration Management**.

---

### The Base + Overlays Idea

```text
                 [ base/ ]  <-- Plain YAML, shared by every environment
                /         \
               v           v
   [ overlays/dev/ ]   [ overlays/prod/ ]
   "1 replica,          "3 replicas, newer image,
    namespace dev"       bigger limits, namespace prod"
```

* **Base**: The common YAML. It is 100% normal Kubernetes YAML: you could `kubectl apply` it directly.
* **Overlay**: A folder that says *"take the base and change these few things."*
* **`kustomization.yaml`**: The control file in every base and overlay folder. It lists the resources and the changes.

No placeholders, no template language. Kustomize **patches** (edits) the YAML for you.

---

### Step 15.1: Create the Folder Structure

Inside `k8s-learning`, create:

```text
kustomize-demo/
├── base/
│   ├── kustomization.yaml
│   ├── deployment.yaml
│   ├── service.yaml
│   └── index.html
└── overlays/
    ├── dev/
    │   └── kustomization.yaml
    └── prod/
        ├── kustomization.yaml
        └── resources-patch.yaml
```

---

### Step 15.2: The Base

**`base/deployment.yaml`**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  labels:
    app: web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
      - name: web
        image: nginx:1.25.5-alpine
        ports:
        - containerPort: 80
        resources:
          requests:
            cpu: 50m
            memory: 64Mi
          limits:
            cpu: 100m
            memory: 128Mi
        volumeMounts:
        - name: html
          mountPath: /usr/share/nginx/html
      volumes:
      - name: html
        configMap:
          name: web-html
```

**`base/service.yaml`**:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
  - port: 80
    targetPort: 80
```

**`base/index.html`**:

```html
<h1>Hello from the BASE configuration</h1>
```

**`base/kustomization.yaml`**:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

resources:
- deployment.yaml
- service.yaml

configMapGenerator:
- name: web-html
  files:
  - index.html
```

* **`resources:`**: The YAML files that belong to this base.
* **`configMapGenerator:`**: Instead of writing a ConfigMap by hand, Kustomize **generates** one named `web-html` from the file `index.html`.

---

### Step 15.3: Preview the Base

`kubectl` has Kustomize built in. Render the result **without applying**:

```bash
kubectl kustomize kustomize-demo/base
```

Look closely at the generated ConfigMap's name:

```text
name: web-html-5g7h2k9m8f
```

Kustomize added a **hash suffix**. It also updated the Deployment's `configMap.name` to match. Why is this brilliant? When `index.html` changes, the hash changes, so the Deployment's Pod template changes and Kubernetes rolls out new Pods automatically. (It is the same problem the `checksum/config` trick solved in Helm, solved for free.)

---

### Step 15.4: The Dev Overlay

**`overlays/dev/kustomization.yaml`**:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

namespace: dev

resources:
- ../../base

replicas:
- name: web
  count: 1

configMapGenerator:
- name: web-html
  behavior: replace
  literals:
  - index.html=<h1>DEV environment</h1>
```

Line by line:
* **`namespace: dev`**: Sets `metadata.namespace: dev` on **every** resource. No more `-n` flags.
* **`resources: - ../../base`**: "Start from the base."
* **`replicas:`**: Changes the replica count of the Deployment named `web` to `1` (dev doesn't need high availability).
* **`configMapGenerator` with `behavior: replace`**: Replaces the base's HTML with a dev-specific page. `literals` lets you write the content inline as `key=value`.

---

### Step 15.5: The Prod Overlay

**`overlays/prod/kustomization.yaml`**:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

namespace: prod

resources:
- ../../base

replicas:
- name: web
  count: 3

images:
- name: nginx
  newTag: 1.27-alpine

patches:
- path: resources-patch.yaml

configMapGenerator:
- name: web-html
  behavior: replace
  literals:
  - index.html=<h1>PRODUCTION environment</h1>
```

**`overlays/prod/resources-patch.yaml`**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  template:
    spec:
      containers:
      - name: web
        resources:
          limits:
            cpu: 250m
            memory: 256Mi
```

The two new tools:
* **`images:`**: Finds every container using the image `nginx` and changes only its tag to `1.27-alpine`. This is how CI/CD pipelines bump versions without touching YAML by hand.
* **`patches:`**: A **patch** is a partial YAML that is merged on top of the base. Kustomize matches it by `kind` + `metadata.name` (the Deployment `web`), then by container `name: web`, and overwrites only the `limits`. Everything else (image, ports, volumes) stays as in the base.

---

### Step 15.6: Compare the Two Environments

Render both and compare:

```bash
kubectl kustomize kustomize-demo/overlays/dev
kubectl kustomize kustomize-demo/overlays/prod
```

Check in the output:

| Field | dev | prod |
| :--- | :--- | :--- |
| `namespace` | `dev` | `prod` |
| `replicas` | `1` | `3` |
| `image` | `nginx:1.25.5-alpine` | `nginx:1.27-alpine` |
| `limits.memory` | `128Mi` | `256Mi` |

Same base, two environments, zero copy-paste.

---

### Step 15.7: Deploy Both Environments

Kustomize does not create namespaces by itself here, so create them first:

```bash
kubectl create namespace dev
kubectl create namespace prod
```

Apply with the `-k` flag (`-k` means "this is a Kustomize folder", just like `-f` means "this is a file"):

```bash
kubectl apply -k kustomize-demo/overlays/dev
kubectl apply -k kustomize-demo/overlays/prod
```

Verify:

```bash
kubectl get pods -n dev
kubectl get pods -n prod
```

You will see 1 Pod in `dev` and 3 Pods in `prod`.

Test each one:

```bash
kubectl port-forward svc/web 8085:80 -n prod
```

Open `http://localhost:8085` and you'll see **PRODUCTION environment**. Stop with `Ctrl+C`, then try the same with `-n dev`.

---

### Step 15.8: Preview Changes Safely with `kubectl diff`

Before changing production, always check what *would* change. Edit `overlays/prod/kustomization.yaml` and set `count: 5`, then run:

```bash
kubectl diff -k kustomize-demo/overlays/prod
```

The output shows a diff (`-` lines are current, `+` lines are new): `-  replicas: 3` / `+  replicas: 5`. Nothing has been applied yet. This is the same "review before apply" habit as `helm template`.

Apply it if you're happy, or revert the file.

---

### Step 15.9: Clean Up

```bash
kubectl delete -k kustomize-demo/overlays/dev
kubectl delete -k kustomize-demo/overlays/prod
kubectl delete namespace dev prod
```

Keep the `kustomize-demo` folder. We will push it to Git and deploy it automatically with GitOps in Step 26.

---

### The Senior Engineer Insight: Helm or Kustomize?

| | Helm | Kustomize |
| :--- | :--- | :--- |
| **Approach** | Templates + values | Plain YAML + patches |
| **Best for** | Distributing reusable packages (databases, ingress, monitoring) | Your own apps across dev/staging/prod |
| **Release history & rollback** | Yes (`helm rollback`) | No (use Git history) |
| **Installation** | Separate CLI | Built into `kubectl` |

In real companies you will usually see **both**: Helm to install third-party software, Kustomize to manage in-house applications per environment.

---

### Your Turn
1. Build the `kustomize-demo` folder with the base and both overlays.
2. Run `kubectl kustomize` on base, dev and prod and find the hash suffix and the differences.
3. Apply both overlays and verify 1 Pod in `dev` and 3 in `prod`.
4. Change the prod replica count and preview it with `kubectl diff -k`.
5. Clean up.

Once you've compared both environments, we will move to **Step 16: StatefulSets — Running Databases with Stable Identity and Storage**.
