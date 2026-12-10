# Chapter 1.1 — What is Kubernetes?

> **Section:** 1 — Getting Started · **Lesson time:** ~25 min · **Video length:** ~12 min
> **Prerequisites:** Basic Docker (images, containers, `docker run`). For the optional demo at the end: Chapter 1.3 (lab setup) done.
> **Tested:** ✅ Docker Desktop Kubernetes v1.36.1 on Windows 11, 2026-12-07

## What you'll build / learn

- Why running containers "by hand" with Docker stops working once you have many of them.
- The four big jobs Kubernetes does for you: **self-healing**, **scaling**, **rollouts** and **spreading work across machines**.
- The single most important idea in Kubernetes: **desired state vs current state**.
- Where Kubernetes fits next to Docker and Docker Compose.
- A 3-minute demo: you delete a running container and watch Kubernetes bring it back.

## Key terms

| Term | Meaning |
|---|---|
| Container | A running copy of an image: your app plus everything it needs, isolated from other apps. You already know this from Docker. |
| Kubernetes (K8s) | An open-source system that runs and manages containers across one or many machines. "K8s" = "K", 8 letters, "s". |
| Cluster | A group of machines that Kubernetes manages as one big computer. |
| Node | One machine (physical or virtual) in the cluster that runs containers. |
| Container orchestration | Automatically starting, stopping, connecting, scaling and repairing many containers. Kubernetes is a container orchestrator. |
| Pod | The smallest thing Kubernetes runs: a wrapper around one (sometimes more) containers. Chapter 2.1 covers it in depth. |
| Deployment | A Kubernetes object that says "keep N copies of this Pod running, and update them safely". Chapter 2.4 covers it. |
| Replica | One copy of a Pod. "3 replicas" = 3 identical Pods. |
| Desired state | What you *want* to be running (for example "3 copies of nginx"). You write it down; Kubernetes stores it. |
| Current state | What is *actually* running right now. |
| Self-healing | Kubernetes notices that the current state no longer matches the desired state (a container crashed, a machine died) and fixes it by itself. |
| Scaling | Changing how many copies of your app run, to handle more or less traffic. |
| Rollout | Replacing the old version of your app with a new one, a few copies at a time, so users see no downtime. |
| Declarative | You describe *what* you want and let the tool work out *how*. The opposite is **imperative**: you give step-by-step commands. |

## Concepts

### The problem: containers at scale

With Docker you run a container like this:

```powershell
docker run -d -p 8080:80 nginx:1.27-alpine
```

That is perfect for one app on one laptop. Now imagine a real company:

- 40 different services (web, API, payments, search, ...), each needing 3–10 copies.
- 20 servers to run them on.
- New versions released several times a day.
- Servers that sometimes crash at 3 a.m.

Ask yourself who does these jobs:

| Job | With plain Docker | With Kubernetes |
|---|---|---|
| A container crashes | You notice (maybe) and restart it | Restarted automatically |
| A whole server dies | You move its containers to other servers by hand | Moved automatically |
| Traffic doubles | You start more containers by hand, on servers with free space | One command (or automatic, Chapter 5.3) |
| New version | You stop old containers and start new ones, hoping nothing breaks | Rolling update with automatic rollback option (Chapter 2.5) |
| Which server has free CPU/RAM? | You keep a spreadsheet | The scheduler decides |
| How does container A find container B? | You hard-code IP addresses | Built-in names and load balancing (Section 3) |

Docker answers "how do I run **a** container?". Kubernetes answers "how do I run **hundreds** of containers, on **many** machines, **all the time**, without a human watching?".

### The key idea: desired state vs current state

You never tell Kubernetes "start a container now". Instead you tell it what the world *should look like*:

> "I want 3 copies of `nginx:1.27-alpine` running."

Kubernetes saves this **desired state**. Then small programs called **controllers** run in an endless loop:

```
        +-------------------------+
        |  1. Observe             |
        |  How many are running?  |  <-- current state
        +-----------+-------------+
                    |
                    v
        +-------------------------+
        |  2. Compare             |
        |  Want 3, have 2         |  <-- desired state
        +-----------+-------------+
                    |
                    v
        +-------------------------+
        |  3. Act                 |
        |  Start 1 more           |
        +-----------+-------------+
                    |
                    +-----> back to 1 (forever)
```

This is called the **reconciliation loop** (reconcile = make two things agree). It is the reason Kubernetes can self-heal: it does not remember that *you* started something; it only keeps checking that reality matches what you asked for.

A good everyday comparison is a room thermostat. You set 22 °C (desired state). The thermostat keeps measuring the room (current state) and turns the heating on or off until they match. You do not say "heat for 10 minutes".

### Where Kubernetes fits next to Docker and Docker Compose

| Tool | What it does | Where it runs | Good for |
|---|---|---|---|
| **Docker** | Builds images and runs single containers | One machine | Building images, running one container |
| **Docker Compose** | Starts a group of related containers from one YAML file | One machine | Local development, small single-server setups |
| **Kubernetes** | Keeps many containers running to a desired state, with self-healing, scaling and rollouts | One or many machines | Production, and learning production skills |

Important points:

- Kubernetes does **not** replace Docker for *building* images. You still write a `Dockerfile` and run `docker build`. Kubernetes *runs* those images.
- Inside the cluster, Kubernetes does not use the Docker engine to run containers. It talks to a **container runtime** (on our lab cluster, **containerd**). Any image built with Docker works, because images follow a common standard (OCI, the Open Container Initiative image format).
- Docker Compose and Kubernetes both use YAML files that describe your app. Compose is simpler; Kubernetes adds the self-healing, scaling and multi-machine features. Many teams use Compose on laptops and Kubernetes in production.

## Hands-on

This demo needs the lab cluster from **Chapter 1.3**. If you have not set it up yet, read this part now and come back to type it after Chapter 1.3. Do not worry about understanding every command yet; each one gets its own chapter later.

### Step 1 — Ask for 3 copies of nginx (the desired state)

```powershell
kubectl create deployment hello --image=nginx:1.27-alpine --replicas=3
```

Expected output:

```
deployment.apps/hello created
```

You did not start 3 containers. You told Kubernetes "I want 3". Wait until it is done:

```powershell
kubectl rollout status deployment/hello
```

```
Waiting for deployment "hello" rollout to finish: 0 of 3 updated replicas are available...
Waiting for deployment "hello" rollout to finish: 1 of 3 updated replicas are available...
Waiting for deployment "hello" rollout to finish: 2 of 3 updated replicas are available...
deployment "hello" successfully rolled out
```

### Step 2 — Look at the current state

```powershell
kubectl get pods
```

```
NAME                     READY   STATUS    RESTARTS   AGE
hello-794dcf845b-9r6xj   1/1     Running   0          5s
hello-794dcf845b-bs49k   1/1     Running   0          5s
hello-794dcf845b-cvkp6   1/1     Running   0          5s
```

Three Pods, all `Running`. Your names will differ (the last part is random).

### Step 3 — Break it on purpose (self-healing)

Copy the name of one Pod from *your* output and delete it:

```powershell
kubectl delete pod hello-794dcf845b-9r6xj
kubectl get pods
```

```
pod "hello-794dcf845b-9r6xj" deleted from default namespace
NAME                     READY   STATUS              RESTARTS   AGE
hello-794dcf845b-bs49k   1/1     Running             0          14s
hello-794dcf845b-cvkp6   1/1     Running             0          14s
hello-794dcf845b-lqw9m   0/1     ContainerCreating   0          4s
```

What to notice: the deleted Pod is gone, but a **new** Pod (`...-lqw9m`, age 4s) is already being created. Desired state = 3, current state dropped to 2, the controller started one more. With plain `docker rm -f`, the container would simply be gone.

### Step 4 — Change the desired state (scaling)

```powershell
kubectl scale deployment hello --replicas=5
kubectl get pods
```

```
deployment.apps/hello scaled
NAME                     READY   STATUS    RESTARTS   AGE
hello-794dcf845b-bm8s6   1/1     Running   0          8s
hello-794dcf845b-bs49k   1/1     Running   0          25s
hello-794dcf845b-cvkp6   1/1     Running   0          25s
hello-794dcf845b-lqw9m   1/1     Running   0          15s
hello-794dcf845b-m5jfg   1/1     Running   0          8s
```

You changed one number. Kubernetes worked out that it needed 2 more Pods and started them.

## How it works

1. `kubectl create deployment` sent your wish ("3 replicas of nginx") to the cluster, which stored it.
2. A controller saw "want 3, have 0" and asked for 3 Pods. Kubernetes picked a node for each and the node started the containers.
3. When you deleted a Pod, the controller saw "want 3, have 2" and created a replacement. Nobody told it to; the reconciliation loop did it.
4. `kubectl scale` only changed the desired number to 5. The same loop did the rest.

Chapter 1.2 opens the box and shows exactly which component does each of these steps.

## Common errors and fixes

| Symptom | Cause | Fix |
|---|---|---|
| `The connection to the server ... was refused` or `Unable to connect to the server` | Kubernetes is not running in Docker Desktop yet | Do Chapter 1.3 first, then check `kubectl get nodes` |
| `error: failed to create deployment: deployments.apps "hello" already exists` | You ran Step 1 twice | Fine — it is already there. Or run Cleanup and start again |
| Pods stay in `ContainerCreating` for a while | The image is being downloaded the first time | Wait 30–60 seconds; check with `kubectl get pods` again |

## Cleanup

```powershell
kubectl delete deployment hello
kubectl get deployments,pods
```

Expected (once the Pods have finished stopping, a few seconds later):

```
No resources found in default namespace.
```

Deleting the Deployment deletes the desired state, so Kubernetes also removes its Pods.

## Recap

- Docker runs containers on one machine; Kubernetes keeps **many** containers running across **many** machines.
- Kubernetes gives you self-healing, scaling, rolling updates and automatic placement of containers.
- You describe the **desired state**; controllers keep comparing it with the **current state** and fix differences (the reconciliation loop).
- You still use Docker (or any tool) to **build** images; Kubernetes **runs** them through a container runtime such as containerd.
- Docker Compose = a group of containers on one machine; Kubernetes = production-grade orchestration.
- Deleting a Pod that a Deployment owns does not "stop the app" — Kubernetes replaces it.

## Practice

1. In your own words, what is the difference between desired state and current state? Give a non-computer example.
2. You run `kubectl scale deployment hello --replicas=2` while 5 Pods are running. What will Kubernetes do?
3. Which tool would you pick for: (a) building an image, (b) running a web app + database on your laptop for development, (c) running 30 services on 10 servers in production?

<details><summary>Answers</summary>

1. Desired state is what you asked for and stored in the cluster; current state is what is really running now. Example: a thermostat set to 22 °C (desired) while the room is 19 °C (current).
2. It compares "want 2, have 5" and deletes 3 Pods until only 2 remain.
3. (a) Docker (`docker build`), (b) Docker Compose, (c) Kubernetes.

</details>

---

⬅️ Previous: [Course overview](../readme.md) · ➡️ Next: [Chapter 1.2 — Kubernetes architecture](02-architecture.md)

---

## 🎬 Recording script

**Target length:** ~12 min · **Format:** screen recording (slides or whiteboard + terminal), optional face-cam in intro/outro

### Before you record
- [ ] Chapter 1.3 lab is working: `kubectl get nodes` shows `desktop-control-plane   Ready`.
- [ ] `kubectl config current-context` shows `docker-desktop`.
- [ ] Clean state: run the Cleanup command; `kubectl get deployments` shows `No resources found`.
- [ ] Pull the image once before recording so the demo is fast: run Step 1, wait, then Cleanup.
- [ ] Terminal font size ≥ 18, notifications off.
- [ ] Prepare 3 simple visuals: the "Docker vs Kubernetes" job table, the reconciliation loop diagram, the Docker / Compose / Kubernetes comparison table.

### Scene 1 — Hook (0:00–0:45)
**On screen:** Face-cam or title card "What is Kubernetes?"
**Say:** "You already know how to run a container with Docker. One command, and your app is up. But what happens when you have forty apps, each needing five copies, spread across twenty servers, and one of those servers dies at three in the morning? Who restarts everything? In this video you will learn the problem Kubernetes solves, the one big idea that makes it work, and at the end I will delete a running container and Kubernetes will bring it back on its own."

### Scene 2 — The problem: containers at scale (0:45–3:00)
**On screen:** The "Docker vs Kubernetes" job table.
**Say:** "With Docker, `docker run` starts one container on one machine. That is great on a laptop. Now picture a real company. Containers crash. Servers die. Traffic doubles on a sale day. New versions ship several times a day. With plain Docker, a human has to notice each of these and fix it by hand. Kubernetes, often written K8s, K, eight letters, s, is a container orchestrator. Orchestration means it starts, stops, connects, scales and repairs containers for you, across many machines that it treats as one big computer called a cluster. Each machine in the cluster is called a node. Look at this table. Container crashes: restarted automatically. Server dies: its work moves to other servers. Traffic doubles: one command, or even automatic. New version: a rolling update, a few copies at a time, so users see no downtime."

### Scene 3 — Desired state vs current state (3:00–5:30)
**On screen:** The reconciliation loop diagram.
**Say:** "Here is the single most important idea in this whole course. You never tell Kubernetes 'start a container now'. You tell it what the world should look like, for example 'I want three copies of nginx'. That is the desired state. What is actually running right now is the current state. Inside Kubernetes, small programs called controllers run a loop forever: observe the current state, compare it with the desired state, and act to fix any difference. This is called the reconciliation loop. Think of a thermostat. You set twenty-two degrees. You never say 'heat for ten minutes'. The thermostat keeps measuring and switches the heating on and off until the room matches. Kubernetes is a thermostat for your containers. This style, where you describe what you want instead of giving step-by-step orders, is called declarative."

### Scene 4 — Docker, Compose and Kubernetes (5:30–7:00)
**On screen:** The Docker / Compose / Kubernetes table.
**Say:** "So does Kubernetes replace Docker? No. You still write a Dockerfile and use docker build to make images. Kubernetes runs those images. Inside the cluster it uses a container runtime, on our lab that is containerd, and any image built with Docker works because images follow a common standard. Docker Compose starts a group of containers from one YAML file, but on one machine only and without self-healing across servers. A common setup is Compose on your laptop and Kubernetes in production. In this course you will run real Kubernetes on your laptop, so you learn the production skills."

### Scene 5 — Demo: self-healing and scaling (7:00–10:30)
**On screen:** Terminal.
**Say:** "Let me show you desired state in action. Do not worry about the commands yet; each one gets its own chapter. I will ask for three copies of nginx."
**Do:** `kubectl create deployment hello --image=nginx:1.27-alpine --replicas=3`, then `kubectl rollout status deployment/hello`, then `kubectl get pods`.
**Say:** "Three Pods. A Pod is the wrapper Kubernetes puts around a container. All three are Running. Now I will be the 3 a.m. disaster and delete one of them."
**Do:** Copy one Pod name; `kubectl delete pod <name>`; immediately `kubectl get pods`.
**Say:** "Look. The one I deleted is gone, but there is a brand new Pod, only a few seconds old, already being created. I did not ask for that. The controller saw 'want three, have two' and fixed it. Now let me change the desired state."
**Do:** `kubectl scale deployment hello --replicas=5`, then `kubectl get pods`.
**Say:** "I changed one number, from three to five. Kubernetes worked out that it needed two more and started them. That is scaling."

### Scene 6 — Cleanup (10:30–11:15)
**Do:** `kubectl delete deployment hello`, then `kubectl get deployments,pods`.
**Say:** "To clean up, I delete the Deployment, which is the desired state. With nothing desired anymore, Kubernetes removes the Pods too. 'No resources found' — we are clean."

### Final scene — Recap & next chapter (11:15–12:00)
**Say:** "Let us recap. Docker runs containers on one machine. Kubernetes keeps many containers running across many machines, with self-healing, scaling and rolling updates. You describe the desired state, and controllers keep fixing the current state to match it. You still build images with Docker. In the next chapter, Kubernetes architecture, we open the box and look at the real components inside our cluster: the API server, etcd, the scheduler, the kubelet and more, and we follow one command all the way to a running container. See you there."

### Editing notes
- Show the reconciliation loop diagram as an animation if you can (arrows lighting up one by one).
- In Scene 5, zoom in on the `AGE` column when the new Pod appears (`4s`) and add a callout "new Pod, created automatically".
- If the image download makes Pods sit in `ContainerCreating`, cut the waiting time.
