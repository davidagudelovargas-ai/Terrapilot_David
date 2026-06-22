# How to Open TerraPilot / Como Abrir TerraPilot

## Espanol

Para abrir TerraPilot, necesitas usar **dos terminales separadas**: una para el backend y otra para el frontend.

Estas instrucciones funcionan aunque la carpeta raiz se renombre. Primero abre una terminal en la carpeta raiz del proyecto, por ejemplo la carpeta que contiene `backend/` y `terrapilot-konva-agent/`.

---

## 1. Backend

Abre la **Terminal 1** y ejecuta:

```powershell
cd backend
pip install -r requirements.txt
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8010
```

Deja esta terminal abierta.

Debe aparecer algo parecido a:

```text
Uvicorn running on http://127.0.0.1:8010
Application startup complete
```

---

## 2. Frontend

Abre la **Terminal 2** y ejecuta:

```powershell
cd terrapilot-konva-agent
npm install
$env:VITE_API_BASE_URL="http://127.0.0.1:8010"
node .\node_modules\vite\bin\vite.js --host 127.0.0.1 --port 5173
```

Deja esta terminal abierta.

Si el puerto `5173` esta ocupado, Vite puede abrir otro puerto, por ejemplo:

```text
http://127.0.0.1:5174/
```

Abre exactamente la URL que aparezca en la terminal.

---

## Reglas importantes

- Si la ruta de la carpeta tiene caracteres especiales como `&`, usa el comando directo de `node .\node_modules\vite\bin\vite.js`.
- Si la carpeta tiene un nombre normal, tambien puede funcionar `npm run dev`.
- Para usar el mapa real, crea `terrapilot-konva-agent/.env` a partir de `terrapilot-konva-agent/.env.example` y agrega `VITE_MAPBOX_ACCESS_TOKEN`.
- No compartas tu `.env` real; contiene tokens personales.
- No escribas `conda activate base` en la terminal donde ya esta corriendo Vite.
- No cierres las terminales mientras estes usando la app.
- Si aparece `ERR_CONNECTION_REFUSED`, normalmente significa que cerraste la terminal del frontend o abriste el puerto equivocado.
- En la app debe aparecer `FASTAPI CONNECTED`.

---

# English

To open TerraPilot, you need **two separate terminals**: one for the backend and one for the frontend.

These instructions work even if the root folder is renamed. First open a terminal in the project root folder, the folder that contains `backend/` and `terrapilot-konva-agent/`.

---

## 1. Backend

Open **Terminal 1** and run:

```powershell
cd backend
pip install -r requirements.txt
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8010
```

Keep this terminal open.

You should see something like:

```text
Uvicorn running on http://127.0.0.1:8010
Application startup complete
```

---

## 2. Frontend

Open **Terminal 2** and run:

```powershell
cd terrapilot-konva-agent
npm install
$env:VITE_API_BASE_URL="http://127.0.0.1:8010"
node .\node_modules\vite\bin\vite.js --host 127.0.0.1 --port 5173
```

Keep this terminal open.

If port `5173` is already in use, Vite may open another port, for example:

```text
http://127.0.0.1:5174/
```

Open exactly the URL shown in the terminal.

---

## Important Rules

- If the folder path contains special characters like `&`, use the direct `node .\node_modules\vite\bin\vite.js` command.
- If the folder has a normal name, `npm run dev` can also work.
- To use the real map, create `terrapilot-konva-agent/.env` from `terrapilot-konva-agent/.env.example` and add `VITE_MAPBOX_ACCESS_TOKEN`.
- Do not share your real `.env`; it contains personal tokens.
- Do not type `conda activate base` in the terminal where Vite is already running.
- Do not close the terminals while using the app.
- If you see `ERR_CONNECTION_REFUSED`, it usually means the frontend terminal was closed or you opened the wrong port.
- The app should show `FASTAPI CONNECTED`.
