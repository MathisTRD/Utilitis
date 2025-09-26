import tkinter as tk
from tkinter import messagebox
from threading import Thread
import sys
import os
import traceback

# Import main logic from main.py
import main

# Minimal dark theme colors
BG = '#23272A'  # Discord dark grey
FG = '#F3F3F3'  # Light text
BTN_BG = '#2C2F33'
BTN_FG = FG
ENTRY_BG = '#2C2F33'
ENTRY_FG = FG

class Mp3DownloaderGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('MP3 Downloader')
        self.configure(bg=BG)
        self.geometry('500x320')
        self.resizable(False, False)

        # Modern flat style
        self.container = tk.Frame(self, bg=BG)
        self.container.pack(expand=True, fill='both')

        tk.Label(self.container, text='YouTube URL', bg=BG, fg=FG, font=('Segoe UI', 14, 'bold')).pack(pady=(36, 10))
        self.url_entry = tk.Entry(self.container, bg=ENTRY_BG, fg=ENTRY_FG, insertbackground=FG, font=('Segoe UI', 13), width=40, borderwidth=0, relief='flat', highlightthickness=2, highlightbackground='#444', highlightcolor='#8c7bb6')
        self.url_entry.pack(pady=(0, 24), ipady=8)
        self.url_entry.focus()

        self.download_btn = tk.Button(self.container, text='Download MP3', command=self.start_download, bg='#8c7bb6', fg=BTN_FG, font=('Segoe UI', 13, 'bold'), activebackground='#6c5b99', activeforeground=FG, borderwidth=0, padx=16, pady=10, cursor='hand2')
        self.download_btn.pack(pady=(0, 24))

        self.status_label = tk.Label(self.container, text='', bg=BG, fg=FG, font=('Segoe UI', 12))
        self.status_label.pack(pady=(0, 10))

        # Rectangular progress bar
        self.progressbar = tk.Canvas(self.container, width=400, height=22, bg=BG, highlightthickness=0, bd=0)
        self.progressbar.pack(pady=(10, 0))
        # Background bar
        self.progressbar.create_rectangle(0, 0, 400, 22, fill='#2C2F33', outline='', width=0)
        # Foreground bar
        self.progress_rect = self.progressbar.create_rectangle(0, 0, 0, 22, fill='#8c7bb6', outline='', width=0)

        self.animating = False
        self.animation_step = 0

    def start_download(self):
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showerror('Error', 'Please enter a YouTube video or playlist URL.')
            return
        self.download_btn.config(state='disabled')
        self.status_label.config(text='Downloading...')
        self.status_label.config(fg=FG)
        self.animating = True
        self.animation_step = 0
        self.set_progress(0)
        self.animate_status()
        Thread(target=self.download_thread, args=(url,), daemon=True).start()
    def set_progress(self, percent):
        percent = max(0, min(100, percent))
        bar_width = int(400 * percent / 100)
        self.progressbar.coords(self.progress_rect, 0, 0, bar_width, 22)

    def download_thread(self, url):
        def progress_callback(percent):
            self.status_label.after(0, lambda: self.set_progress(percent))
        try:
            main.main(url, progress_callback=progress_callback)
            self.animating = False
            self.status_label.after(0, self.show_complete)
        except Exception as e:
            self.animating = False
            traceback.print_exc()
            self.status_label.after(0, lambda: self.status_label.config(text='Error occurred.', fg='#FF5555'))
            messagebox.showerror('Error', f'An error occurred:\n{e}')
        finally:
            self.download_btn.config(state='normal')

    def animate_status(self):
        if not self.animating:
            return
        dots = '.' * (self.animation_step % 4)
        self.status_label.config(text=f'Downloading{dots}', fg=FG)
        self.animation_step += 1
        self.status_label.after(400, self.animate_status)

    def show_complete(self):
        self.status_label.config(text='✔ Download complete!', fg='#43FF43', font=('Segoe UI', 12, 'bold'))

def run_gui():
    app = Mp3DownloaderGUI()
    app.mainloop()

if __name__ == '__main__':
    run_gui()
