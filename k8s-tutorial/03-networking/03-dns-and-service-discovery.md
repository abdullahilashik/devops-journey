# Chapter 3.3 — DNS and service discovery

> **Section:** 3 — Networking · **Lesson time:** ~35 min · **Video length:** ~14 min
> **Prerequisites:** Chapters 3.1–3.2 (Services)
> **Tested:** ⚠️ Not tested. The commands are written for Docker Desktop Kubernetes v1.36 on Windows 11. The outputs are representative (written from the expected behaviour, not captured from a run), so your names, IPs and timings will differ.

## What you'll build / learn

- Find the cluster's DNS server (**CoreDNS**) and see how every pod is configured to use it.
- Look up Service names with `nslookup` from inside a pod: short name, `name.namespace`, and the full name.
- Call a Service that lives in **another namespace**.
- See what a **headless Service** returns and when it is used.

## Key terms

| Term | Meaning |
|---|---|
| **DNS** | Domain Name System: turns a name (like `hello`) into an IP address. |
| **Service discovery** | How one app finds the address of another app. In Kubernetes this is done with DNS names of Services. |
| **CoreDNS** | The DNS server that runs inside the cluster (in the `kube-system` namespace). |
| **kube-dns** | The name of the Service in front of CoreDNS. Every pod sends its DNS questions to its ClusterIP. |
| **Namespace** | A named group of objects inside a cluster (for example `default`, `kube-system`). Section 4 covers them in depth. |
| **FQDN** | Fully qualified domain name: the complete name, e.g. `hello.default.svc.cluster.local`. |
| **Search domains** | Suffixes the pod tries automatically when you type a short name (listed in `/etc/resolv.conf`). |
| **/etc/resolv.conf** | The Linux file that says which DNS server to use and which search domains to try. |
| **A record** | A DNS answer that maps a name to an IPv4 address. |
| **Headless Service** | A Service with `clusterIP: None`. It has no virtual IP; DNS returns the IPs of the pods instead. |

## Concepts

### Every Service gets a DNS name

When you create a Service, CoreDNS automatically answers for this name:

```
<service>.<namespace>.svc.cluster.local
   hello . default  .svc.cluster.local      →  10.96.x.x (the ClusterIP)
```

- `cluster.local` is the cluster's domain (the default on almost every cluster).
- `svc` means "this is a Service".

### Short names work thanks to search domains

Kubernetes writes `/etc/resolv.conf` into every pod. For a pod in namespace `default` it contains search domains like:

```
search default.svc.cluster.local svc.cluster.local cluster.local
```

So when a pod asks for `hello`, the resolver tries `hello.default.svc.cluster.local` first — and finds it. This gives you three ways to write the same name:

| You write | Works from | Example |
|---|---|---|
| `hello` | pods in the **same** namespace only | `http://hello` |
| `hello.default` | pods in **any** namespace | `http://hello.default` |
| `hello.default.svc.cluster.local` | anywhere in the cluster (full name, no guessing) | `http://hello.default.svc.cluster.local` |

Rule of thumb: use the short name inside one namespace, and `service.namespace` when you call across namespaces.

### Who answers the questions

```
pod  ──"hello?"──►  kube-dns Service (10.96.0.10)  ──►  CoreDNS pods  ──► "10.96.x.x"
```

CoreDNS watches the API server for Services and EndpointSlices, so new Services are resolvable within seconds — no restart needed.

## Hands-on

Work in the folder from Chapter 3.1. You need `hello-deployment.yaml` and `hello-service.yaml`.

### Step 1 — Meet CoreDNS

```powershell
kubectl get pods -n kube-system -l k8s-app=kube-dns
kubectl get service kube-dns -n kube-system
```

```
NAME                       READY   STATUS    RESTARTS   AGE
coredns-7db6d8ff4d-8kzqp   1/1     Running   0          3h
coredns-7db6d8ff4d-xw4tn   1/1     Running   0          3h
NAME       TYPE        CLUSTER-IP   EXTERNAL-IP   PORT(S)                  AGE
kube-dns   ClusterIP   10.96.0.10   <none>        53/UDP,53/TCP,9153/TCP   3h
```

- CoreDNS runs as two pods (for availability) in `kube-system`.
- The Service is still called `kube-dns` for historical reasons; its ClusterIP is `10.96.0.10`. Remember that number.

### Step 2 — Start the app and a client pod

```powershell
kubectl apply -f hello-deployment.yaml -f hello-service.yaml
kubectl run client --image=busybox:1.37 -- sleep 3600
kubectl wait --for=condition=Ready pod/client --timeout=60s
```

```
deployment.apps/hello created
service/hello created
pod/client created
pod/client condition met
```

### Step 3 — Look inside the pod's DNS settings

```powershell
kubectl exec client -- cat /etc/resolv.conf
```

```
search default.svc.cluster.local svc.cluster.local cluster.local
nameserver 10.96.0.10
options ndots:5
```

- `nameserver 10.96.0.10` — the kube-dns Service from Step 1.
- `search ...` — the search domains that make short names work.
- `options ndots:5` — if a name has fewer than 5 dots, the search domains are tried first. That is why `hello` becomes `hello.default.svc.cluster.local`.

### Step 4 — Look up the Service in three ways

```powershell
kubectl exec client -- nslookup hello
```

```
Server:		10.96.0.10
Address:	10.96.0.10:53

** server can't find hello.cluster.local: NXDOMAIN

** server can't find hello.svc.cluster.local: NXDOMAIN

Name:	hello.default.svc.cluster.local
Address: 10.96.7.224
```

`nslookup` asks the DNS server for a name. The `Server` line shows who answered (CoreDNS via `10.96.0.10`). `Name`/`Address` is the answer: the ClusterIP of `hello`. Compare it with `kubectl get svc hello`.

Now the longer names:

```powershell
kubectl exec client -- nslookup hello.default
kubectl exec client -- nslookup hello.default.svc.cluster.local
```

```
Server:		10.96.0.10
Address:	10.96.0.10:53

Name:	hello.default.svc.cluster.local
Address: 10.96.7.224

Server:		10.96.0.10
Address:	10.96.0.10:53

Name:	hello.default.svc.cluster.local
Address: 10.96.7.224
```

All three names resolve to the same ClusterIP.

### Step 5 — Call a Service in another namespace

Create a second namespace with its own copy of the app:

```powershell
kubectl create namespace other
kubectl apply -n other -f hello-deployment.yaml -f hello-service.yaml
kubectl rollout status deployment hello -n other
```

```
namespace/other created
deployment.apps/hello created
service/hello created
Waiting for deployment "hello" rollout to finish: 0 of 3 updated replicas are available...
deployment "hello" successfully rolled out
```

`-n other` creates the same Deployment and Service in namespace `other`. Now there are **two** Services called `hello` — one per namespace. Which one does our client (in `default`) reach?

```powershell
kubectl exec client -- wget -qO- http://hello
kubectl exec client -- wget -qO- http://hello.other
kubectl get svc hello -n other
```

```
Hello from hello-7b655b9d7-ndpff
Hello from hello-7b655b9d7-m4vqc
NAME    TYPE        CLUSTER-IP     EXTERNAL-IP   PORT(S)   AGE
hello   ClusterIP   10.96.203.15   <none>        80/TCP    40s
```

- `hello` resolved inside the client's own namespace (`default`).
- `hello.other` reached the Service in namespace `other` — the answer came from one of its pods.

Check with `nslookup` that the two names point to two different ClusterIPs:

```powershell
kubectl exec client -- nslookup hello.other
```

```
Server:		10.96.0.10
Address:	10.96.0.10:53

Name:	hello.other.svc.cluster.local
Address: 10.96.203.15
```

### Step 6 — A headless Service

Sometimes a client wants the IPs of **all pods**, not one virtual IP — for example a database cluster where each member must talk to each other member (StatefulSets, Chapter 6.4). For this you create a **headless** Service with `clusterIP: None`.

Create `hello-headless.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: hello-headless
spec:
  clusterIP: None        # headless: no virtual IP
  selector:
    app: hello
  ports:
    - port: 5678
```

```powershell
kubectl apply -f hello-headless.yaml
kubectl get svc hello-headless
kubectl exec client -- nslookup hello-headless
kubectl get pods -l app=hello -o wide
```

```
service/hello-headless created
NAME             TYPE        CLUSTER-IP   EXTERNAL-IP   PORT(S)    AGE
hello-headless   ClusterIP   None         <none>        5678/TCP   0s
Server:		10.96.0.10
Address:	10.96.0.10:53

Name:	hello-headless.default.svc.cluster.local
Address: 10.244.0.31
Name:	hello-headless.default.svc.cluster.local
Address: 10.244.0.33
Name:	hello-headless.default.svc.cluster.local
Address: 10.244.0.35

NAME                    READY   STATUS    RESTARTS   AGE   IP            NODE                    NOMINATED NODE   READINESS GATES
hello-7b655b9d7-ndpff   1/1     Running   0          5m    10.244.0.33   desktop-control-plane   <none>           <none>
hello-7b655b9d7-rcpq2   1/1     Running   0          5m    10.244.0.31   desktop-control-plane   <none>           <none>
hello-7b655b9d7-zjr6p   1/1     Running   0          5m    10.244.0.35   desktop-control-plane   <none>           <none>
```

- `CLUSTER-IP` is `None`.
- DNS returns **one A record per ready pod** — the pod IPs, not a Service IP. Compare them with the IP column of `kubectl get pods -o wide`.
- There is no load balancing by kube-proxy here: the client decides which IP to use.

### Step 7 — What a wrong name looks like

```powershell
kubectl exec client -- nslookup nope
```

```
Server:		10.96.0.10
Address:	10.96.0.10:53

** server can't find nope.default.svc.cluster.local: NXDOMAIN

** server can't find nope.svc.cluster.local: NXDOMAIN

** server can't find nope.cluster.local: NXDOMAIN

** server can't find nope: NXDOMAIN

command terminated with exit code 1
```

`NXDOMAIN` means "this name does not exist". When an app logs "could not resolve host", check the Service name and namespace first.

## How it works

1. When the client pod was created, the kubelet wrote `/etc/resolv.conf` into it: the nameserver is the `kube-dns` Service IP (`10.96.0.10`), and the search domains start with the pod's own namespace.
2. When the app asks for `hello`, the resolver adds the search domains one by one (because `hello` has fewer than 5 dots) and sends each question to `10.96.0.10`.
3. kube-proxy forwards that question to one of the CoreDNS pods, like any other Service traffic.
4. CoreDNS watches the API server. It knows every Service and its ClusterIP, so it answers `hello.default.svc.cluster.local → 10.96.7.224`.
5. For a **headless** Service there is no ClusterIP, so CoreDNS answers with the IPs of the ready pods from the EndpointSlice instead.
6. The app then connects to the IP it got. DNS only finds the address; the Service (kube-proxy) does the routing.

## Common errors and fixes

| Symptom | Cause | Fix |
|---|---|---|
| `bad address 'hello'` / `NXDOMAIN` | Wrong Service name, or the Service is in another namespace | `kubectl get svc -A` to find it; use `name.namespace` |
| Name resolves but the call times out | The Service has no endpoints (see Chapter 3.1) | `kubectl describe svc <name>`; check labels and readiness |
| All DNS lookups fail with "connection timed out; no servers could be reached" | CoreDNS pods are not running | `kubectl get pods -n kube-system -l k8s-app=kube-dns`; read their logs |
| `nslookup` shows extra lines like `NXDOMAIN` for some search domains | busybox `nslookup` tries several search domains and prints them | Look for the line with `Name:` and `Address:` — that is the answer |
| Calling `http://hello` from your Windows terminal fails | Cluster DNS names only work inside the cluster | Use port-forward, LoadBalancer or Ingress |

## Cleanup

```powershell
kubectl delete pod client
kubectl delete -f hello-headless.yaml -f hello-service.yaml -f hello-deployment.yaml
kubectl delete namespace other
kubectl get deploy,svc,pods
kubectl get namespace other
```

```
pod "client" deleted from default namespace
service "hello-headless" deleted from default namespace
service "hello" deleted from default namespace
deployment.apps "hello" deleted from default namespace
namespace "other" deleted
NAME                 TYPE        CLUSTER-IP   EXTERNAL-IP   PORT(S)   AGE
service/kubernetes   ClusterIP   10.96.0.1    <none>        443/TCP   3h
Error from server (NotFound): namespaces "other" not found
```

The last line is what you want: the `other` namespace is gone. (If it still shows `Terminating`, wait a few seconds and run the command again.)

Deleting a namespace deletes everything inside it.

## Recap

- **CoreDNS** is the cluster's DNS server; pods reach it through the `kube-dns` Service (`10.96.0.10`).
- Every Service gets the name `<service>.<namespace>.svc.cluster.local`.
- Search domains in `/etc/resolv.conf` let you use the short name `hello` within the same namespace.
- Use `service.namespace` to call across namespaces.
- `nslookup` inside a pod is the quickest way to check DNS.
- A **headless** Service (`clusterIP: None`) returns the pod IPs instead of one virtual IP.

## Practice

1. From the client pod, what is the full DNS name of the Kubernetes API server's Service `kubernetes` in namespace `default`? Look it up.
2. Start a second client pod in namespace `other` and run `wget -qO- http://hello`. Which namespace's app answers?
3. Scale `hello` to 1 replica and run `nslookup hello-headless` again. How many addresses do you get?

<details><summary>Answers</summary>

1. `kubernetes.default.svc.cluster.local` — `kubectl exec client -- nslookup kubernetes.default.svc.cluster.local` returns `10.96.0.1`.
2. The one in `other`, because the short name uses the client's own namespace first: `kubectl run client2 -n other --image=busybox:1.37 -- sleep 3600`, then `kubectl exec -n other client2 -- wget -qO- http://hello`.
3. One address — headless DNS returns only the ready pods.

</details>

**Previous:** [Chapter 3.2 — NodePort and LoadBalancer](02-nodeport-and-loadbalancer.md) · **Next:** [Chapter 3.4 — Ingress](04-ingress.md)

---

## 🎬 Recording script

**Target length:** ~14 min · **Format:** screen recording (terminal), optional face-cam in intro/outro

### Before you record
- [ ] Clean state: `kubectl get all` shows only `service/kubernetes`; namespace `other` does not exist.
- [ ] `hello-deployment.yaml` and `hello-service.yaml` from Chapter 3.1 are in the folder.
- [ ] `docker pull busybox:1.37` and `docker pull hashicorp/http-echo:1.0` done.
- [ ] Font size ≥ 18; terminal wide enough for `-o wide`; notifications off.

### Scene 1 — Hook (0:00–0:45)
**On screen:** Face-cam or title card "DNS and service discovery".
**Say:** "Last time, our client pod called the app just by typing its name: hello. No IP address, nothing else. That felt a bit like magic. Today we open up the magic box. You'll see who answers that name, how a short word like 'hello' becomes a full address, and how to call an app that lives in a completely different namespace."

### Scene 2 — Meet CoreDNS (0:45–2:30)
**Do:** `kubectl get pods -n kube-system -l k8s-app=kube-dns`, `kubectl get service kube-dns -n kube-system`.
**Say:** "Every Kubernetes cluster runs its own DNS server. It's called CoreDNS, and here it is, two copies so it keeps working if one dies. In front of it there's a Service, which for historical reasons is still called kube-dns. Remember this address, ten dot ninety-six dot zero dot ten. We're going to see it again in a minute."

### Scene 3 — Inside a pod's DNS settings (2:30–5:00)
**Do:** `kubectl apply -f hello-deployment.yaml -f hello-service.yaml`, `kubectl run client ...`, `kubectl wait ...`, `kubectl exec client -- cat /etc/resolv.conf`.
**Say:** "Every pod gets a small file called resolv.conf. It's the pod's address book settings. First line, nameserver: there's our ten dot ninety-six dot zero dot ten. So every pod asks CoreDNS. Then this search line. These are endings the pod tries automatically. So when I type just 'hello', the pod quietly tries 'hello dot default dot svc dot cluster dot local' first. And that's exactly the Service's full name. That's the whole trick behind short names."

### Scene 4 — Three ways to write a name (5:00–7:00)
**On screen:** The "three ways" table, then terminal.
**Do:** `kubectl exec client -- nslookup hello`, then `hello.default` and the full name.
**Say:** "nslookup asks the DNS server a question and shows the answer. Ignore these 'can't find' lines, that's just busybox showing you the endings it tried along the way. The real answer is down here: Name and Address. And that address is our Service's cluster IP. The short name, name dot namespace, and the full name... all three give the same answer. Simple rule: inside one namespace, use the short name. Across namespaces, use name dot namespace."

### Scene 5 — Across namespaces (7:00–10:00)
**Do:** `kubectl create namespace other`, apply both files with `-n other`, rollout status.
**Say:** "Now let's make it interesting. I'm creating a second namespace called other, and putting a second copy of the same app in it. So now there are two Services, both called hello. Which one does our client reach?"
**Do:** `kubectl exec client -- wget -qO- http://hello`, then `http://hello.other`, then `nslookup hello.other`.
**Say:** "Plain 'hello' reaches the one in our own namespace, default. 'hello dot other' reaches the copy in the other namespace. Two different cluster IPs. So the namespace is literally part of the address. That's how two teams can both have an app called 'api' without any clash."

### Scene 6 — Headless Service (10:00–12:00)
**On screen:** VS Code with `hello-headless.yaml`.
**Say:** "One more type of Service you should know: headless. You make one by setting cluster IP to None."
**Do:** Apply it, `kubectl get svc hello-headless`, `kubectl exec client -- nslookup hello-headless`, `kubectl get pods -l app=hello -o wide`.
**Say:** "No cluster IP. And DNS now gives back three addresses, one for each pod. Compare them with the pod list... same IPs. So with a headless Service, the client gets every pod's address and picks for itself. Sounds odd, but databases love this, because each member of a database cluster needs to talk to each other member directly. We'll use it for real with StatefulSets in chapter six-four."

### Scene 7 — A wrong name (12:00–12:45)
**Do:** `kubectl exec client -- nslookup nope`.
**Say:** "And this is what a wrong name looks like: NXDOMAIN. That basically means 'never heard of it'. When an app's log says 'could not resolve host', check two things: the Service name, and the namespace."

### Final scene — Recap & next chapter (12:45–14:00)
**Do:** Run the Cleanup commands.
**Say:** "Recap. CoreDNS is the cluster's DNS server, and every pod uses it. Every Service gets a name: service, dot namespace, dot svc dot cluster dot local. Short names work inside one namespace thanks to the search list, and name dot namespace works from anywhere. And a headless Service hands out the pod IPs directly. Next, we'll put lots of apps behind one single entry point, with Ingress. See you there."

### Editing notes
- In Scene 3, highlight the `nameserver` and `search` lines.
- In Scene 4, dim the `NXDOMAIN` lines and highlight the final `Name:` / `Address:` pair.
- In Scene 5, show both Services with their namespaces as a small diagram overlay.
- Cut rollout waiting time.
