# Chapter 3.2 — NodePort and LoadBalancer

> **Section:** 3 — Networking · **Lesson time:** ~35 min · **Video length:** ~14 min
> **Prerequisites:** Chapter 3.1 (Services: ClusterIP)
> **Tested:** ✅ Docker Desktop Kubernetes v1.36.1 on Windows 11, 2026-12-07

## What you'll build / learn

- Expose the `hello` app with a **NodePort** Service and understand why it cannot be opened from Windows on this lab.
- Reach any Service from your laptop with **`kubectl port-forward`**.
- Expose the app with a **LoadBalancer** Service and open it at `http://localhost:8120` in your browser.
- Understand what a LoadBalancer Service does in a real cloud.

## Key terms

| Term | Meaning |
|---|---|
| **Node** | A machine (real or virtual) that runs pods. Our lab has one node, `desktop-control-plane`, which is itself a Docker container. |
| **NodePort** | A Service type that opens the same port (30000–32767) on **every node**. Traffic to `<node-IP>:<nodePort>` goes to the Service. |
| **nodePort** | The field that holds that node port number. Kubernetes picks one at random if you do not set it. |
| **LoadBalancer** | A Service type that asks the platform (cloud or Docker Desktop) for an external load balancer with its own address. |
| **External IP** | The address of that load balancer, shown in the `EXTERNAL-IP` column. |
| **Port publishing** | Docker's way to make a container port reachable from the host (`docker run -p 8080:80`). |
| **port-forward** | A kubectl command that opens a tunnel from a port on your laptop to a pod or Service, through the API server. |
| **Cloud controller manager** | A Kubernetes component that talks to a cloud provider (AWS, Azure, GCP) to create load balancers, disks, etc. |

## Concepts

### The three Service types build on each other

```
LoadBalancer  = NodePort  + an external load balancer in front
NodePort      = ClusterIP + a port opened on every node
ClusterIP     = stable internal IP + DNS name     (Chapter 3.1)
```

A NodePort Service still has a ClusterIP. A LoadBalancer Service still has a ClusterIP **and** a nodePort. Each type adds one more way in.

### NodePort

```
outside ──► <any node IP>:30080 ──► Service (ClusterIP) ──► pods :5678
```

- Kubernetes reserves the port range **30000–32767** for node ports, so they do not clash with normal ports on the machine.
- Every node listens on that port, even nodes that run none of the pods.
- It is simple, but you must know node IPs, ports are ugly numbers, and nodes come and go. In production it is mostly used as a building block behind a load balancer.

### Why NodePort does not work from Windows on this lab

On Docker Desktop the "node" is a Docker container named `desktop-control-plane`. The node port `30080` is open **inside that container**, but Docker Desktop does **not publish** node ports to Windows (as `docker run -p` would). So `http://localhost:30080` on Windows finds nothing. On a real Linux server or a cloud VM, NodePort works as described above. Here, we use `kubectl port-forward` to reach the app instead.

### LoadBalancer

```
browser ──► load balancer (EXTERNAL-IP:port) ──► node ports ──► pods
```

- **In the cloud** (AWS EKS, Azure AKS, Google GKE), creating a LoadBalancer Service makes the cloud controller manager create a **real cloud load balancer** (for example an AWS Network Load Balancer) with a public address. It costs money while it exists, and it is deleted when you delete the Service.
- **On Docker Desktop**, a small built-in helper plays the role of the cloud. It makes the Service reachable at **`localhost:<port>`** on Windows. That is why this is the easiest way to open an app in your browser on this lab.

### port-forward

`kubectl port-forward` is a debugging tunnel, not a way to publish an app. It works for any Service type (even ClusterIP), only on your machine, and only while the command runs.

## Hands-on

Work in the folder from Chapter 3.1. You need `hello-deployment.yaml` from that chapter.

### Step 1 — Start the app again

```powershell
kubectl apply -f hello-deployment.yaml
kubectl rollout status deployment hello
```

```
OUT_ROLLOUT
```

### Step 2 — Create a NodePort Service

Create `hello-nodeport.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: hello-nodeport
spec:
  type: NodePort
  selector:
    app: hello
  ports:
    - port: 80           # ClusterIP port (inside the cluster)
      targetPort: 5678   # container port
      nodePort: 30080    # port on every node (30000-32767); omit it to get a random one
```

```powershell
kubectl apply -f hello-nodeport.yaml
kubectl get service hello-nodeport
```

```
OUT_NP_GET
```

Read the `PORT(S)` column `80:30080/TCP` as "Service port 80, node port 30080".

### Step 3 — Try it from Windows (it fails, and that is expected)

```powershell
curl.exe -m 5 http://localhost:30080
```

```
OUT_NP_CURL
```

- We use `curl.exe`, not `curl`: in Windows PowerShell 5.1, `curl` is an alias for a different command (`Invoke-WebRequest`).
- `-m 5` = give up after 5 seconds.

It fails because the node port is open inside the `desktop-control-plane` container, and Docker Desktop does not publish it to Windows. Prove that the node port itself works by calling it from **inside** the node container:

```powershell
docker exec desktop-control-plane curl -s http://localhost:30080
```

```
OUT_NP_INSIDE
```

Inside the node, `localhost:30080` answers. The NodePort is fine — it is just not visible to Windows.

### Step 4 — Reach the Service with port-forward

```powershell
kubectl port-forward service/hello-nodeport 8090:80
```

```
OUT_PF
```

The command keeps running. `8090:80` means "local port 8090 on my laptop → Service port 80". Open a **second** PowerShell window and run:

```powershell
curl.exe http://localhost:8090
```

```
OUT_PF_CURL
```

You can also open `http://localhost:8090` in your browser. Press **Ctrl+C** in the first window to stop the tunnel.

> port-forward picks **one** pod when it starts and sends all traffic to it, so you will always see the same pod name. It does not load-balance.

### Step 5 — Create a LoadBalancer Service

Create `hello-lb.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: hello-lb
spec:
  type: LoadBalancer
  selector:
    app: hello
  ports:
    - port: 8120         # the port on the load balancer (localhost:8120 on Docker Desktop)
      targetPort: 5678
```

We use port 8120 because common ports like 8080 are often already used on a developer laptop (for example by Jenkins).

```powershell
kubectl apply -f hello-lb.yaml
kubectl get service hello-lb
```

```
OUT_LB_GET
```

OUT_LB_NOTE

### Step 6 — Open it from Windows

```powershell
curl.exe http://localhost:8120
curl.exe http://localhost:8120
curl.exe http://localhost:8120
```

```
OUT_LB_CURL
```

Open `http://localhost:8120` in your browser too, and refresh a few times.

OUT_LB_HOW

## How it works

HOW_IT_WORKS

## Common errors and fixes

| Symptom | Cause | Fix |
|---|---|---|
| `curl.exe http://localhost:30080` fails on Windows | Lab limitation: the node is a container and node ports are not published | Use `kubectl port-forward` or a LoadBalancer Service |
| `provided port is not in the valid range. The range of valid ports is 30000-32767` | `nodePort` outside the allowed range | Pick a port between 30000 and 32767, or omit `nodePort` |
| `provided port is already allocated` | Another Service already uses that nodePort | Choose another number or omit `nodePort` |
| `EXTERNAL-IP` stays `<pending>` | The platform has no load-balancer provider (common on bare-metal or minikube clusters) | On Docker Desktop wait a few seconds; elsewhere use port-forward or a tool like MetalLB |
| `unable to listen on port 8090 ... address already in use` | Something on your laptop already uses that local port | Pick another local port: `kubectl port-forward service/hello-nodeport 8091:80` |
| `localhost:8120` does not answer although the Service exists | Another program on Windows uses 8120, or no pods match the selector | Use another port; check `kubectl describe svc hello-lb` for endpoints |

## Cleanup

```powershell
kubectl delete -f hello-lb.yaml -f hello-nodeport.yaml -f hello-deployment.yaml
kubectl get deploy,svc
```

CLEANUP_OUT

Keep `hello-deployment.yaml` — Chapter 3.3 uses it again.

## Recap

- Service types build on each other: ClusterIP → NodePort → LoadBalancer.
- **NodePort** opens a port from 30000–32767 on every node.
- On this lab NodePort is **not** reachable from Windows, because the node is a Docker container whose ports are not published.
- **`kubectl port-forward`** tunnels a local port to any Service or pod — great for testing, not for publishing.
- **LoadBalancer** asks the platform for an external load balancer. Docker Desktop makes it reachable at `localhost:<port>`.
- In the cloud, every LoadBalancer Service creates a real (paid) cloud load balancer.
- To publish many apps through one entry point, you will use Ingress (Chapter 3.4).

## Practice

1. Remove the `nodePort: 30080` line, delete and re-create the Service. Which port did you get?
2. Port-forward directly to the Deployment instead of a Service. What is the command?
3. Change `hello-lb.yaml` so the app opens at `http://localhost:8121`. What did you change?

<details><summary>Answers</summary>

1. A random port between 30000 and 32767 — see `kubectl get svc hello-nodeport`.
2. `kubectl port-forward deployment/hello 8090:5678` (with a Deployment you give the **container** port, 5678).
3. Change `port: 8120` to `port: 8121` and apply again.

</details>

**Previous:** [Chapter 3.1 — Services: ClusterIP](01-services-clusterip.md) · **Next:** [Chapter 3.3 — DNS and service discovery](03-dns-and-service-discovery.md)

---

## 🎬 Recording script

RECORDING_SCRIPT
