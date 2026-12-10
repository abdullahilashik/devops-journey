In Step 11, you attached one PersistentVolumeClaim to a Deployment. That works for a single Pod. But what happens if you scale that Deployment to 3 replicas?

* All 3 Pods would try to mount the **same** `ReadWriteOnce` disk (which fails or corrupts data).
* Pod names are random (`my-app-79888d946d-abc12`), so a database cluster can't say *"pod #0 is the primary, pod #1 is a replica"*.
* Pods start and stop in random order, which databases hate.

Databases, message queues and caches need **stable identity**. Kubernetes provides that with a different workload type.

This is **Step 16: StatefulSets & Headless Services**.

---

### Deployment vs. StatefulSet

| | Deployment | StatefulSet |
| :--- | :--- | :--- |
| **Pod names** | Random (`web-79888d946d-abc12`) | Fixed, numbered (`postgres-0`, `postgres-1`) |
| **Storage** | All Pods share one PVC (or none) | **Each Pod gets its own PVC**, which follows it forever |
| **Start/stop order** | All at once, any order | In order: `0` then `1` then `2`; removed in reverse |
| **Network identity** | One shared Service IP | Each Pod gets its **own DNS name** |
| **Typical use** | Stateless web apps, APIs | PostgreSQL, MySQL, MongoDB, Kafka, Redis, Elasticsearch |

---

### What is a Headless Service?

A normal Service (Step 4) gives you **one** virtual IP that load-balances across Pods.

A **headless Service** is a Service with `clusterIP: None`. It has no virtual IP. Instead, the cluster DNS returns the **individual Pod IPs**, and creates a stable DNS name for each Pod:

```text
<pod-name>.<service-name>.<namespace>.svc.cluster.local

postgres-0.postgres-headless.default.svc.cluster.local  --> always Pod #0
postgres-1.postgres-headless.default.svc.cluster.local  --> always Pod #1
```

Even if `postgres-0` is deleted and recreated with a new IP, its DNS name stays the same.

---

### Step 16.1: Create the Database Password Secret

In `k8s-learning`, create `postgres-secret.yaml`:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: postgres-secret
type: Opaque
stringData:
  password: "LabPassword123"
```

```bash
kubectl apply -f postgres-secret.yaml
```

---

### Step 16.2: Create the Headless Service

Create `postgres-headless.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: postgres-headless
spec:
  clusterIP: None
  selector:
    app: postgres
  ports:
  - name: postgres
    port: 5432
    targetPort: 5432
```

* **`clusterIP: None`**: This single line makes it headless.
* **`port: 5432`**: The standard PostgreSQL port.

```bash
kubectl apply -f postgres-headless.yaml
```

---

### Step 16.3: Create the StatefulSet

Create `postgres-statefulset.yaml`:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: postgres
spec:
  serviceName: postgres-headless
  replicas: 2
  selector:
    matchLabels:
      app: postgres
  template:
    metadata:
      labels:
        app: postgres
    spec:
      containers:
      - name: postgres
        image: postgres:16-alpine
        ports:
        - name: postgres
          containerPort: 5432
        env:
        - name: POSTGRES_PASSWORD
          valueFrom:
            secretKeyRef:
              name: postgres-secret
              key: password
        - name: PGDATA
          value: /var/lib/postgresql/data/pgdata
        resources:
          requests:
            cpu: 100m
            memory: 256Mi
          limits:
            cpu: 500m
            memory: 512Mi
        readinessProbe:
          exec:
            command: ["pg_isready", "-U", "postgres"]
          initialDelaySeconds: 5
          periodSeconds: 5
        volumeMounts:
        - name: data
          mountPath: /var/lib/postgresql/data
  volumeClaimTemplates:
  - metadata:
      name: data
    spec:
      accessModes: ["ReadWriteOnce"]
      resources:
        requests:
          storage: 1Gi
```

---

### Step 16.4: Dissecting the StatefulSet

Most of it looks like a Deployment. The new parts:

* **`kind: StatefulSet`**: Also in the `apps/v1` group.
* **`serviceName: postgres-headless`**: Links the StatefulSet to the headless Service. This is what creates the per-Pod DNS names.
* **`PGDATA`**: Tells PostgreSQL to store its files in a **subfolder** of the mounted disk. Some storage providers put a `lost+found` folder at the root of a new disk, and PostgreSQL refuses to initialise in a non-empty folder.
* **`readinessProbe.exec`**: Instead of an HTTP check (Step 8), this runs a **command** inside the container. `pg_isready` is PostgreSQL's built-in "are you accepting connections?" tool. Exit code `0` = ready.
* **`volumeClaimTemplates:`**: **The most important part.** This is a PVC *blueprint*. For each Pod, the StatefulSet stamps out a new PVC named `<template-name>-<pod-name>`:
  * `data-postgres-0` for `postgres-0`
  * `data-postgres-1` for `postgres-1`

---

### Step 16.5: Apply and Watch the Ordered Startup

```bash
kubectl apply -f postgres-statefulset.yaml
kubectl get pods -l app=postgres -w
```

*(`-w` means watch: the output keeps updating. Press `Ctrl+C` to stop.)*

**What you will see:**
```text
NAME         READY   STATUS              RESTARTS   AGE
postgres-0   0/1     ContainerCreating   0          2s
postgres-0   1/1     Running             0          12s
postgres-1   0/1     Pending             0          0s
postgres-1   0/1     ContainerCreating   0          1s
postgres-1   1/1     Running             0          11s
```

Notice: `postgres-1` was not created until `postgres-0` was **Ready**. That ordered startup is what clustered databases need (the primary must exist before replicas join).

Check the per-Pod disks:

```bash
kubectl get pvc
```

```text
NAME              STATUS   VOLUME        CAPACITY   ACCESS MODES
data-postgres-0   Bound    pvc-1a2b...   1Gi        RWO
data-postgres-1   Bound    pvc-3c4d...   1Gi        RWO
```

---

### Step 16.6: Test the Stable DNS Names

Launch a temporary troubleshooting Pod and query DNS:

```bash
kubectl run dns-test --rm -it --image=busybox:1.28 --restart=Never -- nslookup postgres-headless
```

* **`--rm -it`**: Run interactively and delete the Pod when it exits.
* **`--restart=Never`**: Create a plain Pod, not a Deployment.

**Output:** Two addresses, one per Pod (no single virtual IP, because it's headless).

Now ask for one specific Pod:

```bash
kubectl run dns-test --rm -it --image=busybox:1.28 --restart=Never -- nslookup postgres-0.postgres-headless
```

**Output:** Exactly one IP: the IP of `postgres-0`.

---

### Step 16.7: Each Pod Has Its Own Data

Write data into `postgres-0`:

```bash
kubectl exec -it postgres-0 -- psql -U postgres -c "CREATE TABLE notes (msg text); INSERT INTO notes VALUES ('stored in postgres-0');"
```

Read it back:

```bash
kubectl exec -it postgres-0 -- psql -U postgres -c "SELECT * FROM notes;"
```

Now try to read it from `postgres-1`:

```bash
kubectl exec -it postgres-1 -- psql -U postgres -c "SELECT * FROM notes;"
```

**Output:**
```text
ERROR:  relation "notes" does not exist
```

**This is a crucial lesson.** A StatefulSet gives each Pod a **separate** disk and identity. It does **not** replicate data between them. Turning `postgres-0` and `postgres-1` into a real primary/replica database cluster is the database's own job (PostgreSQL streaming replication), usually handled by a **Kubernetes Operator** such as CloudNativePG. An operator is a controller that encodes expert knowledge of running one specific application.

---

### Step 16.8: The Survival Experiment (Identity Follows the Pod)

Delete `postgres-0`:

```bash
kubectl delete pod postgres-0
kubectl get pods -l app=postgres -w
```

A Deployment would create a Pod with a new random name. The StatefulSet recreates a Pod with the **exact same name**, `postgres-0`, and reattaches the **exact same disk**, `data-postgres-0`.

Once it's `1/1 Running`, check your data:

```bash
kubectl exec -it postgres-0 -- psql -U postgres -c "SELECT * FROM notes;"
```

```text
         msg
----------------------
 stored in postgres-0
```

Same name, same DNS, same disk, same data.

---

### Step 16.9: Ordered Scale-Down and PVC Retention

```bash
kubectl scale statefulset postgres --replicas=1
kubectl get pods -l app=postgres
```

The **highest number is removed first**: `postgres-1` goes, `postgres-0` stays.

Now check the disks:

```bash
kubectl get pvc
```

`data-postgres-1` is **still there**. By default, Kubernetes never deletes a StatefulSet's PVCs automatically: data is too valuable to lose because of a scaling mistake. If you scale back to 2, `postgres-1` comes back with its old data.

---

### Step 16.10: Clean Up

```bash
kubectl delete statefulset postgres
kubectl delete service postgres-headless
kubectl delete secret postgres-secret
kubectl delete pvc data-postgres-0 data-postgres-1
```

Note the last line: you must delete StatefulSet PVCs **manually**. That's by design.

---

### Your Turn
1. Create the Secret, headless Service and StatefulSet.
2. Watch `postgres-0` start before `postgres-1`, and find the two PVCs.
3. Resolve `postgres-0.postgres-headless` with the `busybox` DNS test.
4. Write a row into `postgres-0`, confirm `postgres-1` does **not** have it.
5. Delete `postgres-0` and prove the data survives.
6. Scale down and confirm the PVC remains.

Once you've seen the data survive with the same Pod name, we will move to **Step 17: DaemonSets — Running One Agent on Every Node**.
