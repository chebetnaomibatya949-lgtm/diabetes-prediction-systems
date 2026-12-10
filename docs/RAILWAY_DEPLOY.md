# Hosting the system on Railway

The project is already prepared for Railway (`Procfile`, `railway.json`, `gunicorn`, HTTPS-safe settings).
When it is live you get an `https://....up.railway.app` address that works on any phone or PC, and the
mobile app can be installed from it with the normal "Install app" button.

## A. Put the code on GitHub (private repository)
1. Create a free account at https://github.com if you do not have one.
2. In VS Code open the project folder, go to **Source Control** -> **Initialize Repository**.
3. Type a message (e.g. `first version`) -> **Commit**.
4. Click **Publish Branch** and choose **Publish to GitHub private repository**.
   (`.gitignore` already keeps your `.env`, `venv` and model file out of GitHub.)

## B. Create the project on Railway
1. Go to https://railway.com and log in with GitHub.
2. **New Project** -> **Deploy from GitHub repo** -> choose your repository. The first build starts.
3. In the same project click **+ New** -> **Database** -> **Add PostgreSQL**.

## C. Set the variables (required)
Click your **web service** (not the database) -> **Variables** -> add these:

| Variable | Value |
|---|---|
| `DATABASE_URL` | `${{Postgres.DATABASE_URL}}` (use the exact name of your database service if it is not "Postgres") |
| `SECRET_KEY` | a long random text, e.g. run `python -c "import secrets;print(secrets.token_hex(32))"` |
| `ADMIN_USERNAME` | `admin` |
| `ADMIN_PASSWORD` | a strong password of your own (the system refuses to start with the default one) |

Railway redeploys automatically after you save the variables.

## D. Open the system
1. Service -> **Settings** -> **Networking** -> **Generate Domain**.
2. Open the address, log in with `ADMIN_USERNAME` / `ADMIN_PASSWORD`.
3. On the phone open the same https address -> menu -> **Install app**.

The first start trains the model (about half a minute), so the first deployment takes a little longer.

## If something goes wrong
Open the service -> **Deployments** -> **View logs**.
- `Set ADMIN_PASSWORD ...` or `Set a long random SECRET_KEY ...` -> add that variable (section C).
- `DATABASE_URL is not set` or a `connection refused` error -> add PostgreSQL and the `DATABASE_URL` reference (sections B3 and C).
- Healthcheck fails -> read the log lines just above it; the cause is printed there.

## Important before real use
- **Patient data and privacy.** A hosted system is on the internet. Use only fictional or synthetic data until you have
  the clinic's permission, ethical approval and have checked the requirements of Uganda's Data Protection and Privacy Act, 2019.
- **Real training data.** Do not upload patient records to GitHub. Train on real data on your own computer, and ask for
  help before deploying a model trained from it.
- **Backups and cost.** Check Railway's current plans and set up database backups. Free or trial plans can have limits.
- **Security.** Logins are locked for 10 minutes after 5 wrong passwords, cookies are HTTPS-only, and passwords are hashed.
  Change the administrator password after the first login and create separate accounts for each health worker.
