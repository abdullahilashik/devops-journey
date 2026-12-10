Many teams package apps as Docker images. A container already restarts if you ask Docker to, so why put PM2 inside? Because PM2 still gives you things Docker doesn't: **cluster mode** across the container's CPU cores, **memory-based restarts**, and **zero-downtime reloads** of workers inside one container.

There is one catch, and it explains why PM2 ships a separate command for containers.

This is **Step 8: Running PM2 Inside Docker with `pm2-runtime`**.

---

### The Catch: A Container Needs a Foreground Process

A container lives only as long as its **main process** (the command in `CMD`). `pm2 start` launches the daemon in the **background** and then exits, so the container would stop immediately.

`pm2-runtime` is PM2 made for containers:
* It stays in the **foreground**, so the container keeps running.
* It prints all app logs to the container's output, so `docker logs` works.
* When Docker stops the container, it passes the stop signal on to your app, so graceful shutdown (Step 5.5) still works.

It's included in the normal `pm2` package.

---

### Step 8.1: Write the Dockerfile

In `pm2-lab`, create `Dockerfile`:

```dockerfile
FROM node:22-alpine

WORKDIR /app

# Install PM2 globally inside the image
RUN npm install -g pm2

# Install app dependencies first (better layer caching)
COPY package*.json ./
RUN npm ci --omit=dev

# Copy the app and its ecosystem file
COPY . .

EXPOSE 3000

# pm2-runtime stays in the foreground
CMD ["pm2-runtime", "ecosystem.config.js"]
```

`npm ci --omit=dev` installs exactly the versions in `package-lock.json` and skips development-only packages.

Create `.dockerignore`, so local junk isn't copied into the image:

```text
node_modules
logs
```

---

### Step 8.2: Adjust the Ecosystem File for Containers

Two of our earlier settings don't fit a container:
* `out_file` / `error_file`: logs should go to the container's output (for `docker logs`), not to files inside it. `pm2-runtime` already does this, so **remove** those two lines.
* `instances: 'max'`: inside a container, this counts the **host's** CPU cores, which may be more than the container is allowed to use. Use a fixed number that matches the CPU you give the container, for example `instances: 2`.

---

### Step 8.3: Build and Run

```bash
docker build -t pm2-web .
docker run -d --name pm2-web -p 3000:3000 --cpus 2 pm2-web
```

* `-p 3000:3000`: publish the container's port 3000 on your machine's port 3000.
* `--cpus 2`: let the container use at most 2 CPU cores, matching `instances: 2`.

Open http://localhost:3000, and refresh a few times: the Process ID still alternates between the two workers.

---

### Step 8.4: Operate It

```bash
docker logs -f pm2-web               # app logs, through pm2-runtime
docker exec -it pm2-web pm2 list     # PM2's view inside the container
docker stop pm2-web                  # sends a stop signal; graceful shutdown runs
```

---

### Your Turn
1. Build and run the image, and confirm two workers answer.
2. Run `docker exec -it pm2-web pm2 list` and compare it with `pm2 list` on your machine.
3. Clean up with `docker rm -f pm2-web`. Then we move to **Step 9: The Capstone Project**.
