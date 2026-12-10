Everything you've done so far ran on **one node**: `docker-desktop`. That hides some of the most important parts of Kubernetes:

* How the **scheduler** spreads Pods across machines.
* What happens when a machine needs **maintenance** or a reboot.
* What happens when a machine **dies**.
* Why DaemonSets (Step 17) matter.

Real clusters have many nodes. So it's time to upgrade your lab, as Phase 1 of the roadmap in the introduction planned.

This is **Step 20: Multi-Node Clusters with `kind`**.

---

### What is kind?

**kind** stands for **K**ubernetes **in** **D**ocker. Each Kubernetes **node** runs as a **Docker container** on your machine. It was built by the Kubernetes project to test Kubernetes itself, so it's a real, standard cluster.

```text
 Your laptop (Docker)
 ├── container: k8s-lab-control-plane   <-- node 1 (API server, scheduler, etcd)
 ├── container: k8s-lab-worker          <-- node 2 (runs your Pods)
 └── container: k8s-lab-worker2         <-- node 3 (runs your Pods)
```

You will keep your Docker Desktop cluster too. `kubectl` can switch between clusters.

---

### Step 20.1: Install kind

* **Windows:** `winget install Kubernetes.kind` (then open a new terminal)
* **macOS:** `brew install kind`
* **Linux:** download the binary from the kind releases page on GitHub (`kubernetes-sigs/kind`).

Verify:

```bash
kind version
```

You need **v0.24.0 or newer**. (From that version, kind's built-in network plugin enforces NetworkPolicies, which we need in Step 21.)

---

### Step 20.2: Describe the Cluster in YAML

Yes, even the cluster itself is declarative. In `k8s-learning`, create `kind-config.yaml`:

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
name: k8s-lab
nodes:
- role: control-plane
- role: worker
- role: worker
```

* **`name: k8s-lab`**: The cluster name.
* **`nodes:`**: One control-plane node (the "brain") and two worker nodes (the "muscle").

Create it:

```bash
kind create cluster --config kind-config.yaml
```

This takes 1–3 minutes. kind automatically adds the new cluster to your kubeconfig and switches `kubectl` to it.

---

### Step 20.3: Contexts — Switching Between Clusters

A **context** is a saved "which cluster + which user" pair in your kubeconfig file (`~/.kube/config`).

```bash
kubectl config get-contexts
```

```text
CURRENT   NAME             CLUSTER          AUTHINFO
          docker-desktop   docker-desktop   docker-desktop
*         kind-k8s-lab     kind-k8s-lab     kind-k8s-lab
```

The `*` marks the active one. Switch any time:

```bash
kubectl config use-context docker-desktop
kubectl config use-context kind-k8s-lab
```

> **Production habit:** Always check your current context before running a destructive command. Many outages started with someone running `kubectl delete` against production while believing they were on staging.

Stay on `kind-k8s-lab` for this chapter.

---

### Step 20.4: Meet Your Nodes

```bash
kubectl get nodes -o wide
```

```text
NAME                    STATUS   ROLES           AGE   VERSION
k8s-lab-control-plane   Ready    control-plane   2m    v1.3x.x
k8s-lab-worker          Ready    <none>          2m    v1.3x.x
k8s-lab-worker2         Ready    <none>          2m    v1.3x.x
```

Now look at them from Docker's point of view:

```bash
docker ps
```

You'll see three containers with the same names. **Each "node" is a container.**

Check the control-plane's **taint** (Step 17 mentioned this):

```bash
kubectl describe node k8s-lab-control-plane
```

Find the `Taints:` line:

```text
Taints: node-role.kubernetes.io/control-plane:NoSchedule
```

Normal Pods will **not** be scheduled on the control-plane. Only Pods with a matching toleration will.

---

### Step 20.5: Watch the Scheduler Spread Pods

```bash
kubectl create deployment spread-demo --image=nginx:1.25.5-alpine --replicas=6
kubectl get pods -o wide
```

Look at the `NODE` column: the Pods are split between `k8s-lab-worker` and `k8s-lab-worker2`, and **none** are on the control-plane (because of the taint).

Now apply the DaemonSet from Step 17:

```bash
kubectl apply -f daemonset.yaml
kubectl get pods -l app=node-log-agent -o wide
```

**Three** agent Pods, one per node, **including** the control-plane, because the DaemonSet has the control-plane toleration. Same file as Step 17, different cluster, different result. That's the point of a DaemonSet.

---

### Step 20.6: Cordon — "No New Pods Here"

Imagine `k8s-lab-worker2` is showing disk errors. You want to stop new work landing on it.

```bash
kubectl cordon k8s-lab-worker2
kubectl get nodes
```

```text
k8s-lab-worker2   Ready,SchedulingDisabled   <none>   10m
```

**Cordon** marks the node as unschedulable. Existing Pods keep running; new Pods go elsewhere. Prove it:

```bash
kubectl scale deployment spread-demo --replicas=10
kubectl get pods -o wide
```

All 4 new Pods land on `k8s-lab-worker`.

---

### Step 20.7: Drain — "Move Everything Off, Safely"

Now you need to reboot `k8s-lab-worker` for a security patch. First uncordon worker2 so there is somewhere to go:

```bash
kubectl uncordon k8s-lab-worker2
```

Then drain worker:

```bash
kubectl drain k8s-lab-worker --ignore-daemonsets --delete-emptydir-data
```

* **`drain`**: Cordons the node **and** evicts (gracefully removes) its Pods. Their Deployments recreate them on other nodes.
* **`--ignore-daemonsets`**: DaemonSet Pods are meant to stay on every node, so drain skips them.
* **`--delete-emptydir-data`**: Accept that `emptyDir` data (Step 19) on this node will be lost.

```bash
kubectl get pods -o wide
```

All `spread-demo` Pods now run on `k8s-lab-worker2`. The node is empty and safe to reboot.

Maintenance done? Bring it back:

```bash
kubectl uncordon k8s-lab-worker
kubectl get pods -o wide
```

**Surprise:** The Pods do **not** move back. Kubernetes doesn't rebalance running Pods automatically. To spread them again, trigger a rolling restart:

```bash
kubectl rollout restart deployment spread-demo
kubectl get pods -o wide
```

---

### Step 20.8: Simulate a Node Crash

Drain is a *polite* removal. Now let's pull the power cable. Because nodes are Docker containers, we can stop one:

```bash
docker stop k8s-lab-worker2
kubectl get nodes -w
```

After roughly 40 seconds:

```text
k8s-lab-worker2   NotReady   <none>   20m
```

The kubelet (the node agent) stopped sending heartbeats, so the control plane marks the node `NotReady`.

Now watch the Pods:

```bash
kubectl get pods -o wide
```

The Pods on `worker2` don't move immediately. By default, Kubernetes waits **5 minutes** before evicting Pods from an unreachable node, in case it's just a short network blip. After that, they show `Terminating` and replacements are created on `k8s-lab-worker`.

Wait about 5 minutes and check again. Then restart the node:

```bash
docker start k8s-lab-worker2
kubectl get nodes
```

It returns to `Ready` and becomes available for new Pods.

> **Senior insight:** This is why production clusters run **at least 2 replicas** of every important app, spread across different nodes (and in the cloud, across different availability zones). One node failing should never take down a service.

---

### Step 20.9: Using Your Own Images in kind

kind nodes have their own container storage, separate from your Docker Desktop images. If you build an image locally (for example, your `express-web` app), load it into the cluster:

```bash
kind load docker-image <image-name>:<tag> --name k8s-lab
```

Then set `imagePullPolicy: IfNotPresent` in the Deployment so Kubernetes uses the loaded image instead of pulling from Docker Hub.

---

### Step 20.10: Clean Up (Keep the Cluster)

```bash
kubectl delete deployment spread-demo
kubectl delete -f daemonset.yaml
```

**Keep the `k8s-lab` cluster running.** We'll use it for the next chapters. When you're completely finished with it someday:

```bash
kind delete cluster --name k8s-lab
```

---

### Your Turn
1. Install kind and create the 3-node `k8s-lab` cluster.
2. Switch contexts back and forth with `kubectl config use-context`.
3. Watch 6 Pods spread across two workers; apply the DaemonSet and get 3 agents.
4. Cordon a node, scale up, and see where Pods land.
5. Drain a node, uncordon it, and do a `rollout restart` to rebalance.
6. Stop a node with `docker stop`, observe `NotReady` and the 5-minute eviction, then start it again.

Once you've survived a node crash, we will move to **Step 21: NetworkPolicies — Firewalls Between Your Pods**.
