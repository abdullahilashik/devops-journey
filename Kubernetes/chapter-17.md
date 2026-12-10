So far we've had two kinds of workloads:
* **Deployment**: "Run N copies somewhere in the cluster."
* **StatefulSet**: "Run N copies with stable names and disks."

But some software has a different requirement: **"Run exactly one copy on every machine (node)."**

Think about:
* A **log collector** that reads log files from each node's disk (Fluent Bit, Fluentd).
* A **monitoring agent** that measures each node's CPU, memory and disk (Prometheus Node Exporter, Datadog agent).
* A **network or storage plugin** that must exist on every node (Calico, kube-proxy, CSI node drivers).

When you add a new node, it must automatically get the agent. When you remove a node, the agent should go with it.

This is **Step 17: DaemonSets**.

---

### What is a DaemonSet?

A **DaemonSet** ensures that **one Pod runs on each node** (or on each node that matches a filter).

* The word *daemon* is a classic Unix term for a background service (like `sshd` or `crond`).
* There is **no `replicas:` field**. The number of Pods = the number of nodes.

```text
   Node 1          Node 2          Node 3
 [agent pod]     [agent pod]     [agent pod]    <-- DaemonSet: one per node
 [web] [web]     [web]           [web] [db]     <-- Deployments: placed by the scheduler
```

---

### Step 17.1: You Already Run DaemonSets

Kubernetes itself uses DaemonSets. Check the system namespace:

```bash
kubectl get daemonsets -n kube-system
```
*(Shortcut: `kubectl get ds -n kube-system`)*

You will likely see **`kube-proxy`**: the component that implements Service networking (Step 4) on each node. That's why every node can route Service traffic: there is a `kube-proxy` Pod on each one.

```text
NAME         DESIRED   CURRENT   READY   UP-TO-DATE   AVAILABLE   NODE SELECTOR
kube-proxy   1         1         1       1            1           kubernetes.io/os=linux
```

`DESIRED: 1` because Docker Desktop has 1 node.

---

### Step 17.2: Create `daemonset.yaml`

We will build a mock **node log agent**: it mounts the node's `/var/log` folder and reports what it finds.

In `k8s-learning`, create `daemonset.yaml`:

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-log-agent
  labels:
    app: node-log-agent
spec:
  selector:
    matchLabels:
      app: node-log-agent
  template:
    metadata:
      labels:
        app: node-log-agent
    spec:
      tolerations:
      - key: node-role.kubernetes.io/control-plane
        operator: Exists
        effect: NoSchedule
      containers:
      - name: agent
        image: busybox:1.36
        command:
        - sh
        - -c
        - |
          while true; do
            echo "[$NODE_NAME] agent alive, files in /var/log: $(ls /host/var/log | wc -l)"
            sleep 30
          done
        env:
        - name: NODE_NAME
          valueFrom:
            fieldRef:
              fieldPath: spec.nodeName
        resources:
          requests:
            cpu: 10m
            memory: 16Mi
          limits:
            cpu: 50m
            memory: 32Mi
        volumeMounts:
        - name: varlog
          mountPath: /host/var/log
          readOnly: true
      volumes:
      - name: varlog
        hostPath:
          path: /var/log
```

---

### Step 17.3: Dissecting `daemonset.yaml`

* **`kind: DaemonSet`** and **no `replicas`**: Kubernetes decides the count from the number of nodes.
* **`tolerations:`**: Control-plane nodes usually carry a **taint**: a "keep out" mark that stops normal Pods from being scheduled there. A **toleration** says *"this Pod accepts that taint."* Agents like log collectors usually need to run on control-plane nodes too, so we tolerate it. (Docker Desktop's single node has no such taint, but you'll see this matter on the multi-node cluster in Step 20.)
* **`env.valueFrom.fieldRef: spec.nodeName`**: The **Downward API**. It injects information about the Pod itself into the container. Here, the name of the node the Pod landed on becomes `$NODE_NAME`.
* **`command:` with `- |`**: A multi-line shell script written as a YAML block.
* **`hostPath:` volume**: Mounts a folder **from the node's own filesystem** (`/var/log` on the node) into the container at `/host/var/log`.
* **`readOnly: true`**: The agent can read the node's logs but never modify them.

> **Security warning:** `hostPath` gives a container direct access to the node's disk. It is normal for trusted system agents, but **never** use it for ordinary applications. In Step 22, you will see that the strict security policy blocks `hostPath` entirely.

---

### Step 17.4: Apply and Inspect

```bash
kubectl apply -f daemonset.yaml
kubectl get ds
```

```text
NAME             DESIRED   CURRENT   READY   UP-TO-DATE   AVAILABLE   NODE SELECTOR   AGE
node-log-agent   1         1         1       1            1           <none>          10s
```

See which node each Pod runs on:

```bash
kubectl get pods -l app=node-log-agent -o wide
```

Read the agent's output:

```bash
kubectl logs -l app=node-log-agent
```

**Output:**
```text
[docker-desktop] agent alive, files in /var/log: 12
```

The Pod knows which node it's on, and it can see that node's log folder.

---

### Step 17.5: Self-Healing Works Here Too

Delete the agent Pod:

```bash
kubectl delete pod -l app=node-log-agent
kubectl get pods -l app=node-log-agent
```

A new agent Pod appears immediately on the same node. The DaemonSet controller continuously checks *"does every node have exactly one agent?"*, just like a Deployment checks its replica count.

---

### Step 17.6: Running Only on Some Nodes (`nodeSelector`)

Sometimes an agent should run only on certain nodes (for example, a GPU driver only on GPU machines). You select nodes by **node labels**.

See your node's labels:

```bash
kubectl get nodes --show-labels
```

Add your own label to the node:

```bash
kubectl label node docker-desktop disktype=ssd
```

To restrict the DaemonSet, you would add this under `template.spec` (same level as `containers:`):

```yaml
      nodeSelector:
        disktype: ssd
```

Nodes without `disktype=ssd` would get no agent Pod. Remove the label again when done:

```bash
kubectl label node docker-desktop disktype-
```

*(A trailing `-` after a label key removes that label.)*

---

### Step 17.7: Updating a DaemonSet

DaemonSets support rolling updates, like Deployments. Change the `sleep 30` to `sleep 10` in `daemonset.yaml`, then:

```bash
kubectl apply -f daemonset.yaml
kubectl rollout status daemonset/node-log-agent
```

By default, DaemonSets update **one node at a time** (`maxUnavailable: 1`), so you never lose the agent on all nodes at once.

---

### Step 17.8: Keep It for Later

Don't delete `daemonset.yaml`. In Step 20, you will build a 3-node cluster and apply this same file to watch the DaemonSet create **3 Pods automatically**, one per node.

For now, remove it:

```bash
kubectl delete -f daemonset.yaml
```

---

### Your Turn
1. Run `kubectl get ds -n kube-system` and find `kube-proxy`.
2. Create and apply `daemonset.yaml`.
3. Check `-o wide` and the logs to confirm the Pod knows its node name.
4. Delete the Pod and watch it come back.
5. Practise adding and removing a node label.

Once your agent has reported its node name, we will move to **Step 18: Jobs & CronJobs — Running Batch Tasks and Scheduled Work**.
