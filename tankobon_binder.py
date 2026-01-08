import os
import zipfile
import re
import threading
import io
import json
import tkinter as tk
from PIL import Image, ImageTk
import customtkinter as ctk
from tkinter import filedialog, messagebox

# --- CONFIGURATION ---
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("dark-blue")
STATE_FILE = "app_state.json"

# --- CONSTANTS FOR SYMMETRY ---
BTN_W = 130
BTN_H = 32


class ChapterAccordion(ctk.CTkFrame):
    def __init__(self, parent, chapter_filename, zip_path, image_list, font):
        super().__init__(parent, fg_color="transparent")
        self.is_expanded = False
        self.has_loaded_content = False
        self.chapter_name = chapter_filename
        self.zip_path = zip_path
        self.image_list = image_list
        self.ui_font = font
        self.open_image_widgets = {}

        self.toggle_btn = ctk.CTkButton(
            self,
            text=f"▶  {self.chapter_name}",
            command=self.toggle,
            fg_color="#2B2B2B",
            hover_color="#3A3A3A",
            anchor="w",
            height=30,
            font=self.ui_font,
        )
        self.toggle_btn.pack(fill="x", pady=(0, 2))
        self.content_frame = ctk.CTkFrame(self, fg_color="#1e1e1e")

    def toggle(self):
        if self.is_expanded:
            self.content_frame.pack_forget()
            self.toggle_btn.configure(text=f"▶  {self.chapter_name}")
        else:
            self.content_frame.pack(fill="x", padx=10)
            self.toggle_btn.configure(text=f"▼  {self.chapter_name}")
            if not self.has_loaded_content:
                self.load_page_buttons()
                self.has_loaded_content = True
        self.is_expanded = not self.is_expanded

    def load_page_buttons(self):
        if not self.image_list:
            ctk.CTkLabel(
                self.content_frame,
                text="(No images found)",
                text_color="gray",
                font=self.ui_font,
            ).pack(pady=5)
            return

        # Define the "Sharp" font locally
        sharp_font = ctk.CTkFont(family="Consolas", size=11)

        for img_name in self.image_list:
            row_frame = ctk.CTkFrame(self.content_frame, fg_color="transparent")
            row_frame.pack(fill="x", pady=1)
            btn = ctk.CTkButton(
                row_frame,
                text=f"📄 {os.path.basename(img_name)}",
                command=lambda r=row_frame, i=img_name: self.toggle_image_inline(r, i),
                fg_color="transparent",
                hover_color="#333333",
                anchor="w",
                height=24,
                font=sharp_font,
            )
            btn.pack(fill="x", padx=5)

    def toggle_image_inline(self, row_frame, img_path):
        if img_path in self.open_image_widgets:
            self.open_image_widgets[img_path].destroy()
            del self.open_image_widgets[img_path]
            return
        try:
            with zipfile.ZipFile(self.zip_path, "r") as z:
                img_data = z.read(img_path)
            pil_image = Image.open(io.BytesIO(img_data))
            w, h = pil_image.size
            aspect = w / h
            target_w = 200  # Preview image size
            target_h = int(target_w / aspect)
            ctk_img = ctk.CTkImage(
                light_image=pil_image, dark_image=pil_image, size=(target_w, target_h)
            )
            img_label = ctk.CTkLabel(row_frame, text="", image=ctk_img)
            img_label.pack(pady=5)
            self.open_image_widgets[img_path] = img_label
        except Exception as e:
            err_label = ctk.CTkLabel(
                row_frame, text=f"Error: {e}", text_color="red", font=self.ui_font
            )
            err_label.pack()
            self.open_image_widgets[img_path] = err_label


class TankobonBinder(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Tankobon Binder")
        self.geometry("1100x800")

        # --- SYMMETRIC FONT ---
        self.reg_font = ctk.CTkFont(family="Roboto", size=13)
        self.bold_font = ctk.CTkFont(family="Roboto", size=13, weight="bold")
        self.mono_font = ctk.CTkFont(family="Consolas", size=12)

        # Grid Config
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self.volume_entries = []
        self.active_accordions = []
        self.prefix_history = ["History..."]

        self.create_ui()
        self.protocol("WM_DELETE_WINDOW", self.save_state)
        # self.load_state() # Auto-load disabled

        # Initial schema update
        self.update_schema_preview()

    def create_ui(self):
        # 1. Header
        self.header_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.header_frame.grid(row=0, column=0, sticky="s", padx=20, pady=(20, 10))
        ctk.CTkLabel(
            self.header_frame,
            text="TANKOBON BINDER",
            font=ctk.CTkFont(family="Segoe UI Black", size=32, weight="bold"),
            text_color="#E0E0E0",
        ).pack(side="left")

        # 2. Settings
        self.settings_frame = ctk.CTkFrame(self)
        self.settings_frame.grid(row=1, column=0, sticky="ew", padx=20, pady=5)

        # Dummy column to push generator bar to full width
        self.settings_frame.grid_columnconfigure(3, weight=1)

        ctk.CTkLabel(
            self.settings_frame, text="Source Folder:", font=self.bold_font
        ).grid(row=0, column=0, padx=15, pady=15, sticky="w")
        self.source_entry = ctk.CTkEntry(
            self.settings_frame,
            placeholder_text="Path to folder...",
            font=self.reg_font,
            width=500,
        )
        self.source_entry.grid(row=0, column=1, padx=(0, 10), pady=15, sticky="w")

        ctk.CTkButton(
            self.settings_frame,
            text="Browse",
            width=BTN_W,
            height=BTN_H,
            command=self.browse_folder,
            font=self.reg_font,
        ).grid(row=0, column=2, padx=5, pady=15, sticky="w")

        ctk.CTkLabel(
            self.settings_frame, text="Output Prefix:", font=self.bold_font
        ).grid(row=1, column=0, padx=15, pady=(0, 15), sticky="w")

        self.prefix_box = ctk.CTkComboBox(
            self.settings_frame,
            values=self.prefix_history,
            command=self.on_history_select,
            width=500,
            height=BTN_H,
            font=self.reg_font,
            dropdown_font=self.mono_font,
        )
        self.prefix_box.grid(row=1, column=1, padx=(0, 10), pady=(0, 15), sticky="w")
        self.prefix_box._entry.bind("<KeyRelease>", self.update_schema_preview)

        # Generator
        self.gen_frame = ctk.CTkFrame(self.settings_frame, fg_color="transparent")
        self.gen_frame.grid(
            row=2, column=0, columnspan=4, sticky="ew", padx=15, pady=(0, 15)
        )

        ctk.CTkLabel(self.gen_frame, text="Quick Generate:", font=self.bold_font).pack(
            side="left", padx=(0, 10)
        )

        self.start_vol = ctk.CTkEntry(
            self.gen_frame, width=80, placeholder_text="Start Vol", font=self.reg_font
        )
        self.start_vol.pack(side="left", padx=5)

        self.end_vol = ctk.CTkEntry(
            self.gen_frame, width=80, placeholder_text="End Vol", font=self.reg_font
        )
        self.end_vol.pack(side="left", padx=5)

        self.start_ch = ctk.CTkEntry(
            self.gen_frame, width=80, placeholder_text="Start Ch", font=self.reg_font
        )
        self.start_ch.pack(side="left", padx=5)

        self.stop_ch = ctk.CTkEntry(
            self.gen_frame, width=80, placeholder_text="Limit Ch", font=self.reg_font
        )
        self.stop_ch.pack(side="left", padx=5)
        self.stop_ch.insert(0, "0")

        ctk.CTkButton(
            self.gen_frame,
            text="Generate List",
            command=self.auto_generate,
            fg_color="#2CC985",
            hover_color="#229A65",
            width=BTN_W,
            height=BTN_H,
            font=self.reg_font,
        ).pack(side="left", padx=5)

        # 3. Content Area
        self.content_area = ctk.CTkFrame(self, fg_color="transparent")
        self.content_area.grid(row=2, column=0, sticky="nsew", padx=20, pady=10)

        # --- LEFT SIDE: UNIFIED BOX ---
        self.left_box = ctk.CTkFrame(self.content_area)
        self.left_box.pack(side="left", fill="both", expand=True, padx=(0, 10))

        ctk.CTkLabel(
            self.left_box,
            text=" VOLUME DEFINITION",
            font=self.bold_font,
            fg_color="#7E7B7B",
            corner_radius=6,
        ).pack(fill="x", pady=(0, 5))

        self.list_frame = ctk.CTkScrollableFrame(self.left_box, fg_color="transparent")
        self.list_frame.pack(side="top", fill="both", expand=True, padx=5)

        self.btn_row_frame = ctk.CTkFrame(self.left_box, fg_color="transparent")
        self.btn_row_frame.pack(side="bottom", fill="x", pady=10)

        self.center_btn_wrapper = ctk.CTkFrame(
            self.btn_row_frame, fg_color="transparent"
        )
        self.center_btn_wrapper.pack()

        ctk.CTkButton(
            self.center_btn_wrapper,
            text="+ Add Row",
            command=self.add_row,
            width=BTN_W,
            height=BTN_H,
            font=self.reg_font,
        ).pack(side="left", padx=5)

        ctk.CTkButton(
            self.center_btn_wrapper,
            text="Clear List",
            command=self.clear_list,
            width=BTN_W,
            height=BTN_H,
            fg_color="#C0392B",
            hover_color="#922B21",
            font=self.reg_font,
        ).pack(side="left", padx=5)

        # --- RIGHT SIDE ---
        self.preview_frame = ctk.CTkFrame(self.content_area)
        self.preview_frame.pack(side="right", fill="both", expand=True)

        ctk.CTkLabel(
            self.preview_frame,
            text=" CONTENT PREVIEW ",
            font=self.bold_font,
            fg_color="#7E7B7B",
            corner_radius=6,
        ).pack(fill="x", pady=(0, 5))
        self.preview_container = ctk.CTkScrollableFrame(
            self.preview_frame, fg_color="transparent"
        )
        self.preview_container.pack(fill="both", expand=True, padx=5, pady=(0, 10))

        # 4. Footer
        self.footer = ctk.CTkFrame(self, height=60, fg_color="transparent")
        self.footer.grid(row=3, column=0, sticky="ew", padx=20, pady=20)

        # Left Controls
        self.ctrl_frame = ctk.CTkFrame(self.footer, fg_color="transparent")
        self.ctrl_frame.pack(side="left", fill="y")

        ctk.CTkButton(
            self.ctrl_frame,
            text="Load Previous",
            command=self.load_state,
            width=110,
            height=BTN_H,
            font=self.reg_font,
            fg_color="#555555",
            hover_color="#444444",
        ).pack(side="left", padx=(0, 5))

        ctk.CTkButton(
            self.ctrl_frame,
            text="Clear Cache",
            command=self.clear_cache,
            width=110,
            height=BTN_H,
            font=self.reg_font,
            fg_color="#C0392B",
            hover_color="#922B21",
        ).pack(side="left")

        # Right Controls
        self.btn_run = ctk.CTkButton(
            self.footer,
            text="▶ RUN BINDER",
            command=self.start_process_thread,
            width=BTN_W,
            height=BTN_H,
            font=self.bold_font,
        )
        self.btn_run.pack(side="right", fill="y")

        # --- MOVED: Naming Preview (Bottom Right, Left of Run Button) ---
        self.schema_frame = ctk.CTkFrame(
            self.footer, fg_color="#2B2B2B", corner_radius=6
        )
        self.schema_frame.pack(
            side="right", padx=20, pady=5
        )  # Padding separates it from run button

        ctk.CTkLabel(
            self.schema_frame,
            text="NAMING PREVIEW",
            font=ctk.CTkFont(family="Roboto", size=9, weight="bold"),
            text_color="gray",
        ).pack(anchor="w", padx=10, pady=(2, 0))

        self.lbl_schema = ctk.CTkLabel(
            self.schema_frame,
            text="...",
            font=self.mono_font,
            justify="left",
            text_color="#A0A0A0",
        )
        self.lbl_schema.pack(anchor="w", padx=10, pady=(0, 2))
        # ----------------------------------------------------------------

    # --- LOGIC ---
    def update_schema_preview(self, event=None):
        pfx = self.prefix_box.get()
        if not pfx:
            pfx = "[Prefix]"
        text = f"File: {pfx}01.cbz\nPage: v01_c001.0_001.jpg"
        self.lbl_schema.configure(text=text)

    def on_history_select(self, selection):
        self.update_schema_preview()

    def update_history(self, new_prefix):
        if not new_prefix or new_prefix.strip() == "":
            return
        temp_list = [p for p in self.prefix_history if p != new_prefix]
        temp_list.insert(0, new_prefix)
        self.prefix_history = temp_list[:5]
        self.prefix_box.configure(values=self.prefix_history)

    def browse_folder(self):
        d = filedialog.askdirectory()
        if d:
            self.source_entry.delete(0, "end")
            self.source_entry.insert(0, d)

    def add_row(self, vol="", ch=""):
        row = ctk.CTkFrame(self.list_frame)
        row.pack(fill="x", pady=2)
        ctk.CTkLabel(row, text="Vol:", font=self.reg_font).pack(side="left", padx=5)
        e1 = ctk.CTkEntry(row, width=50, font=self.reg_font)
        e1.pack(side="left")
        if vol:
            e1.insert(0, str(vol))
        ctk.CTkLabel(row, text="Start Ch:", font=self.reg_font).pack(
            side="left", padx=5
        )
        e2 = ctk.CTkEntry(row, width=50, font=self.reg_font)
        e2.pack(side="left")
        if ch:
            e2.insert(0, str(ch))

        ctk.CTkButton(
            row,
            text="×",
            width=30,
            fg_color="#C0392B",
            command=lambda: self.del_row(row),
            font=self.reg_font,
        ).pack(side="right", padx=5)
        ctk.CTkButton(
            row,
            text="👁",
            width=30,
            command=lambda: self.load_preview(e1.get(), e2.get()),
            font=self.reg_font,
        ).pack(side="right", padx=5)
        self.volume_entries.append((row, e1, e2))

    def del_row(self, r):
        self.volume_entries = [x for x in self.volume_entries if x[0] != r]
        r.destroy()

    def clear_list(self):
        for r in self.volume_entries:
            r[0].destroy()
        self.volume_entries = []

    def auto_generate(self):
        try:
            s, e, c = (
                int(self.start_vol.get()),
                int(self.end_vol.get()),
                int(self.start_ch.get()),
            )
            self.clear_list()
            for i in range(e - s + 1):
                self.add_row(s + i, c + (i * 4))
        except:
            messagebox.showerror("Error", "Invalid numbers")

    def save_state(self):
        d = {
            "source": self.source_entry.get(),
            "prefix": self.prefix_box.get(),
            "history": self.prefix_history,
            "rows": [(e1.get(), e2.get()) for _, e1, e2 in self.volume_entries],
        }
        try:
            json.dump(d, open(STATE_FILE, "w"))
        except:
            pass
        self.destroy()

    def load_state(self):
        if os.path.exists(STATE_FILE):
            try:
                d = json.load(open(STATE_FILE))
                self.source_entry.delete(0, "end")
                self.source_entry.insert(0, d.get("source", ""))

                saved_prefix = d.get("prefix", "")
                self.prefix_box.set(saved_prefix)

                loaded_hist = d.get("history", [])
                if loaded_hist:
                    self.prefix_history = loaded_hist
                    self.prefix_box.configure(values=self.prefix_history)

                self.clear_list()
                for v, c in d.get("rows", []):
                    self.add_row(v, c)

                self.update_schema_preview()
            except:
                pass

    def clear_cache(self):
        if os.path.exists(STATE_FILE):
            try:
                os.remove(STATE_FILE)
            except:
                pass

        self.prefix_history = []
        self.volume_entries = []

        self.source_entry.delete(0, "end")
        self.prefix_box.set("")
        self.prefix_box.configure(values=[])
        self.clear_list()
        self.update_schema_preview()

        messagebox.showinfo("Cleared", "Previous settings and cache have been wiped.")

    def load_preview(self, v, c):
        for w in self.preview_container.winfo_children():
            w.destroy()
        self.active_accordions.clear()
        threading.Thread(target=self._scan, args=(v, c), daemon=True).start()

    def _scan(self, v, c):
        src, pfx = self.source_entry.get(), self.prefix_box.get()
        if not src:
            return
        try:
            tv, ts = int(v), int(c)
        except:
            return

        v_defs = {
            int(e1.get()): int(e2.get())
            for _, e1, e2 in self.volume_entries
            if e1.get().isdigit()
        }
        vols = sorted(v_defs.keys())
        try:
            limit = v_defs[vols[vols.index(tv) + 1]]
        except:
            limit = (
                int(self.stop_ch.get())
                if self.stop_ch.get().isdigit() and int(self.stop_ch.get()) > 0
                else 9999
            )

        files = [
            f
            for f in os.listdir(src)
            if f.lower().endswith((".zip", ".cbz")) and not f.startswith(pfx)
        ]
        matches = [f for f in files if ts <= self.get_chapter_number(f) < limit]
        matches.sort(key=self.get_chapter_number)

        data = []
        for m in matches:
            try:
                with zipfile.ZipFile(os.path.join(src, m), "r") as z:
                    pgs = sorted(
                        [
                            x
                            for x in z.namelist()
                            if x.lower().endswith((".jpg", ".png", ".jpeg", ".webp"))
                        ]
                    )
                data.append({"name": m, "path": os.path.join(src, m), "pages": pgs})
            except:
                pass
        self.after(0, lambda: self._build_acc(data))

    def _build_acc(self, data):
        if not data:
            ctk.CTkLabel(
                self.preview_container, text="No files found", font=self.reg_font
            ).pack(pady=20)
            return
        for d in data:
            acc = ChapterAccordion(
                self.preview_container, d["name"], d["path"], d["pages"], self.reg_font
            )
            acc.pack(fill="x", pady=2)
            self.active_accordions.append(acc)

    def get_chapter_number(self, filename):
        clean = re.sub(r"20\d\d", "", filename)
        clean = re.sub(r"[Vv]ol\.?\s?\d+", "", clean)
        match = re.search(r"(?:ch|c|#)\.?\s*(\d+(\.\d+)?)", clean, re.I)
        if match:
            return float(match.group(1))
        matches = re.findall(r"(\d+(\.\d+)?)", clean)
        return float(matches[-1][0]) if matches else 9999.0

    def start_process_thread(self):
        threading.Thread(target=self.run_merger, daemon=True).start()

    def run_merger(self):
        src, pfx = self.source_entry.get(), self.prefix_box.get()

        self.update_history(pfx)

        if not src:
            return
        self.btn_run.configure(state="disabled", text="Processing...")

        log_win = ctk.CTkToplevel(self)
        log_win.geometry("500x400")
        log_box = ctk.CTkTextbox(log_win, font=self.reg_font)
        log_box.pack(fill="both", expand=True)

        v_defs = {
            int(e1.get()): int(e2.get())
            for _, e1, e2 in self.volume_entries
            if e1.get().isdigit()
        }
        vols = sorted(v_defs.keys())
        files = [f for f in os.listdir(src) if f.lower().endswith((".zip", ".cbz"))]
        limit_gl = int(self.stop_ch.get()) if self.stop_ch.get().isdigit() else 0

        for i, v in enumerate(vols):
            start = v_defs[v]
            end = (
                v_defs[vols[i + 1]]
                if i + 1 < len(vols)
                else (limit_gl if limit_gl > 0 else 9999)
            )
            targets = []
            for f in files:
                if pfx and f.startswith(pfx):
                    continue
                n = self.get_chapter_number(f)
                if limit_gl > 0 and n >= limit_gl:
                    continue
                if n >= start and n < end:
                    targets.append(f)

            if targets:
                out_name = f"{pfx}{v:02d}.cbz"
                log_box.insert(
                    "end", f"Creating {out_name} ({len(targets)} chaps)...\n"
                )
                with zipfile.ZipFile(os.path.join(src, out_name), "w") as zout:
                    targets.sort(key=self.get_chapter_number)
                    for tf in targets:
                        try:
                            with zipfile.ZipFile(os.path.join(src, tf), "r") as zin:
                                imgs = sorted(
                                    [
                                        x
                                        for x in zin.namelist()
                                        if x.lower().endswith(
                                            (".jpg", ".png", ".jpeg", ".webp")
                                        )
                                    ]
                                )
                                cn = self.get_chapter_number(tf)
                                for idx, im in enumerate(imgs, 1):
                                    zout.writestr(
                                        f"v{v:02d}_c{cn:06.1f}_{idx:03d}{os.path.splitext(im)[1]}",
                                        zin.read(im),
                                    )
                        except:
                            pass
        log_box.insert("end", "DONE!\n")
        self.btn_run.configure(state="normal", text="▶ RUN BINDER")


if __name__ == "__main__":
    app = TankobonBinder()
    app.mainloop()
