import tkinter as tk
from tkinter import ttk, messagebox
import keyboard
import pyperclip
import time
import webbrowser
import threading
import json
import urllib.request
import urllib.parse
import pystray
from PIL import Image, ImageDraw

class CompactTranslator:
    def __init__(self, root):
        self.root = root
        self.root.title("컴팩트 번역기")
        self.root.geometry("480x400")
        
        self.current_hotkey = "ctrl+q"
        self.hotkey_hook = None 
        self.popup = None
        
        self.lang_map = {
            "자동 감지": "auto",
            "영어": "en",
            "한국어": "ko",
            "일본어": "ja",
            "중국어": "zh-CN",
            "프랑스어": "fr",
            "독일어": "de"
        }
        
        # --- [1. 상단: 언어 및 글자 크기 선택 영역] ---
        lang_frame = ttk.Frame(root)
        lang_frame.pack(fill="x", padx=10, pady=(10, 5))
        
        ttk.Label(lang_frame, text="번역 언어:").pack(side="left", padx=(0, 5))
        
        self.src_lang = ttk.Combobox(lang_frame, values=list(self.lang_map.keys()), width=9, state="readonly")
        self.src_lang.set("자동 감지")
        self.src_lang.pack(side="left")
        
        ttk.Label(lang_frame, text=" ➔ ").pack(side="left")
        
        self.tgt_lang = ttk.Combobox(lang_frame, values=list(self.lang_map.keys())[1:], width=9, state="readonly")
        self.tgt_lang.set("한국어")
        self.tgt_lang.pack(side="left")

        ttk.Label(lang_frame, text="  |  글자 크기:").pack(side="left", padx=(10, 2))
        self.font_size_var = tk.IntVar(value=10)
        self.font_size_combo = ttk.Combobox(lang_frame, textvariable=self.font_size_var, 
                                            values=[8, 9, 10, 11, 12, 14, 16, 18, 20, 24], width=4, state="readonly")
        self.font_size_combo.pack(side="left")
        self.font_size_combo.bind("<<ComboboxSelected>>", self.update_font_size)

        # --- [2. 단축키 설정 영역] ---
        hotkey_frame = ttk.Frame(root)
        hotkey_frame.pack(fill="x", padx=10, pady=5)
        
        ttk.Label(hotkey_frame, text="단축키 설정:").pack(side="left", padx=(0, 5))
        
        self.modifier_combo = ttk.Combobox(hotkey_frame, values=["ctrl", "shift", "alt", "ctrl+shift", "ctrl+alt", "alt+shift"], state="readonly", width=10)
        self.modifier_combo.set("ctrl")
        self.modifier_combo.pack(side="left", padx=(0, 2))
        
        ttk.Label(hotkey_frame, text="+").pack(side="left")
        
        self.key_entry = ttk.Entry(hotkey_frame, justify="center", width=5)
        self.key_entry.insert(0, "q")
        self.key_entry.pack(side="left", padx=(2, 5))
        
        ttk.Button(hotkey_frame, text="단축키 변경", command=self.update_hotkey).pack(side="left")
        
        ttk.Separator(root, orient='horizontal').pack(fill='x', padx=10, pady=10)

        # --- [3. 직접 번역 영역] ---
        ttk.Label(root, text="단어/문장 직접 번역:").pack(anchor="w", padx=10)
        
        input_frame = ttk.Frame(root)
        input_frame.pack(fill="x", padx=10, pady=5)
        
        self.manual_entry = ttk.Entry(input_frame)
        self.manual_entry.pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.manual_entry.bind("<Return>", lambda e: self.manual_translate())
        
        ttk.Button(input_frame, text="번역", command=self.manual_translate, width=6).pack(side="right")
        
        result_frame = ttk.Frame(root)
        result_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        
        self.manual_result = tk.Text(result_frame, wrap="word", bg="#f9f9f9", 
                                     font=("Malgun Gothic", self.font_size_var.get()), relief="solid", borderwidth=1)
        scrollbar = ttk.Scrollbar(result_frame, command=self.manual_result.yview)
        self.manual_result.configure(yscrollcommand=scrollbar.set)
        
        scrollbar.pack(side="right", fill="y")
        self.manual_result.pack(side="left", fill="both", expand=True)
        self.manual_result.config(state="disabled")
        
        # --- [4. 이벤트 바인딩] ---
        self.root.protocol('WM_DELETE_WINDOW', self.minimize_to_tray)
        self.root.bind("<Unmap>", self.on_minimize)
        
        self.register_hotkey()

    def update_font_size(self, event=None):
        new_size = self.font_size_var.get()
        self.manual_result.config(font=("Malgun Gothic", new_size))

    def register_hotkey(self):
        if self.hotkey_hook is not None:
            try:
                keyboard.remove_hotkey(self.hotkey_hook)
            except Exception:
                pass
        try:
            self.hotkey_hook = keyboard.add_hotkey(self.current_hotkey, lambda: self.root.after(0, self.process_translation), suppress=True)
        except Exception as e:
            messagebox.showerror("오류", f"단축키 등록 실패: {e}")

    def update_hotkey(self):
        mod = self.modifier_combo.get()
        key = self.key_entry.get().strip().lower()
        
        if not key:
            messagebox.showwarning("경고", "조합할 알파벳이나 숫자를 입력해 주세요.")
            return
            
        self.current_hotkey = f"{mod}+{key}"
        self.register_hotkey()
        messagebox.showinfo("완료", f"단축키가 '{self.current_hotkey}'(으)로 변경되었습니다.")

    def get_detailed_translation(self, text):
        src_code = self.lang_map.get(self.src_lang.get(), "auto")
        tgt_code = self.lang_map.get(self.tgt_lang.get(), "ko")
        
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl={src_code}&tl={tgt_code}&dt=t&dt=bd&q={urllib.parse.quote(text)}"
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        
        try:
            with urllib.request.urlopen(req) as response:
                data = json.loads(response.read().decode('utf-8'))
                
                main_trans = "".join([sentence[0] for sentence in data[0] if isinstance(sentence, list) and sentence[0]])
                
                dict_text = ""
                if len(data) > 1 and data[1]:
                    for pos_group in data[1]:
                        part_of_speech = pos_group[0]
                        dict_text += f"\n\n{part_of_speech}:\n"
                        
                        if len(pos_group) > 2 and pos_group[2]:
                            for meaning_group in pos_group[2]:
                                kor_meaning = meaning_group[0]
                                eng_synonyms = ", ".join(meaning_group[1])
                                dict_text += f"  {kor_meaning} ({eng_synonyms})\n"
                        else:
                            simple_meanings = ", ".join(pos_group[1])
                            dict_text += f"  {simple_meanings}\n"
                
                return main_trans + dict_text.rstrip()
        except Exception as e:
            return f"번역 데이터를 불러오지 못했습니다: {e}"

    def manual_translate(self):
        text = self.manual_entry.get().strip()
        if not text: return
        
        translated_text = self.get_detailed_translation(text)
        
        self.manual_result.config(state="normal")
        self.manual_result.delete("1.0", "end")
        self.manual_result.insert("end", translated_text)
        self.manual_result.config(state="disabled")

    # --- [핵심 수정 부분: 단축키 풀림 현상 원천 차단] ---
    def process_translation(self):
        # 1. 복사 신호(send)를 보낼 때 OS 단축키 훅이 풀리는 것을 방지하기 위해 잠시 해제
        if self.hotkey_hook is not None:
            try: keyboard.remove_hotkey(self.hotkey_hook)
            except Exception: pass
            self.hotkey_hook = None

        # 2. 물리적 키보드의 'Ctrl' 등이 계속 눌려있어 복사가 씹히는 것을 방지
        try:
            keyboard.release('ctrl')
            keyboard.release('shift')
            keyboard.release('alt')
        except: pass

        # 3. 안전한 상태에서 복사(Ctrl+C) 명령 전송
        keyboard.send('ctrl+c')
        time.sleep(0.15) # 클립보드에 담길 시간을 조금 더 넉넉히 줌
        
        # 4. 복사가 끝난 즉시 단축키를 새롭게 다시 꽉 잡아줌 (재등록)
        self.register_hotkey()

        # 5. 번역 진행
        selected_text = pyperclip.paste().strip()
        if not selected_text: return

        translated_text = self.get_detailed_translation(selected_text)
        self.show_popup(selected_text, translated_text)

    def show_popup(self, original, translated):
        if self.popup and self.popup.winfo_exists():
            self.popup.destroy()

        self.popup = tk.Toplevel(self.root)
        self.popup.attributes("-topmost", True)
        self.popup.overrideredirect(True) 
        self.popup.configure(bg="#f0f0f0", highlightbackground="#c0c0c0", highlightthickness=1)

        header = tk.Frame(self.popup, bg="#e4e4e4", height=24)
        header.pack(fill="x")
        header.pack_propagate(False) 

        close_btn = tk.Label(header, text="✖", bg="#e4e4e4", fg="#ff4444", font=("Arial", 12, "bold"), cursor="hand2")
        close_btn.pack(side="left", padx=8)
        
        close_btn.bind("<Button-1>", lambda e: self.popup.destroy())
        close_btn.bind("<Enter>", lambda e: close_btn.config(fg="#cc0000"))
        close_btn.bind("<Leave>", lambda e: close_btn.config(fg="#ff4444"))

        info_lbl = tk.Label(header, text=f"Google 번역 ({self.tgt_lang.get()})", bg="#e4e4e4", fg="#777", font=("Malgun Gothic", 8))
        info_lbl.pack(side="left")

        search_btn = tk.Label(header, text="🔍 웹 검색", bg="#e4e4e4", fg="#555", font=("Malgun Gothic", 8), cursor="hand2")
        search_btn.pack(side="right", padx=8)
        search_btn.bind("<Button-1>", lambda e: webbrowser.open(f"https://www.google.com/search?q={original}"))

        content_frame = tk.Frame(self.popup, bg="#f0f0f0")
        content_frame.pack(fill="both", expand=True, padx=10, pady=10)

        line_count = translated.count('\n') + 4
        calc_height = min(max(line_count, 5), 18)
        
        current_size = self.font_size_var.get()

        text_box = tk.Text(content_frame, wrap="word", bg="#f0f0f0", relief="flat", 
                           font=("Malgun Gothic", current_size), width=45, height=calc_height)
        
        scrollbar = ttk.Scrollbar(content_frame, command=text_box.yview)
        text_box.configure(yscrollcommand=scrollbar.set)
        
        scrollbar.pack(side="right", fill="y")
        text_box.pack(side="left", fill="both", expand=True)

        text_box.insert("end", f"{original}\n\n", "original_style")
        text_box.insert("end", f"{translated}", "translated_style")
        
        text_box.tag_config("original_style", foreground="#888888", font=("Malgun Gothic", max(8, current_size - 1)))
        text_box.tag_config("translated_style", foreground="#111111")
        text_box.config(state="disabled") 

        def start_move(event):
            self.popup._drag_start_x = event.x_root
            self.popup._drag_start_y = event.y_root

        def do_move(event):
            dx = event.x_root - self.popup._drag_start_x
            dy = event.y_root - self.popup._drag_start_y
            new_x = self.popup.winfo_x() + dx
            new_y = self.popup.winfo_y() + dy
            self.popup.geometry(f"+{new_x}+{new_y}")
            self.popup._drag_start_x = event.x_root
            self.popup._drag_start_y = event.y_root

        header.bind("<ButtonPress-1>", start_move)
        header.bind("<B1-Motion>", do_move)
        info_lbl.bind("<ButtonPress-1>", start_move)
        info_lbl.bind("<B1-Motion>", do_move)

        size_grip = tk.Label(self.popup, text=" ◢ ", fg="#999", bg="#f0f0f0", cursor="bottom_right_corner")
        size_grip.place(relx=1.0, rely=1.0, anchor="se")

        def start_resize(event):
            self.popup._resize_start_x = event.x_root
            self.popup._resize_start_y = event.y_root
            self.popup._resize_start_w = self.popup.winfo_width()
            self.popup._resize_start_h = self.popup.winfo_height()

        def do_resize(event):
            dx = event.x_root - self.popup._resize_start_x
            dy = event.y_root - self.popup._resize_start_y
            new_w = max(250, self.popup._resize_start_w + dx)
            new_h = max(100, self.popup._resize_start_h + dy)
            self.popup.geometry(f"{new_w}x{new_h}")

        size_grip.bind("<ButtonPress-1>", start_resize)
        size_grip.bind("<B1-Motion>", do_resize)

        self.popup.update_idletasks()
        x = self.root.winfo_pointerx() + 15
        y = self.root.winfo_pointery() + 15
        self.popup.geometry(f"+{x}+{y}")

    def create_image(self):
        image = Image.new('RGB', (64, 64), color=(41, 128, 185))
        draw = ImageDraw.Draw(image)
        draw.rectangle((16, 16, 48, 48), fill=(255, 255, 255))
        return image

    def on_minimize(self, event):
        if self.root.state() == 'iconic':
            self.minimize_to_tray()

    def minimize_to_tray(self):
        self.root.withdraw()
        
        menu = pystray.Menu(
            pystray.MenuItem("설정 열기", self.restore_window),
            pystray.MenuItem("종료", self.quit_app)
        )
        self.icon = pystray.Icon("Translator", self.create_image(), "컴팩트 번역기", menu)
        threading.Thread(target=self.icon.run, daemon=True).start()

    def restore_window(self, icon, item):
        self.icon.stop()
        self.root.after(0, self.root.deiconify)

    def quit_app(self, icon, item):
        self.icon.stop()
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = CompactTranslator(root)
    root.mainloop()