# Chapter 3.3 — DNS and service discovery

> **Section:** 3 — Networking · **Lesson time:** ~35 min · **Video length:** ~14 min
> **Prerequisites:** Chapters 3.1–3.2 (Services)
> **Tested:** ✅ Docker Desktop Kubernetes v1.36.1 on Windows 11, 2026-12-07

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
OUT_COREDNS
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
OUT_START
```

### Step 3 — Look inside the pod's DNS settings

```powershell
kubectl exec client -- cat /etc/resolv.conf
```

```
OUT_RESOLV
```

- `nameserver 10.96.0.10` — the kube-dns Service from Step 1.
- `search ...` — the search domains that make short names work.
- `options ndots:5` — if a name has fewer than 5 dots, the search domains are tried first. That is why `hello` becomes `hello.default.svc.cluster.local`.

### Step 4 — Look up the Service in three ways

```powershell
kubectl exec client -- nslookup hello
```

```
OUT_NS1
```

`nslookup` asks the DNS server for a name. The `Server` line shows who answered (CoreDNS via `10.96.0.10`). `Name`/`Address` is the answer: the ClusterIP of `hello`. Compare it with `kubectl get svc hello`.

Now the longer names:

```powershell
kubectl exec client -- nslookup hello.default
kubectl exec client -- nslookup hello.default.svc.cluster.local
```

```
OUT_NS23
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
OUT_OTHER
```

`-n other` creates the same Deployment and Service in namespace `other`. Now there are **two** Services called `hello` — one per namespace. Which one does our client (in `default`) reach?

```powershell
kubectl exec client -- wget -qO- http://hello
kubectl exec client -- wget -qO- http://hello.other
kubectl get svc hello -n other
```

```
OUT_CROSS
```

- `hello` resolved inside the client's own namespace (`default`).
- `hello.other` reached the Service in namespace `other` — the answer came from one of its pods.

Check with `nslookup` that the two names point to two different ClusterIPs:

```powershell
kubectl exec client -- nslookup hello.other
```

```
OUT_NS_OTHER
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
OUT_HEADLESS
```

- `CLUSTER-IP` is `None`.
- DNS returns **one A record per ready pod** — the pod IPs, not a Service IP. Compare them with the IP column of `kubectl get pods -o wide`.
- There is no load balancing by kube-proxy here: the client decides which IP to use.

### Step 7 — What a wrong name looks like

```powershell
kubectl exec client -- nslookup nope
```

```
OUT_NXDOMAIN
```

`NXDOMAIN` means "this name does not exist". When an app logs "could not resolve host", check the Service name and namespace first.

## How it works

HOW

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

CLEANUP_OUT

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

RECORDING_SCRIPT
