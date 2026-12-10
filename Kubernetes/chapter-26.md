Think about how every change has reached your cluster so far: **you typed `kubectl apply` or `helm upgrade` from your laptop.**

In a company, that causes real problems:
* **No audit trail:** Who changed production on Friday at 6 p.m.? Why?
* **Drift:** Someone runs `kubectl scale` during an incident and forgets. Now the cluster no longer matches the YAML files, and nobody knows.
* **Too much access:** Every engineer needs admin credentials to production.

**GitOps** fixes all three with one rule: **Git is the single source of truth.** You never apply changes to the cluster directly. You change Git, and a tool inside the cluster makes the cluster match Git, continuously.

This is **Step 26: GitOps with Argo CD**.

---

### Push vs. Pull Deployment

```text
 PUSH (what you've been doing, and what classic CI pipelines do):
   laptop / CI server ──kubectl apply──> cluster        (needs cluster credentials outside)

 PULL (GitOps):
   you ──git push──> [Git repo] <──watches── [Argo CD inside the cluster] ──applies──> cluster
```

**Argo CD** is a GitOps controller. It:
1. **Watches** a Git repository path.
2. **Compares** what's in Git (desired state) with what's in the cluster (live state).
3. **Syncs**: applies the difference so the cluster matches Git.
4. **Self-heals**: if someone changes the cluster by hand, it changes it back.

Notice this is the same **desired state** idea from Step 3, applied one level higher: a Deployment makes Pods match its spec; Argo CD makes the whole cluster match Git.

---

### Step 26.1: Prepare a Git Repository

1. On GitHub, create a new **public** repository named `k8s-gitops` (public keeps the lab simple: Argo CD can read it without credentials).
2. Clone it and copy in the Kustomize project from Step 15:

```bash
git clone https://github.com/<your-username>/k8s-gitops.git
cd k8s-gitops
cp -r ../k8s-learning/kustomize-demo/base ../k8s-learning/kustomize-demo/overlays .
```

Your repository now looks like:

```text
k8s-gitops/
├── base/
│   ├── kustomization.yaml
│   ├── deployment.yaml
│   ├── service.yaml
│   └── index.html
└── overlays/
    ├── dev/kustomization.yaml
    └── prod/{kustomization.yaml, resources-patch.yaml}
```

3. Commit and push:

```bash
git add .
git commit -m "Add web app base and overlays"
git push
```

> **Never put plain Secrets in this repo.** If the app needed one, you'd commit a SealedSecret (Step 23).

---

### Step 26.2: Install Argo CD

```bash
kubectl create namespace argocd
kubectl apply -n argocd --server-side --force-conflicts -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
```

* **`--server-side`**: Lets the API server do the apply. Argo CD's CRDs are too large for the normal (client-side) apply, which stores a copy of every object in an annotation with a size limit.
* **`--force-conflicts`**: Safe on a fresh install; needed for upgrades.

Wait for the Pods:

```bash
kubectl get pods -n argocd -w
```

---

### Step 26.3: Log In to the Argo CD UI

The initial admin password is stored in a Secret:

**Git Bash / macOS / Linux:**
```bash
kubectl get secret argocd-initial-admin-secret -n argocd -o jsonpath="{.data.password}" | base64 --decode
```

**PowerShell:**
```powershell
$p = kubectl get secret argocd-initial-admin-secret -n argocd -o jsonpath="{.data.password}"
[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($p))
```

Port-forward:

```bash
kubectl port-forward svc/argocd-server -n argocd 8443:443
```

Open `https://localhost:8443`. Your browser warns about a self-signed certificate; accept it for this local lab. Log in as `admin` with that password.

---

### Step 26.4: Declare an Application

Argo CD is configured with... YAML, of course. An **Application** object says *"deploy this Git path into that namespace."*

In `k8s-learning` (not in the GitOps repo), create `argocd-app-dev.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: web-dev
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/<your-username>/k8s-gitops.git
    targetRevision: main
    path: overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: dev
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
    syncOptions:
    - CreateNamespace=true
```

Line by line:
* **`namespace: argocd`**: Application objects live in Argo CD's namespace.
* **`source.repoURL` / `targetRevision` / `path`**: *Which* repo, *which* branch, *which* folder. Argo CD sees `kustomization.yaml` there and runs Kustomize automatically (it also understands Helm charts and plain YAML).
* **`destination.server: https://kubernetes.default.svc`**: "This same cluster" (the API server's internal address).
* **`destination.namespace: dev`**: Where to deploy.
* **`automated:`**: Sync automatically when Git changes (without it, you'd click **Sync** manually).
* **`prune: true`**: If you **delete** a file from Git, delete that object from the cluster too.
* **`selfHeal: true`**: If someone changes the cluster by hand, revert it to match Git.
* **`CreateNamespace=true`**: Create the `dev` namespace if it doesn't exist.

Replace `<your-username>` and apply. This is the **last** `kubectl apply` for this app:

```bash
kubectl apply -f argocd-app-dev.yaml
```

In the UI, the `web-dev` tile appears. Click it to see a live tree: Application → Deployment → ReplicaSet → Pods, plus Service and ConfigMap. Within a minute it shows **Synced** and **Healthy**.

```bash
kubectl get pods -n dev
```

---

### Step 26.5: Experiment 1 — Deploy by Git Push

In your `k8s-gitops` repo, edit `overlays/dev/kustomization.yaml` and change `count: 1` to `count: 2`:

```bash
git commit -am "Scale dev to 2 replicas"
git push
```

Argo CD polls Git about every **3 minutes**. To skip the wait, click **Refresh** on the app in the UI. Then:

```bash
kubectl get pods -n dev
```

Two Pods. **You changed production-style infrastructure without touching `kubectl`.** And `git log` now records who changed what, when, and why.

---

### Step 26.6: Experiment 2 — Self-Healing Against Drift

Pretend you're an engineer making a "quick fix" during an incident:

```bash
kubectl scale deployment web -n dev --replicas=5
kubectl get pods -n dev -w
```

You'll see 3 extra Pods start and, within seconds, get terminated again. Argo CD detected that the cluster **drifted** from Git and corrected it. In the UI, the app's history shows the self-heal.

**Lesson:** In a GitOps cluster, the only way to make a lasting change is through Git. That's a feature, not a limitation.

---

### Step 26.7: Experiment 3 — Rollback with Git

Bad change? Revert the commit:

```bash
git revert HEAD --no-edit
git push
```

Argo CD syncs back to 1 replica. **Your Git history is your deployment history**, and rollback uses the same tool you use for code.

---

### Step 26.8: How This Fits Your CI/CD Lab

Remember the Jenkins lab in this repository (`docker/` and `lab/express-web/`)? Jenkins **builds and pushes** an image. With GitOps, the full flow becomes:

```text
code push ──> Jenkins (CI): test, docker build, docker push image:v42
                     │
                     └──> commits "image tag = v42" into k8s-gitops (e.g. Kustomize `images:` field)
                                         │
                                         v
                           Argo CD (CD) sees the commit and deploys v42
```

CI produces artifacts; Argo CD delivers them. The CI server never needs cluster credentials.

---

### Step 26.9: Clean Up

Deleting the Application with the default settings leaves the deployed objects behind. To remove everything, delete the app and the namespace:

```bash
kubectl delete -f argocd-app-dev.yaml
kubectl delete namespace dev
```

Keep Argo CD installed if you plan to do the capstone (Step 29).

---

### Your Turn
1. Create the `k8s-gitops` repo with the Kustomize base and overlays, and push it.
2. Install Argo CD and log in to the UI.
3. Apply the `web-dev` Application and watch it become Synced and Healthy.
4. Scale via a Git commit; fight drift with `kubectl scale`; roll back with `git revert`.

Once Argo CD has self-healed your manual change, we will move to **Step 27: Progressive Delivery — Canary Releases with Argo Rollouts**.
