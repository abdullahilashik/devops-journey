# Chapter 4.1 — ConfigMaps

> **Section:** 4 — Configuration · **Lesson time:** ~40 min · **Video length:** ~18 min
> **Prerequisites:** Chapter 2.1 (Pods), Chapter 2.4 (Deployments), Chapter 2.5 (Scaling, rolling updates and rollbacks)
> **Tested:** ✅ Docker Desktop Kubernetes v1.36.1 on Windows 11, 2026-12-07

## What you'll build / learn

- Create a ConfigMap in three ways: from literal values, from a file, and from a YAML manifest.
- Give that configuration to a container as **environment variables** and as **files**.
- See with your own eyes what happens when you change a ConfigMap: mounted files update by themselves after a short delay, environment variables do not.
- Use `kubectl rollout restart` to make a Deployment pick up new settings.

## Key terms

| Term | Meaning |
|---|---|
| Configuration | Settings that change between environments (dev, test, production) but are not code: a colour, a mode, a URL, a config file. |
| Hardcode | Writing a value directly inside the code or the image, so changing it needs a new build. |
| ConfigMap | A Kubernetes object that stores non-secret configuration as key–value pairs. |
| Key / value | A name (key, e.g. `APP_COLOR`) and the data stored under it (value, e.g. `green`). |
| Environment variable | A named value the operating system gives a process when it starts (read in Linux with `echo $NAME` or `printenv NAME`). |
| `valueFrom` | Pod field that fills **one** environment variable from **one** key of a ConfigMap (or Secret). |
| `envFrom` | Pod field that turns **every** key of a ConfigMap into an environment variable. |
| Volume | A directory that Kubernetes makes available to a container. A ConfigMap can be a volume. |
| Mount / `mountPath` | Attaching a volume to a folder inside the container; `mountPath` is that folder. |
| Rollout restart | `kubectl rollout restart` — replaces all pods of a Deployment with new ones, one by one, without downtime. |

## Concepts

### Why not hardcode configuration?

Imagine your web app shows a green banner in production and a blue one in testing. If the colour is written inside the code, you need **two different images** — one per environment. That breaks a core container idea: **build one image, run it everywhere**.

The fix is to keep the image the same and give it different settings from outside. Docker already taught you one way: `docker run -e APP_COLOR=green`. In Kubernetes, the place to keep those settings is a **ConfigMap**.

```
          one image: myapp:1.0
                 |
     +-----------+------------+
     |                        |
ConfigMap (dev)          ConfigMap (prod)
APP_COLOR=blue           APP_COLOR=green
     |                        |
 pod in dev               pod in prod
```

### Two ways a pod can use a ConfigMap

```
                ConfigMap "web-config"
                +------------------------+
                | APP_COLOR: green       |
                | APP_MODE: production   |
                | index.html: <h1>...    |
                +-----------+------------+
                            |
          +-----------------+------------------+
          |                                    |
  as ENVIRONMENT VARIABLES             as FILES (a volume)
  APP_COLOR=green                      /usr/share/nginx/html/index.html
  (read once, at container start)      (refreshed by the kubelet)
```

- **Environment variables** — good for short single values. They are read **only when the container starts**.
- **Mounted files** — good for whole config files (nginx.conf, app.properties). Each key becomes a file; the value is the file content. The kubelet (the node agent from Chapter 1.2) refreshes these files after the ConfigMap changes.

A ConfigMap is **not secret**. Anyone who can read it sees the values in plain text. Passwords and tokens go into Secrets (next chapter). A ConfigMap is also limited to 1 MiB of data.

## Hands-on

Create a folder for this chapter, for example `C:\k8s\04-configuration`, open it in VS Code, and open a PowerShell terminal in it.

### Step 1 — Create a ConfigMap from literal values

"Literal" means you type the value directly in the command. This is the fastest way for one or two settings.

```powershell
kubectl create configmap app-settings --from-literal=APP_COLOR=blue --from-literal=APP_MODE=dev
kubectl get configmap app-settings -o yaml
```

Expected output:

```
configmap/app-settings created
apiVersion: v1
data:
  APP_COLOR: blue
  APP_MODE: dev
kind: ConfigMap
metadata:
  creationTimestamp: "2026-12-07T07:17:21Z"
  name: app-settings
  namespace: default
  resourceVersion: "7293"
  uid: 0c852703-b7ca-4f8a-9ab0-1b292595c078
```

Notice the `data:` section — that is where your keys and values live. There is no `spec:` like in a pod; a ConfigMap only holds data.

### Step 2 — Create a ConfigMap from a file

Apps often already have a config file. Create `app.properties` in VS Code:

```properties
color=blue
greeting=Hello from a file
```

Then:

```powershell
kubectl create configmap app-file --from-file=app.properties
kubectl describe configmap app-file
```

Expected output (trimmed):

```
configmap/app-file created
Name:         app-file
Namespace:    default
...
Data
====
app.properties:
----
color=blue
greeting=Hello from a file
```

What to notice: with `--from-file`, the **file name becomes the key** (`app.properties`) and the **whole file content becomes the value**.

### Step 3 — Create a ConfigMap from YAML (the recommended way)

The `kubectl create` commands are quick, but nothing is saved for next time. A YAML file can be kept in Git and re-applied, so this is the way to use in real projects. Create `configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: web-config
data:
  APP_COLOR: "green"
  APP_MODE: "production"
  index.html: |
    <h1>Hello from a ConfigMap</h1>
```

The `|` after `index.html:` means "the following indented lines are one multi-line text value". Put numbers and words like `true` in quotes, because ConfigMap values must be strings.

```powershell
kubectl apply -f configmap.yaml
kubectl get configmaps
```

Expected output:

```
configmap/web-config created
NAME               DATA   AGE
app-file           1      1s
app-settings       2      2s
kube-root-ca.crt   1      28s
web-config         3      1s
```

The `DATA` column counts keys. `kube-root-ca.crt` was not made by you: Kubernetes puts it in every namespace automatically (it holds the cluster's certificate). Leave it alone.

### Step 4 — Use a ConfigMap as environment variables (`valueFrom` and `envFrom`)

Create `pod-env.yaml`. This pod prints three variables and exits:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: env-demo
spec:
  restartPolicy: Never
  containers:
    - name: app
      image: busybox:1.37
      command: ["sh", "-c", "echo MODE=$MODE; echo APP_COLOR=$APP_COLOR; echo APP_MODE=$APP_MODE"]
      env:
        - name: MODE                 # the variable name inside the container
          valueFrom:
            configMapKeyRef:
              name: web-config       # which ConfigMap
              key: APP_MODE          # which key in it
      envFrom:
        - configMapRef:
            name: app-settings       # every key becomes a variable
```

```powershell
kubectl apply -f pod-env.yaml
kubectl get pod env-demo
kubectl logs env-demo
```

Wait until `STATUS` shows `Completed`, then read the logs. Expected log output:

```
MODE=production
APP_COLOR=blue
APP_MODE=dev
```

What to notice:
- `MODE` came from **one key** (`APP_MODE`) of `web-config`, and we gave it a **new name**. That is `valueFrom`.
- `APP_COLOR` and `APP_MODE` came from **all keys** of `app-settings`, with the same names. That is `envFrom`.

### Step 5 — Use a ConfigMap as mounted files

Now a real web server. Create `web-deployment.yaml`. nginx serves whatever is in `/usr/share/nginx/html`, so we mount the `index.html` key there:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:1.27-alpine
          env:
            - name: APP_COLOR
              valueFrom:
                configMapKeyRef:
                  name: web-config
                  key: APP_COLOR
          volumeMounts:
            - name: html                      # must match a volume name below
              mountPath: /usr/share/nginx/html
      volumes:
        - name: html
          configMap:
            name: web-config
            items:                            # only these keys become files
              - key: index.html
                path: index.html
```

```powershell
kubectl apply -f web-deployment.yaml
kubectl rollout status deployment/web
kubectl exec deploy/web -- cat /usr/share/nginx/html/index.html
kubectl exec deploy/web -- printenv APP_COLOR
```

Expected output:

```
deployment.apps/web created
Waiting for deployment "web" rollout to finish: 0 of 1 updated replicas are available...
deployment "web" successfully rolled out
<h1>Hello from a ConfigMap</h1>
green
```

`kubectl exec deploy/web` runs a command in one pod of the Deployment, so you don't need to copy the random pod name.

Look at how the file really sits on disk:

```powershell
kubectl exec deploy/web -- ls -la /usr/share/nginx/html
```

```
total 12
drwxrwxrwx    3 root     root          4096 Dec  7 07:18 .
drwxr-xr-x    3 root     root          4096 Apr 16  2025 ..
drwxr-xr-x    2 root     root          4096 Dec  7 07:18 ..2026_12_07_07_18_01.1988021672
lrwxrwxrwx    1 root     root            32 Dec  7 07:18 ..data -> ..2026_12_07_07_18_01.1988021672
lrwxrwxrwx    1 root     root            17 Dec  7 07:18 index.html -> ..data/index.html
```

`index.html` is a **symbolic link** (a shortcut) to `..data/index.html`, and `..data` points to a timestamped folder. When the ConfigMap changes, the kubelet writes a new timestamped folder and switches `..data` to it in one step. That is how files can change safely while the app is running.

Note: a mounted ConfigMap **replaces the whole folder**. The default nginx `50x.html` file that was in that folder is now hidden. Mount into an empty or dedicated folder when you can.

### Step 6 — Change the ConfigMap and watch what happens

In VS Code, edit `configmap.yaml`: change `APP_COLOR` to `"orange"` and the HTML line to `<h1>Hello - version 2</h1>`. Then apply it and check both values:

```powershell
kubectl apply -f configmap.yaml
kubectl exec deploy/web -- cat /usr/share/nginx/html/index.html
kubectl exec deploy/web -- printenv APP_COLOR
```

@@UPDATE@@

### Step 7 — Restart the Deployment to load new environment variables

```powershell
kubectl rollout restart deployment/web
kubectl rollout status deployment/web
kubectl exec deploy/web -- printenv APP_COLOR
```

@@RESTART@@

`rollout restart` does not change your YAML. It adds a timestamp annotation to the pod template, which makes the Deployment do a normal rolling update (Chapter 2.5): new pods start, read the current ConfigMap, then old pods are removed.

## How it works

1. `kubectl apply` stores the ConfigMap in etcd (the cluster database) through the API server.
2. When a pod is scheduled to a node, the kubelet on that node reads the ConfigMaps the pod refers to.
3. For `env`/`envFrom`, the kubelet copies the values into the container's environment **once**, at container start. Later changes are never pushed into a running process.
4. For a `configMap` volume, the kubelet writes the keys as files and re-checks the ConfigMap periodically. On a change it writes a new copy and swaps the `..data` link. The delay depends on the kubelet's sync period and cache, so it is "up to about a minute", not instant.
5. The app must still **re-read** the file to use the new value. nginx serves files fresh on each request, so it shows the change; many apps read config only at startup and still need a restart.

## Common errors and fixes

| Symptom | Cause | Fix |
|---|---|---|
| Pod status `CreateContainerConfigError`, describe says `configmap "web-config" not found` | The pod refers to a ConfigMap that does not exist (or is in another namespace). | Create the ConfigMap first, in the same namespace as the pod. |
| `couldn't find key APP_COLR in ConfigMap` | Typo in `key:`. | Check keys with `kubectl describe configmap <name>`. |
| Changed the ConfigMap but the env var is still old | Env vars are read only at container start. | `kubectl rollout restart deployment/<name>`. |
| Changed the ConfigMap but the mounted file is still old | The kubelet has not synced yet. | Wait up to about a minute. Note: a volume using `subPath` never updates. |
| Other files in the folder disappeared | A ConfigMap volume hides everything that was in `mountPath`. | Mount to a dedicated folder, or mount single files with `subPath` (but then no auto-update). |

## Cleanup

```powershell
kubectl delete deployment web
kubectl delete pod env-demo
kubectl delete configmap app-settings app-file web-config
kubectl get configmaps,pods
```

Expected: only `kube-root-ca.crt` is left in the ConfigMap list, and no pods from this chapter.

## Recap

- Keep configuration out of the image: one image, different ConfigMaps per environment.
- Create ConfigMaps with `--from-literal`, `--from-file`, or (best) a YAML file you keep in Git.
- `valueFrom.configMapKeyRef` gives one key as one variable (you can rename it); `envFrom.configMapRef` imports all keys.
- A `configMap` volume turns each key into a file inside `mountPath`.
- After a change, mounted files update by themselves after a delay; environment variables only change when the container restarts.
- `kubectl rollout restart deployment/<name>` replaces the pods so they read fresh values.
- ConfigMaps are plain text — never put passwords in them.

## Practice

1. Create a ConfigMap `greeting` from the literal `MESSAGE=Hi` and run a busybox pod that prints `$MESSAGE` using `envFrom`.
2. In the `web` Deployment, what would you change to make the `app.properties` file from Step 2 appear at `/etc/app/app.properties`?
3. You changed a ConfigMap used as an environment variable by a Deployment with 3 replicas. Which single command makes all 3 pods use the new value?

<details><summary>Answers</summary>

1. `kubectl create configmap greeting --from-literal=MESSAGE=Hi`, then a pod with `command: ["sh","-c","echo $MESSAGE"]` and `envFrom: [{configMapRef: {name: greeting}}]`. `kubectl logs` prints `Hi`.
2. Add a volume `configMap: {name: app-file}` and a `volumeMount` with `mountPath: /etc/app`. The key `app.properties` becomes the file `/etc/app/app.properties`.
3. `kubectl rollout restart deployment/<name>`.

</details>

---

⬅️ Previous: [Chapter 3.4 — Ingress](../03-networking/04-ingress.md) · ➡️ Next: [Chapter 4.2 — Secrets](02-secrets.md)

---

## 🎬 Recording script

**Target length:** ~18 min · **Format:** screen recording (terminal + VS Code), optional face-cam in intro/outro

### Before you record
- [ ] Run the Cleanup commands so no `web`, `env-demo` or chapter ConfigMaps exist.
- [ ] `kubectl config current-context` shows `docker-desktop`.
- [ ] Chapter folder open in VS Code with `app.properties`, `configmap.yaml` (original values: `green`, `Hello from a ConfigMap`), `pod-env.yaml`, `web-deployment.yaml` ready.
- [ ] Pull the images once beforehand (run the chapter as a rehearsal) so there is no download wait.
- [ ] Terminal font size 18 or more, notifications off.

### Scene 1 — Hook (0:00–1:00)
**On screen:** face-cam or VS Code with `configmap.yaml`.
**Say:** "Here is a question. Your app shows a blue banner in testing and a green one in production. Do you build two different images? You shouldn't. The golden rule of containers is: build one image and run it everywhere. The settings that change between environments must live outside the image. In Kubernetes, that place is called a ConfigMap. In this video we will create ConfigMaps three different ways, feed them into containers as environment variables and as files, and then change them live to see exactly what updates and what doesn't."

### Scene 2 — What a ConfigMap is (1:00–3:00)
**On screen:** the "two ways a pod can use a ConfigMap" diagram from the lesson.
**Say:** "A ConfigMap is a Kubernetes object that stores configuration as key and value pairs. A key is a name, like APP_COLOR. The value is the data, like green. A pod can use a ConfigMap in two ways. First, as environment variables — named values a process gets when it starts, just like docker run dash e. Second, as files: Kubernetes mounts the ConfigMap as a folder, and every key becomes a file. Keep one thing in mind from the start: a ConfigMap is not secret. Anyone who can read it sees plain text. Passwords go into Secrets, which is the next chapter."

### Scene 3 — Three ways to create one (3:00–6:30)
**On screen:** terminal.
**Say:** "The quickest way is from literal values — values typed right in the command."
**Do:** `kubectl create configmap app-settings --from-literal=APP_COLOR=blue --from-literal=APP_MODE=dev` then `kubectl get configmap app-settings -o yaml`
**Say:** "Look at the data section. Those are our two keys. Notice there is no spec — a ConfigMap just holds data. The second way is from a file. Here is a small properties file."
**Do:** show `app.properties` in VS Code, then `kubectl create configmap app-file --from-file=app.properties` and `kubectl describe configmap app-file`
**Say:** "With from-file, the file name becomes the key and the whole file content becomes the value. Both commands are fast, but nothing is saved for next time. So the third way — a YAML file — is the one we use in real projects, because it lives in Git."
**Do:** show `configmap.yaml`, point at the `|` line.
**Say:** "The pipe symbol means the next indented lines are one multi-line value — here a tiny HTML page. And I put the values in quotes, because ConfigMap values are always strings."
**Do:** `kubectl apply -f configmap.yaml` then `kubectl get configmaps`
**Say:** "The DATA column counts keys. And this kube-root-ca.crt? Kubernetes puts it in every namespace by itself. We leave it alone."

### Scene 4 — Environment variables: valueFrom and envFrom (6:30–9:30)
**On screen:** `pod-env.yaml` in VS Code.
**Say:** "Now let's use them. This little busybox pod prints three variables. Under env, I use valueFrom: take one key, APP_MODE, from the web-config ConfigMap, and call it MODE inside the container — yes, you can rename it. Under envFrom, I say: take every key of app-settings and make each one a variable with the same name."
**Do:** `kubectl apply -f pod-env.yaml`, `kubectl get pod env-demo` (until Completed), `kubectl logs env-demo`
**Say:** "MODE is production — one key, renamed. APP_COLOR blue and APP_MODE dev came in all at once from app-settings. valueFrom for picking, envFrom for everything."

### Scene 5 — Mounting a ConfigMap as files (9:30–12:30)
**On screen:** `web-deployment.yaml`.
**Say:** "Now a real web server. nginx serves files from user share nginx html. I declare a volume of type configMap, choose only the index.html key with items, and mount it at that folder. I also pass APP_COLOR as an environment variable, so we can compare both later."
**Do:** `kubectl apply -f web-deployment.yaml`, `kubectl rollout status deployment/web`, `kubectl exec deploy/web -- cat /usr/share/nginx/html/index.html`, `kubectl exec deploy/web -- printenv APP_COLOR`
**Say:** "Our HTML came from the ConfigMap, and APP_COLOR is green. Let's peek at the folder."
**Do:** `kubectl exec deploy/web -- ls -la /usr/share/nginx/html`
**Say:** "index.html is a shortcut — a symbolic link — to a dot-dot-data folder, which points to a timestamped folder. When the ConfigMap changes, the kubelet writes a new timestamped folder and flips that link in one step. Also notice: the mount hides anything that was in this folder before. Mount into a dedicated folder when you can."

### Scene 6 — Change it live (12:30–15:30)
**On screen:** VS Code edits, then terminal.
**Say:** "Here's the part most people get wrong. I change APP_COLOR to orange and the page to version 2, and apply."
**Do:** edit and `kubectl apply -f configmap.yaml`, then repeat the `cat` and `printenv` commands a few times.
**Say:** "Right away, nothing changed. Give it a moment… and there — the file now says version 2. The kubelet synced the volume, with no restart. But the environment variable still says green. Environment variables are copied into the process only once, when the container starts. Kubernetes never pushes new values into a running process."
**Do:** `kubectl rollout restart deployment/web`, `kubectl rollout status deployment/web`, `kubectl exec deploy/web -- printenv APP_COLOR`
**Say:** "rollout restart replaces the pods one by one, without downtime. The new pod reads the ConfigMap fresh — and now we get orange. It does not change your YAML; it just stamps the pod template with the restart time so a rolling update happens."

### Scene 7 — Errors and cleanup (15:30–17:00)
**On screen:** the Common errors table, then terminal.
**Say:** "Three errors you'll meet. CreateContainerConfigError with 'configmap not found' — the ConfigMap is missing or in another namespace. 'couldn't find key' — a typo in the key. And 'I changed it but nothing happened' — environment variables need a restart, and files need a short wait. Now let's clean up."
**Do:** the Cleanup commands.

### Final scene — Recap & next chapter (17:00–18:00)
**Say:** "Let's recap. Keep settings out of your image. Create ConfigMaps from literals, files, or YAML — and prefer YAML. Use valueFrom for one key, envFrom for all keys, and a volume for whole files. Files update by themselves after a short delay; environment variables need a rollout restart. And never put passwords in a ConfigMap. Where do passwords go? Into Secrets — and that's exactly what we cover in the next chapter, Chapter 4.2, Secrets. See you there."

### Editing notes
- Speed up or cut the wait in Scene 6 between `apply` and the file changing; add a caption "≈ NN seconds later" with your real delay.
- Zoom on the `data:` section in Scene 3 and on the `..data ->` symlink line in Scene 5.
- Add a callout "env = read once at start" vs "volume = refreshed" in Scene 6.
- Show the two-ways diagram as a full-screen graphic in Scene 2.
