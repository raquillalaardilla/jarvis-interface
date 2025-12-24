import pygame
import pyaudio
import struct
from PIL import Image, ImageSequence
import datetime
import threading
import cv2
import mediapipe as mp
import calendar
import pygetwindow as gw
import win32api
import win32con
import win32gui
import math
import time
import webbrowser
import os

# --- CONFIGURACIÓN DE POSICIÓN ---
POS_X = 50   
POS_Y = 50   

# --- CONFIGURACIÓN TÉCNICA ---
ENABLE_HAND_TRACKING = True
CAMERA_INDEX = 0
CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480

# --- BARRERA DE SEGURIDAD (ANTI-TECLADO) ---
ACTIVATION_HEIGHT = 400 

# Teclas Virtuales
VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF
VK_MEDIA_NEXT_TRACK = 0xB0
VK_MEDIA_PLAY_PAUSE = 0xB3

# Inicializar pygame
pygame.init()

# Fuentes
try:
    font_path = 'Orbitron.ttf'
    clock_font = pygame.font.Font(font_path, 80)
    calendar_font = pygame.font.Font(font_path, 20)
    track_font = pygame.font.Font(font_path, 18)
    status_font = pygame.font.Font(font_path, 20)
except:
    clock_font = pygame.font.SysFont("Arial", 80)
    calendar_font = pygame.font.SysFont("Arial", 20)
    track_font = pygame.font.SysFont("Arial", 18)
    status_font = pygame.font.SysFont("Arial", 20)

CYAN = (0, 255, 255)
GREEN = (0, 255, 0)
RED = (255, 50, 50)
YELLOW = (255, 255, 0)
GREY = (100, 100, 100)
FUCSIA = (255, 0, 128)

# Pantalla
info = pygame.display.Info()
screen_width, screen_height = 800, 600
screen = pygame.display.set_mode((screen_width, screen_height), pygame.NOFRAME)
pygame.display.set_caption('J.A.R.V.I.S')

# Transparencia
hwnd = pygame.display.get_wm_info()["window"]
win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE,
                       win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE) | win32con.WS_EX_LAYERED)
win32gui.SetLayeredWindowAttributes(hwnd, win32api.RGB(*FUCSIA), 0, win32con.LWA_COLORKEY)

# --- CAMBIO IMPORTANTE: YA NO ES TOPMOST ---
# Usamos HWND_NOTOPMOST para que se comporte como una ventana normal
win32gui.SetWindowPos(hwnd, win32con.HWND_NOTOPMOST, POS_X, POS_Y, 0, 0, win32con.SWP_NOSIZE)

# GIF
try:
    gif_path = 'jarvis.gif'
    gif = Image.open(gif_path)
    frames = [frame.copy().convert("RGBA") for frame in ImageSequence.Iterator(gif)]
    frame_surfaces = [pygame.image.frombuffer(frame.tobytes(), frame.size, "RGBA") for frame in frames]
except:
    frame_surfaces = []

# Audio
try:
    p = pyaudio.PyAudio()
    stream = p.open(format=pyaudio.paInt16, channels=1, rate=44100, input=True, frames_per_buffer=512)
except:
    stream = None

def get_volume(data):
    if not data: return 0
    count = len(data) // 2
    format = "%dh" % count
    shorts = struct.unpack(format, data)
    sum_squares = sum(s**2 for s in shorts)
    return (sum_squares / count)**0.5

def get_foobar_track():
    try:
        windows = gw.getWindowsWithTitle('foobar2000')
        if windows:
            title = windows[0].title
            clean = title.replace("foobar2000", "").replace("-", "").strip()
            if len(clean) > 40: clean = clean[:37] + "..."
            return clean if len(clean) > 1 else "En Espera"
    except: pass
    return "Enlace Offline"

def render_calendar(surface, x, y):
    now = datetime.datetime.now()
    cal_str = calendar.month(now.year, now.month)
    lines = cal_str.split('\n')
    y_offset = y
    for line in lines:
        if line.strip():
            text_surf = calendar_font.render(line, True, CYAN)
            surface.blit(text_surf, (x, y_offset))
            y_offset += 25

# IA
hand_landmarks_global = None
def hand_tracking_thread():
    global hand_landmarks_global
    mp_hands = mp.solutions.hands
    hands = mp_hands.Hands(max_num_hands=1, model_complexity=0, min_detection_confidence=0.5, min_tracking_confidence=0.5)
    cap = cv2.VideoCapture(CAMERA_INDEX)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)

    while True:
        success, image = cap.read()
        if not success: 
            pygame.time.wait(100)
            continue
        image = cv2.flip(image, 1)
        image.flags.writeable = False
        if ENABLE_HAND_TRACKING:
            results = hands.process(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
            if results.multi_hand_landmarks:
                hand_landmarks_global = results.multi_hand_landmarks[0]
            else:
                hand_landmarks_global = None

threading.Thread(target=hand_tracking_thread, daemon=True).start()

def press_key(key_code):
    win32api.keybd_event(key_code, 0, 0, 0)
    win32api.keybd_event(key_code, 0, win32con.KEYEVENTF_KEYUP, 0)

def count_fingers(lm):
    fingers = []
    if lm.landmark[4].x < lm.landmark[3].x: fingers.append(1)
    else: fingers.append(0)
    tips = [8, 12, 16, 20]
    pips = [6, 10, 14, 18]
    for tip, pip in zip(tips, pips):
        if lm.landmark[tip].y < lm.landmark[pip].y: fingers.append(1)
        else: fingers.append(0)
    return fingers

def main():
    running = True
    frame_idx = 0
    clock = pygame.time.Clock()
    
    prev_y = 0
    gesture_status = "SISTEMA ACTIVO"
    gesture_color = CYAN
    
    last_action_time = 0
    COOLDOWN_MEDIA = 1.5
    COOLDOWN_APP = 3.0

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT: running = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE: running = False
                # TECLA H para ocultar/minimizar
                if event.key == pygame.K_h:
                    pygame.display.iconify()

        screen.fill(FUCSIA)

        # 1. Animación y Audio
        gif_scale = 1.0
        if stream:
            try:
                if stream.get_read_available() > 0:
                    data = stream.read(512, exception_on_overflow=False)
                    vol = get_volume(data)
                    gif_scale = 1 + min(vol / 2000, 0.4)
            except: pass
        
        if frame_surfaces:
            current_frame = frame_surfaces[frame_idx]
            w = int(current_frame.get_width() * gif_scale)
            h = int(current_frame.get_height() * gif_scale)
            scaled_frame = pygame.transform.scale(current_frame, (w, h))
            rect = scaled_frame.get_rect(center=(screen.get_width()//2, screen.get_height()//2))
            screen.blit(scaled_frame, rect)
            frame_idx = (frame_idx + 1) % len(frame_surfaces)

        # 2. HUD
        now = datetime.datetime.now()
        time_surf = clock_font.render(now.strftime("%H:%M:%S"), True, CYAN)
        screen.blit(time_surf, (50, 50))
        track_name = get_foobar_track()
        track_surf = track_font.render(f"MUSIC: {track_name}", True, CYAN)
        screen.blit(track_surf, (50, screen.get_height() - 50))
        render_calendar(screen, screen.get_width() - 220, 50)

        # Barrera Seguridad
        pygame.draw.line(screen, GREY, (0, ACTIVATION_HEIGHT), (screen_width, ACTIVATION_HEIGHT), 1)
        text_safe = status_font.render("--- ALTURA DE ACTIVACIÓN ---", True, GREY)
        screen.blit(text_safe, (screen_width // 2 - 100, ACTIVATION_HEIGHT - 20))

        # 3. LÓGICA DE GESTOS
        current_time = time.time()
        
        if hand_landmarks_global:
            lm = hand_landmarks_global
            
            x_mid = int(lm.landmark[9].x * screen_width) 
            y_mid = int(lm.landmark[9].y * screen_height)
            
            for landmark in lm.landmark:
                lx, ly = int(landmark.x * screen_width), int(landmark.y * screen_height)
                color_mano = CYAN if y_mid < ACTIVATION_HEIGHT else GREY
                pygame.draw.circle(screen, color_mano, (lx, ly), 3)

            # Filtro Seguridad
            if y_mid > ACTIVATION_HEIGHT:
                gesture_status = "MODO REPOSO (Suba la mano)"
                gesture_color = GREY
            else:
                fingers = count_fingers(lm)
                total_fingers = fingers.count(1)
                
                x1, y1 = int(lm.landmark[8].x * screen_width), int(lm.landmark[8].y * screen_height)
                x2, y2 = int(lm.landmark[4].x * screen_width), int(lm.landmark[4].y * screen_height)
                cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
                pinch_dist = math.hypot(x2 - x1, y2 - y1)

                if pinch_dist < 40:
                    pygame.draw.line(screen, GREEN, (x1, y1), (x2, y2), 5)
                    pygame.draw.circle(screen, GREEN, (cx, cy), 10)
                    gesture_status = "VOLUMEN"
                    gesture_color = GREEN
                    if prev_y - cy > 5: press_key(VK_VOLUME_UP)
                    elif cy - prev_y > 5: press_key(VK_VOLUME_DOWN)
                    prev_y = cy
                else:
                    prev_y = cy
                    if total_fingers == 0 or (total_fingers == 1 and fingers[0] == 1):
                        gesture_status = "PUÑO: PAUSA"
                        gesture_color = RED
                        if current_time - last_action_time > COOLDOWN_MEDIA:
                            press_key(VK_MEDIA_PLAY_PAUSE)
                            last_action_time = current_time
                    elif fingers == [1, 0, 0, 0, 1]: 
                        gesture_status = "SHAKA: NEXT >>"
                        gesture_color = YELLOW
                        if current_time - last_action_time > COOLDOWN_MEDIA:
                            press_key(VK_MEDIA_NEXT_TRACK)
                            last_action_time = current_time
                    elif fingers == [0, 1, 1, 0, 0] or fingers == [1, 1, 1, 0, 0]:
                        gesture_status = "2 DEDOS: GOOGLE"
                        gesture_color = CYAN
                        if current_time - last_action_time > COOLDOWN_APP:
                            webbrowser.open('https://www.google.com')
                            last_action_time = current_time
                    elif fingers == [0, 1, 1, 1, 0] or fingers == [1, 1, 1, 1, 0]:
                        gesture_status = "3 DEDOS: FOOBAR"
                        gesture_color = CYAN
                        if current_time - last_action_time > COOLDOWN_APP:
                            try:
                                # RUTA FOOBAR (Revise que siga correcta)
                                os.startfile(r"C:\Program Files (x86)\foobar2000\foobar2000.exe") 
                            except: pass
                            last_action_time = current_time
                    else:
                        gesture_status = "ESCUCHANDO..."
                        gesture_color = CYAN

            status_surf = status_font.render(gesture_status, True, gesture_color)
            if hand_landmarks_global:
                screen.blit(status_surf, (x_mid + 20, y_mid - 40))

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()

if __name__ == '__main__':
    main()