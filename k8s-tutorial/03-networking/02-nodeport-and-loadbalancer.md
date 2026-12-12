# Chapter 3.2 — NodePort and LoadBalancer

> **Section:** 3 — Networking · **Lesson time:** ~35 min · **Video length:** ~14 min
> **Prerequisites:** Chapter 3.1 (Services: ClusterIP)
> **Tested:** ⚠️ Not tested. The commands are written for Docker Desktop Kubernetes v1.36 on Windows 11. The outputs are representative (written from the expected behaviour, not captured from a run), so your names, IPs and timings will differ.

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
deployment.apps/hello created
Waiting for deployment "hello" rollout to finish: 0 of 3 updated replicas are available...
Waiting for deployment "hello" rollout to finish: 1 of 3 updated replicas are available...
Waiting for deployment "hello" rollout to finish: 2 of 3 updated replicas are available...
deployment "hello" successfully rolled out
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
service/hello-nodeport created
NAME             TYPE       CLUSTER-IP     EXTERNAL-IP   PORT(S)        AGE
hello-nodeport   NodePort   10.96.141.32   <none>        80:30080/TCP   0s
```

Read the `PORT(S)` column `80:30080/TCP` as "Service port 80, node port 30080".

### Step 3 — Try it from Windows (it fails, and that is expected)

```powershell
curl.exe -m 5 http://localhost:30080
```

```
curl: (28) Connection timed out after 5002 milliseconds
```

- We use `curl.exe`, not `curl`: in Windows PowerShell 5.1, `curl` is an alias for a different command (`Invoke-WebRequest`).
- `-m 5` = give up after 5 seconds.

It fails because the node port is open inside the `desktop-control-plane` container, and Docker Desktop does not publish it to Windows. Prove that the node port itself works by calling it from **inside** the node container:

```powershell
docker exec desktop-control-plane curl -s http://localhost:30080
```

```
Hello from hello-7b655b9d7-ndpff
```

Inside the node, `localhost:30080` answers. The NodePort is fine — it is just not visible to Windows.

### Step 4 — Reach the Service with port-forward

```powershell
kubectl port-forward service/hello-nodeport 8090:80
```

```
Forwarding from 127.0.0.1:8090 -> 5678
Forwarding from [::1]:8090 -> 5678
```

The command keeps running. `8090:80` means "local port 8090 on my laptop → Service port 80". Open a **second** PowerShell window and run:

```powershell
curl.exe http://localhost:8090
```

```
Hello from hello-7b655b9d7-rcpq2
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
service/hello-lb created
NAME       TYPE           CLUSTER-IP     EXTERNAL-IP   PORT(S)          AGE
hello-lb   LoadBalancer   10.96.88.170   localhost     8120:31545/TCP   1s
```

- `EXTERNAL-IP` may show `<pending>` for a few seconds first. Depending on your Docker Desktop version it then shows `localhost` or an internal IP; either way, the app answers on `localhost:8120` from Windows.
- `PORT(S) 8120:31545/TCP` shows that a LoadBalancer Service **also** got a random nodePort (31545), because it is built on top of NodePort.

### Step 6 — Open it from Windows

```powershell
curl.exe http://localhost:8120
curl.exe http://localhost:8120
curl.exe http://localhost:8120
```

```
Hello from hello-7b655b9d7-ndpff
Hello from hello-7b655b9d7-zjr6p
Hello from hello-7b655b9d7-ndpff
```

Open `http://localhost:8120` in your browser too, and refresh a few times.

Unlike port-forward, the LoadBalancer spreads the requests: different pods answer. (Your browser may keep showing the same pod, because it reuses one open connection; `curl.exe` opens a new connection each time.)

## How it works

1. **NodePort:** when you create the Service, kube-proxy on every node adds a rule: "traffic arriving at this node on port 30080 → the Service → one of the pods on 5678". The ClusterIP part still works as in Chapter 3.1.
2. **Why Windows can't see it:** on Docker Desktop the node is the `desktop-control-plane` container. Port 30080 is open inside that container's network, but Docker Desktop does not publish it to Windows, so the request never arrives.
3. **port-forward:** kubectl asks the API server to open a stream to **one** pod behind the Service. Your local port 8090 is connected to that pod's port 5678 through the API server. No Service load balancing happens, which is why only one pod answers.
4. **LoadBalancer:** Kubernetes first sets up everything a NodePort Service has. Then a controller (in the cloud, the cloud controller manager; on Docker Desktop, a built-in helper) creates a load balancer that forwards its port (8120) to the nodes, and writes its address into `EXTERNAL-IP`. From there, kube-proxy spreads the traffic over the pods.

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

```
service "hello-lb" deleted from default namespace
service "hello-nodeport" deleted from default namespace
deployment.apps "hello" deleted from default namespace
NAME                 TYPE        CLUSTER-IP   EXTERNAL-IP   PORT(S)   AGE
service/kubernetes   ClusterIP   10.96.0.1    <none>        443/TCP   2h
```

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

**Target length:** ~14 min · **Format:** screen recording (terminal + browser), optional face-cam in intro/outro

### Before you record
- [ ] Clean state: `kubectl get all` shows only `service/kubernetes`.
- [ ] `hello-deployment.yaml` from Chapter 3.1 is in the folder; `docker pull hashicorp/http-echo:1.0` done.
- [ ] Ports 8090 and 8120 are free on Windows (close Jenkins or anything else using them).
- [ ] Two PowerShell windows open side by side, plus a browser.
- [ ] Font size ≥ 18; notifications off.

### Scene 1 — Hook (0:00–0:45)
**On screen:** Face-cam or title card "NodePort and LoadBalancer".
**Say:** "In the last video we built a Service, and it worked great... but only from inside the cluster. Your browser couldn't see it at all. Today we open the door to the outside. We'll try three different ways, one of them is going to fail on purpose, and by the end you'll have the app open in your browser."

### Scene 2 — The three Service types (0:45–2:30)
**On screen:** The "three Service types build on each other" diagram.
**Say:** "First, a quick picture that makes the rest easy. There are three Service types, and they stack like building blocks. ClusterIP is the base: a stable address inside the cluster. NodePort is ClusterIP plus a port opened on every node. And LoadBalancer is NodePort plus a real load balancer sitting in front. So each type just adds one more way in."

### Scene 3 — NodePort (2:30–5:30)
**Do:** `kubectl apply -f hello-deployment.yaml`, `kubectl rollout status deployment hello`. Show `hello-nodeport.yaml` in VS Code.
**Say:** "Here's a NodePort Service. Same selector as before, same port and target port, plus one new line: node port, thirty thousand and eighty. Node ports always come from a special range, thirty thousand to about thirty-two thousand, so they never clash with normal ports on the machine."
**Do:** `kubectl apply -f hello-nodeport.yaml`, `kubectl get service hello-nodeport`.
**Say:** "Read this ports column as 'Service port eighty, node port thirty thousand and eighty'. So in theory I can now open localhost, port thirty thousand eighty... let's try."
**Do:** `curl.exe -m 5 http://localhost:30080`.
**Say:** "And... nothing. It times out. That's not a mistake in our YAML. Quick side note: I'm typing curl dot exe, because in Windows PowerShell plain 'curl' is actually a different command."

### Scene 4 — Why it fails here (5:30–7:00)
**Do:** `docker exec desktop-control-plane curl -s http://localhost:30080`.
**Say:** "Here's what's going on. On Docker Desktop, our node isn't a real machine. It's a Docker container called desktop-control-plane. If I run curl *inside* that container... it works. So the node port is fine. Docker Desktop just doesn't pass that port through to Windows. On a real Linux server or a cloud VM, NodePort works exactly the way I described. On our laptop lab, we need another way in."

### Scene 5 — port-forward (7:00–9:00)
**Do:** In window 1: `kubectl port-forward service/hello-nodeport 8090:80`. In window 2: `curl.exe http://localhost:8090` a few times. Open it in the browser.
**Say:** "That other way is port-forward. It's like a private tunnel from my laptop straight into the cluster. Local port eighty-ninety goes to the Service's port eighty. And there it is. One thing to notice, though: it's always the same pod answering. Port-forward picks one pod when it starts and sticks with it. So it's brilliant for testing and debugging, but it's not how you'd publish an app for real users."
**Do:** Ctrl+C in window 1.

### Scene 6 — LoadBalancer (9:00–12:30)
**On screen:** VS Code with `hello-lb.yaml`.
**Say:** "Now the proper way: a LoadBalancer Service. I'm using port eighty-one twenty, because eighty-eighty is often taken on a developer laptop, for example by Jenkins."
**Do:** `kubectl apply -f hello-lb.yaml`, `kubectl get service hello-lb`.
**Say:** "Look at the external IP column. On Docker Desktop, a small built-in helper plays the part of the cloud and makes this reachable on localhost. If it says pending, just give it a few seconds."
**Do:** `curl.exe http://localhost:8120` three times, then open it in the browser and refresh.
**Say:** "And now different pods answer, because this goes through the real Service load balancing. In the browser you might keep seeing the same pod. That's just the browser reusing its connection, nothing's wrong."
**Say:** "In the cloud, this exact same YAML would create a real cloud load balancer with a public IP address. Which is great... except each one costs money. So if you have twenty apps, you don't want twenty load balancers. That's the problem Ingress solves, and we'll get to it in chapter three-four."

### Final scene — Recap & next chapter (12:30–14:00)
**Do:** Run the Cleanup commands.
**Say:** "Let's recap. NodePort opens one port on every node, in the thirty-thousand range. On our Docker Desktop lab you can't reach it from Windows, because the node is a container. Port-forward is your private tunnel for testing. And LoadBalancer gives you a real front door, here on localhost, and in the cloud a real paid load balancer. Next up: how pods find each other by name, with DNS. See you there."

### Editing notes
- Show the "LoadBalancer = NodePort + LB" stack as an overlay during Scene 2 and again in Scene 6.
- In Scene 3, freeze on the `80:30080/TCP` column with a callout.
- In Scene 5, use a split screen for the two PowerShell windows.
- Cut the 5-second timeout wait in Scene 3.
