Back in Step 2, I told you that a Pod can contain **more than one container**, and that 95% of the time it contains just one. Now we look at the other 5%, because those patterns appear in almost every production cluster.

Two common problems:
1. **Startup order:** Your app crashes on boot if the database isn't reachable yet. You want it to **wait** until the database exists.
2. **Helper processes:** Your app writes logs to a file, but your log system reads only container output. You want a small **helper** running next to the app, without changing the app's code.

This is **Step 19: Init Containers & Sidecars**.

---

### The Two Patterns

| Pattern | When it runs | Typical uses |
| :--- | :--- | :--- |
| **Init container** | **Before** the main container. Runs to completion, then exits. The app starts only if all init containers succeeded. | Wait for a database, run a migration, download config files, fix file permissions. |
| **Sidecar container** | **Alongside** the main container for the Pod's entire life. | Ship logs, proxy traffic (service meshes like Istio), refresh certificates or secrets. |

```text
 Pod startup timeline:

 [init: wait-for-db] --> success --> [main app container ...................]
                                     [sidecar: log-shipper ..................]
```

Remember: all containers in a Pod share the same **network** (they can talk via `localhost`) and can share **volumes**.

---

### Step 19.1: Init Container — Wait for the Database

In `k8s-learning`, create `init-demo.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: app-with-init
spec:
  initContainers:
  - name: wait-for-db
    image: busybox:1.28
    command:
    - sh
    - -c
    - |
      until nslookup my-db.default.svc.cluster.local; do
        echo "waiting for my-db..."
        sleep 2
      done
      echo "my-db found!"
  containers:
  - name: app
    image: busybox:1.36
    command: ["sh", "-c", "echo 'App started, database is reachable'; sleep 3600"]
```

* **`initContainers:`**: A list, just like `containers:`. Init containers run **one by one, in order**.
* **`until nslookup ...; do ... done`**: A shell loop: keep looking up the DNS name of a Service called `my-db` until it exists. (A Service gets a DNS name the moment it is created; see Step 4.)
* **`my-db.default.svc.cluster.local`**: The full DNS name of a Service: `<service>.<namespace>.svc.cluster.local`.

> We use a bare Pod here to keep the demo small. In production you would put the same `initContainers:` block inside a Deployment's `template.spec`.

---

### Step 19.2: Watch It Wait

```bash
kubectl apply -f init-demo.yaml
kubectl get pod app-with-init
```

```text
NAME            READY   STATUS     RESTARTS   AGE
app-with-init   0/1     Init:0/1   0          10s
```

* **`Init:0/1`**: 0 of 1 init containers have finished. The main `app` container has **not** started.

Read the init container's logs with `-c` (choose the container):

```bash
kubectl logs app-with-init -c wait-for-db
```

```text
waiting for my-db...
waiting for my-db...
```

---

### Step 19.3: Create the Database Service and Watch It Unblock

Create `my-db-service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: my-db
spec:
  selector:
    app: my-db
  ports:
  - port: 5432
    targetPort: 5432
```

```bash
kubectl apply -f my-db-service.yaml
kubectl get pod app-with-init -w
```

Within a few seconds:

```text
app-with-init   0/1     Init:0/1          0     40s
app-with-init   0/1     PodInitializing   0     42s
app-with-init   1/1     Running           0     43s
```

Check both logs:

```bash
kubectl logs app-with-init -c wait-for-db
kubectl logs app-with-init -c app
```

The init container printed `my-db found!` and exited; then the app printed `App started, database is reachable`.

> **Honest note:** This check only proves the **DNS name exists**, not that PostgreSQL is accepting connections. Real init containers often use a tool like `pg_isready -h my-db` (as in Step 16) for a stronger check. Your app should *also* retry connections on its own, because databases can disappear after startup too.

Clean up:

```bash
kubectl delete -f init-demo.yaml -f my-db-service.yaml
```

---

### Step 19.4: Sidecar — A Log Shipper Next to NGINX

Our NGINX container writes access logs to `/var/log/nginx/access.log`. We'll add a sidecar that reads that file and prints it, the way a real log shipper (Fluent Bit) forwards logs to a central system.

Create `sidecar-demo.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-with-sidecar
spec:
  initContainers:
  - name: log-shipper
    image: busybox:1.36
    restartPolicy: Always
    command: ["sh", "-c", "tail -F /var/log/nginx/access.log"]
    volumeMounts:
    - name: logs
      mountPath: /var/log/nginx
  containers:
  - name: web
    image: nginx:1.25.5-alpine
    ports:
    - containerPort: 80
    volumeMounts:
    - name: logs
      mountPath: /var/log/nginx
  volumes:
  - name: logs
    emptyDir: {}
```

---

### Step 19.5: Dissecting the Sidecar

* **`emptyDir: {}`**: A new volume type. It is an **empty folder created when the Pod starts** and deleted when the Pod is deleted. It's perfect for sharing files between containers in the same Pod.
* **Both containers mount `logs` at `/var/log/nginx`**: NGINX writes the file, the sidecar reads the same file.
* **`tail -F`**: Follows a file and prints new lines as they arrive. The capital `-F` keeps retrying if the file doesn't exist yet.
* **Why is the sidecar under `initContainers:` with `restartPolicy: Always`?** This is the **native sidecar** feature (enabled by default since Kubernetes 1.29, stable since 1.33). It tells Kubernetes:
  * start this container **before** the main app (so no logs are missed),
  * keep it running for the Pod's whole life (it doesn't block startup like a normal init container),
  * restart it if it crashes,
  * and stop it **after** the main app on shutdown.

Check your server version supports it (you need v1.29 or newer):

```bash
kubectl version
```

> Before native sidecars existed, people simply listed the helper as a second entry under `containers:`. That still works, but there's no start/stop order, and it breaks Jobs: the Job never completes because the sidecar never exits.

---

### Step 19.6: Run It and Generate Traffic

```bash
kubectl apply -f sidecar-demo.yaml
kubectl get pod web-with-sidecar
```

```text
NAME               READY   STATUS    RESTARTS   AGE
web-with-sidecar   2/2     Running   0          15s
```

`READY 2/2`: two long-running containers in one Pod.

Send a few requests to NGINX from inside the Pod (`-c web` picks the container; `wget` is available in the Alpine image):

```bash
kubectl exec web-with-sidecar -c web -- wget -qO- http://localhost
kubectl exec web-with-sidecar -c web -- wget -qO- http://localhost/does-not-exist
```

Now read the **sidecar's** output:

```bash
kubectl logs web-with-sidecar -c log-shipper
```

```text
127.0.0.1 - - [10/Dec/2026:10:15:01 +0000] "GET / HTTP/1.1" 200 615 "-" "Wget" "-"
127.0.0.1 - - [10/Dec/2026:10:15:04 +0000] "GET /does-not-exist HTTP/1.1" 404 153 "-" "Wget" "-"
```

NGINX wrote the access log into the shared folder, and the sidecar picked it up. **No change to the NGINX image was needed.**

Clean up:

```bash
kubectl delete -f sidecar-demo.yaml
```

---

### Step 19.7: Debugging Multi-Container Pods (Cheat Sheet)

| Goal | Command |
| :--- | :--- |
| See all container states | `kubectl describe pod <pod>` (look at *Init Containers* and *Containers*) |
| Logs of one container | `kubectl logs <pod> -c <container>` |
| Logs of all containers | `kubectl logs <pod> --all-containers` |
| Shell into one container | `kubectl exec -it <pod> -c <container> -- sh` |

Common statuses:
* **`Init:0/2`**: Waiting on init containers.
* **`Init:Error`** / **`Init:CrashLoopBackOff`**: An init container failed. Read its logs with `-c`.
* **`PodInitializing`**: Init containers are done, main containers are starting.

---

### Your Turn
1. Apply `init-demo.yaml` and confirm the Pod is stuck in `Init:0/1`.
2. Read the init container logs, then create the `my-db` Service and watch the Pod start.
3. Apply `sidecar-demo.yaml`, confirm `READY 2/2`.
4. Generate traffic and read the access log through the sidecar.

Once you've seen both patterns work, we will move to **Step 20: Multi-Node Clusters with kind — Scheduling, Cordon, Drain and Node Failure**.
