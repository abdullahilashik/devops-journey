# Chapter 3.1 — Services: ClusterIP

> **Section:** 3 — Networking · **Lesson time:** ~40 min · **Video length:** ~16 min
> **Prerequisites:** Chapters 1.1–1.5 and 2.1–2.5 (Pods, Deployments, labels and selectors)
> **Tested:** ⚠️ Partly. Steps 1–4 were run on Docker Desktop Kubernetes v1.36.1 on Windows 11, 2026-12-07. The outputs in Steps 5–6 are representative (written from the expected behaviour, not captured from a run).

## What you'll build / learn

- See with your own eyes why you cannot rely on a pod's IP address.
- Put a **Service** in front of a Deployment so other pods can always reach it by one stable name and IP.
- Understand how the Service finds its pods (selector → EndpointSlice) and what `port` and `targetPort` mean.
- Test the Service from inside the cluster with a small "client" pod.

## Key terms

| Term | Meaning |
|---|---|
| **Pod IP** | The private IP address Kubernetes gives each pod. It belongs to that one pod and disappears with it. |
| **Service** | A Kubernetes object that gives a group of pods one stable name and one stable virtual IP, and spreads traffic across them. |
| **ClusterIP** | The default Service type. It gets a virtual IP that works **only inside the cluster**. Also the name of that IP. |
| **Selector** | The label filter in the Service (for example `app: hello`). Every ready pod with matching labels receives traffic. |
| **Endpoint** | One real destination behind a Service: a pod IP plus a port, such as `10.244.0.31:5678`. |
| **EndpointSlice** | The object where Kubernetes stores the list of endpoints for a Service. It is updated automatically when pods come and go. |
| **port** | The port the Service listens on (what clients call). |
| **targetPort** | The port on the pod/container where the traffic is delivered. |
| **kube-proxy** | A program on every node that turns Service IPs into network rules, so traffic to the Service IP reaches a pod. |
| **Load balancing** | Spreading requests across several copies (replicas) of an app. |

## Concepts

### The problem: pod IPs are not stable

Every pod gets its own IP address. But pods are temporary. When a pod crashes, is deleted, or a Deployment rolls out a new version, the old pod is gone and a **new pod with a new IP** takes its place. If a frontend called the backend at `10.244.0.31`, it would break the moment that pod is replaced.

You also usually run several replicas. Which of the three IPs should a client call? The client should not have to know.

### The solution: a Service

A Service is a stable "front door" for a group of pods:

```
                         Service "hello"  (ClusterIP 10.96.7.224, port 80)
   client pod  ──────►   selector: app=hello
                              │   targetPort 5678
              ┌───────────────┼───────────────┐
              ▼               ▼               ▼
        pod 10.244.0.31  pod 10.244.0.33  pod 10.244.0.35
        app=hello        app=hello        app=hello
```

- The Service gets a **ClusterIP** that never changes while the Service exists.
- It also gets a **DNS name** — simply its name, `hello` (Chapter 3.3 explains DNS in detail).
- The Service does not "own" pods. It **finds** them with a **label selector**, exactly like a Deployment does.
- Kubernetes keeps an up-to-date list of the matching, ready pods in an **EndpointSlice**. When a pod is replaced, the list is updated within seconds.
- **kube-proxy** on the node sends each connection to one of the endpoints, so traffic is spread across the replicas.

### port vs targetPort

```
client ──► hello:80  (port)  ──►  pod-IP:5678  (targetPort)  ──► container listening on 5678
```

The client only needs to know the Service port (`80`). The app inside the container can listen on any port (`5678` here). If you leave out `targetPort`, it defaults to the same number as `port`.

### Why "ClusterIP" means "inside only"

The ClusterIP is a virtual address that exists only in the cluster's network rules. Your Windows browser cannot open it. That is on purpose: most services (databases, internal APIs) should never be public. To reach an app from outside, you use other Service types (Chapter 3.2) or an Ingress (Chapter 3.4).

## Hands-on

Create a folder for this section, for example `C:\k8s\03-networking`, and open it in VS Code and in PowerShell.

### Step 1 — Deploy three copies of a small web app

We use `hashicorp/http-echo`, a tiny web server that replies with a fixed text. We make each pod reply with **its own pod name**, so we can see which pod answered.

Create `hello-deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: hello
spec:
  replicas: 3
  selector:
    matchLabels:
      app: hello
  template:
    metadata:
      labels:
        app: hello
    spec:
      containers:
        - name: hello
          image: hashicorp/http-echo:1.0
          args:
            - "-text=Hello from $(POD_NAME)"
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - containerPort: 5678
```

What is new here:
- `env` with `fieldRef: metadata.name` puts the pod's own name into the variable `POD_NAME`. This is called the **Downward API** (a way for a pod to read facts about itself).
- In `args`, Kubernetes replaces `$(POD_NAME)` with that value before starting the container.
- http-echo listens on port **5678** by default.

Apply it and look at the pod IPs:

```powershell
kubectl apply -f hello-deployment.yaml
kubectl get pods -l app=hello -o wide
```

Expected output (your names and IPs will differ):

```
NAME                    READY   STATUS    RESTARTS   AGE   IP            NODE                    NOMINATED NODE   READINESS GATES
hello-7b655b9d7-hkw7t   1/1     Running   0          13s   10.244.0.32   desktop-control-plane   <none>           <none>
hello-7b655b9d7-ndpff   1/1     Running   0          13s   10.244.0.33   desktop-control-plane   <none>           <none>
hello-7b655b9d7-rcpq2   1/1     Running   0          13s   10.244.0.31   desktop-control-plane   <none>           <none>
```

### Step 2 — Prove that pod IPs change

Delete one pod (use one of **your** pod names):

```powershell
kubectl delete pod hello-7b655b9d7-hkw7t
kubectl get pods -l app=hello -o wide
```

```
pod "hello-7b655b9d7-hkw7t" deleted from default namespace
NAME                    READY   STATUS              RESTARTS   AGE   IP            NODE                    NOMINATED NODE   READINESS GATES
hello-7b655b9d7-ndpff   1/1     Running             0          24s   10.244.0.33   desktop-control-plane   <none>           <none>
hello-7b655b9d7-rcpq2   1/1     Running             0          24s   10.244.0.31   desktop-control-plane   <none>           <none>
hello-7b655b9d7-zjr6p   0/1     ContainerCreating   0          5s    <none>        desktop-control-plane   <none>           <none>
```

The Deployment created a replacement pod (`zjr6p`) with a new name. Run the command again after a few seconds: the new pod gets a **new IP** (in our run `10.244.0.35`). The address `10.244.0.32` is gone forever. Anything that used it is now broken.

### Step 3 — Create a ClusterIP Service

Create `hello-service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: hello
spec:
  type: ClusterIP          # the default; you may leave this line out
  selector:
    app: hello             # send traffic to pods with this label
  ports:
    - port: 80             # the port clients call
      targetPort: 5678     # the port the container listens on
```

```powershell
kubectl apply -f hello-service.yaml
kubectl get service hello
```

```
service/hello created
NAME    TYPE        CLUSTER-IP    EXTERNAL-IP   PORT(S)   AGE
hello   ClusterIP   10.96.7.224   <none>        80/TCP    0s
```

- `CLUSTER-IP` is the stable virtual IP. It stays the same until you delete the Service.
- `EXTERNAL-IP <none>` — nothing outside the cluster can use it.
- `PORT(S) 80/TCP` — the Service port.

Tip: `svc` is the short name, so `kubectl get svc` works too.

### Step 4 — See how the Service finds its pods

```powershell
kubectl describe service hello
```

```
Name:                     hello
Namespace:                default
Labels:                   <none>
Annotations:              <none>
Selector:                 app=hello
Type:                     ClusterIP
IP Family Policy:         SingleStack
IP Families:              IPv4
IP:                       10.96.7.224
IPs:                      10.96.7.224
Port:                     <unset>  80/TCP
TargetPort:               5678/TCP
Endpoints:                10.244.0.31:5678,10.244.0.33:5678,10.244.0.35:5678
Session Affinity:         None
Internal Traffic Policy:  Cluster
Events:                   <none>
```

The `Endpoints` line lists the three pod IPs with the **targetPort** `5678`. Notice that `10.244.0.35` — the replacement pod — is already there. The list is stored in an EndpointSlice:

```powershell
kubectl get endpointslices -l kubernetes.io/service-name=hello
```

```
NAME          ADDRESSTYPE   PORTS   ENDPOINTS                             AGE
hello-krs5b   IPv4          5678    10.244.0.31,10.244.0.33,10.244.0.35   1s
```

Kubernetes labels each EndpointSlice with the Service name, so the `-l kubernetes.io/service-name=hello` filter finds it.

> You may see old tutorials use `kubectl get endpoints`. It still works, but on v1.36 it prints `Warning: v1 Endpoints is deprecated in v1.33+; use discovery.k8s.io/v1 EndpointSlice`. Use EndpointSlices.

### Step 5 — Call the Service from inside the cluster

The ClusterIP only works inside the cluster, so we start a small "client" pod there. `busybox` is a tiny image with basic Linux tools, including `wget` (a command-line downloader, like curl).

```powershell
kubectl run client --image=busybox:1.37 -- sleep 3600
kubectl wait --for=condition=Ready pod/client --timeout=60s
```

- `kubectl run` creates a single pod. `-- sleep 3600` is the command it runs: sleep for one hour, so the pod stays alive while we use it.
- `kubectl wait` blocks until the pod is ready.

Now run `wget` inside it with `kubectl exec`:

```powershell
kubectl exec client -- wget -qO- http://hello
```

```
Hello from hello-7b655b9d7-ndpff
```

- `-q` = quiet, `-O-` = print the page to the screen.
- We called the Service by its **name** `hello`. No IP needed.

Call it several times in a loop inside the pod:

```powershell
kubectl exec client -- sh -c "for i in 1 2 3 4 5 6; do wget -qO- http://hello; done"
```

```
Hello from hello-7b655b9d7-rcpq2
Hello from hello-7b655b9d7-ndpff
Hello from hello-7b655b9d7-zjr6p
Hello from hello-7b655b9d7-ndpff
Hello from hello-7b655b9d7-zjr6p
Hello from hello-7b655b9d7-rcpq2
```

Different pods answer: the Service spreads the requests. The order is random, so yours will look different.

The ClusterIP works too (use your own IP from Step 3):

```powershell
kubectl exec client -- wget -qO- http://10.96.7.224
```

```
Hello from hello-7b655b9d7-rcpq2
```

### Step 6 — Show that a Service with no matching pods does not work

Scale the Deployment to zero pods and look at the EndpointSlice:

```powershell
kubectl scale deployment hello --replicas=0
kubectl get endpointslices -l kubernetes.io/service-name=hello
kubectl exec client -- wget -qO- -T 3 http://hello
```

```
deployment.apps/hello scaled
NAME          ADDRESSTYPE   PORTS     ENDPOINTS   AGE
hello-krs5b   IPv4          <unset>   <none>      4m
wget: can't connect to remote host (10.96.7.224): Connection refused
command terminated with exit code 1
```

The Service still exists and still has its IP, but there is nobody behind it. kube-proxy rejects connections to a Service with no endpoints, so the error comes back at once as `Connection refused`. (If it hangs instead, `-T 3` makes wget give up after 3 seconds with `download timed out`.) This is the most common Service problem in real life: **the Service exists but has no endpoints** — usually because the selector does not match the pod labels, or the pods are not ready.

Scale back up:

```powershell
kubectl scale deployment hello --replicas=3
kubectl rollout status deployment hello
kubectl exec client -- wget -qO- http://hello
```

```
deployment.apps/hello scaled
Waiting for deployment "hello" rollout to finish: 0 of 3 updated replicas are available...
Waiting for deployment "hello" rollout to finish: 1 of 3 updated replicas are available...
Waiting for deployment "hello" rollout to finish: 2 of 3 updated replicas are available...
deployment "hello" successfully rolled out
Hello from hello-7b655b9d7-q8x2m
```

The same Service IP and name work again — clients never had to change anything.

## How it works

1. When you created the Service, the API server gave it a free IP from the Service IP range (`10.96.x.x` on this cluster).
2. The **EndpointSlice controller** (part of the control plane) watches pods. Every ready pod whose labels match the selector `app=hello` is written into the Service's EndpointSlice as `podIP:targetPort`.
3. **kube-proxy** on the node watches Services and EndpointSlices and writes network rules: "traffic to `10.96.7.224:80` → pick one of `10.244.0.31:5678`, `10.244.0.33:5678`, `10.244.0.35:5678`".
4. **CoreDNS** (the cluster's DNS server) answers the name `hello` with the ClusterIP. More in Chapter 3.3.
5. When a pod dies, it is removed from the EndpointSlice; when a new pod becomes ready, it is added. The ClusterIP and the name never change.

The ClusterIP is not a real machine and you cannot `ping` it. It only exists as these forwarding rules.

## Common errors and fixes

| Symptom | Cause | Fix |
|---|---|---|
| `kubectl describe svc` shows `Endpoints:` empty, requests time out | Selector does not match pod labels (typo, e.g. `app: helo`) | Compare `kubectl get svc hello -o wide` (SELECTOR column) with `kubectl get pods --show-labels`; fix the label or selector |
| Endpoints are listed but requests fail with "Connection refused" | `targetPort` is not the port the container listens on | Set `targetPort` to the container port (5678 here) |
| Endpoints empty although pods exist | Pods are not Ready (crashing or failing a readiness probe) | `kubectl get pods`; fix the pod first (see Chapter 5.1 for probes) |
| `wget: bad address 'hello'` | The client pod is in another namespace, or the Service name is wrong | Use `hello.<namespace>` (Chapter 3.3) or check `kubectl get svc` |
| Browser on Windows cannot open the ClusterIP | ClusterIP is internal only, by design | Use `kubectl port-forward` or a LoadBalancer Service (Chapter 3.2) |

## Cleanup

```powershell
kubectl delete pod client
kubectl delete -f hello-service.yaml -f hello-deployment.yaml
kubectl get deploy,svc,pods
```

Keep the two YAML files — Chapter 3.2 uses `hello-deployment.yaml` again.
After cleanup, only the built-in `kubernetes` Service should remain in the `default` namespace:

```
NAME                 TYPE        CLUSTER-IP   EXTERNAL-IP   PORT(S)   AGE
service/kubernetes   ClusterIP   10.96.0.1    <none>        443/TCP   73m
```

## Recap

- Pod IPs change every time a pod is replaced, so never hard-code them.
- A **Service** gives a group of pods one stable name and one stable virtual IP.
- The Service finds pods with a **label selector**; the matching ready pods are stored in an **EndpointSlice**.
- `port` is what clients call; `targetPort` is where the container listens.
- **ClusterIP** is the default type and works only inside the cluster.
- kube-proxy spreads connections across the pods.
- A Service with no endpoints is the number-one Service bug: check labels and readiness.

## Practice

1. Change the Service so clients call port `8080` instead of `80`. How do you call it now from the client pod?
2. Edit `hello-service.yaml` and change the selector to `app: helo` (a typo). Apply it. What does `kubectl describe svc hello` show, and what happens when you call it?
3. Without looking at YAML, how can you find which labels a Service selects? Which command shows the pod labels?

<details><summary>Answers</summary>

1. Set `port: 8080` (keep `targetPort: 5678`), apply, then `kubectl exec client -- wget -qO- http://hello:8080`.
2. `Endpoints:` is empty and the call fails (`Connection refused`, or a timeout with `-T 3`). Fix the typo and apply again — the endpoints come back.
3. `kubectl get svc hello -o wide` shows the `SELECTOR` column. `kubectl get pods --show-labels` shows pod labels.

</details>

**Previous:** [Chapter 2.7 — DaemonSets](../02-workloads/07-daemonsets.md) · **Next:** [Chapter 3.2 — NodePort and LoadBalancer](02-nodeport-and-loadbalancer.md)

---

## 🎬 Recording script

**Target length:** ~16 min · **Format:** screen recording (terminal + VS Code), optional face-cam in intro/outro

### Before you record
- [ ] Clean state: `kubectl get all` shows only `service/kubernetes`.
- [ ] `kubectl config current-context` shows `docker-desktop`.
- [ ] Images pulled beforehand: `docker pull hashicorp/http-echo:1.0` and `docker pull busybox:1.37`.
- [ ] Empty folder `ch31` open in VS Code, PowerShell window in that folder.
- [ ] Font size ≥ 18; terminal wide enough for `-o wide`; notifications off.

### Scene 1 — Hook (0:00–0:45)
**On screen:** Face-cam or title card "Services: ClusterIP".
**Say:** "Here's a question that confuses almost everyone at the start. You've got three copies of your app running in Kubernetes. Another app wants to talk to it. So... which address does it use? Each pod has an IP, sure, but I'm going to show you in about two minutes why you should never, ever use those IPs. And then we'll fix the problem properly, with a Service."

### Scene 2 — Deploy the app (0:45–3:00)
**On screen:** VS Code with `hello-deployment.yaml`, then terminal.
**Say:** "Let's start with a tiny web app. It's called http-echo, and all it does is reply with a bit of text. I've set it up so every pod replies with its own name. That way, when we call it later, we'll actually see which pod answered."
**Do:** Point at the `env` / `fieldRef` block.
**Say:** "This little block here is the trick. It's called the Downward API. It just means the pod can read facts about itself, like its own name, and we pass that name into the text."
**Do:** `kubectl apply -f hello-deployment.yaml`, then `kubectl get pods -l app=hello -o wide`.
**Say:** "Three pods, and look at this IP column. Every pod has its own address. Keep an eye on these."

### Scene 3 — Pod IPs are not stable (3:00–5:00)
**Do:** Copy one pod name. `kubectl delete pod <name>`, then `kubectl get pods -l app=hello -o wide` twice, a few seconds apart.
**Say:** "Now let's be mean and delete one of them. The Deployment notices right away and makes a replacement... but look. New name. And once it's running... new IP. The old address is just gone. If another app had that IP written in its config, it would now be broken. And in real life pods get replaced all the time: updates, crashes, nodes going down. So we need something that doesn't move."

### Scene 4 — Create the Service (5:00–7:30)
**On screen:** VS Code with `hello-service.yaml`.
**Say:** "That something is a Service. Think of it as a permanent front door for a group of pods. The pods behind the door can come and go, but the door stays in the same place."
**Do:** Point at `selector`, `port`, `targetPort`.
**Say:** "Two parts really matter here. The selector says which pods belong behind this door: everything with the label app equals hello. Then the ports. Port is the number clients call, eighty. Target port is where the container is actually listening, fifty-six seventy-eight. People mix these two up all the time, so it's worth saying it twice: port is the front door, target port is the room inside."
**Do:** `kubectl apply -f hello-service.yaml`, `kubectl get service hello`.
**Say:** "And there's our cluster IP. This one doesn't change for as long as the Service exists."

### Scene 5 — How the Service finds pods (7:30–9:30)
**Do:** `kubectl describe service hello`, then `kubectl get endpointslices -l kubernetes.io/service-name=hello`.
**Say:** "So how does the Service know where to send traffic? Look at the Endpoints line. These are our pod IPs, with port fifty-six seventy-eight. And notice, the replacement pod from a minute ago is already in the list. Kubernetes keeps this list up to date for us, in an object called an EndpointSlice. Pods come, pods go, the list follows."

### Scene 6 — Call it from inside the cluster (9:30–12:30)
**Say:** "A cluster IP only works inside the cluster, so to test it I need to be inside too. I'll start a tiny pod called client, using busybox, which is basically a pocket knife of Linux tools."
**Do:** `kubectl run client --image=busybox:1.37 -- sleep 3600`, `kubectl wait ...`, then `kubectl exec client -- wget -qO- http://hello`.
**Say:** "And look at what I typed. Not an IP. Just the name, hello. That works thanks to the cluster's DNS, which we'll dig into in chapter three-three."
**Do:** The six-call loop.
**Say:** "Now let's call it six times. Different pods are answering. The Service is spreading the requests across all three, so we get load balancing for free."
**Do:** `kubectl exec client -- wget -qO- http://<your-cluster-ip>`.
**Say:** "The IP works too, of course. But the name is what you'll actually use."

### Scene 7 — The number-one Service bug (12:30–14:30)
**Do:** `kubectl scale deployment hello --replicas=0`, `kubectl get endpointslices ...`, `kubectl exec client -- wget -qO- -T 3 http://hello`.
**Say:** "Let me show you the bug you'll meet most often in real life. I'll scale the app to zero. The Service is still there, it still has its IP... but the endpoint list is empty. And the call fails. When someone says 'my Service doesn't work', nine times out of ten it's this: there's nobody behind the door. Either the labels don't match the selector, or the pods aren't ready."
**Do:** Scale back to 3, `kubectl rollout status deployment hello`, call it again.
**Say:** "Bring the pods back, and it works again. Same name, same IP. The client never had to change a thing."

### Final scene — Recap & next chapter (14:30–16:00)
**Do:** Run the Cleanup commands.
**Say:** "So, quick recap. Pod IPs change, so don't rely on them. A Service gives your pods one stable name and one stable IP. It finds its pods with a label selector, and keeps the live list in an EndpointSlice. Port is what clients call, target port is where the container listens. And if a Service seems broken, check the endpoints first. Now, this Service only works inside the cluster. In the next chapter we'll open the door to the outside world, with NodePort and LoadBalancer. See you there."

### Editing notes
- Add a callout "port = what clients call · targetPort = where the container listens" in Scene 4.
- In Scene 3, highlight the old and new IP side by side.
- In Scene 5, zoom into the `Endpoints:` line.
- Cut image pull and rollout waiting time.
