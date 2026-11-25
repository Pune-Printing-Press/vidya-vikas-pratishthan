# Vidya Vikas Pratishthan

A starter full-stack project with React, Tailwind CSS, FastAPI, and MongoDB.

## Run the complete stack

1. Copy `.env.example` to `.env` in the repository root.
2. Start Docker Desktop, then run:

   ```sh
   docker compose up --build
   ```

3. Open [http://localhost:8080](http://localhost:8080). The page checks the
   FastAPI and MongoDB connection; the API is also available at
   [http://localhost:8080/api/health](http://localhost:8080/api/health).

Compose starts MongoDB with a persistent volume. Set `MONGODB_URI` in the root
`.env` to your MongoDB connection string when using a hosted database. Keep
credentials out of `.env.example`.

## Run services locally without Docker

Create and activate a Python virtual environment, install
`backend/requirements.txt`, and run the API from the repository root:

```sh
python -m pip install -r backend/requirements.txt
uvicorn backend.main:app --reload
```

Set `MONGODB_URI=mongodb://localhost:27017` in the root `.env` when using a
local MongoDB server. In another terminal:

```sh
cd frontend
npm ci
npm run dev
```

Open the Vite URL shown in the terminal. Vite proxies `/api` requests to
FastAPI at `http://localhost:8000`.
