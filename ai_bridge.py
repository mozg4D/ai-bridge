import tkinter as tk
from tkinter import messagebox
import pyautogui
import pygetwindow as gw
import win32gui
import win32con
import win32clipboard
import pyperclip
import time
import threading
import os
from io import BytesIO
from PIL import ImageGrab

# Настройки безопасности
pyautogui.FAILSAFE = True 

class AIBridgeApp:
    def __init__(self, root):
        self.root = root
        self.root.title("AI Bridge Smart PRO")
        self.root.geometry("320x130")
        self.root.attributes('-topmost', True) # Всегда поверх окон
        
        self.target_title = None 
        self.last_pos = None # Для отслеживания вмешательства пользователя

        # Интерфейс
        self.btn_frame = tk.Frame(root)
        self.btn_frame.pack(expand=True, fill=tk.BOTH)

        self.btn_screen = tk.Button(self.btn_frame, text="👁 Screen\n(Active Win)", 
                                    command=self.take_screenshot_thread, bg="#d9e3f0", font=("Arial", 10, "bold"))
        self.btn_screen.pack(side=tk.LEFT, padx=10, pady=10, expand=True, fill=tk.BOTH)

        self.btn_run = tk.Button(self.btn_frame, text="▶ Execute\n(from Buffer)", 
                                 command=self.run_code_thread, bg="#d0f0c0", font=("Arial", 10, "bold"))
        self.btn_run.pack(side=tk.RIGHT, padx=10, pady=10, expand=True, fill=tk.BOTH)

        self.status = tk.Label(root, text="Ready", bd=1, relief=tk.SUNKEN, anchor=tk.W)
        self.status.pack(side=tk.BOTTOM, fill=tk.X)

    def force_focus(self, title):
        """Программная активация окна через Win32 API"""
        try:
            hwnd = win32gui.FindWindow(None, title)
            if hwnd:
                if win32gui.IsIconic(hwnd):
                    win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                win32gui.SetForegroundWindow(hwnd)
                return True
        except Exception as e:
            print(f"Focus error: {e}")
        return False

    def check_user_interruption(self):
        """Проверка: не сдвинул ли пользователь мышь вручную"""
        if self.last_pos:
            current_pos = pyautogui.position()
            if abs(current_pos[0] - self.last_pos[0]) > 10 or abs(current_pos[1] - self.last_pos[1]) > 10:
                raise Exception("USER_INTERRUPT")

    def run_code(self):
        code = pyperclip.paste()
        if not self.target_title:
            messagebox.showwarning("Error", "Take a screenshot first!")
            return

        # 1. Активируем целевое окно
        if not self.force_focus(self.target_title):
            self.status.config(text="❌ Window not found", fg="red")
            return
        
        time.sleep(0.5) # Пауза для смены контекста ОС

        try:
            # Ищем актуальные координаты окна (на случай если его сдвинули)
            wins = gw.getWindowsWithTitle(self.target_title)
            if not wins: return
            win = wins[0]
            win_x, win_y = win.left, win.top

            # Инициализируем трекер позиции
            self.last_pos = pyautogui.position()

            # Обертки для команд ИИ с проверкой прерывания
            def s_click(x, y, **kw):
                self.check_user_interruption()
                pyautogui.click(win_x + x, win_y + y, **kw)
                self.last_pos = pyautogui.position()

            def s_move(x, y, **kw):
                self.check_user_interruption()
                pyautogui.moveTo(win_x + x, win_y + y, **kw)
                self.last_pos = pyautogui.position()

            def s_drag(x, y, **kw):
                self.check_user_interruption()
                pyautogui.dragRel(x, y, **kw)
                self.last_pos = pyautogui.position()

            def s_press(k, **kw): self.check_user_interruption(); pyautogui.press(k, **kw)
            def s_write(t, **kw): self.check_user_interruption(); pyautogui.typewrite(t, **kw)
            def s_hotkey(*a): self.check_user_interruption(); pyautogui.hotkey(*a)
            def s_down(**kw): self.check_user_interruption(); pyautogui.mouseDown(**kw)
            def s_up(**kw): self.check_user_interruption(); pyautogui.mouseUp(**kw)

            # Окружение для выполнения кода
            env = {
                'pyautogui': pyautogui, 'time': time, 
                'click': s_click, 'move': s_move, 'drag': s_drag,
                'press': s_press, 'typewrite': s_write, 'hotkey': s_hotkey,
                'mouseDown': s_down, 'mouseUp': s_up, 'print': print
            }
            
            self.status.config(text="🚀 AI Executing...", fg="blue")
            exec(code, env)
            self.status.config(text="✅ Task Finished", fg="green")
            
        except Exception as e:
            if "USER_INTERRUPT" in str(e):
                self.status.config(text="🛑 ABORTED BY USER", fg="red")
            elif "FailSafeException" in str(e):
                self.status.config(text="🛑 FAILSAFE STOP", fg="red")
            else:
                self.status.config(text="❌ Error", fg="red")
                messagebox.showerror("Execution Error", str(e))
        finally:
            self.last_pos = None

    def take_screenshot(self):
        self.status.config(text="Capturing...", fg="blue")
        self.root.withdraw() # Скрыть интерфейс моста
        time.sleep(0.5) 
        
        try:
            win = gw.getActiveWindow()
            if win and win.title:
                self.target_title = win.title
                # Снимок только активного окна
                bbox = (win.left, win.top, win.left + win.width, win.top + win.height)
                img = ImageGrab.grab(bbox=bbox, all_screens=True)
                img.save("context_screen.png")
                
                # Копирование картинки в буфер Windows (CF_DIB формат)
                output = BytesIO()
                img.convert("RGB").save(output, "BMP")
                data = output.getvalue()[14:]
                output.close()
                
                win32clipboard.OpenClipboard()
                win32clipboard.EmptyClipboard()
                win32clipboard.SetClipboardData(win32clipboard.CF_DIB, data)
                win32clipboard.CloseClipboard()
                
                self.status.config(text=f"✅ Linked: {win.title[:15]}...", fg="green")
            else:
                self.status.config(text="❌ No active window found", fg="red")
        
        except Exception as e:
            print(f"Screenshot Error: {e}")
            self.status.config(text="❌ Screenshot Error", fg="red")
            
        finally:
            # Гарантированный возврат окна на экран
            self.root.deiconify()
            self.root.attributes('-topmost', True)

    def take_screenshot_thread(self):
        threading.Thread(target=self.take_screenshot, daemon=True).start()

    def run_code_thread(self):
        threading.Thread(target=self.run_code, daemon=True).start()

if __name__ == "__main__":
    root = tk.Tk()
    app = AIBridgeApp(root)
    root.mainloop()