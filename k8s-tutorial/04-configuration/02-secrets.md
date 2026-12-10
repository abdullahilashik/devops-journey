# Chapter 4.2 — Secrets

> **Section:** 4 — Configuration · **Lesson time:** ~35 min · **Video length:** ~16 min
> **Prerequisites:** Chapter 4.1 (ConfigMaps)
> **Tested:** ✅ Docker Desktop Kubernetes v1.36.1 on Windows 11, 2026-12-07

## What you'll build / learn

- Create Secrets from the command line and from YAML (`data` vs `stringData`).
- Prove to yourself that base64 is **encoding, not encryption**, by decoding a Secret in one line.
- Use a Secret as an environment variable and as mounted files.
- Know the three Secret types you will meet (Opaque, docker-registry, tls) and the basic rules for keeping Secrets safe.

## Key terms

| Term | Meaning |
|---|---|
| Secret | A Kubernetes object for sensitive data: passwords, API keys, tokens, certificates. Works almost like a ConfigMap. |
| Sensitive data | Data that would cause harm if someone else saw it. |
| base64 | A way to write any bytes (even binary) using only 64 safe text characters. Anyone can reverse it. |
| Encoding | Changing the format of data so it can be stored or sent. No key is needed to reverse it. |
| Encryption | Scrambling data with a key so that only someone with the key can read it. |
| `data` | Secret field whose values you must write in base64. |
| `stringData` | Secret field where you write plain text; Kubernetes converts it to base64 for you. |
| Secret type | A label that says what shape of data the Secret holds (`Opaque`, `kubernetes.io/dockerconfigjson`, `kubernetes.io/tls`, ...). |
| RBAC | Role-Based Access Control: rules that say who may read or change which objects (Chapter 7.1). |
| etcd | The database where the cluster stores every object, including Secrets. |

## Concepts

### Secret vs ConfigMap

A Secret is used exactly like a ConfigMap (env vars or files). The differences are about **care**, not about features:

| | ConfigMap | Secret |
|---|---|---|
| For | normal settings | passwords, keys, tokens, certificates |
| Values stored as | plain text | base64 |
| Shown by `kubectl describe` | yes | no — only the size in bytes |
| Can be protected separately with RBAC and encryption at rest | — | yes |
| Mounted files live in | node disk | memory (tmpfs), never written to the node's disk |

### base64 is NOT encryption

This is the most important sentence in this chapter. When you look at a Secret you see something like `UzNjcjN0IQ==`. It looks scrambled, but it is only **encoded**. There is no key. Anyone who can run `kubectl get secret` can turn it back into the password in one command — you will do it yourself in Step 3.

Why base64 at all? Because Secrets can hold binary data (like certificate files), and base64 lets any bytes travel safely inside YAML and JSON.

So the real protection of a Secret is **who is allowed to read it** (RBAC) and **how it is stored** (encryption at rest) — not the base64.

### Secret types

| Type | Created with | Used for |
|---|---|---|
| `Opaque` (default) | `kubectl create secret generic` | any key–value data you choose |
| `kubernetes.io/dockerconfigjson` | `kubectl create secret docker-registry` | logging in to a private image registry (`imagePullSecrets`) |
| `kubernetes.io/tls` | `kubectl create secret tls` | a TLS certificate and key, e.g. for Ingress HTTPS |

"Opaque" means "Kubernetes doesn't care what is inside".

## Hands-on

Use the same chapter folder as Chapter 4.1 (for example `C:\k8s\04-configuration`).

### Step 1 — Create a Secret from literal values

```powershell
kubectl create secret generic db-secret --from-literal=username=admin --from-literal=password='S3cr3t!'
kubectl get secrets
```

@@S1@@

The single quotes around `S3cr3t!` stop PowerShell from treating special characters in it.

### Step 2 — Look at it: describe hides values, get -o yaml does not

```powershell
kubectl describe secret db-secret
kubectl get secret db-secret -o yaml
```

@@S2@@

`describe` only shows the size of each value. But `-o yaml` shows the values in base64. Watch what that means in the next step.

### Step 3 — Decode it: base64 is encoding, not encryption

Pull out only the password, then decode it with .NET (built into PowerShell):

```powershell
kubectl get secret db-secret -o jsonpath="{.data.password}"
[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String("UzNjcjN0IQ=="))
```

@@S3@@

One line, no key, password visible. This is why **anyone who can read Secrets can read your passwords**. Encoding works the other way too — this is how you would produce a value for the `data:` field:

```powershell
[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("token-from-data"))
```

@@S3B@@

### Step 4 — Create a Secret from YAML: `data` vs `stringData`

Create `secret.yaml`:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: api-secret
type: Opaque
stringData:
  API_KEY: "abc123-from-stringData"   # plain text — Kubernetes encodes it
data:
  API_TOKEN: dG9rZW4tZnJvbS1kYXRh     # must already be base64
```

```powershell
kubectl apply -f secret.yaml
kubectl get secret api-secret -o yaml
```

@@S4@@

What to notice: there is no `stringData` in the stored object. Kubernetes converted `API_KEY` to base64 and merged it into `data`. `stringData` is a **write-only convenience**. If you put the same key in both, `stringData` wins.

Never commit a file like this to Git — see "Good practices" below.

### Step 5 — Use Secrets as an environment variable and as files

Create `secret-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: secret-demo
spec:
  containers:
    - name: app
      image: busybox:1.37
      command: ["sh", "-c", "sleep 3600"]
      env:
        - name: DB_PASSWORD
          valueFrom:
            secretKeyRef:            # like configMapKeyRef, but for Secrets
              name: db-secret
              key: password
      volumeMounts:
        - name: creds
          mountPath: /etc/creds
          readOnly: true
  volumes:
    - name: creds
      secret:
        secretName: api-secret       # note: secretName, not name
```

```powershell
kubectl apply -f secret-pod.yaml
kubectl wait --for=condition=Ready pod/secret-demo --timeout=60s
kubectl exec secret-demo -- printenv DB_PASSWORD
kubectl exec secret-demo -- ls /etc/creds
kubectl exec secret-demo -- cat /etc/creds/API_KEY
kubectl exec secret-demo -- df -h /etc/creds
```

@@S5@@

What to notice:
- Inside the container the values are **already decoded** — the app sees the real password, not base64.
- Each key became a file in `/etc/creds`.
- `df` shows the filesystem is `tmpfs` — the Secret lives in memory on the node, not on its disk.
- `envFrom` with `secretRef` also exists and works like the ConfigMap version.

Files are usually safer than env vars: env vars can leak into logs, crash reports, and `kubectl describe` of child processes, and every process in the container inherits them.

### Step 6 — The other Secret types (short look)

A **docker-registry** Secret stores login data for a private registry. The values here are fake — Kubernetes does not check them when creating the Secret:

```powershell
kubectl create secret docker-registry regcred --docker-server=registry.example.com --docker-username=demo --docker-password=demo-pass --docker-email=demo@example.com
kubectl get secret regcred
```

@@S6@@

A pod uses it with `imagePullSecrets: [{name: regcred}]` under `spec:`, so the kubelet can log in when it pulls the image.

A **tls** Secret holds a certificate and its private key, usually for HTTPS on an Ingress (Chapter 3.4). If you have the two files:

```powershell
kubectl create secret tls my-tls --cert=tls.crt --key=tls.key
```

@@S6B@@

The keys are always named `tls.crt` and `tls.key`.

## Good practices

- **Limit who can read Secrets with RBAC** (Chapter 7.1). Reading a Secret = knowing the password. Give `get`/`list` on secrets only to people and apps that need it.
- **Never commit Secret YAML (or `.env` files with passwords) to Git.** Git history keeps them forever, even after you delete the file.
- **Encryption at rest** — the cluster admin can configure the API server to encrypt Secrets inside etcd, so a stolen database backup is useless.
- **External secret managers** — tools such as HashiCorp Vault, AWS Secrets Manager or the External Secrets Operator keep the real secret outside the cluster and deliver it to pods.
- Prefer mounting Secrets as files over env vars, and mount only the keys a container needs.

## How it works

1. The API server stores the Secret in etcd (base64, and encrypted only if encryption at rest is configured).
2. When a pod that uses the Secret is scheduled, the kubelet on that node fetches it — a node only gets Secrets for pods that run on it.
3. For env vars, the kubelet decodes the value and puts it in the container's environment at start.
4. For volumes, the kubelet writes the decoded values into a **tmpfs** (memory-backed) folder and mounts it. Like ConfigMaps, mounted Secret files update after a change; env vars need a restart.
5. When the pod is deleted, the tmpfs folder is removed.

## Common errors and fixes

| Symptom | Cause | Fix |
|---|---|---|
| `CreateContainerConfigError`, describe says `secret "db-secret" not found` | Secret missing or in another namespace. | Create it in the pod's namespace. |
| `illegal base64 data at input byte ...` on apply | A plain-text value was put under `data:`. | Encode it, or move it to `stringData:`. |
| App gets a password with a strange extra character at the end | You base64-encoded a value with a trailing newline (common with `echo` in Linux). | Encode without a newline, or use `stringData`. |
| Volume mount fails with `name` in the secret volume | Secret volumes use `secretName:`, ConfigMap volumes use `name:`. | Use `secret: {secretName: ...}`. |
| `ErrImagePull` with `unauthorized` for a private image | No or wrong `imagePullSecrets`. | Create a docker-registry Secret and reference it in the pod. |

## Cleanup

```powershell
kubectl delete pod secret-demo
kubectl delete secret db-secret api-secret regcred
kubectl get secrets,pods
```

@@CLEAN@@

## Recap

- Secrets hold sensitive data and are used like ConfigMaps: `secretKeyRef`, `secretRef`, or a `secret` volume.
- base64 is encoding, not encryption: one command decodes it.
- `stringData` lets you write plain text; Kubernetes stores everything in `data` as base64.
- Inside the container values are decoded; mounted Secret files live in memory (tmpfs).
- Types: `Opaque` (generic), `docker-registry` (image pull login), `tls` (certificate + key).
- Real protection = RBAC + no Secrets in Git + encryption at rest, or an external secret manager.

## Practice

1. Create a Secret `smtp` with key `password=mail123` and print the decoded value using only `kubectl` and PowerShell.
2. Write a Secret YAML that stores `TOKEN=hello` without you doing any base64 yourself.
3. A teammate says "our passwords are safe in Kubernetes, they are base64-encoded". What do you answer?

<details><summary>Answers</summary>

1. `kubectl create secret generic smtp --from-literal=password=mail123`, then `[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String((kubectl get secret smtp -o jsonpath="{.data.password}")))` prints `mail123`.
2. `kind: Secret`, `type: Opaque`, and `stringData: {TOKEN: "hello"}`.
3. base64 is encoding, not encryption — anyone with read access can decode it in one line. Safety comes from RBAC limits, encryption at rest, keeping Secrets out of Git, or an external secret manager.

</details>

---

⬅️ Previous: [Chapter 4.1 — ConfigMaps](01-configmaps.md) · ➡️ Next: [Chapter 4.3 — Resource requests and limits](03-resource-requests-and-limits.md)

---

## 🎬 Recording script

**Target length:** ~16 min · **Format:** screen recording (terminal + VS Code), optional face-cam in intro/outro

### Before you record
- [ ] Run the Cleanup commands; `kubectl get secrets` shows no chapter Secrets.
- [ ] `kubectl config current-context` shows `docker-desktop`.
- [ ] `secret.yaml` and `secret-pod.yaml` ready in VS Code.
- [ ] Use only demo passwords on screen — never a real one.
- [ ] Terminal font size 18 or more, notifications off.

### Scene 1 — Hook (0:00–1:00)
**On screen:** face-cam, then the terminal.
**Say:** "In the last chapter we put settings in ConfigMaps. But what about passwords, API keys and tokens? Kubernetes has a separate object for those, called a Secret. And in this video I'm going to show you something that surprises almost every beginner: a Kubernetes Secret, by default, is not encrypted. I'll decode one in a single line. Then we'll see how to use Secrets correctly, and how to really keep them safe."

### Scene 2 — Secret vs ConfigMap (1:00–2:30)
**On screen:** the Secret vs ConfigMap table.
**Say:** "A Secret works almost exactly like a ConfigMap. You can turn it into environment variables or into files. The differences are about care. Values are stored in base64. kubectl describe hides them. Mounted Secret files live in memory, not on disk. And you can protect Secrets separately with access rules. Let's create one."

### Scene 3 — Create and inspect (2:30–5:00)
**On screen:** terminal.
**Do:** `kubectl create secret generic db-secret --from-literal=username=admin --from-literal=password='S3cr3t!'`, then `kubectl get secrets`
**Say:** "generic means type Opaque — Kubernetes doesn't care what's inside. The DATA column says two keys. Let's describe it."
**Do:** `kubectl describe secret db-secret`
**Say:** "Describe is polite: it only shows sizes in bytes. But now watch this."
**Do:** `kubectl get secret db-secret -o yaml`
**Say:** "Here are the values. They look scrambled. They are not."

### Scene 4 — Decode it (5:00–7:00)
**On screen:** terminal, zoomed.
**Do:** `kubectl get secret db-secret -o jsonpath="{.data.password}"`, then the `FromBase64String` line.
**Say:** "Base64 is encoding, not encryption. Encoding just changes the format, and anybody can reverse it — no key needed. Encryption needs a key. So the rule is: anyone who can read a Secret can read your password. Why base64 then? Because Secrets can hold binary files like certificates, and base64 lets any bytes travel safely in YAML. And going the other way is just as easy."
**Do:** the `ToBase64String` line.

### Scene 5 — YAML: data vs stringData (7:00–9:00)
**On screen:** `secret.yaml`.
**Say:** "In YAML you have two fields. Under data, values must already be base64. Under stringData, you write plain text and Kubernetes encodes it for you. Most people use stringData because it's less error-prone."
**Do:** `kubectl apply -f secret.yaml`, `kubectl get secret api-secret -o yaml`
**Say:** "Look — stringData is gone. Kubernetes converted it and stored everything under data. stringData is only a writing convenience. And a file like this must never go into Git, because Git remembers everything forever."

### Scene 6 — Use it in a pod (9:00–12:00)
**On screen:** `secret-pod.yaml`, then terminal.
**Say:** "Using a Secret looks just like a ConfigMap. secretKeyRef for one environment variable, and a volume of type secret — careful, the field is secretName here, not name."
**Do:** apply, wait, then `printenv DB_PASSWORD`, `ls /etc/creds`, `cat /etc/creds/API_KEY`, `df -h /etc/creds`
**Say:** "Inside the container, the values are already decoded — the app sees the real password. Each key is a file. And the filesystem is tmpfs, which means memory: the Secret is never written to the node's disk. Files are usually the safer choice, because environment variables can leak into logs and crash reports."

### Scene 7 — Other types and good practices (12:00–14:30)
**On screen:** terminal, then the Good practices list.
**Do:** the `docker-registry` command and `kubectl get secret regcred`
**Say:** "Two more types you'll meet. docker-registry stores login details for a private image registry; a pod uses it through imagePullSecrets. And tls holds a certificate and a private key, mostly for HTTPS on an Ingress. Now, how do we keep Secrets actually safe? One: limit who can read them with RBAC — that's Chapter 7.1. Two: never commit them to Git. Three: encryption at rest, so the cluster database stores them encrypted. Four: for production, external secret managers like Vault, AWS Secrets Manager, or the External Secrets Operator."

### Scene 8 — Cleanup (14:30–15:15)
**Do:** the Cleanup commands.

### Final scene — Recap & next chapter (15:15–16:00)
**Say:** "Recap. Secrets hold sensitive data and are used like ConfigMaps. Base64 is encoding, not encryption. stringData saves you from encoding by hand. Inside the pod, values are decoded, and mounted Secrets live in memory. Real safety comes from RBAC, keeping Secrets out of Git, and encryption at rest. Next, in Chapter 4.3, we'll control how much CPU and memory a container can use — and we'll watch Kubernetes kill a container that eats too much memory."

### Editing notes
- Big zoom and a caption "base64 ≠ encryption" when the password appears decoded in Scene 4.
- Blur nothing — all values are demo values — but add a small "demo password" label.
- Highlight `secretName` vs `name` in Scene 6.
- Highlight `tmpfs` in the `df` output.
