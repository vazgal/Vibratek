import os
import streamlit.components.v1 as components
import streamlit as st
import pandas as pd
import serial
import time
import math
import random
import plotly.graph_objects as go
from collections import deque
from datetime import datetime
import json

st.set_page_config(page_title="Vibratek OS", layout="wide")

# --- ESTILOS CSS (TEMA CLARO EMPRESARIAL Y ALERTAS) ---
st.markdown("""
    <style>
    /* Fondo general claro */
    .stApp { background-color: #f4f6f9; }
    
    /* Cajas de métricas blancas con sombra sutil */
    .metric-box { 
        background-color: #ffffff; padding: 20px; border-radius: 12px; 
        border-left: 6px solid #0984e3; box-shadow: 0 4px 6px rgba(0,0,0,0.05); 
        color: #2d3436; margin-bottom: 15px; transition: 0.3s;
    }
    .metric-title { font-size: 14px; font-weight: bold; color: #636e72; text-transform: uppercase; }
    .metric-value { font-size: 28px; font-weight: bold; margin-top: 5px; color: #2d3436;}
    
    /* EFECTO FLASH DE ALERTA ROJA */
    .alert-flash { 
        background-color: #ff7675 !important; border-left: 6px solid #d63031 !important; 
        animation: parpadeo 1s infinite;
    }
    .alert-flash .metric-title, .alert-flash .metric-value { color: white !important; }
    
    @keyframes parpadeo {
        0% { opacity: 1; }
        50% { opacity: 0.8; background-color: #d63031; }
        100% { opacity: 1; }
    }
    </style>
    """, unsafe_allow_html=True)

st.title("Vibratek OS - Panel de Control Predictivo")

# --- BASE DE DATOS NOSQL ---
DB_FILE = "mantenimiento_vibratek.json"
def cargar_tareas(): return json.load(open(DB_FILE, "r", encoding='utf-8')) if os.path.exists(DB_FILE) else []
def guardar_tarea(nueva):
    tareas = cargar_tareas()
    tareas.append(nueva)
    json.dump(tareas, open(DB_FILE, "w", encoding='utf-8'), indent=4)

# --- MEMORIA RAM Y ESTADÍSTICAS ---
MAX = 60
if 'datos' not in st.session_state:
    st.session_state.datos = {
        'tiempo': deque(maxlen=MAX), 'vib': deque(maxlen=MAX), 'accX': deque(maxlen=MAX), 
        'accY': deque(maxlen=MAX), 'accZ': deque(maxlen=MAX), 'temp': deque(maxlen=MAX), 
        'ruido': deque(maxlen=MAX), 'hum': deque(maxlen=MAX)
    }
    st.session_state.alarmas = []
    st.session_state.kpi_max_vib = 0.0
    st.session_state.kpi_sum_temp = 0.0
    st.session_state.kpi_lecturas = 0

# --- BARRA LATERAL (SEMÁFOROS DE HARDWARE) ---
with st.sidebar:
    st.header("Control Principal")
    puerto = st.text_input("Puerto COM", value="COM3")
    iniciar = st.checkbox("Activar Telemetría Real")
    simular = st.checkbox("Activar Simulación")
    
    st.markdown("---")
    st.markdown("### 🚥 Estado del Sistema")
    if iniciar: st.markdown("**ESP32:** 🟢 Online")
    elif simular: st.markdown("**ESP32:** 🟡 Simulación")
    else: st.markdown("**ESP32:** 🔴 Offline")
    
    st.markdown("**Base de Datos:** 🟢 Activa (JSON)")
    st.markdown("**Visión IA (LiDAR):** 🟡 En Espera")
    
    st.markdown("---")
    if st.button("Limpiar Bitácora"): st.session_state.alarmas = []

# --- FUNCIONES DE GRÁFICAS (TEMA CLARO) ---
def gauge_salud(valor):
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=valor, domain={'x': [0, 1], 'y': [0, 1]},
        title={'text': "Índice de Salud", 'font': {'size': 18, 'color': '#2d3436'}},
        gauge={'axis': {'range': [0, 100], 'tickcolor': '#2d3436'},
               'steps': [{'range': [0, 50], 'color': "#ff7675"}, {'range': [50, 80], 'color': "#ffeaa7"}, {'range': [80, 100], 'color': "#55efc4"}],
               'threshold': {'line': {'color': "#d63031", 'width': 4}, 'thickness': 0.75, 'value': 85}}
    ))
    fig.update_layout(height=250, margin=dict(l=10, r=10, t=30, b=10), template="plotly_white", paper_bgcolor='rgba(0,0,0,0)')
    return fig

def orbita_3d(x, y, z):
    fig = go.Figure(data=[go.Scatter3d(
        x=list(x), y=list(y), z=list(z), mode='lines+markers',
        marker=dict(size=4, color=list(z), colorscale='Blues', opacity=0.8),
        line=dict(color='#0984e3', width=2)
    )])
    fig.update_layout(
        title={'text': "Gemelo Digital: Órbita del Eje", 'font': {'color': '#2d3436'}},
        scene=dict(xaxis_title='X', yaxis_title='Y', zaxis_title='Z', xaxis=dict(range=[-6, 6]), yaxis=dict(range=[-6, 6])),
        height=350, margin=dict(l=0, r=0, t=30, b=0), template="plotly_white", paper_bgcolor='rgba(0,0,0,0)')
    return fig

def crear_grafica(x, y, titulo, color):
    fig = go.Figure(go.Scatter(x=list(x), y=list(y), mode='lines', fill='tozeroy', line=dict(color=color, width=3)))
    fig.update_layout(title={'text': titulo, 'font': {'color': '#2d3436'}}, template="plotly_white", height=250, margin=dict(l=0, r=0, t=40, b=0), paper_bgcolor='rgba(0,0,0,0)')
    return fig

# --- ESTRUCTURA DE PESTAÑAS ---
tab_main, tab_hist, tab_agenda, tab_vision, tab_chat = st.tabs(["Valores en Vivo", "Datos Históricos", "Agenda CMMS", "Vibratek Vision IA", "Copiloto IA"])

# 1. Pestaña Principal (Solo Números y Estado en Vivo)
with tab_main:
    st.markdown("### Telemetría en Tiempo Real")
    c1, c2, c3, c4, c5 = st.columns(5)
    ph_vib = c1.empty()
    ph_son = c2.empty()
    ph_temp = c3.empty()
    ph_hum = c4.empty()
    ph_cons = c5.empty()
    
    st.markdown("---")
    cg1, cg2 = st.columns([1, 2])
    ph_gauge = cg1.empty()
    ph_orbit = cg2.empty()

# 2. Pestaña Histórica (Gráficas y Bitácora)
with tab_hist:
    st.markdown("### Análisis de Tendencias y KPIs")
    k1, k2, k3 = st.columns(3)
    ph_kpi_max_vib = k1.empty()
    ph_kpi_avg_temp = k2.empty()
    ph_kpi_fallas = k3.empty()
    
    gh1, gh2 = st.columns(2)
    ph_graf_vib = gh1.empty()
    ph_graf_temp = gh2.empty()
    
    st.markdown("### Registro de Eventos (Event Log)")
    ph_alarmas = st.empty()

# 3. Pestaña Agenda (NoSQL)
with tab_agenda:
    st.markdown("### Órdenes de Trabajo")
    col_f, col_t = st.columns([1, 2])
    with col_f:
        with st.form("form_manto", clear_on_submit=True):
            eq = st.selectbox("Máquina", ["Motor Principal", "Bomba 1", "Ventilador Sur"])
            tipo = st.radio("Tipo", ["Preventivo", "Predictivo", "Correctivo"])
            fecha = st.date_input("Fecha")
            resp = st.text_input("Ingeniero", value="Leonardo")
            det = st.text_area("Detalles")
            if st.form_submit_button(" Guardar") and resp:
                guardar_tarea({"Equipo": eq, "Tipo": tipo, "Fecha": str(fecha), "Responsable": resp, "Estado": "🟡 Pendiente", "Detalles": det})
                st.success("Guardado en Base de Datos Local.")
    with col_t:
        datos_db = cargar_tareas()
        if datos_db: st.data_editor(pd.DataFrame(datos_db), column_config={"Estado": st.column_config.SelectboxColumn(options=["🟡 Pendiente", "🟢 Completado", "🔴 Retrasado"])}, use_container_width=True, hide_index=True)

# 4. Pestaña de Visión Artificial
with tab_vision:
    st.markdown("### Clasificación Topológica por IA")
    st.write("Escáner neuronal en tiempo real impulsado por TensorFlow.js")
    try:
        ruta_actual = os.path.dirname(os.path.abspath(__file__))
        ruta_html = os.path.join(ruta_actual, "scanner.html")
        with open(ruta_html, "r", encoding="utf-8") as f:
            codigo_scanner = f.read()
        components.html(codigo_scanner, height=650, scrolling=True)
    except FileNotFoundError:
        st.error(f"⚠️ Python está buscando el archivo exactamente aquí: {ruta_html}")
        st.info("💡 Asegúrate de que no se haya guardado como 'scanner.html.txt'.")

# 5. Pestaña del Copiloto IA (Diagnóstico Prescriptivo)
with tab_chat:
    st.markdown("### 🤖 Copiloto de Diagnóstico Vibratek")
    st.write("Analista virtual basado en firmas de falla mecánica.")
    chat_container = st.container()
    
    if st.button("🔍 Solicitar Diagnóstico Actual", type="primary", use_container_width=True):
        with chat_container:
            with st.chat_message("user"):
                st.write("Analiza los últimos parámetros del motor y dime qué está fallando.")
            
            with st.spinner("Procesando firmas de vibración y espectro acústico..."):
                time.sleep(1.5) 
                if len(st.session_state.datos['vib']) > 0:
                    ult_vib = st.session_state.datos['vib'][-1]
                    ult_temp = st.session_state.datos['temp'][-1]
                    ult_ruido = st.session_state.datos['ruido'][-1]
                    
                    diagnostico, accion = "", ""
                    if ult_vib > 6.0 and ult_temp > 45.0 and ult_ruido > 1.5:
                        diagnostico = "⚠️ **Falla de Rodamiento (Balero) Crítica.** Se detecta alta vibración combinada con un pico de temperatura y ruido de fricción constante."
                        accion = "🛠️ **Acción Recomendada:** Paro de emergencia. Reemplazar baleros frontales."
                    elif ult_vib > 6.0 and ult_temp <= 40.0:
                        diagnostico = "⚠️ **Desbalanceo o Desalineación.** El motor presenta alta vibración mecánica, pero la temperatura es estable."
                        accion = "🛠️ **Acción Recomendada:** Revisar alineación del eje y balanceo del rotor."
                    elif ult_temp > 45.0 and ult_vib < 4.0:
                        diagnostico = "🔥 **Sobrecalentamiento/Sobrecarga.** La vibración es normal, pero hay temperatura excesiva."
                        accion = "🛠️ **Acción Recomendada:** Inspeccionar el ventilador de enfriamiento."
                    else:
                        diagnostico = "✅ **Operación Nominal.** Las firmas están dentro de los parámetros saludables."
                        accion = "📝 **Acción Recomendada:** Continuar monitoreo predictivo estándar."

                    with st.chat_message("assistant"):
                        st.markdown(f"He analizado la telemetría (Vibración: {ult_vib:.2f}G, Temperatura: {ult_temp:.1f}°C, Ruido: {ult_ruido:.2f}V).")
                        st.markdown(diagnostico)
                        st.markdown(accion)
                else:
                    with st.chat_message("assistant"):
                        st.error("No hay datos suficientes en la memoria. Enciende la telemetría o el simulador primero.")

# --- CONEXIÓN SERIAL ESTABLE ---
@st.cache_resource
def conectar_esp32(puerto_com):
    try:
        s = serial.Serial(puerto_com, 115200, timeout=0.1)
        return s
    except Exception:
        return None

# --- BUCLE DE PROCESAMIENTO CENTRAL ---
if iniciar or simular:
    try:
        ser = conectar_esp32(puerto) if iniciar and not simular else None
        ultimo_refresco = time.time()
        tiempo_sim = 0.0
        
        while True:
            valores = []
            
            # --- OPCIÓN 1: Simulador ---
            if simular:
                tiempo_sim += 0.5
                falla = random.choice([True, False, False, False, False])
                mod = 4.0 if falla else 0.5
                valores = ["0", math.sin(tiempo_sim)*mod, math.cos(tiempo_sim)*mod, random.uniform(-0.5, 0.5), random.uniform(35, 45) + (mod*2), random.uniform(40, 45), random.uniform(0.5, 2.0)*mod]
                time.sleep(0.1)
                
            # --- OPCIÓN 2: Lectura Real ESP32 ---
            elif ser and ser.in_waiting > 0:
                linea = ser.readline().decode('utf-8', errors='ignore').strip()
                valores = linea.split(',')
                
            # --- OPCIÓN 3: Descanso CPU ---
            else:
                time.sleep(0.05)
                continue 

            # --- PROCESAMIENTO DE DATOS ---
            if len(valores) == 7:
                try:
                    ax = float(valores[1])
                    ay = float(valores[2])
                    az = float(valores[3])
                    temp = float(valores[4])
                    hum = float(valores[5])
                    ruido = float(valores[6])
                    
                    vib_total = math.sqrt(ax**2 + ay**2 + az**2)
                    consumo = 5.0 + (vib_total * 0.4)
                    
                    salud = 100.0 - (vib_total * 4) - ((temp - 30) * 1.5)
                    salud = max(0.0, min(100.0, salud))
                    
                    # Guardar KPIs
                    st.session_state.kpi_lecturas += 1
                    st.session_state.kpi_sum_temp += temp
                    if vib_total > st.session_state.kpi_max_vib: 
                        st.session_state.kpi_max_vib = vib_total
                    
                    ahora = datetime.now().strftime("%H:%M:%S")
                    if salud < 50:
                        st.session_state.alarmas.insert(0, {"Hora": ahora, "Evento": "Pico Crítico", "Gravedad": "ALTA", "Valor": f"{vib_total:.2f} G"})
                    
                    # Guardar en RAM
                    st.session_state.datos['tiempo'].append(ahora)
                    st.session_state.datos['vib'].append(vib_total)
                    st.session_state.datos['accX'].append(ax)
                    st.session_state.datos['accY'].append(ay)
                    st.session_state.datos['accZ'].append(az)
                    st.session_state.datos['temp'].append(temp)
                    st.session_state.datos['ruido'].append(ruido)
                    st.session_state.datos['hum'].append(hum)
                    
                except Exception as e:
                    print(f"⚠️ ERROR DETECTADO: {e} | DATOS: {valores}")
                    continue
                
                # --- REFRESCO DE PANTALLA ---
                if (time.time() - ultimo_refresco) >= 3.0:
                    clase_css = "metric-box alert-flash" if salud < 50 else "metric-box"
                    color_norm = "#0984e3" if salud >= 50 else "white"
                    
                    # Actualizar métricas principales
                    ph_vib.markdown(f"<div class='{clase_css}'><div class='metric-title'>Vibración (RMS)</div><div class='metric-value' style='color:{color_norm};'>{vib_total:.2f} G</div></div>", unsafe_allow_html=True)
                    ph_son.markdown(f"<div class='metric-box'><div class='metric-title'>Sonido (I2S)</div><div class='metric-value' style='color:#6c5ce7;'>{ruido:.2f} V</div></div>", unsafe_allow_html=True)
                    ph_temp.markdown(f"<div class='metric-box'><div class='metric-title'>Temperatura</div><div class='metric-value' style='color:#e17055;'>{temp:.1f} °C</div></div>", unsafe_allow_html=True)
                    ph_hum.markdown(f"<div class='metric-box'><div class='metric-title'>Humedad</div><div class='metric-value' style='color:#00cec9;'>{hum:.1f} %</div></div>", unsafe_allow_html=True)
                    ph_cons.markdown(f"<div class='metric-box'><div class='metric-title'>Consumo Eléctrico</div><div class='metric-value' style='color:#d63031;'>{consumo:.2f} A</div></div>", unsafe_allow_html=True)
                    
                    ph_gauge.plotly_chart(gauge_salud(salud), use_container_width=True)
                    ph_orbit.plotly_chart(orbita_3d(st.session_state.datos['accX'], st.session_state.datos['accY'], st.session_state.datos['accZ']), use_container_width=True)
                    
                    # Actualizar KPIs Históricos
                    avg_temp = st.session_state.kpi_sum_temp / max(1, st.session_state.kpi_lecturas)
                    tot_fallas = len(st.session_state.alarmas)
                    
                    ph_kpi_max_vib.markdown(f"<div class='metric-box'><div class='metric-title'>Pico Máximo</div><div class='metric-value' style='color:#d63031;'>{st.session_state.kpi_max_vib:.2f} G</div></div>", unsafe_allow_html=True)
                    ph_kpi_avg_temp.markdown(f"<div class='metric-box'><div class='metric-title'>Temp Promedio</div><div class='metric-value' style='color:#e1b12c;'>{avg_temp:.1f} °C</div></div>", unsafe_allow_html=True)
                    ph_kpi_fallas.markdown(f"<div class='metric-box'><div class='metric-title'>Total Fallas</div><div class='metric-value'>{tot_fallas}</div></div>", unsafe_allow_html=True)
                    
                    t = st.session_state.datos['tiempo']
                    ph_graf_vib.plotly_chart(crear_grafica(t, st.session_state.datos['vib'], "Histórico de Vibración", "rgba(9, 132, 227, 0.5)"), use_container_width=True)
                    ph_graf_temp.plotly_chart(crear_grafica(t, st.session_state.datos['temp'], "Histórico de Calor", "rgba(214, 48, 49, 0.5)"), use_container_width=True)
                    
                    if st.session_state.alarmas: 
                        ph_alarmas.dataframe(pd.DataFrame(st.session_state.alarmas), use_container_width=True)
                    
                    ultimo_refresco = time.time()

    except serial.SerialException:
        st.error("ESP32 no conectado. Revisa el puerto COM o enciende la Simulación.")