Look at what you can do now. In Step 1 you ran a single fragile `node` process. Since then you've learned how to:

* Run apps in the background and operate them (`list`, `logs`, `show`, `monit`).
* Make them self-healing with auto-restarts, memory limits and backoff.
* Describe them as code in an ecosystem file, with per-environment settings.
* Use every CPU core with cluster mode, and deploy with zero downtime using `reload` and graceful shutdown.
* Keep logs timestamped and rotated.
* Survive reboots with `startup` and `save`, and run in Docker with `pm2-runtime`.

Now you put it all together, without step-by-step instructions, the way you would at work.

This is **Step 9: The Capstone Project**.

---

### The Brief

Your team is moving the Express app from `lab/express-web` to a single Linux server. Your job is to deliver:

1. **One ecosystem file** in Git that runs the app:
   * in **cluster mode**, with a fixed number of workers,
   * with `max_memory_restart`, `max_restarts`, `min_uptime` and `exp_backoff_restart_delay`,
   * with `env` and `env_production` blocks (different `PORT` values),
   * with timestamped logs.
2. **Graceful shutdown** code, and a `kill_timeout` that gives it enough time.
3. **Log rotation** with `pm2-logrotate`: maximum 10 MB per file, 7 files kept.
4. **Boot survival**: `pm2 startup` + `pm2 save` on a Linux VM, proved by a reboot.
5. **A zero-downtime release**: change the page text and ship it with `pm2 reload` while another terminal sends requests.

---

### Proving Zero Downtime

While you run the reload, keep this loop running in a second terminal on the VM. It requests the page twice a second and prints only the HTTP status code:

```bash
while true; do curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8080; sleep 0.5; done
```

Run `pm2 reload ecosystem.config.js --env production` in the first terminal. If every line stays `200` (the HTTP code for "OK"), your release had zero downtime. Any `000` means a request found no process listening.

---

### Definition of Done

* [ ] `pm2 list` shows the app in `cluster` mode, all workers `online`.
* [ ] `/crash` is answered by a restart, and the other workers keep serving.
* [ ] `pm2 logs` lines start with a timestamp.
* [ ] `pm2 conf pm2-logrotate` shows your limits.
* [ ] After `sudo reboot`, the app is back without you typing anything.
* [ ] The reload test printed only `200`.

---

### Where to Go Next

* **`pm2 deploy`**: PM2's built-in tool to pull code from Git onto remote servers over SSH and run a post-deploy command (such as `pm2 reload`). It is configured in a `deploy` section of the ecosystem file.
* **A reverse proxy**: put **Nginx** in front of PM2 for HTTPS, compression and serving static files. A *reverse proxy* is a server that receives users' requests and forwards them to your app.
* **When to move on**: once you need many servers, automatic scaling across machines, or self-healing at the server level, that's the point where Kubernetes (see the `Kubernetes/` tutorial) replaces PM2. Inside a Kubernetes Pod, Kubernetes does PM2's restart and scaling jobs, so most teams run plain `node` there.

Congratulations. You can now run Node.js in production the way real teams do on a single server.
