# How to Open TerraPilot / Como Abrir TerraPilot

## Espanol

Para abrir TerraPilot, necesitas usar **dos terminales separadas**: una para el backend y otra para el frontend.

---

## 1. Backend

Abre la **Terminal 1** y ejecuta:

```powershell
cd "C:\agent_S&D\backend"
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
cd "C:\agent_S&D\terrapilot-konva-agent"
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

- No uses `npm run dev`, porque la ruta `C:\agent_S&D` tiene `&` y puede romper el comando.
- No escribas `conda activate base` en la terminal donde ya esta corriendo Vite.
- No cierres las terminales mientras estes usando la app.
- Si aparece `ERR_CONNECTION_REFUSED`, normalmente significa que cerraste la terminal del frontend o abriste el puerto equivocado.
- En la app debe aparecer `FASTAPI CONNECTED`.

---

# English

To open TerraPilot, you need **two separate terminals**: one for the backend and one for the frontend.

---

## 1. Backend

Open **Terminal 1** and run:

```powershell
cd "C:\agent_S&D\backend"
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
cd "C:\agent_S&D\terrapilot-konva-agent"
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

- Do not use `npm run dev`, because the path `C:\agent_S&D` contains `&`, which can break the command.
- Do not type `conda activate base` in the terminal where Vite is already running.
- Do not close the terminals while using the app.
- If you see `ERR_CONNECTION_REFUSED`, it usually means the frontend terminal was closed or you opened the wrong port.
- The app should show `FASTAPI CONNECTED`.
