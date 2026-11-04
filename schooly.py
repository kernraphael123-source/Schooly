"""
Schooly – ein schwebendes Dark-Mode-Chat-Overlay im Claude-Look mit Gemini-API.
Wenn ein API-Key aufgebraucht ist (Quota/429), wird automatisch der nächste aktiviert.

Installation:   pip install requests keyboard
Start:          python gemini_overlay.py
Hotkey:         Strg+Alt+Leertaste blendet das Overlay ein/aus (änderbar in den Einstellungen)
"""
import json
import os
import queue
import re
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox

import requests

try:
    import keyboard  # globaler Hotkey (optional)
except ImportError:
    keyboard = None

# Als .exe (PyInstaller) liegt die config.json neben der exe, sonst neben dem Skript
if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
DEFAULT_CONFIG = {
    "keys": [],
    "active": 0,
    "model": "gemini-3.8-flash",
    "auto_rotate": True,
    "cooldown_min": 60,
    "hotkey": "ctrl+alt+space",
    "system_prompt": "Du bist Schooly, ein hilfreicher Assistent. Antworte in der Sprache des Nutzers, klar und präzise.",
}

# Claude-ähnliche Dark-Mode-Farben
BG = "#262624"
BG_USER = "#3A3936"
BG_HEADER = "#1F1E1D"
BG_INPUT = "#30302E"
BG_CODE = "#1B1A19"
FG = "#E8E6DC"
FG_MUTED = "#9C9A90"
ACCENT = "#D97757"
BORDER = "#3F3E3B"
FONT = ("Segoe UI", 10)
FONT_SERIF = ("Georgia", 11)
FONT_MONO = ("Consolas", 10)


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg.update(json.load(f))
        except Exception:
            pass
    # Abgeschaltete Alt-Modelle automatisch auf das aktuelle Standardmodell umstellen
    if cfg.get("model") in ("gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash"):
        cfg["model"] = DEFAULT_CONFIG["model"]
        try:
            save_config(cfg)
        except Exception:
            pass
    return cfg


def save_config(cfg):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


def dark_entry(parent, **kw):
    return tk.Entry(parent, bg=BG_INPUT, fg=FG, insertbackground=FG, relief="flat", bd=0,
                    highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT, **kw)


def dark_titlebar(win):
    """Dunkle Titelleiste unter Windows 10/11 (best effort)."""
    try:
        import ctypes
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        val = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(val), ctypes.sizeof(val))
    except Exception:
        pass


class KeyManager:
    """Verwaltet die Keys und merkt sich, welche gerade erschöpft sind."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.exhausted = {}  # index -> Zeitpunkt

    @property
    def keys(self):
        return [k for k in self.cfg["keys"] if k.strip()]

    def usable(self, i):
        t = self.exhausted.get(i)
        if t is None:
            return True
        if time.time() - t > self.cfg["cooldown_min"] * 60:
            del self.exhausted[i]
            return True
        return False

    def pick(self):
        """Liefert den Index des nächsten nutzbaren Keys (beginnend beim aktiven)."""
        n = len(self.keys)
        if n == 0:
            return None
        start = self.cfg["active"] % n
        for off in range(n):
            i = (start + off) % n
            if self.usable(i):
                self.cfg["active"] = i
                return i
        return None

    def mark_exhausted(self, i):
        self.exhausted[i] = time.time()

    def manual_next(self):
        n = len(self.keys)
        if n:
            self.cfg["active"] = (self.cfg["active"] + 1) % n
            self.exhausted.pop(self.cfg["active"], None)


class Overlay:
    def __init__(self):
        self.cfg = load_config()
        self.km = KeyManager(self.cfg)
        self.history = []
        self.q = queue.Queue()
        self.busy = False
        self.visible = True

        self.root = tk.Tk()
        self.root.title("Schooly")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.97)
        self.root.configure(bg=BORDER)
        sw = self.root.winfo_screenwidth()
        self.root.geometry(f"460x640+{sw - 500}+60")
        self.root.minsize(340, 360)

        self.build_ui()
        self.update_status()
        self.root.after(300, self.focus_entry)
        self.root.after(50, self.poll)

        if keyboard:
            try:
                keyboard.add_hotkey(self.cfg["hotkey"], lambda: self.root.after(0, self.toggle))
            except Exception as e:
                self.notice(f"Hotkey konnte nicht gesetzt werden: {e}")
        if not self.km.keys:
            self.root.after(300, self.open_settings)

    # ---------- UI ----------
    def build_ui(self):
        outer = tk.Frame(self.root, bg=BG)
        outer.pack(fill="both", expand=True, padx=1, pady=1)

        # Header (Drag-Bereich)
        header = tk.Frame(outer, bg=BG_HEADER, height=44)
        header.pack(fill="x")
        header.pack_propagate(False)
        header.bind("<ButtonPress-1>", self.drag_start)
        header.bind("<B1-Motion>", self.drag_move)

        star = tk.Label(header, text="✻", fg=ACCENT, bg=BG_HEADER, font=("Segoe UI", 16))
        star.pack(side="left", padx=(12, 4))
        star.bind("<ButtonPress-1>", self.drag_start)
        star.bind("<B1-Motion>", self.drag_move)

        title_box = tk.Frame(header, bg=BG_HEADER)
        title_box.pack(side="left")
        title_box.bind("<ButtonPress-1>", self.drag_start)
        title_box.bind("<B1-Motion>", self.drag_move)
        tk.Label(title_box, text="Schooly", fg=FG, bg=BG_HEADER, font=("Georgia", 12, "bold")).pack(anchor="w")
        self.status = tk.Label(title_box, text="", fg=FG_MUTED, bg=BG_HEADER, font=("Segoe UI", 8))
        self.status.pack(anchor="w")

        for text, cmd in [("✕", self.root.destroy), ("–", self.toggle), ("⚙", self.open_settings),
                          ("⌫", self.clear_chat), ("⟳", self.manual_switch)]:
            b = tk.Label(header, text=text, fg=FG_MUTED, bg=BG_HEADER, font=("Segoe UI", 12), cursor="hand2", padx=7)
            b.pack(side="right")
            b.bind("<Button-1>", lambda e, c=cmd: c())
            b.bind("<Enter>", lambda e, w=b: w.config(fg=ACCENT))
            b.bind("<Leave>", lambda e, w=b: w.config(fg=FG_MUTED))

        # Chatbereich
        body = tk.Frame(outer, bg=BG)
        body.pack(fill="both", expand=True)
        self.text = tk.Text(body, bg=BG, fg=FG, font=FONT_SERIF, wrap="word", height=10, width=10, bd=0, highlightthickness=0,
                            padx=14, pady=10, spacing1=2, spacing3=4, state="disabled", cursor="arrow")
        sb = tk.Scrollbar(body, command=self.text.yview, width=8, bd=0, relief="flat",
                          bg=BG_HEADER, troughcolor=BG, activebackground=BORDER, highlightthickness=0)
        self.text.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)
        self.text.tag_configure("user", background=BG_USER, lmargin1=10, lmargin2=10, rmargin=10,
                                spacing1=6, spacing3=6, font=FONT_SERIF)
        self.text.tag_configure("bold", font=("Georgia", 11, "bold"))
        self.text.tag_configure("code", font=FONT_MONO, background=BG_USER)
        self.text.tag_configure("codeblock", font=FONT_MONO, background=BG_CODE, lmargin1=12, lmargin2=12,
                                spacing1=4, spacing3=4)
        self.text.tag_configure("notice", foreground=ACCENT, font=("Segoe UI", 9, "italic"))
        self.text.tag_configure("error", foreground="#E5736A", font=("Segoe UI", 9))
        self.text.tag_configure("label", foreground=ACCENT, font=("Segoe UI", 8, "bold"))
        self.text.tag_configure("welcome", foreground=FG_MUTED, font=("Georgia", 11, "italic"))
        self.text.configure(state="normal")
        self.text.insert("end", "Wie kann ich dir helfen?\n", "welcome")
        self.text.configure(state="disabled")

        # Eingabe
        inp = tk.Frame(outer, bg=BG, padx=12, pady=10)
        inp.pack(fill="x", side="bottom", before=body)
        box = tk.Frame(inp, bg=BORDER, padx=1, pady=1)
        box.pack(fill="x")
        inner = tk.Frame(box, bg=BG_INPUT)
        inner.pack(fill="x")
        self.entry = tk.Text(inner, height=3, bg=BG_INPUT, fg=FG, font=FONT, bd=0, highlightthickness=0,
                             wrap="word", padx=10, pady=8, insertbackground=FG)
        self.entry.pack(side="left", fill="x", expand=True)
        self.send_btn = tk.Label(inner, text="↑", bg=ACCENT, fg="white", font=("Segoe UI", 13, "bold"),
                                 width=3, cursor="hand2")
        self.send_btn.pack(side="right", padx=8, pady=8)
        self.send_btn.bind("<Button-1>", lambda e: self.send())
        self.entry.bind("<Return>", self.on_enter)
        self.entry.bind("<Button-1>", lambda e: self.focus_entry())
        self.entry.focus_set()

        # Resize-Griff
        grip = tk.Label(outer, text="◢", fg=BORDER, bg=BG, font=("Segoe UI", 9))
        for cur in ("size_nw_se", "bottom_right_corner", "sizing"):
            try:
                grip.config(cursor=cur)
                break
            except tk.TclError:
                continue
        grip.place(relx=1.0, rely=1.0, anchor="se")
        grip.bind("<B1-Motion>", self.resize)

    def focus_entry(self):
        try:
            self.root.focus_force()
            self.entry.focus_set()
        except tk.TclError:
            pass

    def drag_start(self, e):
        self._dx, self._dy = e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y()

    def drag_move(self, e):
        self.root.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def resize(self, e):
        w = max(340, e.x_root - self.root.winfo_x())
        h = max(360, e.y_root - self.root.winfo_y())
        self.root.geometry(f"{w}x{h}")

    def toggle(self):
        if self.visible:
            self.root.withdraw()
        else:
            self.root.deiconify()
            self.root.attributes("-topmost", True)
            self.root.focus_force()
            self.entry.focus_set()
        self.visible = not self.visible

    def update_status(self):
        n = len(self.km.keys)
        if n == 0:
            self.status.config(text="kein API-Key – ⚙ öffnen")
            return
        i = self.cfg["active"] % n
        mode = "Auto" if self.cfg["auto_rotate"] else "manuell"
        flag = " (erschöpft)" if not self.km.usable(i) else ""
        self.status.config(text=f"Key {i + 1}/{n}{flag} · {self.cfg['model']} · {mode}")

    # ---------- Textausgabe ----------
    def append(self, s, tag=None):
        self.text.configure(state="normal")
        self.text.insert("end", s, tag)
        self.text.configure(state="disabled")
        self.text.see("end")

    def notice(self, s):
        self.append(f"\n{s}\n", "notice")

    def render_markdown(self, raw):
        """Rendert fertigen Text mit einfachem Markdown (Codeblöcke, **fett**, `code`)."""
        parts = raw.split("```")
        for idx, part in enumerate(parts):
            if idx % 2 == 1:
                lines = part.split("\n", 1)
                code = lines[1] if len(lines) > 1 else lines[0]
                self.text.insert("end", code.strip("\n") + "\n", "codeblock")
            else:
                for tok in re.split(r"(\*\*.+?\*\*|`[^`\n]+`)", part):
                    if tok.startswith("**") and tok.endswith("**") and len(tok) > 4:
                        self.text.insert("end", tok[2:-2], "bold")
                    elif tok.startswith("`") and tok.endswith("`") and len(tok) > 2:
                        self.text.insert("end", tok[1:-1], "code")
                    else:
                        self.text.insert("end", tok)

    # ---------- Aktionen ----------
    def on_enter(self, e):
        if e.state & 0x0001:  # Shift+Enter = neue Zeile
            return None
        self.send()
        return "break"

    def send(self):
        if self.busy:
            return
        msg = self.entry.get("1.0", "end").strip()
        if not msg:
            return
        if not self.km.keys:
            self.open_settings()
            return
        self.entry.delete("1.0", "end")
        self.append("\nDu\n", "label")
        self.append(msg + "\n", "user")
        self.append("\nSchooly\n", "label")
        self.text.configure(state="normal")
        self.text.mark_set("ai_start", "end-1c")
        self.text.mark_gravity("ai_start", "left")
        self.text.configure(state="disabled")
        self.history.append({"role": "user", "parts": [{"text": msg}]})
        self.busy = True
        self.send_btn.config(bg=FG_MUTED)
        threading.Thread(target=self.worker, daemon=True).start()

    def clear_chat(self):
        if self.busy:
            return
        self.history.clear()
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("end", "Neuer Chat. Wie kann ich helfen?\n", "welcome")
        self.text.configure(state="disabled")

    def manual_switch(self):
        self.km.manual_next()
        save_config(self.cfg)
        self.update_status()

    # ---------- API-Worker ----------
    def worker(self):
        model = self.cfg["model"]
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:streamGenerateContent?alt=sse"
        body = {"contents": self.history}
        if self.cfg["system_prompt"].strip():
            body["systemInstruction"] = {"parts": [{"text": self.cfg["system_prompt"]}]}

        while True:
            idx = self.km.pick() if self.cfg["auto_rotate"] else (self.cfg["active"] % max(1, len(self.km.keys)))
            if idx is None:
                self.q.put(("error", "Alle Keys sind aktuell erschöpft. Warte etwas oder füge neue Keys hinzu."))
                return
            key = self.km.keys[idx]
            self.q.put(("status", None))
            try:
                r = requests.post(url, headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                                  json=body, stream=True, timeout=60)
            except requests.RequestException as e:
                self.q.put(("error", f"Netzwerkfehler: {e}"))
                return

            if r.status_code != 200:
                txt = r.text
                quota_like = (r.status_code in (429, 403) or "RESOURCE_EXHAUSTED" in txt
                              or "API_KEY_INVALID" in txt or "API key not valid" in txt)
                if quota_like and self.cfg["auto_rotate"]:
                    self.km.mark_exhausted(idx)
                    nxt = self.km.pick()
                    if nxt is None:
                        self.q.put(("error", f"Key {idx + 1} erschöpft und kein weiterer Key verfügbar."))
                        return
                    self.q.put(("notice", f"⟳ Key {idx + 1} aufgebraucht → wechsle zu Key {nxt + 1}"))
                    continue
                if r.status_code == 404:
                    self.q.put(("error", f"Modell \"{model}\" ist nicht (mehr) verfügbar. Öffne ⚙ und wähle "
                                         f"über \"Modelle laden\" ein aktuelles Modell.\n{txt[:200]}"))
                    return
                self.q.put(("error", f"API-Fehler {r.status_code}: {txt[:300]}"))
                return

            r.encoding = "utf-8"
            full = ""
            try:
                for line in r.iter_lines(decode_unicode=True):
                    if not line or not line.startswith("data:"):
                        continue
                    try:
                        data = json.loads(line[5:].strip())
                    except json.JSONDecodeError:
                        continue
                    if "promptFeedback" in data and data["promptFeedback"].get("blockReason"):
                        self.q.put(("error", f"Blockiert: {data['promptFeedback']['blockReason']}"))
                        return
                    for cand in data.get("candidates", []):
                        for p in cand.get("content", {}).get("parts", []):
                            t = p.get("text", "")
                            if t and not p.get("thought"):
                                full += t
                                self.q.put(("chunk", t))
            except requests.RequestException as e:
                self.q.put(("error", f"Stream unterbrochen: {e}"))
                return
            self.q.put(("done", full))
            return

    def poll(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "chunk":
                    self.append(val)
                elif kind == "notice":
                    self.notice(val)
                elif kind == "status":
                    self.update_status()
                elif kind == "error":
                    self.append(f"\n⚠ {val}\n", "error")
                    if self.history and self.history[-1]["role"] == "user":
                        self.history.pop()
                    self.finish()
                elif kind == "done":
                    self.history.append({"role": "model", "parts": [{"text": val}]})
                    # Rohtext durch formatierte Version ersetzen
                    self.text.configure(state="normal")
                    self.text.delete("ai_start", "end-1c")
                    self.render_markdown(val)
                    self.text.configure(state="disabled")
                    self.text.see("end")
                    self.finish()
        except queue.Empty:
            pass
        self.root.after(50, self.poll)

    def finish(self):
        self.busy = False
        self.send_btn.config(bg=ACCENT)
        self.update_status()
        save_config(self.cfg)

    # ---------- Einstellungen ----------
    def open_settings(self):
        w = tk.Toplevel(self.root)
        w.title("Einstellungen")
        w.configure(bg=BG, padx=16, pady=14)
        w.attributes("-topmost", True)
        w.geometry("+%d+%d" % (self.root.winfo_x() - 20, self.root.winfo_y() + 50))
        dark_titlebar(w)

        def label(t):
            tk.Label(w, text=t, bg=BG, fg=FG, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(8, 2))

        label("Gemini API-Keys (einer pro Zeile, Reihenfolge = Priorität)")
        keys_box = tk.Text(w, height=6, width=52, font=FONT_MONO, bd=0, relief="flat", highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT, bg=BG_INPUT, fg=FG, insertbackground=FG)
        keys_box.pack()
        keys_box.insert("1.0", "\n".join(self.cfg["keys"]))

        label("Modell")
        model_var = tk.StringVar(value=self.cfg["model"])
        row = tk.Frame(w, bg=BG)
        row.pack(anchor="w", fill="x")
        dark_entry(row, textvariable=model_var, width=30, font=FONT).pack(side="left")
        load_btn = tk.Label(row, text="Modelle laden", bg=BG_INPUT, fg=FG, font=("Segoe UI", 9),
                            padx=10, pady=3, cursor="hand2")
        load_btn.pack(side="left", padx=(8, 0))
        model_status = tk.Label(w, text="", bg=BG, fg=FG_MUTED, font=("Segoe UI", 8))
        model_status.pack(anchor="w")
        model_list = tk.Listbox(w, height=5, bg=BG_INPUT, fg=FG, selectbackground=ACCENT, selectforeground="white",
                                relief="flat", bd=0, highlightthickness=1, highlightbackground=BORDER,
                                font=FONT_MONO, exportselection=False)

        def pick_model(_e=None):
            sel = model_list.curselection()
            if sel:
                model_var.set(model_list.get(sel[0]))

        model_list.bind("<<ListboxSelect>>", pick_model)

        def load_models(_e=None):
            ks = [k.strip() for k in keys_box.get("1.0", "end").splitlines() if k.strip()]
            if not ks:
                model_status.config(text="Erst oben einen API-Key eintragen.", fg="#E5736A")
                return
            model_status.config(text="Lade …", fg=FG_MUTED)
            w.update_idletasks()
            try:
                r = requests.get("https://generativelanguage.googleapis.com/v1beta/models",
                                 params={"pageSize": 200}, headers={"x-goog-api-key": ks[0]}, timeout=15)
                r.raise_for_status()
                names = []
                for m in r.json().get("models", []):
                    name = m.get("name", "").replace("models/", "")
                    if (name.startswith("gemini") and "generateContent" in m.get("supportedGenerationMethods", [])
                            and not any(x in name for x in ("tts", "live", "image", "embedding", "audio",
                                                              "transcribe", "omni"))):
                        names.append(name)
            except Exception as ex:
                model_status.config(text=f"Fehler: {ex}"[:90], fg="#E5736A")
                return
            names.sort(reverse=True)
            model_list.delete(0, "end")
            for n in names:
                model_list.insert("end", n)
            if not model_list.winfo_ismapped():
                model_list.pack(fill="x", after=model_status)
            model_status.config(text=f"{len(names)} Modelle gefunden – anklicken zum Übernehmen", fg=FG_MUTED)

        load_btn.bind("<Button-1>", load_models)

        auto_var = tk.BooleanVar(value=self.cfg["auto_rotate"])
        tk.Checkbutton(w, text="Automatisch zum nächsten Key wechseln, wenn einer aufgebraucht ist",
                       variable=auto_var, bg=BG, fg=FG, activebackground=BG, activeforeground=FG, selectcolor=BG_INPUT, font=FONT).pack(anchor="w", pady=(10, 0))

        label("Erschöpfte Keys wieder versuchen nach (Minuten)")
        cd_var = tk.StringVar(value=str(self.cfg["cooldown_min"]))
        dark_entry(w, textvariable=cd_var, width=8, font=FONT).pack(anchor="w")

        label("Hotkey (Neustart nötig)")
        hk_var = tk.StringVar(value=self.cfg["hotkey"])
        dark_entry(w, textvariable=hk_var, width=24, font=FONT).pack(anchor="w")

        label("System-Prompt")
        sp = tk.Text(w, height=3, width=52, font=FONT, bd=0, relief="flat", highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT, bg=BG_INPUT, fg=FG, insertbackground=FG, wrap="word")
        sp.pack()
        sp.insert("1.0", self.cfg["system_prompt"])

        def save():
            keys = [k.strip() for k in keys_box.get("1.0", "end").splitlines() if k.strip()]
            try:
                cd = max(1, int(cd_var.get()))
            except ValueError:
                messagebox.showerror("Fehler", "Minuten müssen eine Zahl sein.", parent=w)
                return
            self.cfg.update(keys=keys, model=model_var.get().strip() or DEFAULT_CONFIG["model"],
                            auto_rotate=auto_var.get(), cooldown_min=cd, hotkey=hk_var.get().strip(),
                            system_prompt=sp.get("1.0", "end").strip())
            self.cfg["active"] = 0 if not keys else self.cfg["active"] % len(keys)
            self.km.exhausted.clear()
            save_config(self.cfg)
            self.update_status()
            w.destroy()

        btn = tk.Label(w, text="Speichern", bg=ACCENT, fg="white", font=("Segoe UI", 10, "bold"),
                       padx=18, pady=6, cursor="hand2")
        btn.pack(anchor="e", pady=(14, 0))
        btn.bind("<Button-1>", lambda e: save())

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    Overlay().run()
