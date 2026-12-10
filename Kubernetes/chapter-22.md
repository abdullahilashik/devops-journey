In Step 21, you limited **where** a hacked container can connect. Now we limit **what a hacked container can do** on the machine it runs on.

Run this quick check:

```bash
kubectl run root-check --image=busybox:1.36 --restart=Never -- id
kubectl logs root-check
```

```text
uid=0(root) gid=0(root) groups=0(root),10(wheel)
```

**`uid=0` means root.** By default, most container images run as the **root** user. Containers are isolated, but they share the host's Linux kernel. If an attacker finds a container-escape bug, being root inside the container makes taking over the whole node far easier.

```bash
kubectl delete pod root-check
```

This is **Step 22: Pod Security — SecurityContext and Pod Security Admission**.

---

### The Two Tools

| Tool | Role | Analogy |
| :--- | :--- | :--- |
| **`securityContext`** | Settings **you** put on a Pod/container to lock it down (run as non-root, read-only disk...). | Wearing a seatbelt. |
| **Pod Security Admission (PSA)** | A built-in **gatekeeper** that **rejects** Pods in a namespace if they don't meet a security level. | A police checkpoint that won't let you drive without one. |

**Admission** means the step where the Kubernetes API server checks an object **before** saving it. If admission says no, the object is never created.

---

### Step 22.1: The Three Pod Security Standards

Kubernetes defines three official levels:

| Level | Meaning | Use for |
| :--- | :--- | :--- |
| **`privileged`** | No restrictions at all. | System components (CNI plugins, storage drivers). |
| **`baseline`** | Blocks the obviously dangerous things (host networking, `hostPath`, privileged containers). | A sensible minimum for most apps. |
| **`restricted`** | Strict hardening: must run as non-root, drop all Linux capabilities, block privilege escalation, use a seccomp profile. | Your own applications in production. |

And three **modes** for applying a level to a namespace:

| Mode | Effect |
| :--- | :--- |
| **`enforce`** | Violating Pods are **rejected**. |
| **`warn`** | Allowed, but `kubectl` prints a warning. |
| **`audit`** | Allowed, but recorded in the cluster's audit log. |

Teams usually roll out with `warn` first, fix the warnings, then switch to `enforce`.

---

### Step 22.2: Create a Restricted Namespace

PSA is configured with **labels on the namespace**. In `k8s-learning`, create `secure-namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: secure-apps
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
```

* **`enforce: restricted`**: Reject any Pod that doesn't meet the `restricted` standard.
* **`enforce-version: latest`**: Use the rules of the current Kubernetes version.
* **`warn: restricted`**: Also print warnings (helpful for Deployments; see below).

```bash
kubectl apply -f secure-namespace.yaml
```

---

### Step 22.3: Watch the Gatekeeper Say No

Try to run a normal NGINX Pod there:

```bash
kubectl run bad-pod --image=nginx:1.25.5-alpine -n secure-apps
```

```text
Error from server (Forbidden): pods "bad-pod" is forbidden: violates PodSecurity "restricted:latest":
  allowPrivilegeEscalation != false (container "bad-pod" must set securityContext.allowPrivilegeEscalation=false),
  unconfined capabilities (container "bad-pod" must set securityContext.capabilities.drop=["ALL"]),
  runAsNonRoot != true (pod or container "bad-pod" must set securityContext.runAsNonRoot=true),
  seccompProfile (pod or container "bad-pod" must set securityContext.seccompProfile.type to "RuntimeDefault" or "Localhost")
```

The error message is your **checklist**. Four things are missing. Let's fix each one.

> **Deployment gotcha:** PSA checks **Pods**, not Deployments. If you apply a non-compliant Deployment, the Deployment itself is created, but its Pods are silently rejected. You'd see `READY 0/1` and the reason only in `kubectl describe replicaset`. That's why we also enabled `warn`: kubectl shows the warning at apply time.

---

### Step 22.4: Choose an Image That Can Run as Non-Root

The standard `nginx` image starts as root, because ports below 1024 (like 80) traditionally require root. We'll use the official **unprivileged** variant: `nginxinc/nginx-unprivileged`, which runs as user `101` and listens on port **8080**.

> **Senior lesson:** Security starts at the image. If an image *requires* root, no Kubernetes setting can fix that cleanly. When you write Dockerfiles, add a `USER` line so the app runs as a non-root user.

---

### Step 22.5: Create `secure-deployment.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: secure-web
  namespace: secure-apps
spec:
  replicas: 2
  selector:
    matchLabels:
      app: secure-web
  template:
    metadata:
      labels:
        app: secure-web
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 101
        runAsGroup: 101
        seccompProfile:
          type: RuntimeDefault
      containers:
      - name: web
        image: nginxinc/nginx-unprivileged:1.27-alpine
        ports:
        - containerPort: 8080
        securityContext:
          allowPrivilegeEscalation: false
          readOnlyRootFilesystem: true
          capabilities:
            drop: ["ALL"]
        resources:
          requests:
            cpu: 50m
            memory: 64Mi
          limits:
            cpu: 100m
            memory: 128Mi
        volumeMounts:
        - name: tmp
          mountPath: /tmp
        - name: cache
          mountPath: /var/cache/nginx
      volumes:
      - name: tmp
        emptyDir: {}
      - name: cache
        emptyDir: {}
```

---

### Step 22.6: Dissecting Every Security Field

**Pod-level `securityContext`** (applies to all containers in the Pod):
* **`runAsNonRoot: true`**: A safety check. If the image would start as root, the kubelet refuses to start the container.
* **`runAsUser: 101` / `runAsGroup: 101`**: Run the process as user ID 101 and group ID 101 (the `nginx` user in this image).
* **`seccompProfile: RuntimeDefault`**: **seccomp** (secure computing mode) is a Linux kernel feature that limits which **system calls** (requests a program makes to the kernel) a process may use. `RuntimeDefault` applies the container runtime's standard safe list, blocking rarely needed, dangerous calls.

**Container-level `securityContext`**:
* **`allowPrivilegeEscalation: false`**: The process can never gain more privileges than it started with (blocks `sudo`-style tricks, setuid binaries).
* **`capabilities.drop: ["ALL"]`**: Linux splits root's power into ~40 **capabilities** (e.g., `NET_ADMIN` to change networking, `SYS_TIME` to change the clock). We drop **every one**. A web server needs none.
* **`readOnlyRootFilesystem: true`**: The container's filesystem becomes read-only. An attacker can't download tools or modify binaries. (Not required by `restricted`, but strongly recommended.)

**Why the two `emptyDir` volumes?** NGINX still needs to write a few temporary files (its PID file and cache). We give it two small writable folders, `/tmp` and `/var/cache/nginx`, while the rest of the disk stays read-only. This "read-only root + writable scratch folders" pattern is standard.

---

### Step 22.7: Apply and Verify

```bash
kubectl apply -f secure-deployment.yaml
kubectl get pods -n secure-apps
```

```text
NAME                          READY   STATUS    RESTARTS   AGE
secure-web-xxxxxxxxxx-abcde   1/1     Running   0          15s
secure-web-xxxxxxxxxx-fghij   1/1     Running   0          15s
```

No warnings, no rejection. Now prove the hardening works:

**1. Who am I?**
```bash
kubectl exec -n secure-apps deploy/secure-web -- id
```
```text
uid=101(nginx) gid=101(nginx) groups=101(nginx)
```
Not root.

**2. Can I modify the system?**
```bash
kubectl exec -n secure-apps deploy/secure-web -- touch /etc/hacked
```
```text
touch: /etc/hacked: Read-only file system
```

**3. Can I still write where the app needs to?**
```bash
kubectl exec -n secure-apps deploy/secure-web -- touch /tmp/ok
```
Succeeds silently.

**4. Does the website still work?**
```bash
kubectl port-forward -n secure-apps deploy/secure-web 8086:8080
```
Open `http://localhost:8086`: the NGINX welcome page. Fully functional, fully locked down. (`Ctrl+C` to stop.)

> You may see a line in `kubectl logs` saying the startup script "can not modify /etc/nginx/conf.d/default.conf (read-only file system?)". That's expected and harmless: an optional IPv6 tweak is skipped.

---

### Step 22.8: Checking Existing Namespaces Before Enforcing

Before enforcing `restricted` on a namespace that already has workloads, do a dry run. It reports violations without changing anything:

```bash
kubectl label --dry-run=server --overwrite namespace default pod-security.kubernetes.io/enforce=restricted
```

Any Pod that would be blocked is listed as a warning. Fix those first, then apply the label for real.

---

### Step 22.9: Clean Up

```bash
kubectl delete namespace secure-apps
```

---

### The Senior Engineer Checklist (Memorise This)

For every container you ship to production:

- [ ] Image runs as a non-root `USER`
- [ ] `runAsNonRoot: true`
- [ ] `allowPrivilegeEscalation: false`
- [ ] `capabilities.drop: ["ALL"]`
- [ ] `seccompProfile.type: RuntimeDefault`
- [ ] `readOnlyRootFilesystem: true` + `emptyDir` for scratch folders
- [ ] Resource requests and limits (Step 9)
- [ ] Namespace labelled `pod-security.kubernetes.io/enforce: restricted`

---

### Your Turn
1. Confirm that `busybox` runs as root by default.
2. Create the `secure-apps` namespace and watch `kubectl run` get rejected with the 4-item checklist.
3. Apply `secure-deployment.yaml` and get both Pods `Running`.
4. Verify: `id` shows uid 101, `/etc` is read-only, `/tmp` is writable, the site works.
5. Run the dry-run label command against `default` and read the warnings.

Once your locked-down Pod serves the page, we will move to **Step 23: Safe Secrets in Git — Sealed Secrets**.
