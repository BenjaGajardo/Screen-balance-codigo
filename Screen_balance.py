import cv2
import time
import threading
from collections import deque
import screen_brightness_control as sbc
import tkinter as tk
from tkinter import messagebox
import queue
import requests

# ----------------- Configuración -----------------
FLASK_URL = "http://10.236.32.207:5000/alerta"  # IP de Flask

# Umbrales de fatiga (segundos)
T1 = 5
T2 = 8
T3 = 12

alerta_queue = queue.Queue()  # Cola para alertas

# ----------------- Función para mostrar alertas -----------------
def mostrar_alertas_tk():
    root = tk.Tk()
    root.withdraw()
    while True:
        mensaje = alerta_queue.get()
        if mensaje is None:
            break
        messagebox.showwarning("Alerta Screen Balance", mensaje)
        try:
            requests.post(FLASK_URL, json={"alerta": mensaje})
        except:
            print("❌ No se pudo enviar alerta a Flask")
    root.destroy()

# ----------------- Detector de Fatiga Visual -----------------
def detector_fatiga():
    eye_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_eye_tree_eyeglasses.xml")
    cap_eye = cv2.VideoCapture(0)

    # Tiempo del último “parpadeo”
    ultimo_parpadeo = time.time()

    # Estados de alertas y transición de detección
    alerta1 = alerta2 = alerta3 = False
    ojos_detectados_previo = True  # como en tu ejemplo

    consejos_fatiga = (
        "👉 Consejos:\n"
        "- Parpadea más seguido\n"
        "- Haz la regla 20-20-20\n"
        "- Relaja los ojos cerrándolos unos segundos"
    )

    while True:
        ret, img = cap_eye.read()
        if not ret:
            continue

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        ojos = eye_cascade.detectMultiScale(gray, 1.1, 4)

        # ---- Lógica de transición (tu enfoque) ----
        if len(ojos) == 0 and ojos_detectados_previo:
            ultimo_parpadeo = time.time()
            ojos_detectados_previo = False
        elif len(ojos) > 0:
            ojos_detectados_previo = True

        # Dibujar ojos
        for (x, y, w, h) in ojos:
            cv2.rectangle(img, (x, y), (x + w, y + h), (255, 0, 0), 2)

        # Tiempo sin “parpadeo”
        tiempo_sin_parpadeo = time.time() - ultimo_parpadeo

        # Niveles de alerta (5/8/12 s)
        if tiempo_sin_parpadeo > T1 and not alerta1:
            alerta_queue.put(f"⚠ Fatiga Visual - Nivel 1: No parpadeaste {T1}s\n{consejos_fatiga}")
            alerta1 = True

        if tiempo_sin_parpadeo > T2 and not alerta2:
            try:
                sbc.set_brightness(50)
            except Exception as e:
                print(f"❌ No se pudo ajustar brillo a 50%: {e}")
            alerta_queue.put(f"⚠ Fatiga Visual - Nivel 2: Brillo 50%\n{consejos_fatiga}")
            alerta2 = True

        if tiempo_sin_parpadeo > T3 and not alerta3:
            try:
                sbc.set_brightness(0)  # 👈 Brillo al mínimo
            except Exception as e:
                print(f"❌ No se pudo ajustar brillo al mínimo: {e}")
            alerta_queue.put(f"⚠ Fatiga Visual - Nivel 3: Brillo al mínimo\nPantalla casi apagada, descansa YA\n{consejos_fatiga}")
            alerta3 = True

        cv2.imshow("Fatiga Visual", img)
        if cv2.waitKey(1) & 0xFF == 27:
            break

    cap_eye.release()
    cv2.destroyWindow('Fatiga Visual')

# ----------------- Detector de Postura -----------------
def detector_postura():
    upper_body_cascade = cv2.CascadeClassifier('haarcascade_upperbody.xml')
    cap_body = cv2.VideoCapture(1)
    ultimas_alturas = deque(maxlen=10)
    ultimas_y = deque(maxlen=10)
    altura_ref = None
    posicion_ref = None
    alerta_postura = False

    consejos_postura = (
        "👉 Consejos para mejorar la postura:\n"
        "- Siéntate derecho con la espalda apoyada en el respaldo\n"
        "- Mantén los pies apoyados en el suelo\n"
        "- Ajusta la altura de la silla y del monitor\n"
        "- Relaja los hombros y evita encorvarte hacia adelante"
    )

    while True:
        ret, frame = cap_body.read()
        if not ret:
            continue
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        upper_bodies = upper_body_cascade.detectMultiScale(gray, 1.1, 5, minSize=(100, 100))
        if len(upper_bodies) > 0:
            x, y, w, h = upper_bodies[0]
            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
            if altura_ref is None:
                altura_ref = h
                posicion_ref = y
            ultimas_alturas.append(h)
            ultimas_y.append(y)
            h_prom = sum(ultimas_alturas) / len(ultimas_alturas)
            mala_postura = h_prom < altura_ref * 0.8
            if mala_postura and not alerta_postura:
                alerta_queue.put(f"⚠ Mala Postura detectada: Corrige postura\n{consejos_postura}")
                alerta_postura = True
            if not mala_postura:
                alerta_postura = False
        cv2.imshow("Postura General", frame)
        if cv2.waitKey(1) & 0xFF == 27:
            break

    cap_body.release()
    cv2.destroyWindow("Postura General")

# ----------------- Ejecutar hilos -----------------
if __name__ == "__main__":
    threading.Thread(target=mostrar_alertas_tk, daemon=True).start()
    threading.Thread(target=detector_fatiga, daemon=True).start()
    threading.Thread(target=detector_postura, daemon=True).start()

    while True:
        time.sleep(1)
