Look how far you've come. In Step 1 you turned on a single-node cluster and ran `kubectl get nodes`. Since then you've learned how to:

* **Run** workloads: Pods, Deployments, StatefulSets, DaemonSets, Jobs, CronJobs, init containers and sidecars.
* **Connect** them: Services, Ingress, NetworkPolicies.
* **Configure** and **store**: ConfigMaps, Secrets, Sealed Secrets, PVCs.
* **Protect** them: probes, resource limits, namespaces, RBAC, Pod Security.
* **Package** and **deliver** them: Helm, Kustomize, Argo CD, Argo Rollouts.
* **Observe** and **fix** them: troubleshooting, Prometheus, Grafana, alerts.
* **Build** the platform: multi-node kind clusters and a cloud cluster with Terraform.

Now it's time to prove it. This last step has **no copy-paste YAML**. You'll build a complete system yourself, using the previous chapters as your reference, exactly as you would at work.

This is **Step 29: The Capstone Project**.

---

### The Project: Multi-Tier App with GitOps and Observability

Deploy a two-tier application:

```text
  Browser ──> [Ingress: express.local] ──> [web: Express app, 2+ replicas]
                                                  │  (only web may connect)
                                                  v
                                     [postgres: StatefulSet + PVC]

  Everything deployed by Argo CD from Git, and watched by Prometheus + Grafana.
```

* **Frontend:** the Express app from this repository (`lab/express-web/`, port 3000). It has a `Dockerfile` already.
* **Database:** PostgreSQL as a StatefulSet.

> The app doesn't have to actually query the database for this project. The goal is the **platform**: secure, observable, automatically delivered infrastructure around the app. (Connecting the app to PostgreSQL is a stretch goal.)

---

### Milestone 1: The Cluster

**Requirements:**
- [ ] A multi-node `kind` cluster (1 control plane + 2 workers) defined in `kind-config.yaml`. → *Step 20*
- [ ] An Ingress controller installed. → *Step 12*

> **kind + Ingress tip:** Unlike Docker Desktop, kind doesn't expose ports 80/443 on `localhost` automatically. Either use `kubectl port-forward` to the ingress controller's Service, or recreate the cluster with `extraPortMappings` (ports 80/443) on the control-plane node, as described in the Ingress page of the kind documentation. Researching this yourself is part of the exercise.

---

### Milestone 2: The Image

**Requirements:**
- [ ] Add a non-root `USER` to `lab/express-web/Dockerfile` (the `node` base image already includes a user named `node`). → *Step 22*
- [ ] Add a `GET /health` route to `index.js` that returns HTTP 200. → *Step 8*
- [ ] Build the image and either push it to Docker Hub or load it with `kind load docker-image`. → *Step 20*

---

### Milestone 3: The Helm Chart

**Requirements:**
- [ ] A chart `express-web-chart/` written by you (not `helm create`). → *Step 14*
- [ ] Templates: Deployment, Service, Ingress (host `express.local`).
- [ ] Values for: replica count, image repository/tag, resources, ingress host.
- [ ] The Deployment has:
  - [ ] Readiness **and** liveness probes on `/health` → *Step 8*
  - [ ] Requests and limits → *Step 9*
  - [ ] The full security checklist: `runAsNonRoot`, `allowPrivilegeEscalation: false`, drop `ALL` capabilities, `seccompProfile: RuntimeDefault`, `readOnlyRootFilesystem` (+ `emptyDir` for `/tmp` if needed) → *Step 22*
- [ ] `helm lint` passes with zero failures.

---

### Milestone 4: The Database

**Requirements:**
- [ ] PostgreSQL as a StatefulSet with a headless Service and `volumeClaimTemplates`. → *Step 16*
- [ ] The password comes from a **SealedSecret**. No plain Secret in Git. → *Step 23*
- [ ] Data survives deleting `postgres-0`.

---

### Milestone 5: Isolation and Access

**Requirements:**
- [ ] Everything runs in a namespace `capstone` labelled `pod-security.kubernetes.io/enforce: restricted`. → *Steps 10 and 22*
  - (Hint: the official PostgreSQL image may need its own `securityContext` settings to pass `restricted`. Use the error message as your checklist, as in Step 22.3.)
- [ ] NetworkPolicies: default-deny ingress; the Ingress controller may reach `web`; only `web` may reach `postgres` on 5432. → *Step 21*
  - (Hint: to allow traffic from the Ingress controller, use a `namespaceSelector` matching its namespace.)
- [ ] A ServiceAccount `capstone-viewer` that can only `get`/`list`/`watch` Pods and logs in `capstone`. → *Step 13*

---

### Milestone 6: GitOps

**Requirements:**
- [ ] A Git repository containing the Helm chart, the database YAML and the SealedSecret.
- [ ] Argo CD Application(s) with `automated`, `prune` and `selfHeal`. → *Step 26*
- [ ] After the initial Argo CD setup, **no more `kubectl apply` or `helm install`** for this app. Every change goes through Git.

---

### Milestone 7: Observability

**Requirements:**
- [ ] kube-prometheus-stack installed. → *Step 25*
- [ ] A Grafana dashboard (or the built-in *Namespace (Pods)* dashboard) showing CPU and memory of the `capstone` namespace.
- [ ] A PrometheusRule alert that fires when any Pod in `capstone` restarts more than 3 times in 15 minutes.

---

### Acceptance Tests: How You Know You're Done

Run each check. All must pass.

| # | Test | Expected |
| :--- | :--- | :--- |
| 1 | `kubectl get nodes` | 3 nodes `Ready` |
| 2 | Open `http://express.local` (hosts file or `curl --resolve`) | App responds |
| 3 | `kubectl get pods -n capstone -o wide` | `web` Pods spread over both workers, all `READY` |
| 4 | `kubectl exec -n capstone deploy/web -- id` | Not `uid=0` |
| 5 | Delete `postgres-0`, then read your test data | Data still there |
| 6 | `kubectl run np-test -n capstone --rm -it --image=postgres:16-alpine --restart=Never -- pg_isready -h postgres-headless -p 5432 -t 3` | **Fails** (the test Pod isn't `web`). *Note: because the namespace enforces `restricted`, you'll need to pass a compliant `securityContext` with `--overrides`, or run this test from a Pod that you define in YAML. Working that out is part of the test.* |
| 7 | `kubectl auth can-i delete pods -n capstone --as=system:serviceaccount:capstone:capstone-viewer` | `no` |
| 8 | Change `replicaCount` in Git and push | Argo CD scales the app, with no `kubectl` |
| 9 | `kubectl scale deploy/web -n capstone --replicas=7` | Argo CD reverts it |
| 10 | `grep -ri "password" <your-repo>` | No plain-text passwords (SealedSecret only) |
| 11 | Push a broken image tag via Git | You can diagnose it with the Step 24 method and fix it with `git revert` |
| 12 | Grafana | Shows `capstone` CPU/memory |

---

### Stretch Goals (Optional)

Pick any once the core project passes:

1. **Canary releases:** Replace the `web` Deployment with an Argo Rollout and a 20% → 50% → 100% canary. → *Step 27*
2. **Environments:** Use Kustomize overlays (or Helm values files) for `dev` and `prod` namespaces, with one Argo CD Application each. → *Steps 15 and 26*
3. **Full CI/CD:** Make the Jenkins pipeline in this repository build the image, push it with a unique tag (e.g., the Git commit hash), and commit the new tag to the GitOps repo, so Argo CD deploys it. → *Step 26.8*
4. **Real database connection:** Make the Express app read and write to PostgreSQL, with an init container that waits for the database. → *Step 19*
5. **Nightly backup:** A CronJob running `pg_dump` into a PVC every night. → *Step 18*
6. **Cloud:** Run the entire project on the Terraform-built cloud cluster, then destroy it. → *Step 28*

---

### Write It Up (Portfolio)

A project nobody can see doesn't help your career. In your GitOps repository, add a `README.md` with:

1. **An architecture diagram** (a text diagram like the one above is fine).
2. **How to run it**, step by step.
3. **Design decisions:** why Helm vs. Kustomize, why these NetworkPolicies, why these resource limits.
4. **Screenshots:** Argo CD tree, Grafana dashboard, a firing alert.
5. **What you'd do next** for real production (multiple clusters, backups, high-availability PostgreSQL with an operator).

Being able to explain *why* is what interviewers look for.

---

### Where to Go Next: Certifications

As the introduction suggested, certifications give your learning a clear target:

| Certification | Focus | You've already covered |
| :--- | :--- | :--- |
| **CKAD** (Certified Kubernetes Application Developer) | Writing manifests, configuring and debugging apps | Most of Steps 2–19, 22, 24 |
| **CKA** (Certified Kubernetes Administrator) | Cluster architecture, scheduling, networking, storage, RBAC, troubleshooting | Most of this course; add cluster installation with **kubeadm** and **etcd backup/restore** |
| **CKS** (Certified Kubernetes Security Specialist) | Hardening, supply chain, runtime security | Steps 13, 21, 22, 23; requires CKA first |

All three are **hands-on exams in a live terminal**, so the habits you built here (reading `describe` events, writing YAML from memory, `kubectl auth can-i`) are exactly what they test. Practise speed with imperative commands such as `kubectl create deployment ... --dry-run=client -o yaml > file.yaml` to generate YAML skeletons quickly.

---

### Final Words from Your Senior Engineer

The commands will change. Tools come and go: today's Argo CD may be replaced by something else in a few years. What lasts is the mindset you practised in every chapter:

1. **Declare the desired state** and let controllers do the work.
2. **Read before you act**: `describe`, `logs`, `plan`, `diff`.
3. **Assume things will fail**: replicas, probes, limits, rollbacks.
4. **Give the least access needed**: RBAC, NetworkPolicies, non-root containers.
5. **Put everything in Git**, and never put plain secrets there.

Build the capstone, break it on purpose, fix it, and write it up. When every acceptance test passes, you're no longer a beginner. You're ready for real production clusters.

Good luck.
