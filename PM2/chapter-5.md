Node.js runs your JavaScript on **one thread**: one line of work at a time, on one CPU core. If your server has 8 cores, a single `node app.js` leaves 7 of them idle.

And every `pm2 restart` creates a short gap where no process is listening. Users who send a request at that moment get an error.

Cluster mode fixes both problems.

This is **Step 5: Cluster Mode and Zero-Downtime Reloads**.

---

### How Cluster Mode Works

In **cluster mode**, PM2 starts several copies of your app, called **instances** or **workers**. They all share **one port**. Node's built-in `cluster` module sends incoming connections to the workers in turn (**round-robin**), so the load spreads across CPU cores.

You don't change any app code. Each worker is just your normal `app.js`.

> Cluster mode only works for Node.js apps. For other programs (Python, Bash, and so on), PM2 uses fork mode.

---

### Step 5.1: Turn On Cluster Mode

Edit `ecosystem.config.js` and add two lines to the `web` app:

```javascript
      script: './app.js',
      instances: 'max',       // one worker per CPU core ('max' or a number like 2)
      exec_mode: 'cluster',   // instead of the default 'fork'
```

Apply it:

```bash
pm2 delete web
pm2 start ecosystem.config.js
pm2 list
```

You now see several rows named `web`, each with mode `cluster`.

---

### Step 5.2: See the Load Spreading

Refresh http://localhost:3000 several times, or run this a few times:

```bash
curl http://localhost:3000
```

The **Process ID** changes between requests: different workers are answering.

Crash one with `/crash`. The other workers keep serving while PM2 replaces the dead one. With several workers, a crash no longer means downtime.

---

### Step 5.3: Scale Up or Down Without Editing the File

```bash
pm2 scale web 2    # exactly 2 workers
pm2 scale web +1   # add one more
```

---

### Step 5.4: Zero-Downtime Deploys with `reload`

| Command | What happens |
| :--- | :--- |
| `pm2 restart web` | Kills **all** workers, then starts them again. There is a short gap. |
| `pm2 reload web` | Replaces workers **one at a time**: starts a new worker, waits until it is ready, then stops an old one. There is always a worker listening. |

Change the message in `app.js` (for example, to `Hello from PM2 v2!`), then:

```bash
pm2 reload web
```

Refresh the page. You get the new message, and no request failed during the switch. This is the PM2 version of the Kubernetes **rolling update** from Step 5 of the Kubernetes tutorial.

---

### Step 5.5: Graceful Shutdown

During a reload, PM2 stops old workers by sending them a **signal** called `SIGINT` (a message from the operating system saying "please stop"). If the worker is still running after `kill_timeout` milliseconds (default 1600), PM2 force-kills it, and any half-finished request is lost.

A **graceful shutdown** means: stop accepting new connections, finish the current ones, then exit. Change the last part of `app.js`:

```javascript
const server = app.listen(port, () => {
  console.log(`Listening on http://localhost:${port} (pid ${process.pid})`);
});

process.on('SIGINT', () => {
  console.log('SIGINT received: finishing open requests...');
  server.close(() => {          // stop accepting, wait for open requests
    console.log('All requests finished, exiting.');
    process.exit(0);
  });
});
```

If your app needs more time (for example, to close database connections), raise the limit in the ecosystem file:

```javascript
      kill_timeout: 5000,   // give each worker up to 5 seconds to exit
```

Apply it with `pm2 reload ecosystem.config.js`.

---

### Your Turn
1. Switch to cluster mode and watch the Process ID change between requests.
2. Edit the message in `app.js` and ship it with `pm2 reload web`.
3. Add the `SIGINT` handler, reload, and find the `SIGINT received` line in `pm2 logs`. Then we move to **Step 6: Logs in Production**.
