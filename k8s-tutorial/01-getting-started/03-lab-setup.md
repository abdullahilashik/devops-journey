# Chapter 1.3 — Lab setup: Kubernetes on Docker Desktop

> **Section:** 1 — Getting Started · **Lesson time:** ~45 min · **Video length:** ~18 min
> **Prerequisites:** Chapters 1.1 and 1.2. Docker Desktop installed and running.
> **Tested:** ⚠️ Partly tested: Step 1 (turning Kubernetes on in the Docker Desktop window) is written from the official Docker docs and could not be clicked through in the test; every command from Step 2 on was run on Docker Desktop 4.98 / Kubernetes v1.36.1, Windows 11, 2026-12-07.

## What you'll build / learn

- A working single-node Kubernetes cluster inside Docker Desktop, and how to check it.
- How kubectl knows which cluster to talk to (the **context**).
- The three facts about this lab that you will use in every later chapter:
  1. **LoadBalancer** Services open at `http://localhost:<port>`.
  2. **NodePort** Services do **not** open from Windows — use `kubectl port-forward`.
  3. **Images you build locally** must be loaded into the cluster with one command.

## Key terms

| Term | Meaning |
|---|---|
| Docker Desktop | The Windows app that runs Docker (inside a small WSL2 Linux virtual machine). It can also run a Kubernetes cluster. |
| WSL2 | Windows Subsystem for Linux 2: a light Linux virtual machine built into Windows. Docker Desktop runs inside it. |
| kubeadm | The official tool for building a cluster. Docker Desktop's older way of creating its cluster (always one node). |
| kind | "Kubernetes IN Docker": runs each Kubernetes node as a Docker container. Docker Desktop's newer way (you can pick the version and number of nodes). |
| kubeconfig | The file `C:\Users\<you>\.kube\config` that tells kubectl which clusters exist and how to log in to them. |
| Context | One entry in the kubeconfig: "this cluster + this user (+ optional default namespace)". kubectl always uses the **current context**. Ours is `docker-desktop`. |
| Service | A stable address in front of a group of Pods (Section 3 covers it in depth). |
| NodePort | A Service type that opens the same port (30000–32767) on every node. |
| LoadBalancer | A Service type that asks for an external load balancer with its own address. In the cloud it creates a real cloud load balancer; in Docker Desktop it opens on `localhost`. |
| port-forward | `kubectl port-forward`: kubectl opens a port on your PC and tunnels it, through the API server, to a Pod or Service inside the cluster. Works for any Service type. |
| Image pull policy | `imagePullPolicy` in a Pod: `Always` (always download), `IfNotPresent` (download only if missing), `Never` (never download; the image must already be on the node). |
| ctr | The command-line tool of containerd. We use it once, to import an image into the node. |

## Concepts

### What Docker Desktop builds for you

```
 Windows 11
 └── Docker Desktop (WSL2 Linux VM)
     ├── Docker engine  ── your normal containers, your images (docker build)
     ├── desktop-control-plane   ← container = the Kubernetes NODE (kind)
     │      ├── control plane: apiserver, etcd, scheduler, controller-manager
     │      ├── kubelet + containerd  ← has its OWN image store
     │      └── your Pods
     ├── kind-cloud-provider     ← makes LoadBalancer Services work
     └── kind-registry-mirror    ← image cache used by the node
 kubectl.exe (Windows) ──HTTPS──► 127.0.0.1:<port> ──► apiserver
```

Keep this picture in mind. It explains all three lab facts:

1. **LoadBalancer works at localhost** because `kind-cloud-provider` watches for LoadBalancer Services and publishes their port to Windows.
2. **NodePort does not** because the node is a container, and Docker Desktop only published the API server port of that container to Windows. Port 31106 "on the node" is a port inside a container nobody mapped.
3. **Local images are a separate world** because `docker build` stores the image in the Docker engine, while the kubelet asks the node's **own** containerd for images.

### kubeadm or kind?

When you create the cluster, Docker Desktop asks you to pick a provisioner (the tool that builds the cluster):

| | kubeadm | kind |
|---|---|---|
| Nodes | 1 | 1 or more |
| Choose Kubernetes version | No (Docker Desktop picks) | Yes |
| Start time (per Docker docs) | ~1 min | ~30 s |
| Image store needed | Docker or containerd | **containerd image store** (the default in current Docker Desktop) |
| Node name you will see | `docker-desktop` | `desktop-control-plane` |

**This course uses kind with 1 node.** It is the newer method, it lets you choose the version, and it is what all outputs in this course come from. If you pick kubeadm, almost everything still works, but the node name and the image-loading command (Step 6) are different.

## Hands-on

### Step 1 — Turn on Kubernetes in Docker Desktop

> ⚠️ Not tested by clicking: the steps below follow the official Docker Desktop documentation (docs.docker.com/desktop/use-desktop/kubernetes/). Button names can change between Docker Desktop versions.

1. Open **Docker Desktop** and wait until it says the engine is running.
2. In the left menu of the Dashboard, select **Kubernetes**.
3. Select **Create cluster**.
4. Choose **kind** as the cluster type. Keep **1 node**. If a version list is shown, pick the newest (this course used **v1.36.1**).
5. Leave **Show system containers (advanced)** off. (On: Docker commands like `docker ps` would also list Kubernetes' internal containers.)
6. Select **Create** and wait. Docker Desktop downloads the node images and installs `kubectl.exe` for you. When it is ready, the Kubernetes view shows the cluster as running.

Older Docker Desktop versions had this under **Settings → Kubernetes → Enable Kubernetes** instead. If your window looks like that, tick **Enable Kubernetes**, choose **kind** if offered, and select **Apply & restart**.

If the cluster does not start, give Docker Desktop more memory under **Settings → Resources** (4 GB or more for Docker Desktop is a good start).

### Step 2 — Check kubectl

Open **PowerShell** (a new window, so it finds the new `kubectl.exe`):

```powershell
kubectl version
```

```
Client Version: v1.36.1
Kustomize Version: v5.8.1
Server Version: v1.36.1
```

`Client Version` is kubectl on Windows; `Server Version` is the API server inside the cluster. Getting a server version proves kubectl can reach the cluster.

Where is kubectl?

```powershell
(Get-Command kubectl).Source
```

```
C:\Users\<you>\AppData\Local\Programs\DockerDesktop\resources\bin\kubectl.exe
```

(For an "all users" install of Docker Desktop it is `C:\Program Files\Docker\Docker\resources\bin\kubectl.exe`.)

### Step 3 — Check the context

```powershell
kubectl config get-contexts
kubectl config current-context
```

```
CURRENT   NAME             CLUSTER          AUTHINFO         NAMESPACE
*         docker-desktop   docker-desktop   docker-desktop
docker-desktop
```

The `*` marks the current context. Every kubectl command in this course goes to `docker-desktop`. If you also use other clusters (for example at work), switch back with:

```powershell
kubectl config use-context docker-desktop
```

### Step 4 — Check the node

```powershell
kubectl get nodes
```

```
NAME                    STATUS   ROLES           AGE   VERSION
desktop-control-plane   Ready    control-plane   74m   v1.36.1
```

`Ready` means the node can run Pods. Your lab is working.

### Step 5 — Fact 1 and 2: LoadBalancer works at localhost, NodePort does not

Start a small web server (a Deployment, Chapter 2.4) and put a **LoadBalancer** Service in front of it on port 8100:

```powershell
kubectl create deployment web --image=nginx:1.27-alpine
kubectl expose deployment web --type=LoadBalancer --port=8100 --target-port=80
kubectl get svc web
```

```
NAME   TYPE           CLUSTER-IP      EXTERNAL-IP   PORT(S)          AGE
web    LoadBalancer   10.96.200.107   <pending>     8100:32075/TCP   9s
```

`<pending>` means the load balancer is not ready yet. Wait 10–30 seconds and run `kubectl get svc web` again:

```
NAME   TYPE           CLUSTER-IP      EXTERNAL-IP   PORT(S)          AGE
web    LoadBalancer   10.96.200.107   172.21.0.5    8100:32075/TCP   24s
```

The `EXTERNAL-IP` is an address on Docker's internal network (yours will differ). You do not use it; Docker Desktop also publishes the port on **localhost**:

```powershell
curl.exe -s http://localhost:8100
```

```
<!DOCTYPE html>
<html>
<head>
<title>Welcome to nginx!</title>
...
```

Use `curl.exe`, not `curl`: in PowerShell 5.1, `curl` is a different command (`Invoke-WebRequest`). You can also open http://localhost:8100 in your browser.

Notice `8100:32075/TCP`: a LoadBalancer Service also gets a NodePort (32075). Now create a pure **NodePort** Service and try it:

```powershell
kubectl expose deployment web --name=web-np --type=NodePort --port=80
kubectl get svc web-np
```

```
NAME     TYPE       CLUSTER-IP     EXTERNAL-IP   PORT(S)        AGE
web-np   NodePort   10.96.26.126   <none>        80:31106/TCP   1s
```

Use **your** NodePort number (the one after `80:`):

```powershell
curl.exe -m 5 http://localhost:31106
```

```
curl: (7) Failed to connect to localhost:31106 after 2 ms: Could not connect to server
```

It fails, and that is expected. Ask Docker which ports of the node container are published to Windows:

```powershell
docker port desktop-control-plane
```

```
6443/tcp -> 127.0.0.1:60836
```

Only 6443 (the API server) is published. NodePort 31106 exists on the node, but the node is a container whose port 31106 nobody mapped to Windows.

**The way to reach any Service from Windows: `kubectl port-forward`.** Open a **second PowerShell window** and run:

```powershell
kubectl port-forward service/web-np 8105:80
```

```
Forwarding from 127.0.0.1:8105 -> 80
Forwarding from [::1]:8105 -> 80
```

It keeps running (do not close it). In the **first** window:

```powershell
curl.exe -s http://localhost:8105 | Select-String title
```

```
<title>Welcome to nginx!</title>
```

The second window prints `Handling connection for 8105`. Press **Ctrl+C** in the second window to stop the port-forward.

### Step 6 — Fact 3: using an image you built yourself

Create a folder `myapp` with two files in VS Code.

`myapp\index.html`:

```html
<h1>Hello from my local image!</h1>
```

`myapp\Dockerfile`:

```dockerfile
FROM nginx:1.27-alpine
COPY index.html /usr/share/nginx/html/index.html
```

Build it (from the folder that contains `myapp`):

```powershell
docker build -t myapp:1.0 myapp
docker images myapp
```

```
IMAGE       ID             DISK USAGE   CONTENT SIZE   EXTRA
myapp:1.0   9da195b81f6b       73.6MB           21MB
```

Now run it in the cluster with `imagePullPolicy: Never` ("only use an image that is already on the node"):

```powershell
kubectl run myapp --image=myapp:1.0 --image-pull-policy=Never
kubectl get pod myapp
```

<<NEVER_OUTPUT>>

`ErrImageNeverPull` proves the point: Docker has `myapp:1.0`, but the node's containerd does not. Delete the Pod:

```powershell
kubectl delete pod myapp
```

**Load the image into the node** (one line):

```powershell
cmd /c "docker save myapp:1.0 | docker exec -i desktop-control-plane ctr -n k8s.io images import -"
```

<<IMPORT_OUTPUT>>

What this does:

- `docker save myapp:1.0` writes the image as one archive file to the output.
- `|` pipes it into `docker exec -i desktop-control-plane ...`, which runs a command inside the node container.
- `ctr -n k8s.io images import -` makes the node's containerd import the archive from its input (`-`). `k8s.io` is the containerd namespace (a separate image list) that the kubelet uses.
- **Why `cmd /c "..."`?** In Windows PowerShell 5.1, the `|` pipe treats data as text and corrupts binary data such as an image archive. `cmd.exe` passes the bytes through unchanged.

Run the Pod again:

```powershell
kubectl run myapp --image=myapp:1.0 --image-pull-policy=Never
kubectl get pod myapp
kubectl exec myapp -- cat /usr/share/nginx/html/index.html
```

<<AFTER_IMPORT_OUTPUT>>

Your own image runs in the cluster.

**Rules to remember for your own images in this course:**

- Load the image with the command above after **every** `docker build`.
- Use a version tag (`myapp:1.0`, `myapp:1.1`), **not** `latest`. With `latest`, Kubernetes defaults to `imagePullPolicy: Always` and tries to download it.
- Set `imagePullPolicy: Never` (or `IfNotPresent`) for your local images.

> **Note — what we saw on Docker Desktop 4.98:** with the *default* pull policy, the cluster was also able to find a locally built image, through Docker Desktop's `kind-registry-mirror` container. This is not described in Docker's documentation and depends on your Docker Desktop version and image-store setting, so this course does not rely on it. The `docker save | ctr import` method plus `imagePullPolicy: Never` always uses exactly the image you loaded.

### Alternatives (for later)

**minikube** and **kind** (stand-alone, without Docker Desktop) are popular free tools to run Kubernetes locally. They work well, but their commands for images and networking differ; this course sticks to Docker Desktop.

## How it works

- Docker Desktop's **kind** provisioner runs the whole cluster in the container `desktop-control-plane` and writes a `docker-desktop` context into `C:\Users\<you>\.kube\config`. kubectl reads that file and talks to `https://127.0.0.1:<port>`, which Docker maps to port 6443 (the API server) of the node container.
- When you created the LoadBalancer Service, the `kind-cloud-provider` container (playing the cloud-controller-manager role from Chapter 1.2) gave it an external IP and published the port on `localhost`.
- The NodePort was opened by kube-proxy **inside** the node container only. Nothing publishes it to Windows.
- `kubectl port-forward` goes a different way: kubectl → API server → kubelet → Pod. It needs no published port, which is why it always works.
- The kubelet only asks the node's containerd (namespace `k8s.io`) for images. `ctr images import` puts your image there.

## Common errors and fixes

| Symptom | Cause | Fix |
|---|---|---|
| `kubectl : The term 'kubectl' is not recognized` | Kubernetes not created yet, or PowerShell opened before it was | Create the cluster (Step 1), then open a **new** PowerShell window |
| `Unable to connect to the server` | Docker Desktop or the cluster is stopped or still starting | Start Docker Desktop, wait for Kubernetes to be running, retry |
| `Unable to connect to the server: net/http: TLS handshake timeout` | Laptop or Docker Desktop is short on CPU/memory | Close heavy programs, raise memory under Settings → Resources, wait and retry |
| Current context is not `docker-desktop` | Another tool changed the kubeconfig | `kubectl config use-context docker-desktop` |
| `EXTERNAL-IP` stays `<pending>` | The load balancer helper is still starting, or the port is already used on Windows | Wait 30 s; pick another port if something on Windows already uses it |
| `curl: (7) Failed to connect` on a NodePort | NodePorts are not published to Windows in this lab | Use `kubectl port-forward service/<name> <local-port>:<service-port>` |
| `bind: address already in use` / `unable to listen on port` with port-forward | Another program uses that local port | Choose another local port, e.g. `8106:80` |
| Pod status `ErrImageNeverPull` | The image is not in the node's containerd | Run the `cmd /c "docker save ... | docker exec ... ctr ... import -"` command; check the tag matches exactly |
| Pod status `ErrImagePull` / `ImagePullBackOff` for your own image | Pull policy lets Kubernetes try Docker Hub, where your image does not exist | Load the image and set `imagePullPolicy: Never` |
| `ctr` prints an error about the archive, or the import fails | The pipe ran in PowerShell instead of `cmd`, so the binary data was changed | Wrap the whole command in `cmd /c "..."` exactly as shown |
| `ctr: connection error ... containerd.sock` | The node is overloaded or still starting | Wait until `kubectl get nodes` answers quickly, then run the import again |
| `Error response from daemon: No such container: desktop-control-plane` | Your cluster was created with **kubeadm**, not kind | This course assumes kind: recreate the cluster with kind (Step 1) |

## Cleanup

```powershell
kubectl delete pod myapp
kubectl delete service web web-np
kubectl delete deployment web
docker exec desktop-control-plane ctr -n k8s.io images rm docker.io/library/myapp:1.0
docker rmi myapp:1.0
kubectl get all
```

<<CLEANUP_OUTPUT>>

Only the built-in `kubernetes` Service remains; it always exists in the `default` namespace. You can also delete the `myapp` folder.

## Recap

- Docker Desktop → **Kubernetes** → **Create cluster** → **kind** gives you a one-node cluster in the container `desktop-control-plane`.
- `kubectl version`, `kubectl config current-context` (must be `docker-desktop`) and `kubectl get nodes` (`Ready`) prove the lab works.
- **Fact 1:** LoadBalancer Services open at `http://localhost:<port>`.
- **Fact 2:** NodePort Services do not open from Windows (the node is a container); use `kubectl port-forward`.
- **Fact 3:** load your own images with `cmd /c "docker save <img> | docker exec -i desktop-control-plane ctr -n k8s.io images import -"`, use a version tag and `imagePullPolicy: Never`.
- In PowerShell 5.1 use `curl.exe`, not `curl`.

## Practice

1. Create a Deployment `echo` with image `nginx:1.27-alpine`, expose it as a LoadBalancer on port 9090, and open it in your browser.
2. Reach the same Deployment with `kubectl port-forward deployment/echo 9091:80`. Which address do you open?
3. Change `myapp\index.html`, build it as `myapp:1.1`, load it, and run it as a Pod `myapp2`. Check the new text with `kubectl exec`.
4. Clean up everything from 1–3.

<details><summary>Answers</summary>

1. `kubectl create deployment echo --image=nginx:1.27-alpine`, then `kubectl expose deployment echo --type=LoadBalancer --port=9090 --target-port=80`, wait for `EXTERNAL-IP`, open http://localhost:9090.
2. http://localhost:9091 (while the port-forward window is running). port-forward also works with a Deployment or Pod name.
3. `docker build -t myapp:1.1 myapp`, then `cmd /c "docker save myapp:1.1 | docker exec -i desktop-control-plane ctr -n k8s.io images import -"`, then `kubectl run myapp2 --image=myapp:1.1 --image-pull-policy=Never`, then `kubectl exec myapp2 -- cat /usr/share/nginx/html/index.html`.
4. `kubectl delete pod myapp2`, `kubectl delete service echo`, `kubectl delete deployment echo`, `docker exec desktop-control-plane ctr -n k8s.io images rm docker.io/library/myapp:1.1`, `docker rmi myapp:1.1`.

</details>

---

⬅️ Previous: [Chapter 1.2 — Kubernetes architecture](02-architecture.md) · ➡️ Next: [Chapter 1.4 — kubectl essentials](04-kubectl-essentials.md)

---

## 🎬 Recording script

**Target length:** ~18 min · **Format:** screen recording (Docker Desktop window + terminal + VS Code), optional face-cam in intro/outro

### Before you record
- [ ] Decide: record Step 1 on a machine where Kubernetes is **not** created yet, or show it with Docker Desktop's **Stop** then **Create cluster** (re-creating takes a few minutes; cut the wait).
- [ ] Docker Desktop has at least 4 GB memory (Settings → Resources).
- [ ] Clean state: run Cleanup; `kubectl get all` shows only `service/kubernetes`.
- [ ] `docker pull nginx:1.27-alpine` done before recording.
- [ ] `myapp` folder with `index.html` and `Dockerfile` ready in VS Code.
- [ ] Ports 8100 and 8105 free on Windows.
- [ ] Two PowerShell windows side by side, font size ≥ 18; notifications off.

### Scene 1 — Hook (0:00–0:45)
**On screen:** Face-cam or title card.
**Say:** "In this video we build our Kubernetes lab, for free, on your Windows laptop, using Docker Desktop. And I will show you three facts about this lab that confuse almost every beginner: why one kind of Service opens in your browser and another does not, and why the image you just built is 'not found' by Kubernetes. Learn these three now and you will save hours later."

### Scene 2 — Create the cluster (0:45–3:30)
**On screen:** Docker Desktop window.
**Say:** "Open Docker Desktop and make sure the engine is running. In the left menu, select Kubernetes, then Create cluster. Docker Desktop offers two cluster types. Kubeadm is the older one, always a single node, and Docker Desktop picks the version. Kind, which stands for Kubernetes in Docker, is the newer one: each node is a Docker container, and you can choose the version and the number of nodes. We choose kind, with one node. Leave 'show system containers' off, and select Create. Docker Desktop downloads the images and installs kubectl for us. If your Docker Desktop is older, you will find a checkbox called Enable Kubernetes under Settings, Kubernetes instead."
**Do:** Kubernetes → Create cluster → kind → 1 node → Create. Cut the wait.

### Scene 3 — Check kubectl, the context and the node (3:30–5:30)
**On screen:** PowerShell (new window).
**Do:** `kubectl version`
**Say:** "I open a new PowerShell window so it finds kubectl. Client version is kubectl on Windows, server version is the cluster. Seeing a server version means we are connected."
**Do:** `kubectl config get-contexts`, then `kubectl config current-context`
**Say:** "kubectl reads a file called kubeconfig, in your user folder under dot kube. Each entry is a context: a cluster plus a user. The star shows the current one, docker-desktop. Every command in this course goes there. If you ever work with another cluster, kubectl config use-context docker-desktop brings you back."
**Do:** `kubectl get nodes`
**Say:** "One node, desktop-control-plane, Ready. Our lab works."

### Scene 4 — The lab picture (5:30–7:00)
**On screen:** The "What Docker Desktop builds for you" diagram.
**Say:** "Before the three facts, look at this picture. Windows runs Docker Desktop. Inside it, the Kubernetes node is just a container called desktop-control-plane. Next to it, kind-cloud-provider makes LoadBalancer Services work. And notice: the node has its own containerd with its own image store, separate from the Docker engine where docker build puts your images. Keep this in mind; it explains everything that follows."

### Scene 5 — Fact 1: LoadBalancer at localhost (7:00–9:00)
**Do:** `kubectl create deployment web --image=nginx:1.27-alpine`, `kubectl expose deployment web --type=LoadBalancer --port=8100 --target-port=80`, `kubectl get svc web` (repeat until EXTERNAL-IP shows), `curl.exe -s http://localhost:8100`, then open http://localhost:8100 in the browser.
**Say:** "I start nginx and put a LoadBalancer Service in front of it on port 8100. External IP is pending for a few seconds, then it gets an address on Docker's internal network. We do not need that address, because Docker Desktop also publishes the port on localhost. Note I type curl dot exe: in Windows PowerShell, plain curl is a different command. And here is the nginx welcome page, in the terminal and in the browser. Fact one: LoadBalancer works at localhost."

### Scene 6 — Fact 2: NodePort does not, port-forward does (9:00–12:00)
**Do:** `kubectl expose deployment web --name=web-np --type=NodePort --port=80`, `kubectl get svc web-np`, `curl.exe -m 5 http://localhost:<nodeport>`.
**Say:** "Now a NodePort Service. It gets a port between thirty thousand and thirty-two thousand seven hundred sixty-seven on the node. Let me try it on localhost. Could not connect. Why?"
**Do:** `docker port desktop-control-plane`
**Say:** "Docker only published one port of the node container to Windows, 6443, the API server. The NodePort is open inside the node container, but nobody mapped it to Windows. Fact two: in this lab, NodePort does not open from Windows. The tool that always works is port-forward."
**Do:** Second window: `kubectl port-forward service/web-np 8105:80`. First window: `curl.exe -s http://localhost:8105 | Select-String title`. Then Ctrl+C in the second window.
**Say:** "Port-forward opens port 8105 on my PC and tunnels it through the API server to the Service. It keeps running in this second window. And there is our nginx title. Ctrl C stops it."

### Scene 7 — Fact 3: your own image (12:00–16:00)
**On screen:** VS Code with `myapp`, then terminal.
**Say:** "Last fact. Here is a tiny image: nginx with my own index page."
**Do:** `docker build -t myapp:1.0 myapp`, `kubectl run myapp --image=myapp:1.0 --image-pull-policy=Never`, `kubectl get pod myapp`.
**Say:** "Image pull policy Never means: only use an image that is already on the node. ErrImageNeverPull. Docker has my image, but the node's containerd does not; remember the picture. Let me delete this Pod and load the image into the node."
**Do:** `kubectl delete pod myapp`, then the `cmd /c "docker save ... | docker exec -i desktop-control-plane ctr -n k8s.io images import -"` command.
**Say:** "docker save turns the image into one archive. The pipe sends it into the node container, where ctr, the containerd tool, imports it into the k8s.io namespace that the kubelet uses. Why cmd slash c? Because the pipe in Windows PowerShell 5.1 treats data as text and corrupts binary data like an image. cmd passes the bytes through untouched."
**Do:** `kubectl run myapp --image=myapp:1.0 --image-pull-policy=Never`, `kubectl get pod myapp`, `kubectl exec myapp -- cat /usr/share/nginx/html/index.html`.
**Say:** "Running, and that is my own page. Three rules for your own images in this course: load the image after every build, use a version tag and never latest, and set the pull policy to Never."

### Scene 8 — Cleanup (16:00–17:00)
**Do:** The Cleanup commands, ending with `kubectl get all`.
**Say:** "I delete the Pod, both Services, the Deployment, the image inside the node and the image in Docker. Only the built-in kubernetes Service is left. That one always exists."

### Final scene — Recap & next chapter (17:00–18:00)
**Say:** "Recap. Docker Desktop, Kubernetes, Create cluster, kind, and you have a one-node cluster. kubectl version, current-context and get nodes prove it works. Fact one: LoadBalancer opens at localhost. Fact two: NodePort does not, so use port-forward. Fact three: load your own images into the node with the cmd slash c command, use a version tag and pull policy Never. Alternatives like minikube or stand-alone kind also exist, but we stay with Docker Desktop. In the next chapter, kubectl essentials, you will learn the ten kubectl commands you will use every single day. See you there."

### Editing notes
- Cut all waiting time (cluster creation, `<pending>` external IP, image pulls).
- Show the lab diagram again, small in a corner, during each of the three facts.
- Callout on `curl.exe`: "PowerShell 5.1: curl ≠ curl.exe".
- In Scene 6, highlight `6443/tcp` in `docker port` output and the NodePort number in `kubectl get svc`.
- In Scene 7, highlight `ErrImageNeverPull`, and add a caption on `cmd /c`: "PowerShell 5.1 pipes corrupt binary data".
