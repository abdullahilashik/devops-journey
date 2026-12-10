Your start command now looks like this:

```bash
pm2 start app.js --name web --max-memory-restart 200M --max-restarts 10 --min-uptime 5000 --exp-backoff-restart-delay 100
```

Nobody will remember that. A teammate who restarts the app "the simple way" will silently lose every protection. The professional fix is the same one you used with Kubernetes YAML: **describe the app in a file, and commit the file to Git.**

This is **Step 4: The Ecosystem File — Configuration as Code**.

---

### Step 4.1: Generate the File

In `pm2-lab`, run:

```bash
pm2 init simple
```

This creates `ecosystem.config.js`. An **ecosystem file** is a JavaScript file that exports a list of apps and their settings.

---

### Step 4.2: Describe the App

Replace its contents with:

```javascript
module.exports = {
  apps: [
    {
      name: 'web',
      script: './app.js',

      // Self-healing (Step 3)
      max_memory_restart: '200M',
      max_restarts: 10,
      min_uptime: 5000,
      exp_backoff_restart_delay: 100,

      // Default environment variables
      env: {
        NODE_ENV: 'development',
        PORT: 3000,
      },

      // Used only with --env production
      env_production: {
        NODE_ENV: 'production',
        PORT: 8080,
      },
    },
  ],
};
```

Notice that the command-line flags became properties with underscores: `--max-memory-restart` became `max_memory_restart`.

---

### Step 4.3: Dissecting the Environment Blocks

* **`env`**: always applied. These are the defaults.
* **`env_production`**: applied **on top of** `env` when you start with `--env production`. You can add any name you like: `env_staging` is used with `--env staging`.

Our app reads `process.env.PORT`, so the same code listens on port 3000 in development and 8080 in production.

---

### Step 4.4: Start From the File

Remove the old process first, so you don't end up with two apps called `web`:

```bash
pm2 delete web
pm2 start ecosystem.config.js
```

Open http://localhost:3000. Now switch to production settings:

```bash
pm2 delete web
pm2 start ecosystem.config.js --env production
```

Open http://localhost:8080.

---

### Step 4.5: Changing Settings Later

When you edit environment variables in the file, a plain `pm2 restart web` keeps the **old** values. PM2 saves an app's environment when it first starts it. Tell PM2 to re-read them:

```bash
pm2 restart ecosystem.config.js --update-env
```

This trips up almost everyone once. Now it won't trip you.

---

### Your Turn
1. Create `ecosystem.config.js` and start the app from it.
2. Start it again with `--env production` and confirm it answers on port 8080.
3. Change the production `PORT` to `8081`, apply it with `--env production --update-env`, and confirm. Then we move to **Step 5: Cluster Mode and Zero-Downtime Reloads**.
