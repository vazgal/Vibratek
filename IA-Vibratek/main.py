from fastapi import FastAPI
from pydantic import BaseModel
import uvicorn

# Inicializamos la aplicación FastAPI
app = FastAPI(title="Vibratek OS - API de Ingesta")

# Definimos el esquema de datos esperado (Payload)
class PayloadTelemetria(BaseModel):
    id_motor: str
    vib_rms: float
    temp: float

@app.post("/api/telemetria")
async def recibir_telemetria(datos: PayloadTelemetria):
    # Imprimimos en la consola el JSON validado
    print(f"[NUEVO DATO RECIBIDO] -> {datos.model_dump()}")
    
    # FastAPI retorna automáticamente un código HTTP 200 OK al ejecutar exitosamente la función
    return {"mensaje": "Datos recibidos correctamente", "estado": "exito"}

if __name__ == "__main__":
    # Esto permite ejecutar el script directamente con 'python main.py'
    uvicorn.run(app, host="0.0.0.0", port=8000)