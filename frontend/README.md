# Home-Solar React frontend
Extract directly into C:\Home-Solar_1\frontend (not a nested frontend folder). This replaces the Vite starter index, package.json and src entry files. It does not modify Python, Express or the SQLite database.

Run `npm install` and `npm run dev` from frontend. Keep FastAPI on 127.0.0.1:8000 and Express on 127.0.0.1:5000 running. Open http://localhost:5173 (not 127.0.0.1:5173, because Express CORS allows localhost by default). Optional API override: create .env.local with VITE_API_URL=http://127.0.0.1:5000/api and restart Vite.

Forecast uses GET /api/forecast/dates and POST /api/predict. History uses GET /api/readings/BR02. Model uses GET /api/model/info. New readings upload uses POST /api/readings (plain CSV, no embedded commas), and retraining uses POST /api/model/retrain. Upload/retraining modify the production database/model; make a backup first. Historical mode is the default because the dataset is from 2021. Tariff results are only as valid as your Python tariff configuration.

Run npm run build to check the production bundle. This is a local self-dev UI, not an authenticated public deployment.
