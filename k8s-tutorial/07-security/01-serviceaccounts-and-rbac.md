# Chapter 7.1 — ServiceAccounts and RBAC

> **Section:** 7 — Security · **Lesson time:** ~45 min · **Video length:** ~18 min
> **Prerequisites:** Chapter 4.4 (Namespaces and resource quotas)
> **Tested:** ✅ Docker Desktop Kubernetes v1.36.1 on Windows 11, 2026-12-07

## What you'll build / learn

- Tell the difference between **users** (people) and **ServiceAccounts** (apps inside the cluster).
- Write a **Role** and a **RoleBinding**, and know when to use a **ClusterRole** / **ClusterRoleBinding** instead.
- Check permissions with `kubectl auth can-i --as=...`.
- Run a pod with its own ServiceAccount that can **list pods — and nothing else**.

## Key terms

| Term | Meaning |
|---|---|
| Authentication | Proving **who** you are (certificate, token). |
| Authorization | Deciding **what** you are allowed to do. RBAC is Kubernetes' authorization system. |
| User | A human identity. Kubernetes has **no User object** — users come from certificates or an external login system. |
| ServiceAccount | A Kubernetes object that gives an identity to **processes in pods**. Namespaced. |
| Token | A secret string a pod sends to the API server to prove it is a ServiceAccount. Mounted into the pod automatically. |
| RBAC | Role-Based Access Control: permissions are grouped into roles, and roles are given to identities. |
| Rule | One permission line: which **API groups**, which **resources**, which **verbs**. |
| Verb | The action: `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`. |
| API group | The family a resource belongs to. Core objects (pods, services, secrets) have group `""`; Deployments are in `apps`. |
| Role | A set of rules valid inside **one namespace**. |
| ClusterRole | A set of rules valid **cluster-wide** (or reusable in many namespaces). |
| RoleBinding | Gives a Role (or ClusterRole) to subjects **inside one namespace**. |
| ClusterRoleBinding | Gives a ClusterRole to subjects in **all namespaces**. |
| Subject | Who gets the permission: a User, a Group, or a ServiceAccount. |
| Least privilege | Give only the permissions that are really needed, nothing more. |

## Concepts

### Users vs ServiceAccounts

| | User | ServiceAccount |
|---|---|---|
| Who | a person (you, a teammate, Jenkins from outside) | a program running in a pod |
| Stored in Kubernetes? | no — comes from a certificate or a login provider | yes — `kubectl get serviceaccounts` |
| Scope | cluster | one namespace |
| Full name in RBAC | e.g. `jane` | `system:serviceaccount:<namespace>:<name>` |

Every namespace has a ServiceAccount called `default`. A pod that doesn't name one uses it. On Docker Desktop **you** are an admin (your kubeconfig certificate is in the `system:masters`-like admin group), which is why every command has worked so far.

### How RBAC fits together

RBAC is "**who** can do **what** on **which** things", split into two objects:

```
     Role "pod-reader"                 RoleBinding "pod-reader-binding"
  +---------------------------+      +-----------------------------------+
  | apiGroups: [""]           | <----| roleRef: Role pod-reader          |
  | resources: ["pods"]       |      | subjects:                         |
  | verbs: [get, list, watch] |      |   ServiceAccount pod-reader-sa  --+--> the pod using it
  +---------------------------+      +-----------------------------------+
         WHAT is allowed                       WHO gets it (and where)
```

- RBAC only **allows**. There are no "deny" rules. Anything not allowed is forbidden.
- **Role + RoleBinding** → permissions in one namespace.
- **ClusterRole + ClusterRoleBinding** → permissions in every namespace, and on cluster-scoped things like nodes or namespaces.
- **ClusterRole + RoleBinding** → reuse one common ClusterRole, but only inside the RoleBinding's namespace. Kubernetes ships ready ClusterRoles such as `view`, `edit` and `admin` for this.

## Hands-on

Create a chapter folder, for example `C:\k8s\07-security`. We'll work in a namespace called `rbac-demo` to keep things tidy.

```powershell
kubectl create namespace rbac-demo
```

### Step 1 — Look at ServiceAccounts

```powershell
kubectl get serviceaccounts -n rbac-demo
kubectl auth can-i list pods -n rbac-demo --as=system:serviceaccount:rbac-demo:default
```

@@SA1@@

`--as` lets an admin **impersonate** (pretend to be) another identity, so you can test permissions without logging in as it. The `default` ServiceAccount can do nothing useful — good.

### Step 2 — Create a ServiceAccount, a Role and a RoleBinding

Create `rbac.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: pod-reader-sa
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
rules:
  - apiGroups: [""]                   # "" = core group (pods live here)
    resources: ["pods"]
    verbs: ["get", "list", "watch"]   # read-only
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-reader-binding
subjects:
  - kind: ServiceAccount
    name: pod-reader-sa
    # namespace: defaults to the RoleBinding's namespace
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
```

`---` separates several objects in one file.

```powershell
kubectl apply -f rbac.yaml -n rbac-demo
kubectl describe role pod-reader -n rbac-demo
kubectl describe rolebinding pod-reader-binding -n rbac-demo
```

@@SA2@@

### Step 3 — Check permissions with `kubectl auth can-i`

```powershell
$sa = "system:serviceaccount:rbac-demo:pod-reader-sa"
kubectl auth can-i list pods -n rbac-demo --as=$sa
kubectl auth can-i delete pods -n rbac-demo --as=$sa
kubectl auth can-i list secrets -n rbac-demo --as=$sa
kubectl auth can-i list pods -n default --as=$sa
kubectl auth can-i --list -n rbac-demo --as=$sa
```

@@SA3@@

What to notice: `list pods` is allowed **only in `rbac-demo`** — a Role never reaches outside its namespace. Deleting pods and reading secrets are denied because nobody allowed them. `--list` shows everything the identity may do (the extra lines are basic discovery permissions every authenticated identity has).

### Step 4 — A pod that uses the ServiceAccount

We use the official `kubectl` image, so the pod can talk to the API server. Inside a pod, kubectl automatically uses the ServiceAccount token that Kubernetes mounts at `/var/run/secrets/kubernetes.io/serviceaccount/`. Create `kubectl-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: pod-lister
spec:
  serviceAccountName: pod-reader-sa     # run as this identity
  restartPolicy: Never
  containers:
    - name: kubectl
      image: registry.k8s.io/kubectl:v1.36.1
      args: ["get", "pods"]             # the image's entrypoint is kubectl
```

```powershell
kubectl apply -f kubectl-pod.yaml -n rbac-demo
kubectl get pod pod-lister -n rbac-demo
kubectl logs pod-lister -n rbac-demo
```

@@SA4@@

The pod listed pods in its own namespace (including itself).

### Step 5 — Prove it can't do anything else

Create `kubectl-pod-secrets.yaml` — the same pod, but it tries to list secrets:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: secret-lister
spec:
  serviceAccountName: pod-reader-sa
  restartPolicy: Never
  containers:
    - name: kubectl
      image: registry.k8s.io/kubectl:v1.36.1
      args: ["get", "secrets"]
```

```powershell
kubectl apply -f kubectl-pod-secrets.yaml -n rbac-demo
kubectl get pod secret-lister -n rbac-demo
kubectl logs secret-lister -n rbac-demo
```

@@SA5@@

`Forbidden`, with the exact identity, verb, resource and namespace. That message is your best friend when debugging RBAC.

### Step 6 — A ClusterRole and ClusterRoleBinding

Namespaces are cluster-scoped, so a Role can never allow listing them. That needs a ClusterRole. Create `clusterrole.yaml`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: namespace-reader            # no namespace: cluster-scoped
rules:
  - apiGroups: [""]
    resources: ["namespaces"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: namespace-reader-binding
subjects:
  - kind: ServiceAccount
    name: pod-reader-sa
    namespace: rbac-demo            # required here
roleRef:
  kind: ClusterRole
  name: namespace-reader
  apiGroup: rbac.authorization.k8s.io
```

```powershell
kubectl auth can-i list namespaces --as=$sa
kubectl apply -f clusterrole.yaml
kubectl auth can-i list namespaces --as=$sa
```

@@SA6@@

You can also see the built-in ClusterRoles:

```powershell
kubectl get clusterroles view edit admin cluster-admin
```

@@SA7@@

## How it works

1. When a pod starts, Kubernetes mounts a short-lived, auto-rotated **token** for its ServiceAccount into the pod (a "projected" volume), together with the cluster's CA certificate.
2. The app (here kubectl) sends that token with every API request. The API server **authenticates** it as `system:serviceaccount:rbac-demo:pod-reader-sa`.
3. The **RBAC authorizer** collects all RoleBindings in the request's namespace and all ClusterRoleBindings that name this subject, and checks if any rule matches the verb + resource + namespace. One match = allowed. No match = `403 Forbidden`.
4. `kubectl auth can-i --as` asks the same authorizer, without doing the action.

## Common errors and fixes

| Symptom | Cause | Fix |
|---|---|---|
| `Forbidden: User "system:serviceaccount:..." cannot list resource "X"` | No rule allows that verb/resource in that namespace. | Add the rule to the Role, or bind the right Role. |
| Works in one namespace, `Forbidden` in another | A Role/RoleBinding only applies in its own namespace. | Add a RoleBinding in the other namespace, or use a ClusterRoleBinding. |
| Rule for `deployments` doesn't work | Wrong API group: Deployments are in `apps`, not `""`. | `apiGroups: ["apps"]`. Find groups with `kubectl api-resources`. |
| ClusterRoleBinding applied but SA still denied | `subjects[].namespace` missing or wrong for a ServiceAccount. | Set the ServiceAccount's namespace. |
| `cannot change roleRef` on apply | A binding's `roleRef` is fixed after creation. | Delete the binding and create it again. |
| Pod fails: `serviceaccount "x" not found` | The ServiceAccount doesn't exist in the pod's namespace. | Create it first. |

## Cleanup

```powershell
kubectl delete namespace rbac-demo
kubectl delete -f clusterrole.yaml
kubectl get clusterrole namespace-reader
kubectl get namespace rbac-demo
```

@@CLEAN@@

Deleting the namespace removes the ServiceAccount, Role, RoleBinding and pods. The ClusterRole and ClusterRoleBinding are cluster-scoped, so we delete them separately.

## Recap

- Users are people and are not Kubernetes objects; ServiceAccounts are identities for pods, one per namespace.
- A Role/ClusterRole says **what** (apiGroups + resources + verbs); a RoleBinding/ClusterRoleBinding says **who** and **where**.
- RBAC only allows; everything else is denied.
- `kubectl auth can-i <verb> <resource> --as=system:serviceaccount:<ns>:<name>` tests permissions safely.
- Set `serviceAccountName` in a pod to run it as a specific identity.
- Follow least privilege: give each app its own ServiceAccount with only what it needs.

## Practice

1. Allow `pod-reader-sa` to also read pod logs. (Hint: the resource is `pods/log`.)
2. Write a rule that allows `get`, `list` and `update` on Deployments.
3. Without creating anything, how do you check whether the `default` ServiceAccount in `default` may create ConfigMaps?

<details><summary>Answers</summary>

1. Add `pods/log` to the Role: `resources: ["pods", "pods/log"]`, verbs at least `get`.
2. `apiGroups: ["apps"]`, `resources: ["deployments"]`, `verbs: ["get", "list", "update"]`.
3. `kubectl auth can-i create configmaps -n default --as=system:serviceaccount:default:default` (answer: `no`).

</details>

---

⬅️ Previous: [Chapter 6.4 — StatefulSets](../06-storage/04-statefulsets.md) · ➡️ Next: [Chapter 7.2 — Security context](02-security-context.md)

---

## 🎬 Recording script

**Target length:** ~18 min · **Format:** screen recording (terminal + VS Code), optional face-cam in intro/outro

### Before you record
- [ ] `kubectl get namespace rbac-demo` and `kubectl get clusterrole namespace-reader` both return NotFound (run Cleanup if needed).
- [ ] `kubectl config current-context` shows `docker-desktop`.
- [ ] `rbac.yaml`, `kubectl-pod.yaml`, `kubectl-pod-secrets.yaml`, `clusterrole.yaml` ready in VS Code.
- [ ] Rehearse once so `registry.k8s.io/kubectl:v1.36.1` is already pulled.
- [ ] Terminal font size 18 or more, notifications off.

### Scene 1 — Hook (0:00–1:00)
**On screen:** face-cam.
**Say:** "Every command we've run so far worked, because on Docker Desktop we're the cluster admin. But what about the apps running inside the cluster? Should a small monitoring pod be able to delete your Deployments or read your Secrets? Of course not. In this video we'll give a pod its own identity, called a ServiceAccount, and use RBAC to let it list pods — and absolutely nothing else."

### Scene 2 — Users vs ServiceAccounts (1:00–3:00)
**On screen:** Users vs ServiceAccounts table.
**Say:** "Two words first. Authentication is proving who you are. Authorization is deciding what you may do. Kubernetes knows two kinds of identities. Users are people — and here's a surprise: Kubernetes has no User object. Users come from certificates or an outside login system. ServiceAccounts are identities for programs running in pods. They are real Kubernetes objects, they live in a namespace, and their full name is system colon serviceaccount colon namespace colon name. Every namespace has one called default."

### Scene 3 — The RBAC model (3:00–5:00)
**On screen:** the RBAC diagram.
**Say:** "RBAC — role-based access control — answers: who can do what, on which things. It uses two objects. A Role lists what is allowed: API groups, resources, and verbs, like get, list or delete. A RoleBinding says who gets that Role. A Role works in one namespace. A ClusterRole works across the whole cluster, and with a ClusterRoleBinding it applies everywhere. And remember: RBAC only allows. There is no deny. Anything not allowed is forbidden."

### Scene 4 — Create the identity and rules (5:00–8:00)
**On screen:** terminal, then `rbac.yaml`.
**Do:** `kubectl create namespace rbac-demo`, `kubectl get serviceaccounts -n rbac-demo`, the `can-i` command for `default`.
**Say:** "kubectl auth can-i asks the cluster: may this identity do this? Dash dash as lets me, the admin, pretend to be someone else. The default ServiceAccount can't list pods. Good. Now our file: a ServiceAccount, a Role that allows get, list and watch on pods — the empty string means the core API group, where pods live — and a RoleBinding that gives that Role to our ServiceAccount."
**Do:** `kubectl apply -f rbac.yaml -n rbac-demo`, the two describe commands.

### Scene 5 — Testing with can-i (8:00–10:30)
**On screen:** terminal.
**Do:** set `$sa`, then the five `can-i` commands.
**Say:** "List pods in rbac-demo: yes. Delete pods: no. List secrets: no. List pods in default: no — a Role never reaches outside its namespace. And dash dash list shows the full picture. The extra lines are basic discovery rights every logged-in identity has."

### Scene 6 — A pod using it (10:30–13:30)
**On screen:** `kubectl-pod.yaml`, then terminal.
**Say:** "Now the real thing. This pod runs the official kubectl image, and serviceAccountName tells Kubernetes to run it as pod-reader-sa. Kubernetes mounts a token for that ServiceAccount into the pod, and kubectl inside picks it up automatically."
**Do:** apply, `kubectl get pod pod-lister -n rbac-demo` until Completed, `kubectl logs pod-lister -n rbac-demo`
**Say:** "It listed the pods — it even sees itself. Now the same pod, but it tries to list secrets."
**Do:** apply `kubectl-pod-secrets.yaml`, wait, `kubectl logs secret-lister -n rbac-demo`
**Say:** "Forbidden. And look how precise the message is: which identity, which verb, which resource, which namespace. When you debug RBAC, read this line carefully."

### Scene 7 — ClusterRole (13:30–16:00)
**On screen:** `clusterrole.yaml`, then terminal.
**Say:** "Some things don't live in a namespace — like namespaces themselves, or nodes. A Role can't cover them. For that we need a ClusterRole and a ClusterRoleBinding. Notice the binding needs the ServiceAccount's namespace."
**Do:** `can-i list namespaces` (no), apply, `can-i` again (yes), then `kubectl get clusterroles view edit admin cluster-admin`
**Say:** "Kubernetes also ships ready-made ClusterRoles: view, edit, admin and cluster-admin. A nice trick: bind a ClusterRole like view with a RoleBinding, and it only applies inside that one namespace."

### Scene 8 — Cleanup (16:00–16:45)
**Do:** the Cleanup commands.
**Say:** "Deleting the namespace removes the ServiceAccount, Role, binding and pods. The ClusterRole and its binding are cluster-wide, so we remove them separately."

### Final scene — Recap & next chapter (16:45–18:00)
**Say:** "Recap. People are users, pods use ServiceAccounts. Roles say what, bindings say who and where. Role for one namespace, ClusterRole for the whole cluster. RBAC only allows. Test with kubectl auth can-i dash dash as. And give every app its own ServiceAccount with the least it needs. RBAC controls what a pod may ask the API. But what may the container do on the node itself — run as root, write files, gain privileges? That's Chapter 7.2: Security context."

### Editing notes
- Show the RBAC diagram full-screen in Scene 3 and highlight "WHAT" vs "WHO".
- Zoom on each yes/no answer in Scene 5; consider green/red captions.
- Zoom on the `Forbidden` line in Scene 6.
- Cut the image pull wait for the kubectl image.
