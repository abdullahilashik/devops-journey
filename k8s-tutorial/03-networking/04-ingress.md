# Chapter 3.4 — Ingress

> **Section:** 3 — Networking · **Lesson time:** ~50 min · **Video length:** ~18 min
> **Prerequisites:** Chapters 3.1–3.3
> **Tested:** ✅ Docker Desktop Kubernetes v1.36.1 on Windows 11, 2026-12-07

## What you'll build / learn

- Install an **ingress controller** (Traefik) and understand why a cluster needs one.
- Route two apps through **one** entry point: by host name (`apple.localhost`, `banana.localhost`) and by path (`/apple`, `/banana`).
- Understand the difference between the **Ingress resource**, the **ingress controller** and the **IngressClass**.
- Know what changed in the Ingress world in 2026 and what **Gateway API** is.

## Key terms

| Term | Meaning |
|---|---|
| **HTTP** | The protocol browsers use to talk to web servers. An HTTP request carries a **host** name and a **path**. |
| **Host** | The domain name in the request, e.g. `apple.localhost` in `http://apple.localhost:8121/`. Sent in the `Host` header. |
| **Path** | The part after the host, e.g. `/banana` in `http://localhost:8121/banana`. |
| **Reverse proxy** | A server that receives requests from clients and forwards each one to the right backend app. |
| **Ingress (resource)** | A Kubernetes object that holds HTTP routing **rules**: "host X / path Y → Service Z". It does nothing by itself. |
| **Ingress controller** | A reverse proxy running in the cluster that reads Ingress resources and does the actual routing. |
| **IngressClass** | A small cluster-wide object that names an ingress controller, so an Ingress can say which controller should handle it. |
| **Traefik** | A popular open-source reverse proxy and ingress controller. We use it in this chapter. |
| **ClusterRole / ClusterRoleBinding** | Permissions (RBAC, Chapter 7.1) that let the controller read Ingresses and Services across the cluster. |
| **Gateway API** | The newer, more powerful Kubernetes API for traffic routing, designed as the successor to Ingress. |

## Concepts

### Why Ingress?

With only Services, every app you publish needs its own LoadBalancer — in the cloud that means one paid load balancer (and one IP) per app. Real websites want something else: **one** entry point, and routing by name or URL:

```
                          ┌──────── Ingress controller (Traefik) ────────┐
browser ─► localhost:8121 │  Host apple.localhost    ─► Service apple    │─► apple pod
                          │  Host banana.localhost   ─► Service banana   │─► banana pod
                          │  localhost/apple         ─► Service apple    │
                          │  localhost/banana        ─► Service banana   │
                          └───────────────────────────────────────────────┘
```

Only the controller has a LoadBalancer Service. All apps behind it stay **ClusterIP**.

### Three separate pieces

1. **Ingress controller** — a real program (a pod) that proxies traffic. Kubernetes does **not** ship one; you install it. Without a controller, Ingress objects are just ignored text.
2. **IngressClass** — says "the class named `traefik` is handled by controller `traefik.io/ingress-controller`". One cluster can run several controllers.
3. **Ingress** — your routing rules. Its `ingressClassName: traefik` picks the controller.

### Which controller? (status as of December 2026)

For years the most-used controller was the community **ingress-nginx** project. The Kubernetes project **retired it in March 2026**: no more releases, bug fixes or security patches, and its GitHub repository is read-only. Existing installations keep running, but they are no longer patched, so new tutorials should not use it. (Do not confuse it with the separate, still-maintained NGINX Ingress Controller from F5/NGINX.)

The **Ingress API itself is not going away** — it is stable (GA) and supported, but **frozen**: it will get no new features. New features go into **Gateway API**.

This course uses **Traefik** because:
- it is actively maintained, open source and widely used (it is the default ingress controller in k3s);
- it supports both Ingress and Gateway API, so what you learn carries over;
- it runs as one small container and can be installed with one plain YAML file — no Helm needed yet (Helm comes in Section 8).

Other maintained choices exist (for example HAProxy Ingress, Contour, Kong, Envoy Gateway for Gateway API, and every cloud's own controller). The Ingress YAML you write is the same for all of them; only the `ingressClassName` changes.

## Hands-on

### Step 1 — Install the Traefik ingress controller

Create `traefik.yaml` in VS Code. It contains everything the controller needs:

```yaml
# Traefik ingress controller - minimal install for a local learning cluster
apiVersion: v1
kind: Namespace
metadata:
  name: traefik
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: traefik
  namespace: traefik
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: traefik
rules:
  - apiGroups: [""]
    resources: ["services", "secrets", "nodes", "namespaces"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["networking.k8s.io"]
    resources: ["ingresses", "ingressclasses"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["networking.k8s.io"]
    resources: ["ingresses/status"]
    verbs: ["update"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: traefik
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: traefik
subjects:
  - kind: ServiceAccount
    name: traefik
    namespace: traefik
---
apiVersion: networking.k8s.io/v1
kind: IngressClass
metadata:
  name: traefik
spec:
  controller: traefik.io/ingress-controller
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: traefik
  namespace: traefik
spec:
  replicas: 1
  selector:
    matchLabels:
      app: traefik
  template:
    metadata:
      labels:
        app: traefik
    spec:
      serviceAccountName: traefik
      containers:
        - name: traefik
          image: traefik:v3.8
          args:
            - --entryPoints.web.address=:8000
            - --providers.kubernetesingress=true
            - --providers.kubernetesingress.ingressclass=traefik
            - --providers.kubernetesingress.ingressendpoint.publishedservice=traefik/traefik
          ports:
            - name: web
              containerPort: 8000
---
apiVersion: v1
kind: Service
metadata:
  name: traefik
  namespace: traefik
spec:
  type: LoadBalancer
  selector:
    app: traefik
  ports:
    - name: web
      port: 8121
      targetPort: 8000
```

What each part does:
- **Namespace** `traefik` — keeps the controller apart from your apps.
- **ServiceAccount + ClusterRole + ClusterRoleBinding** — an identity for the Traefik pod and permission to *read* Ingresses, Services, EndpointSlices etc. in all namespaces, and to *update* the status of Ingresses. (RBAC is explained in Chapter 7.1.)
- **IngressClass** `traefik` — registers the class name.
- **Deployment** — the Traefik container. The arguments:
  - `--entryPoints.web.address=:8000` — listen for HTTP on port 8000 (an *entry point* is Traefik's word for a listening port).
  - `--providers.kubernetesingress=true` — read Kubernetes Ingress objects.
  - `--providers.kubernetesingress.ingressclass=traefik` — only handle Ingresses of class `traefik`.
  - `...publishedservice=traefik/traefik` — copy the address of the Service below into each Ingress's status, so `kubectl get ingress` shows an ADDRESS.
- **Service** of type LoadBalancer — makes Traefik reachable at `http://localhost:8121` on Docker Desktop (Chapter 3.2). In the cloud this would be the **one** cloud load balancer for all your apps.

Apply it:

```powershell
kubectl apply -f traefik.yaml
kubectl rollout status deployment traefik -n traefik
kubectl get pods,svc -n traefik
kubectl get ingressclass
```

```
OUT_INSTALL
```

Ask Traefik before you add any rules:

```powershell
curl.exe -i http://localhost:8121/
```

```
OUT_404
```

`404 page not found` is good news: Traefik is answering, it just has no rules yet.

### Step 2 — Deploy two apps

Create `apple.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: apple
spec:
  replicas: 1
  selector:
    matchLabels:
      app: apple
  template:
    metadata:
      labels:
        app: apple
    spec:
      containers:
        - name: apple
          image: hashicorp/http-echo:1.0
          args: ["-text=I am the apple app"]
          ports:
            - containerPort: 5678
---
apiVersion: v1
kind: Service
metadata:
  name: apple
spec:
  selector:
    app: apple
  ports:
    - port: 80
      targetPort: 5678
```

Create `banana.yaml` — the same file with every `apple` replaced by `banana` (VS Code: Ctrl+H, "Replace All").

```powershell
kubectl apply -f apple.yaml -f banana.yaml
kubectl get deploy,svc
```

```
OUT_APPS
```

Both Services are plain ClusterIP — not reachable from Windows on their own.

### Step 3 — Write the Ingress

Create `fruit-ingress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: fruit
spec:
  ingressClassName: traefik          # which controller handles this Ingress
  rules:
    # 1) host-based routing: one host name per app
    - host: apple.localhost
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: apple
                port:
                  number: 80
    - host: banana.localhost
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: banana
                port:
                  number: 80
    # 2) path-based routing: one host, one path per app
    - host: localhost
      http:
        paths:
          - path: /apple
            pathType: Prefix
            backend:
              service:
                name: apple
                port:
                  number: 80
          - path: /banana
            pathType: Prefix
            backend:
              service:
                name: banana
                port:
                  number: 80
```

- Each **rule** matches a `host`. Inside it, each **path** sends matching requests to a **backend** Service and port.
- `pathType: Prefix` means "this path and everything below it" (`/apple`, `/apple/x`). The other common value is `Exact`.
- Why `*.localhost`? Names that end in `.localhost` always point to your own computer (`127.0.0.1`) in browsers and in `curl.exe`, so you do not need to edit the Windows hosts file.

```powershell
kubectl apply -f fruit-ingress.yaml
kubectl get ingress
kubectl describe ingress fruit
```

```
OUT_ING
```

`ADDRESS` comes from the Traefik Service (thanks to `publishedservice`). The `Rules` table shows every host/path → backend, with the pod endpoints behind each Service.

### Step 4 — Test host-based routing

```powershell
curl.exe http://apple.localhost:8121/
curl.exe http://banana.localhost:8121/
```

```
OUT_HOST
```

Same IP, same port — different app, chosen only by the host name. Open both URLs in your browser too.

Under the hood, the host name travels in the HTTP `Host` header. You can set it by hand, which is how you test an Ingress for a real domain you do not own yet:

```powershell
curl.exe -H "Host: banana.localhost" http://localhost:8121/
```

```
OUT_HOSTHDR
```

### Step 5 — Test path-based routing

```powershell
curl.exe http://localhost:8121/apple
curl.exe http://localhost:8121/banana
curl.exe -i http://localhost:8121/cherry
```

```
OUT_PATH
```

`/cherry` matches no rule, so Traefik answers `404`.

## How it works

HOW

## What's next: Gateway API

Gateway API is the official successor to Ingress (current release: v1.6, mid-2026). Instead of one Ingress object it splits the job into roles:

| Gateway API object | Rough Ingress equivalent | Who usually owns it |
|---|---|---|
| `GatewayClass` | IngressClass | the platform / controller vendor |
| `Gateway` | the controller's listening ports (our LoadBalancer Service) | the cluster operator |
| `HTTPRoute` | the rules in an Ingress | the app team |

It also supports things Ingress cannot express without vendor-specific annotations: header matching, traffic splitting between versions, TCP/UDP routes and more. Gateway API types are **not** built into Kubernetes; you install them as CRDs (custom resource definitions) together with a controller that supports them — Traefik is one. The `ingress2gateway` tool converts existing Ingress objects. Everything you learned here — controller, class, rules → Services — maps directly onto it.

## Common errors and fixes

| Symptom | Cause | Fix |
|---|---|---|
| `curl.exe http://localhost:8121` gets "Connection refused" / no answer | Traefik not running, or its LoadBalancer Service not ready | `kubectl get pods,svc -n traefik`; check `kubectl logs -n traefik deploy/traefik` |
| Every URL gives `404 page not found` | The Ingress is not picked up: wrong or missing `ingressClassName`, or host name does not match | `kubectl get ingress` (CLASS column must be `traefik`); check the host you typed |
| `404` only for one app | Path or host typo in the rule | `kubectl describe ingress fruit` |
| `Service Unavailable` / `502 Bad Gateway` | The backend Service has no ready endpoints, or wrong Service port | `kubectl describe svc apple`; port in the Ingress must be the **Service** port (80), not 5678 |
| `ADDRESS` column empty | Traefik could not update the status (missing `publishedservice` flag or RBAC) | Cosmetic for routing; check Traefik logs |
| Traefik logs show `forbidden` errors | ClusterRole missing a resource | Compare your ClusterRole with Step 1 |

## Cleanup

Delete the apps and the Ingress, then uninstall Traefik completely:

```powershell
kubectl delete -f fruit-ingress.yaml -f apple.yaml -f banana.yaml
kubectl delete -f traefik.yaml
kubectl get ingress,deploy,svc
kubectl get ingressclass
kubectl get namespace traefik
kubectl get clusterrole traefik
```

CLEANUP_OUT

Deleting `traefik.yaml` removes the namespace (with the Deployment and Service inside), the ClusterRole, the ClusterRoleBinding and the IngressClass.

## Recap

- An **Ingress** holds HTTP routing rules (host and path → Service). It needs an **ingress controller** to do anything.
- The **IngressClass** connects an Ingress (`ingressClassName`) to a controller.
- One controller with one LoadBalancer can serve many apps; the apps stay ClusterIP.
- Host-based routing uses the `Host` header; path-based routing uses the URL path with `pathType` `Prefix` or `Exact`.
- The community **ingress-nginx** controller was retired in March 2026; use a maintained controller such as **Traefik**.
- The Ingress API is stable but frozen. **Gateway API** is where new features go.

## Practice

1. Add a rule so that `http://localhost:8121/` (just `/`) shows the apple app, while `/banana` still shows banana. Does the order of paths matter?
2. Change `ingressClassName` to `nginx` and apply. What happens to your URLs, and why?
3. Scale `banana` to 0 replicas. What does `curl.exe http://banana.localhost:8121/` return now?

<details><summary>Answers</summary>

1. Add a path `/` with `pathType: Prefix` → `apple` under host `localhost`. Order does not matter: the controller always prefers the longest matching path, so `/banana` still wins for `/banana`.
2. All URLs return 404, because no controller handles class `nginx`; Traefik ignores the Ingress. Set it back to `traefik`.
3. ANSWER3

</details>

**Previous:** [Chapter 3.3 — DNS and service discovery](03-dns-and-service-discovery.md) · **Next:** [Chapter 4.1 — ConfigMaps](../04-configuration/01-configmaps.md)

---

## 🎬 Recording script

RECORDING_SCRIPT
