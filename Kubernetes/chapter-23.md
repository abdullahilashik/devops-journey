In Step 7, I warned you: **Base64 is not encryption**, so never commit `secret.yaml` to Git.

But that creates a real problem. Modern teams want **everything** in Git (in Step 26 we'll deploy automatically from Git with GitOps). If Secrets can't go in Git, how does the cluster get them? Someone running `kubectl apply` by hand from their laptop is exactly what we're trying to eliminate.

The solution: put an **encrypted** version of the Secret in Git, one that only the cluster can decrypt.

This is **Step 23: Sealed Secrets**.

---

### How Sealed Secrets Works

Sealed Secrets uses **public-key (asymmetric) cryptography**:
* A **public key** can only **lock** (encrypt). Safe to share with anyone.
* A **private key** can **unlock** (decrypt). Never leaves the cluster.

```text
  YOUR LAPTOP                                  CLUSTER
  ───────────                                  ───────
  secret (plain) ──> kubeseal ──> SealedSecret ──Git──> [sealed-secrets controller]
                      (uses the                          (holds the PRIVATE key)
                       PUBLIC key)                              │ decrypts
                                                                v
                                                       normal Secret "app-secret"
                                                                │
                                                                v
                                                          your Pods (Step 7)
```

Two components:
1. **The controller**: runs in the cluster, owns the private key, and turns `SealedSecret` objects into normal `Secret` objects.
2. **`kubeseal`**: a CLI on your laptop that encrypts a Secret using the controller's public key.

The `SealedSecret` file is safe to commit, even to a public repository: without the private key, it's unreadable.

---

### Step 23.1: Install the Controller (with Helm)

Use the Helm skills from Step 14:

```bash
helm repo add sealed-secrets https://bitnami-labs.github.io/sealed-secrets
helm repo update
helm install sealed-secrets sealed-secrets/sealed-secrets -n kube-system --set-string fullnameOverride=sealed-secrets-controller
```

* **`-n kube-system`**: The controller is cluster infrastructure, so it lives with the system components.
* **`fullnameOverride=sealed-secrets-controller`**: Names the controller `sealed-secrets-controller`, which is the name `kubeseal` looks for by default. Without it, you'd have to pass `--controller-name` on every `kubeseal` command.

Verify:

```bash
kubectl get pods -n kube-system -l app.kubernetes.io/name=sealed-secrets
```

Wait for `1/1 Running`.

---

### Step 23.2: Install `kubeseal`

* **macOS:** `brew install kubeseal`
* **Windows / Linux:** Download the `kubeseal` archive for your system from the **Releases** page of the `bitnami-labs/sealed-secrets` GitHub repository, extract it, and put `kubeseal` (`kubeseal.exe` on Windows) in a folder on your `PATH`.

Verify:

```bash
kubeseal --version
```

> **Windows users:** Run the commands in this chapter in **Git Bash**. They use the `>` redirect to write YAML files, and older PowerShell versions may save those files in an encoding (UTF-16) that `kubectl` can't read.

---

### Step 23.3: Seal Your First Secret

Delete the old plain Secret from Step 7 (if it still exists):

```bash
kubectl delete secret app-secret --ignore-not-found
```

Now create the Secret **locally only** and pipe it straight into `kubeseal`:

```bash
kubectl create secret generic app-secret \
  --namespace default \
  --from-literal=db-password='SuperSecretPassword123!' \
  --from-literal=api-key='xyz-98765-production-token' \
  --dry-run=client -o yaml \
  | kubeseal --format yaml > sealed-secret.yaml
```

Breaking down the pipeline:
* **`kubectl create secret generic ... --from-literal=key=value`**: Builds a Secret from key/value pairs.
* **`--dry-run=client -o yaml`**: **Don't send it to the cluster.** Just print the YAML. (The plain password never touches the cluster or the disk.)
* **`| kubeseal --format yaml`**: Encrypt it with the controller's public key.
* **`> sealed-secret.yaml`**: Save the encrypted result.

Look at the file:

```bash
cat sealed-secret.yaml
```

```yaml
apiVersion: bitnami.com/v1alpha1
kind: SealedSecret
metadata:
  name: app-secret
  namespace: default
spec:
  encryptedData:
    api-key: AgBy8hT2...(long random-looking text)...
    db-password: AgCx91Lk...(long random-looking text)...
  template:
    metadata:
      name: app-secret
      namespace: default
```

* **`kind: SealedSecret`**: A **CRD** (Custom Resource Definition): a new object type that the Sealed Secrets install added to Kubernetes. Your cluster now understands `SealedSecret` just like it understands `Deployment`.
* **`encryptedData`**: Real encryption. Unlike Base64, there's no way to decode this without the private key.

**This file is safe to commit to Git.**

---

### Step 23.4: Apply It and Watch the Controller Unseal It

```bash
kubectl apply -f sealed-secret.yaml
kubectl get sealedsecrets
kubectl get secret app-secret
```

The controller saw the `SealedSecret`, decrypted it, and created a normal `Secret` named `app-secret`. Your Deployment from Step 7 (which reads `app-secret`) works unchanged.

Prove the values arrived correctly:

```bash
kubectl get secret app-secret -o jsonpath="{.data.db-password}" | base64 --decode
```

```text
SuperSecretPassword123!
```

*(`-o jsonpath` extracts a single field from the object.)*

---

### Step 23.5: The Tamper Experiment (Scope Protection)

By default, a SealedSecret is locked to its **exact name and namespace**. This stops someone copying your production secret into a namespace they control to read it.

Make a copy and change the namespace:

```bash
sed 's/namespace: default/namespace: kube-public/' sealed-secret.yaml > stolen.yaml
kubectl apply -f stolen.yaml
kubectl describe sealedsecret app-secret -n kube-public
```

In **Events** you'll see an unseal error (`no key could decrypt secret`). No Secret is created in `kube-public`. The encryption includes the name and namespace, so moving it breaks it.

Clean up the copy:

```bash
kubectl delete -f stolen.yaml
rm stolen.yaml
```

---

### Step 23.6: Updating a Secret Value

To rotate the password, repeat Step 23.3 with the new value and re-apply. The controller updates `app-secret` automatically.

Note: Pods read environment variables **only at startup**. After rotating, restart the app so it picks up the new value:

```bash
kubectl rollout restart deployment my-web-app
```

---

### Step 23.7: Back Up the Private Key (Critical)

If the cluster is destroyed, its private key is gone, and **every SealedSecret in Git becomes permanently unreadable**. Back up the key:

```bash
kubectl get secret -n kube-system -l sealedsecrets.bitnami.com/sealed-secrets-key -o yaml > sealed-secrets-master-key.yaml
```

> **Store this file in a password manager or secure vault. NEVER commit it to Git.** It can decrypt every secret you've ever sealed.

To restore on a new cluster: apply this file to `kube-system` **before** installing the controller (or restart the controller after applying).

---

### Step 23.8: Sealed Secrets vs. External Secrets Operator

The introduction also mentioned the **External Secrets Operator (ESO)**. Here's how they compare:

| | Sealed Secrets | External Secrets Operator |
| :--- | :--- | :--- |
| **Where the real secret lives** | Encrypted in Git | In a secret manager (AWS Secrets Manager, Azure Key Vault, HashiCorp Vault...) |
| **What goes in Git** | The encrypted value | Only a *pointer* ("fetch `prod/db-password` from AWS") |
| **Extra infrastructure** | None | A cloud secret manager |
| **Best for** | Labs, small teams, on-premises | Companies already using a cloud secret manager |

Both solve the same problem: **no plain-text secrets in Git**.

---

### Step 23.9: Clean Up

Keep the controller installed. Remove the demo objects:

```bash
kubectl delete -f sealed-secret.yaml
```

Deleting the `SealedSecret` also deletes the `Secret` it created.

---

### Your Turn
1. Install the controller with Helm and install `kubeseal`.
2. Create `sealed-secret.yaml` with the `--dry-run | kubeseal` pipeline and read the encrypted file.
3. Apply it and confirm the normal `app-secret` appears with the right value.
4. Do the tamper experiment and find the unseal error.
5. Back up the private key (to a safe place, not Git).

Once your sealed secret unseals correctly, we will move to **Step 24: Troubleshooting Like a Senior Engineer — CrashLoopBackOff, Pending, OOMKilled and More**.
