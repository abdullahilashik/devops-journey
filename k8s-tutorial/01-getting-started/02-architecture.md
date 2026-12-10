# Chapter 1.2 — Kubernetes architecture

> **Section:** 1 — Getting Started · **Lesson time:** ~35 min · **Video length:** ~15 min
> **Prerequisites:** Chapter 1.1. For the hands-on part: Chapter 1.3 (lab setup) done.
> **Tested:** ✅ Docker Desktop Kubernetes v1.36.1 on Windows 11, 2026-12-07

## What you'll build / learn

- The two halves of every cluster: the **control plane** (the brain) and the **nodes** (the workers).
- What each core component does: kube-apiserver, etcd, kube-scheduler, kube-controller-manager, cloud-controller-manager, kubelet, kube-proxy and the container runtime.
- How to **see these components for real** on your own cluster (read-only commands).
- The full journey of one command: `kubectl apply` → a running container.

## Key terms

| Term | Meaning |
|---|---|
| Control plane | The set of programs that make the decisions for the cluster: store the desired state, choose nodes, run controllers. |
| Worker node | A machine that runs your app containers. On our lab, one machine is both control plane and worker. |
| kube-apiserver | The "front door" of the cluster. Every request (from you, from other components) goes through it, over HTTPS. |
| etcd | A small, reliable key-value database (it stores data as "key → value" pairs). It holds the whole state of the cluster. Only the API server talks to it. |
| kube-scheduler | Picks which node each new Pod should run on. |
| kube-controller-manager | Runs the built-in controllers (the reconciliation loops from Chapter 1.1), for example the one that keeps the right number of Pods. |
| cloud-controller-manager | Talks to a cloud provider (AWS, Azure, ...) to create things like cloud load balancers. Only present when a cloud (or something that acts like one) is involved. |
| kubelet | An agent on every node. It receives the list of Pods for its node and makes the container runtime start them, then reports their status. |
| kube-proxy | Runs on every node and sets up network rules so that a Service (a stable address for a group of Pods, Section 3) forwards traffic to the right Pods. |
| Container runtime | The program that actually starts and stops containers on a node. Our lab uses **containerd**. |
| kubectl | The command-line tool you use to talk to the API server. Pronounced "kube-control" or "kube-cuttle". |
| Static Pod | A Pod that the kubelet starts directly from a file on the node, without the scheduler. The control-plane components run like this on our lab. |
| Namespace | A named folder inside the cluster that groups objects. System components live in the `kube-system` namespace (Chapter 4.4 covers namespaces). |
| Add-on | An extra component that is not part of core Kubernetes but most clusters need, for example CoreDNS (the cluster's DNS server) and a network plugin. |

## Concepts

### The big picture

```
                     you
                      |  kubectl (HTTPS requests)
                      v
+-------------------- CONTROL PLANE -----------------------+
|                                                          |
|   +----------------+        +--------+                   |
|   | kube-apiserver |<------>|  etcd  |  (cluster state)  |
|   +----------------+        +--------+                   |
|      ^          ^                                        |
|      |          |                                        |
| +----+------+ +-+-----------------------+  +------------+ |
| | scheduler | | controller-manager      |  | cloud-ctrl- | |
| +-----------+ | (Deployment, ReplicaSet,|  | manager     | |
|               |  Node, Job controllers) |  | (optional)  | |
|               +-------------------------+  +------------+ |
+----------------------------^-----------------------------+
                             | watch / report status
+--------------------- WORKER NODE ------------------------+
|   +---------+     +-------------------------+            |
|   | kubelet |---->| container runtime       |--> containers
|   +---------+     | (containerd)            |   (in Pods) |
|   +------------+  +-------------------------+            |
|   | kube-proxy |  (network rules for Services)           |
|   +------------+                                         |
+----------------------------------------------------------+
```

Two rules make the picture easy to remember:

1. **Everything talks to the API server.** The scheduler, the controllers and the kubelets never talk to each other directly. They read and write objects through the API server.
2. **Only the API server talks to etcd.** etcd is the single source of truth. If etcd is lost without a backup, the cluster forgets everything you deployed.

### Control plane components

| Component | Job in one sentence | Analogy (a restaurant) |
|---|---|---|
| kube-apiserver | Checks every request (who are you? is this allowed? is the YAML valid?) and saves it. | The waiter who takes every order |
| etcd | Stores all objects and their state. | The order book |
| kube-scheduler | For each new Pod with no node yet, picks the best node (enough free CPU/memory, rules you set). | The head chef deciding which cook takes the order |
| kube-controller-manager | Runs many controllers, each fixing one kind of difference between desired and current state. | The manager checking every table got what it ordered |
| cloud-controller-manager | Asks the cloud for real load balancers, disks, etc. | The supplier who delivers extra furniture |

On a real cloud cluster (Section 10) the cloud-controller-manager creates, for example, an AWS load balancer when you ask for a `LoadBalancer` Service. Docker Desktop has no cloud, so it runs a small helper container, `kind-cloud-provider`, that plays this role on your laptop. That is why `LoadBalancer` Services work at `localhost` in our lab (Chapter 1.3).

### Node components

| Component | Job in one sentence |
|---|---|
| kubelet | Watches the API server for Pods assigned to its node, tells the runtime to start their containers, restarts them if they crash, and reports status back. |
| container runtime (containerd) | Pulls images and runs containers. Kubernetes talks to it through a standard plug-in interface called CRI (Container Runtime Interface). |
| kube-proxy | Turns Services into network rules on the node so traffic reaches the right Pods. |

Note: the kubelet and containerd are normal programs running on the node, **not** Pods. That is why you will not see them in `kubectl get pods`. kube-proxy usually runs as a Pod.

### The journey: `kubectl apply` → running container

```
 1. kubectl apply -f pod.yaml  ─────► kube-apiserver
 2. apiserver: authenticate, authorize, validate ──► saves Pod to etcd
                                                    (nodeName: empty, status: Pending)
 3. kube-scheduler (watching): "new Pod with no node" ──► picks a node,
                                                    writes nodeName via apiserver
 4. kubelet on that node (watching): "a Pod for me!" ──► asks containerd
 5. containerd: pulls the image (if needed), creates and starts the container
 6. kubelet ──► reports status "Running" to apiserver ──► saved in etcd
 7. kubectl get pods ──► apiserver reads etcd ──► you see Running
```

If you create a **Deployment** instead of a single Pod, one more actor joins at the start: a controller in kube-controller-manager sees the Deployment and creates the Pods for it (steps 2–7 then happen for each Pod).

## Hands-on

All commands in this chapter only **read** information. They change nothing.

### Step 1 — See your node

```powershell
kubectl get nodes -o wide
```

```
NAME                    STATUS   ROLES           AGE   VERSION   INTERNAL-IP   EXTERNAL-IP   OS-IMAGE                       KERNEL-VERSION                              CONTAINER-RUNTIME
desktop-control-plane   Ready    control-plane   74m   v1.36.1   172.21.0.2    <none>        Debian GNU/Linux 13 (trixie)   6.18.33.2-microsoft-standard-WSL2 (amd64)   containerd://2.3.1
```

What to notice:

- **One node**, named `desktop-control-plane`, with the role `control-plane`. In our lab, the same node is the brain **and** the worker. Real clusters separate them.
- `VERSION v1.36.1` is the kubelet version on that node.
- `CONTAINER-RUNTIME containerd://2.3.1` — the container runtime is containerd, not the Docker engine.
- `OS-IMAGE Debian` and `KERNEL ... WSL2`: the "node" is really a Linux container running inside Docker Desktop's WSL2 virtual machine. Your IP and age will differ.

You can see that container from Docker's side:

```powershell
docker ps --format "table {{.Names}}\t{{.Image}}"
```

```
NAMES                       IMAGE
kind-cloud-provider         docker/desktop-cloud-provider-kind:v0.8.0
kind-registry-mirror        docker/desktop-containerd-registry-mirror:v0.0.5
desktop-control-plane       kindest/node:v1.36.1
...
```

`desktop-control-plane` is the node. `kind-cloud-provider` is the cloud-controller helper mentioned above. (`...` = your own other containers, if any.)

### Step 2 — See the control-plane components

```powershell
kubectl get pods -n kube-system
```

`-n kube-system` means "look in the `kube-system` namespace", where system components live.

```
NAME                                            READY   STATUS    RESTARTS      AGE
coredns-589f44dc88-d7czq                        1/1     Running   0             73m
coredns-589f44dc88-rlmwc                        1/1     Running   0             73m
etcd-desktop-control-plane                      1/1     Running   0             73m
kindnet-h9m85                                   1/1     Running   0             73m
kube-apiserver-desktop-control-plane            1/1     Running   0             74m
kube-controller-manager-desktop-control-plane   1/1     Running   2 (31m ago)   73m
kube-proxy-smrrn                                1/1     Running   0             73m
kube-scheduler-desktop-control-plane            1/1     Running   2 (31m ago)   74m
```

Match them with the diagram:

| Pod | Component |
|---|---|
| `kube-apiserver-desktop-control-plane` | API server |
| `etcd-desktop-control-plane` | etcd database |
| `kube-scheduler-desktop-control-plane` | scheduler |
| `kube-controller-manager-desktop-control-plane` | controller manager |
| `kube-proxy-...` | kube-proxy (node component) |
| `coredns-...` (2 copies) | Add-on: the cluster DNS server (Chapter 3.3) |
| `kindnet-...` | Add-on: the network plugin that gives every Pod an IP address |

The four control-plane Pods end with the node name. That is because they are **static Pods**: the kubelet starts them from files on the node. Ask Kubernetes who owns one of them:

```powershell
kubectl get pod etcd-desktop-control-plane -n kube-system -o jsonpath="{.metadata.ownerReferences[0].kind}"
```

```
Node
```

Its owner is the **Node** itself, not a Deployment. (`-o jsonpath=...` prints just one field; Chapter 1.4 explains output formats.) A non-zero `RESTARTS` count on the scheduler or controller manager is normal on a laptop after sleep or heavy load; the kubelet restarted them, which is self-healing at work.

You can filter just the control plane with a label (labels are explained in Chapter 1.5):

```powershell
kubectl get pods -n kube-system -l tier=control-plane
```

```
NAME                                            READY   STATUS    RESTARTS      AGE
etcd-desktop-control-plane                      1/1     Running   0             74m
kube-apiserver-desktop-control-plane            1/1     Running   0             74m
kube-controller-manager-desktop-control-plane   1/1     Running   2 (32m ago)   74m
kube-scheduler-desktop-control-plane            1/1     Running   2 (32m ago)   74m
```

### Step 3 — Find the API server and the kubelet

Where does kubectl send its requests?

```powershell
kubectl cluster-info
```

```
Kubernetes control plane is running at https://127.0.0.1:60836
CoreDNS is running at https://127.0.0.1:60836/api/v1/namespaces/kube-system/services/kube-dns:dns/proxy
```

That HTTPS address is the kube-apiserver (your port number will differ). Ask the API server if it is healthy:

```powershell
kubectl get --raw /livez
```

```
ok
```

The kubelet and containerd are not Pods, so look at the node's details instead:

```powershell
kubectl describe node desktop-control-plane | Select-String "Kubelet Version|Container Runtime"
```

```
  Container Runtime Version:  containerd://2.3.1
  Kubelet Version:            v1.36.1
```

You can even ask the kubelet itself, through the API server, if it is healthy:

```powershell
kubectl get --raw "/api/v1/nodes/desktop-control-plane/proxy/healthz"
```

```
ok
```

### Step 4 — Watch the journey of one Pod

This step creates one small Pod and deletes it at the end.

```powershell
kubectl run web --image=nginx:1.27-alpine
kubectl get events --sort-by=.metadata.creationTimestamp
```

```
LAST SEEN   TYPE     REASON      OBJECT    MESSAGE
2s          Normal   Scheduled   pod/web   Successfully assigned default/web to desktop-control-plane
1s          Normal   Pulled      pod/web   Container image "nginx:1.27-alpine" already present on machine and can be accessed by the pod
1s          Normal   Created     pod/web   Container created
0s          Normal   Started     pod/web   Container started
```

**Events** are short messages that components write through the API server. Read them as the journey:

- `Scheduled` — written by the **scheduler**: it chose `desktop-control-plane`.
- `Pulled` — written by the **kubelet**: the image was already on the node. The very first time you will see `Pulling` and then `Successfully pulled image ...`.
- `Created`, `Started` — the **kubelet** asked **containerd** to create and start the container.

Then:

```powershell
kubectl get pod web -o wide
```

```
NAME   READY   STATUS    RESTARTS   AGE   IP            NODE                    NOMINATED NODE   READINESS GATES
web    1/1     Running   0          2s    10.244.0.15   desktop-control-plane   <none>           <none>
```

The Pod got its own IP address (from the network plugin) and runs on our single node.

## How it works

When you ran `kubectl run web`:

1. kubectl sent an HTTPS request to the **kube-apiserver** at `127.0.0.1:<port>`.
2. The API server checked your identity and permissions, validated the Pod, and stored it in **etcd** with no node assigned.
3. The **kube-scheduler**, which watches for Pods without a node, picked `desktop-control-plane` and recorded that choice (event `Scheduled`).
4. The **kubelet** on that node saw a new Pod for itself and asked **containerd** to get the image and start the container (events `Pulled`, `Created`, `Started`).
5. The kubelet reported `Running` back to the API server, which saved it in etcd. `kubectl get pod` read that state.

No component told another one what to do directly; each one watched the API server and reacted. This "everyone watches the API server" design is why Kubernetes keeps working when one part restarts: it simply catches up from the stored state.

## Common errors and fixes

| Symptom | Cause | Fix |
|---|---|---|
| `Unable to connect to the server` / `connection refused` | Kubernetes is stopped in Docker Desktop, or Docker Desktop is still starting | Start Docker Desktop, wait for Kubernetes to show as running, try again (Chapter 1.3) |
| `Unable to connect to the server: net/http: TLS handshake timeout` | The API server is overloaded or the laptop is short on memory | Wait a minute and retry; close heavy programs; give Docker Desktop more memory |
| `No resources found in default namespace.` when looking for system Pods | You forgot `-n kube-system` | Add `-n kube-system` |
| You look for a `kubelet` Pod and cannot find it | The kubelet is not a Pod; it is a program on the node | Use `kubectl describe node <name>` or `kubectl get nodes -o wide` |
| `kubectl get componentstatuses` prints a deprecation warning | That command is deprecated | Use `kubectl get --raw /livez` and `kubectl get pods -n kube-system` instead |

## Cleanup

Only Step 4 created something.

```powershell
kubectl delete pod web
kubectl get pods
```

```
pod "web" deleted from default namespace
No resources found in default namespace.
```

Never delete anything in `kube-system`: those Pods are your cluster.

## Recap

- A cluster = a **control plane** (decides) + **nodes** (run containers). Our lab has one node that does both.
- Control plane: **kube-apiserver** (front door), **etcd** (database), **kube-scheduler** (picks a node), **kube-controller-manager** (reconciliation loops), **cloud-controller-manager** (talks to a cloud; Docker Desktop uses a helper container instead).
- Node: **kubelet** (starts Pods on its node), **kube-proxy** (Service network rules), **container runtime** (containerd).
- Everything talks to the API server; only the API server talks to etcd.
- `kubectl get pods -n kube-system` and `kubectl get nodes -o wide` show the real components.
- Events (`kubectl get events`) let you watch the journey: Scheduled → Pulled → Created → Started.

## Practice

1. Which component decides on which node a new Pod runs? Which component actually starts the container?
2. Run `kubectl get pods -n kube-system -o wide`. What IP address do the control-plane Pods have, and why is it the same as the node's IP?
3. Your teammate deletes the etcd data without a backup. What happens to the Deployments you created?
4. Why can't you find the kubelet with `kubectl get pods -A`?

<details><summary>Answers</summary>

1. The **kube-scheduler** picks the node; the **kubelet** on that node asks the **container runtime** (containerd) to start the container.
2. They show the node's IP (`172.21.0.2` on the test machine). Control-plane static Pods use the node's own network (host network) instead of getting a Pod IP. CoreDNS Pods, by contrast, get `10.244.x.x` Pod IPs.
3. They are lost. etcd is the only place the cluster state is stored, so the cluster "forgets" them. This is why production teams back up etcd.
4. The kubelet is a normal program (a system service) on the node, not a Pod. `-A` means all namespaces.

</details>

---

⬅️ Previous: [Chapter 1.1 — What is Kubernetes?](01-what-is-kubernetes.md) · ➡️ Next: [Chapter 1.3 — Lab setup: Kubernetes on Docker Desktop](03-lab-setup.md)

---

## 🎬 Recording script

**Target length:** ~15 min · **Format:** screen recording (diagram + terminal), optional face-cam in intro/outro

### Before you record
- [ ] Kubernetes is running: `kubectl get nodes` shows `Ready`.
- [ ] `kubectl config current-context` shows `docker-desktop`.
- [ ] Clean state: `kubectl get pods` shows `No resources found in default namespace.` (run Cleanup if not).
- [ ] Pull the image once before recording (`docker pull nginx:1.27-alpine`) so Step 4 is fast.
- [ ] Terminal font size ≥ 18, wide window (the `-o wide` output is long), notifications off.
- [ ] Have the big-picture diagram and the journey diagram ready as slides.

### Scene 1 — Hook (0:00–0:45)
**On screen:** Face-cam or the big-picture diagram.
**Say:** "In the last video you saw Kubernetes bring a deleted container back to life. But who actually did that? In this video we open the box. I will show you the brain of the cluster, the workers, and every component by name, and then we will see them for real on our own laptop, and follow one command all the way to a running container."

### Scene 2 — Control plane and nodes (0:45–3:30)
**On screen:** The big-picture diagram.
**Say:** "Every Kubernetes cluster has two halves. The control plane is the brain: it stores what you want and makes decisions. The nodes are the workers: they run your containers. The control plane has four main parts. The kube-apiserver is the front door. Every request, from you or from any other component, goes through it over HTTPS. It checks who you are, whether you are allowed, and whether your request is valid. etcd is a small, very reliable key-value database. It stores the entire state of the cluster, and only the API server talks to it. The kube-scheduler picks a node for every new Pod. And the kube-controller-manager runs the controllers, the reconciliation loops from the last chapter. There is an optional fifth part, the cloud-controller-manager, which talks to a cloud provider to create things like real load balancers. Think of a restaurant: the API server is the waiter, etcd is the order book, the scheduler decides which cook takes the order, and the controller manager checks every table got what it ordered."

### Scene 3 — Node components (3:30–5:00)
**On screen:** Zoom into the worker node part of the diagram.
**Say:** "On every node there are three things. The kubelet is an agent that watches the API server for Pods assigned to its node, asks the container runtime to start them, restarts them if they crash, and reports their status. The container runtime actually runs containers; on our lab it is containerd, not the Docker engine. And kube-proxy turns Services into network rules, which we will meet in Section 3. Two rules to remember: everything talks to the API server, and only the API server talks to etcd."

### Scene 4 — See the node (5:00–6:45)
**On screen:** Terminal.
**Do:** `kubectl get nodes -o wide`
**Say:** "Here is our cluster. One node called desktop-control-plane, with the role control-plane. On our laptop, one node is both the brain and the worker. Look at the container runtime column: containerd. And the OS image is Debian, on a WSL2 kernel. That is because the node is actually a Linux container that Docker Desktop runs for us."
**Do:** `docker ps --format "table {{.Names}}\t{{.Image}}"`
**Say:** "And there it is from Docker's side: desktop-control-plane, made from the kindest/node image. Next to it is kind-cloud-provider. Remember the cloud-controller-manager? Docker Desktop has no cloud, so this helper plays that role. It is the reason LoadBalancer Services will open on localhost in our lab."

### Scene 5 — See the control plane (6:45–9:30)
**Do:** `kubectl get pods -n kube-system`
**Say:** "System components live in a namespace called kube-system, so I add dash n kube-system. Now match them with the diagram: kube-apiserver, etcd, kube-scheduler, kube-controller-manager. Here is kube-proxy, the node component. CoreDNS is the cluster's DNS server, and kindnet is the network plugin that gives every Pod an IP address. Those two are add-ons."
**Do:** `kubectl get pod etcd-desktop-control-plane -n kube-system -o jsonpath="{.metadata.ownerReferences[0].kind}"`
**Say:** "Notice the four control-plane Pods end with the node name. They are static Pods: the kubelet starts them straight from files on the node. Asking who owns etcd's Pod gives 'Node'. If you see restarts on the scheduler or controller manager, that is normal on a laptop; the kubelet restarted them."
**Do:** `kubectl cluster-info`, then `kubectl get --raw /livez`
**Say:** "kubectl sends every request to this HTTPS address: that is the API server. And it answers 'ok' when I ask if it is alive."
**Do:** `kubectl describe node desktop-control-plane | Select-String "Kubelet Version|Container Runtime"`
**Say:** "The kubelet and containerd are not Pods, they are programs on the node, so we find them in the node description."

### Scene 6 — The journey of one Pod (9:30–13:00)
**On screen:** The journey diagram, then terminal.
**Say:** "Now let us follow one command. kubectl sends the Pod to the API server. The API server checks it and saves it in etcd, with no node yet. The scheduler notices a Pod without a node and picks one. The kubelet on that node notices a Pod for itself and asks containerd to pull the image and start the container. Then the kubelet reports back 'Running'. Let us watch that happen."
**Do:** `kubectl run web --image=nginx:1.27-alpine`, then `kubectl get events --sort-by=.metadata.creationTimestamp`
**Say:** "Events are short messages the components write. Scheduled, from the scheduler: it chose our node. Pulled, from the kubelet: the image was already here; the first time you would see Pulling. Created and Started: the kubelet asked containerd to start the container."
**Do:** `kubectl get pod web -o wide`
**Say:** "Running, with its own Pod IP, on our only node. That is the full journey."

### Scene 7 — Cleanup (13:00–13:45)
**Do:** `kubectl delete pod web`, then `kubectl get pods`
**Say:** "I delete my test Pod. And one warning: never delete anything in kube-system. Those Pods are your cluster."

### Final scene — Recap & next chapter (13:45–15:00)
**Say:** "To recap: the control plane decides, the nodes run containers. The API server is the front door, etcd stores everything, the scheduler picks nodes, the controller manager runs the reconciliation loops. On each node, the kubelet starts Pods through containerd, and kube-proxy handles Service traffic. Everything talks to the API server. In the next chapter, Lab setup, we set up this cluster on Docker Desktop step by step, and I will show you three facts about this lab that will save you hours: what works at localhost, what does not, and how to use your own images. See you there."

### Editing notes
- Highlight each Pod name in the `kube-system` list as you name its component (colored boxes matching the diagram).
- Animate the journey diagram step by step, then cut to the events output and highlight each `REASON`.
- The `-o wide` output is long: zoom on `ROLES`, `VERSION` and `CONTAINER-RUNTIME`.
- Blur or ignore your own unrelated containers in the `docker ps` output.
