# Deployment — Streamlit Community Cloud

**Suitable?** Yes. The app is pure Python, uses relative paths, has no secrets or external APIs, needs ~5 packages (see `requirements.txt`) and the sample CSV is only ~1 MB.

**Status: NOT deployed.** Deployment needs your GitHub account and Streamlit Cloud login, which I cannot use. No public URL exists yet; do not quote one until you have created it.

## Steps (you do these)
1. Create an empty GitHub repo (e.g. `sahulat-data-intelligence`).
2. From the project folder:
   ```bash
   git init && git add . && git commit -m "Sahulat Data Intelligence"
   git branch -M main
   git remote add origin https://github.com/<your-username>/sahulat-data-intelligence.git
   git push -u origin main
   ```
3. Go to https://share.streamlit.io → sign in with GitHub → **Create app**.
4. Repository: your repo · Branch: `main` · Main file path: `app.py` → **Deploy**.
5. Open the URL Streamlit gives you and run the flow: Load sample → Clean → Export.

Notes: `data/original/*.csv` must be committed (the bundled sample button reads them). No secrets are needed. If the build fails, check the Python version in *Advanced settings* (3.11+ recommended).
