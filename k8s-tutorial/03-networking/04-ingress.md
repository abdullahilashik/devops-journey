# Chapter 3.4 — Ingress

> **Section:** 3 — Networking · **Lesson time:** ~50 min · **Video length:** ~18 min
> **Prerequisites:** Chapters 3.1–3.3
> **Tested:** ⚠️ Not tested. The commands are written for Docker Desktop Kubernetes v1.36 on Windows 11 with Traefik v3.8. The outputs are representative (written from the expected behaviour, not captured from a run), so your names, IPs and timings will differ.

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
namespace/traefik created
serviceaccount/traefik created
clusterrole.rbac.authorization.k8s.io/traefik created
clusterrolebinding.rbac.authorization.k8s.io/traefik created
ingressclass.networking.k8s.io/traefik created
deployment.apps/traefik created
service/traefik created
Waiting for deployment "traefik" rollout to finish: 0 of 1 updated replicas are available...
deployment "traefik" successfully rolled out
NAME                           READY   STATUS    RESTARTS   AGE
pod/traefik-6c8d9f7b5d-k2v9x   1/1     Running   0          12s

NAME              TYPE           CLUSTER-IP     EXTERNAL-IP   PORT(S)          AGE
service/traefik   LoadBalancer   10.96.150.77   localhost     8121:30412/TCP   12s
NAME      CONTROLLER                      PARAMETERS   AGE
traefik   traefik.io/ingress-controller   <none>       12s
```

Ask Traefik before you add any rules:

```powershell
curl.exe -i http://localhost:8121/
```

```
HTTP/1.1 404 Not Found
Content-Type: text/plain; charset=utf-8
X-Content-Type-Options: nosniff
Date: Mon, 07 Dec 2026 10:15:02 GMT
Content-Length: 19

404 page not found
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
deployment.apps/apple created
service/apple created
deployment.apps/banana created
service/banana created
NAME                     READY   UP-TO-DATE   AVAILABLE   AGE
deployment.apps/apple    1/1     1            1           6s
deployment.apps/banana   1/1     1            1           6s

NAME                 TYPE        CLUSTER-IP      EXTERNAL-IP   PORT(S)   AGE
service/apple        ClusterIP   10.96.34.201    <none>        80/TCP    6s
service/banana       ClusterIP   10.96.118.66    <none>        80/TCP    6s
service/kubernetes   ClusterIP   10.96.0.1       <none>        443/TCP   4h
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
ingress.networking.k8s.io/fruit created
NAME    CLASS     HOSTS                                        ADDRESS     PORTS   AGE
fruit   traefik   apple.localhost,banana.localhost,localhost   localhost   80      3s
Name:             fruit
Labels:           <none>
Namespace:        default
Address:          localhost
Ingress Class:    traefik
Default backend:  <default>
Rules:
  Host              Path  Backends
  ----              ----  --------
  apple.localhost
                    /         apple:80 (10.244.0.40:5678)
  banana.localhost
                    /         banana:80 (10.244.0.41:5678)
  localhost
                    /apple    apple:80 (10.244.0.40:5678)
                    /banana   banana:80 (10.244.0.41:5678)
Annotations:        <none>
Events:             <none>
```

`ADDRESS` comes from the Traefik Service (thanks to `publishedservice`). The `Rules` table shows every host/path → backend, with the pod endpoints behind each Service.

### Step 4 — Test host-based routing

```powershell
curl.exe http://apple.localhost:8121/
curl.exe http://banana.localhost:8121/
```

```
I am the apple app
I am the banana app
```

Same IP, same port — different app, chosen only by the host name. Open both URLs in your browser too.

Under the hood, the host name travels in the HTTP `Host` header. You can set it by hand, which is how you test an Ingress for a real domain you do not own yet:

```powershell
curl.exe -H "Host: banana.localhost" http://localhost:8121/
```

```
I am the banana app
```

### Step 5 — Test path-based routing

```powershell
curl.exe http://localhost:8121/apple
curl.exe http://localhost:8121/banana
curl.exe -i http://localhost:8121/cherry
```

```
I am the apple app
I am the banana app
HTTP/1.1 404 Not Found
Content-Type: text/plain; charset=utf-8
X-Content-Type-Options: nosniff
Date: Mon, 07 Dec 2026 10:17:40 GMT
Content-Length: 19

404 page not found
```

`/cherry` matches no rule, so Traefik answers `404`.

## How it works

1. Traefik runs as a normal pod. Its ServiceAccount and ClusterRole allow it to **watch** Ingresses, Services and EndpointSlices in every namespace.
2. When you applied `fruit-ingress.yaml`, Traefik saw a new Ingress with `ingressClassName: traefik` and turned each rule into an internal **router** (host + path) pointing at a **service** (the pod endpoints of `apple` or `banana`).
3. A request to `http://apple.localhost:8121/` reaches the Traefik LoadBalancer Service on Docker Desktop, then the Traefik pod on port 8000.
4. Traefik reads the `Host` header (`apple.localhost`) and the path (`/`), finds the matching router, and forwards the request **directly to a pod IP** on port 5678. It uses the Service only to look up the endpoints; the ClusterIP itself is not used.
5. The pod's answer travels back through Traefik to your browser.
6. Requests that match no rule get Traefik's own `404 page not found`.
7. Traefik also writes the Traefik Service's address into the Ingress status, which is what fills the `ADDRESS` column.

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
| `404` for an app whose pods are down, or `502 Bad Gateway` | The backend Service has no ready endpoints (Traefik drops routes to empty Services by default), or the Ingress uses the wrong Service port | `kubectl describe svc apple`; the port in the Ingress must be the **Service** port (80), not 5678 |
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

```
ingress.networking.k8s.io "fruit" deleted from default namespace
deployment.apps "apple" deleted from default namespace
service "apple" deleted from default namespace
deployment.apps "banana" deleted from default namespace
service "banana" deleted from default namespace
namespace "traefik" deleted
serviceaccount "traefik" deleted from traefik namespace
clusterrole.rbac.authorization.k8s.io "traefik" deleted
clusterrolebinding.rbac.authorization.k8s.io "traefik" deleted
ingressclass.networking.k8s.io "traefik" deleted
deployment.apps "traefik" deleted from traefik namespace
service "traefik" deleted from traefik namespace
NAME                 TYPE        CLUSTER-IP   EXTERNAL-IP   PORT(S)   AGE
service/kubernetes   ClusterIP   10.96.0.1    <none>        443/TCP   4h
No resources found
Error from server (NotFound): namespaces "traefik" not found
Error from server (NotFound): clusterroles.rbac.authorization.k8s.io "traefik" not found
```

The `NotFound` errors at the end are what you want: everything is gone. (If the namespace still shows `Terminating`, wait a few seconds and check again.)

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
3. `404 page not found`. With no ready pods, the `banana` Service has no endpoints, and by default Traefik drops routes that point to an empty Service, so the request matches nothing. (Traefik has an `allowEmptyServices` option that makes it answer `503 Service Unavailable` instead.) Scale `banana` back to 1 and it works again.

</details>

**Previous:** [Chapter 3.3 — DNS and service discovery](03-dns-and-service-discovery.md) · **Next:** [Chapter 4.1 — ConfigMaps](../04-configuration/01-configmaps.md)

---

## 🎬 Recording script

**Target length:** ~18 min · **Format:** screen recording (terminal + VS Code + browser), optional face-cam in intro/outro

### Before you record
- [ ] Clean state: `kubectl get all` shows only `service/kubernetes`; `kubectl get ingressclass` shows nothing; namespace `traefik` does not exist.
- [ ] `docker pull traefik:v3.8` and `docker pull hashicorp/http-echo:1.0` done.
- [ ] Port 8121 free on Windows.
- [ ] `traefik.yaml`, `apple.yaml`, `banana.yaml`, `fruit-ingress.yaml` prepared in the folder (or type them live, but keep a copy ready).
- [ ] Browser open; font size ≥ 18; notifications off.

### Scene 1 — Hook (0:00–1:00)
**On screen:** Face-cam or title card "Ingress".
**Say:** "Last time we published an app with a LoadBalancer, and I left you with a problem. In the cloud, every LoadBalancer is a real load balancer that you pay for. Twenty apps, twenty load balancers, twenty bills. Real websites don't work like that. They have one front door, and behind it, traffic goes to the right app based on the address you typed. That's Ingress, and by the end of this video you'll have two apps behind one single door."

### Scene 2 — The idea, and the three pieces (1:00–4:00)
**On screen:** The "Why Ingress?" diagram, then the three-pieces list.
**Say:** "Here's the picture. One entry point, on localhost eighty-one twenty. If you ask for apple dot localhost, you get the apple app. Ask for banana dot localhost, you get banana. Or you can split by path: slash apple, slash banana. Only the front door is published. The apps behind it stay internal, plain ClusterIP."
**Say:** "Now, this is the part that confuses everyone, so let's go slowly. Ingress is really three separate things. One: the ingress controller. That's an actual program, a reverse proxy, running in a pod. It does the real work. And here's the catch: Kubernetes doesn't come with one. You have to install it. Two: the IngressClass, which is just a name tag for a controller. And three: the Ingress itself, which is your list of rules. Without a controller, those rules are just... text that nobody reads."

### Scene 3 — Which controller, and why Traefik (4:00–5:30)
**Say:** "Quick bit of news you need to know. For years the most popular controller was ingress-nginx. In March twenty twenty-six, the Kubernetes project retired it. No more updates, no more security fixes. Old setups still run, but you shouldn't start anything new with it. So in this course we use Traefik. It's actively maintained, it's free, and we can install it with one YAML file. And the good news: the Ingress rules you write are the same whatever controller you use. Only the class name changes."

### Scene 4 — Install Traefik (5:30–8:30)
**On screen:** VS Code with `traefik.yaml`, scrolling block by block.
**Say:** "This file looks long, but it's just six small parts. A namespace to keep Traefik tidy. An identity, the ServiceAccount, plus permission to read Ingresses and Services across the cluster. We cover permissions properly in chapter seven-one. Then the IngressClass called traefik. The Deployment, which is Traefik itself, listening on port eight thousand. And finally a LoadBalancer Service on eighty-one twenty. That's our one front door."
**Do:** `kubectl apply -f traefik.yaml`, `kubectl rollout status deployment traefik -n traefik`, `kubectl get pods,svc -n traefik`, `kubectl get ingressclass`.
**Do:** `curl.exe -i http://localhost:8121/`.
**Say:** "Let's knock on the door. Four-oh-four, page not found. And honestly, that's good news. Traefik is answering. It just doesn't have any rules yet."

### Scene 5 — Two apps (8:30–10:00)
**Do:** Show `apple.yaml`, make `banana.yaml` with Ctrl+H, `kubectl apply -f apple.yaml -f banana.yaml`, `kubectl get deploy,svc`.
**Say:** "Two tiny apps, apple and banana. Each one just says its own name. And notice their Services are plain ClusterIP. You can't reach them from Windows at all. Not yet."

### Scene 6 — Write the Ingress (10:00–13:00)
**On screen:** VS Code with `fruit-ingress.yaml`.
**Say:** "Now the rules. First line that matters: ingress class name, traefik. That picks the controller. Then the rules. Each rule matches a host, and inside it, each path goes to a Service and a port. Up here, host-based: apple dot localhost goes to apple. Down here, path-based: plain localhost, slash apple goes to apple, slash banana goes to banana."
**Say:** "Why dot localhost? Because any name ending in dot localhost always points back to your own computer. So we don't need to edit the Windows hosts file. Handy."
**Do:** `kubectl apply -f fruit-ingress.yaml`, `kubectl get ingress`, `kubectl describe ingress fruit`.
**Say:** "describe shows every rule, and even the pod addresses behind each Service. If something's wrong with an Ingress, this is the first place to look."

### Scene 7 — Test it (13:00–16:00)
**Do:** `curl.exe http://apple.localhost:8121/`, `curl.exe http://banana.localhost:8121/`; open both in the browser.
**Say:** "Apple... and banana. Same address, same port, but a different app, picked only by the name I typed. That name travels inside the request in something called the Host header."
**Do:** `curl.exe -H "Host: banana.localhost" http://localhost:8121/`.
**Say:** "And I can even set that header by hand. This is a really useful trick at work, when you want to test a real domain before its DNS is pointing at your cluster."
**Do:** `curl.exe http://localhost:8121/apple`, `/banana`, `curl.exe -i http://localhost:8121/cherry`.
**Say:** "Path-based works too. And cherry? There's no rule for cherry, so we get Traefik's four-oh-four."

### Scene 8 — What's next: Gateway API (16:00–17:00)
**On screen:** The Gateway API table.
**Say:** "One last thing so you're ready for the future. The Ingress API isn't going anywhere, it's stable. But it's frozen: no new features. New features go into its successor, called Gateway API. It splits the same job into roles: the platform team owns the Gateway, the app team owns the routes. Everything you learned today, controller, class, rules pointing to Services, carries straight over."

### Final scene — Recap & next chapter (17:00–18:00)
**Do:** Run the Cleanup commands.
**Say:** "Recap. An Ingress is a set of rules: host and path go to a Service. It needs a controller to actually do anything, and the IngressClass connects the two. One controller, one load balancer, lots of apps behind it. And remember: ingress-nginx is retired, so use a maintained controller like Traefik. That wraps up networking! In the next section we look at configuring apps properly, starting with ConfigMaps. See you there."

### Editing notes
- Animate the three pieces (controller, IngressClass, Ingress) appearing one by one in Scene 2.
- In Scene 4, add a lower-third "404 = Traefik is working, no rules yet".
- In Scene 7, split screen: browser on the left, terminal on the right.
- Cut rollout and image pull waits.
