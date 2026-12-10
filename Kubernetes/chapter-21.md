Here is a fact that surprises many engineers: **by default, every Pod in a Kubernetes cluster can talk to every other Pod**, in every namespace.

That means if an attacker breaks into your public website container, they can connect directly to your database, your payment service, and your internal admin tools. There is no firewall inside the cluster unless you create one.

In security terms, a single compromised container gives the attacker **lateral movement**: freedom to move sideways to other systems.

This is **Step 21: NetworkPolicies — Firewalls Between Pods**.

---

### What is a NetworkPolicy?

A **NetworkPolicy** is a firewall rule for Pods, written in YAML. It selects Pods by **labels** (again!) and says who may connect **in** (`Ingress`) and where they may connect **out** (`Egress`).

> **Don't confuse the words:** "Ingress" in a NetworkPolicy means **incoming traffic to a Pod**. It has nothing to do with the Ingress *object* from Step 12.

The goal of this chapter is a classic three-tier setup:

```text
  [frontend] ──✔──> [backend] ──✔──> [database]
       │                                  ▲
       └────────────────✘─────────────────┘
          (frontend must NEVER reach the database directly)
```

> **Requirement:** NetworkPolicies are enforced by the cluster's **network plugin (CNI)**, not by Kubernetes itself. Some plugins ignore them silently. Docker Desktop's built-in cluster does **not** enforce them. Your `kind` cluster from Step 20 (v0.24.0+) does. If your policies seem to have no effect, the CNI is the first thing to check. Calico and Cilium are popular plugins that enforce policies.

Make sure you're on the kind cluster:

```bash
kubectl config use-context kind-k8s-lab
```

---

### Step 21.1: Deploy the Three Tiers

We'll use NGINX for all three tiers. They are stand-ins: what matters is whether a connection succeeds or not.

```bash
kubectl create namespace netpol-demo

kubectl create deployment frontend --image=nginx:1.25.5-alpine -n netpol-demo
kubectl create deployment backend  --image=nginx:1.25.5-alpine -n netpol-demo
kubectl create deployment database --image=nginx:1.25.5-alpine -n netpol-demo

kubectl expose deployment frontend --port=80 -n netpol-demo
kubectl expose deployment backend  --port=80 -n netpol-demo
kubectl expose deployment database --port=80 -n netpol-demo
```

* **`kubectl create deployment`** automatically labels the Pods `app=<name>` (e.g., `app=frontend`).
* **`kubectl expose`** creates a ClusterIP Service with the same name and selector.

Verify the labels:

```bash
kubectl get pods -n netpol-demo --show-labels
```

---

### Step 21.2: Test Connectivity Before Any Policy

We use `wget` from inside one Pod to another Service. `-T 2` means "give up after 2 seconds".

```bash
kubectl exec -n netpol-demo deploy/frontend -- wget -qO- -T 2 http://backend
kubectl exec -n netpol-demo deploy/frontend -- wget -qO- -T 2 http://database
kubectl exec -n netpol-demo deploy/backend  -- wget -qO- -T 2 http://database
```

*(`deploy/frontend` tells kubectl to pick any Pod of that Deployment.)*

All three print the NGINX welcome HTML. **Everything can reach everything**, including frontend → database. That's the problem we're fixing.

---

### Step 21.3: Default Deny — Close Every Door

The professional approach is **"deny by default, allow by exception"**: block everything, then open only what's needed.

Create `netpol-default-deny.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: netpol-demo
spec:
  podSelector: {}
  policyTypes:
  - Ingress
```

* **`podSelector: {}`**: An **empty** selector matches **all Pods** in the namespace.
* **`policyTypes: [Ingress]`**: This policy controls incoming traffic.
* **No `ingress:` rules listed**: So nothing is allowed in.

The key rule to remember: once **any** policy selects a Pod for Ingress, that Pod accepts **only** the traffic some policy explicitly allows.

```bash
kubectl apply -f netpol-default-deny.yaml
```

Test again:

```bash
kubectl exec -n netpol-demo deploy/frontend -- wget -qO- -T 2 http://backend
```

```text
wget: download timed out
command terminated with exit code 1
```

Every tier is now isolated.

---

### Step 21.4: Allow Frontend → Backend

Create `netpol-allow-frontend-to-backend.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-backend
  namespace: netpol-demo
spec:
  podSelector:
    matchLabels:
      app: backend
  policyTypes:
  - Ingress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: frontend
    ports:
    - protocol: TCP
      port: 80
```

Read it as a sentence:
* **`podSelector: app: backend`**: "This rule protects the **backend** Pods."
* **`ingress.from.podSelector: app: frontend`**: "Allow incoming connections **from** Pods labelled `app: frontend`..."
* **`ports: 80/TCP`**: "...but only on TCP port 80."

```bash
kubectl apply -f netpol-allow-frontend-to-backend.yaml
```

---

### Step 21.5: Allow Backend → Database

Create `netpol-allow-backend-to-database.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-backend-to-database
  namespace: netpol-demo
spec:
  podSelector:
    matchLabels:
      app: database
  policyTypes:
  - Ingress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: backend
    ports:
    - protocol: TCP
      port: 80
```

```bash
kubectl apply -f netpol-allow-backend-to-database.yaml
```

---

### Step 21.6: Verify the Firewall Matrix

```bash
kubectl exec -n netpol-demo deploy/frontend -- wget -qO- -T 2 http://backend
kubectl exec -n netpol-demo deploy/backend  -- wget -qO- -T 2 http://database
kubectl exec -n netpol-demo deploy/frontend -- wget -qO- -T 2 http://database
```

| From → To | Result |
| :--- | :--- |
| frontend → backend | ✔ HTML returned |
| backend → database | ✔ HTML returned |
| frontend → database | ✘ `download timed out` |

You've built the exact architecture from the diagram. A compromised frontend can no longer reach the database.

List your policies:

```bash
kubectl get networkpolicy -n netpol-demo
```
*(Shortcut: `kubectl get netpol`)*

---

### Step 21.7: Egress — Stop the Database Calling Out

Attackers who break into a database often try to **send data out** (download tools, upload stolen data). A database should never start outgoing connections.

Create `netpol-database-egress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: database-egress-dns-only
  namespace: netpol-demo
spec:
  podSelector:
    matchLabels:
      app: database
  policyTypes:
  - Egress
  egress:
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
    ports:
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
```

* **`policyTypes: [Egress]`**: Controls **outgoing** traffic from the database Pods.
* **The only allowed destination**: Pods in the `kube-system` namespace on port 53, which is **DNS** (CoreDNS lives there). Without DNS, even name lookups would fail.
* **`kubernetes.io/metadata.name`**: A label Kubernetes adds to every namespace automatically, holding its name.

```bash
kubectl apply -f netpol-database-egress.yaml
```

Test:

```bash
kubectl exec -n netpol-demo deploy/database -- wget -qO- -T 2 http://backend
kubectl exec -n netpol-demo deploy/backend  -- wget -qO- -T 2 http://database
```

* database → backend: **timed out** (outgoing blocked).
* backend → database: **still works**. NetworkPolicies are **stateful**: replies to an allowed incoming connection are always permitted. You don't need an egress rule for responses.

---

### Step 21.8: The #1 NetworkPolicy Trap: AND vs. OR

Look at these two `from:` blocks. They differ by **one dash**:

```yaml
# Version A: ONE item with two selectors = AND
ingress:
- from:
  - namespaceSelector:
      matchLabels:
        team: payments
    podSelector:
      matchLabels:
        app: api
```

```yaml
# Version B: TWO items = OR
ingress:
- from:
  - namespaceSelector:
      matchLabels:
        team: payments
  - podSelector:
      matchLabels:
        app: api
```

* **A** allows: Pods labelled `app: api` **that are in** a namespace labelled `team: payments`.
* **B** allows: **any** Pod in a `team: payments` namespace, **or** any `app: api` Pod in *this* namespace.

Version B is much more open. This single dash has caused real security holes. Always read `from:` lists slowly.

---

### Step 21.9: Clean Up

```bash
kubectl delete namespace netpol-demo
```

Deleting the namespace removes the Deployments, Services and all policies.

---

### Your Turn
1. Deploy the three tiers in `netpol-demo` and confirm everything can reach everything.
2. Apply the default-deny policy and confirm everything is blocked.
3. Add the two allow policies and verify the firewall matrix.
4. Add the egress policy and confirm the database can't call out, while backend → database still works.
5. Explain the AND/OR difference to yourself in one sentence.

Once your matrix matches the table, we will move to **Step 22: Pod Security — Non-Root Containers and the Restricted Policy**.
