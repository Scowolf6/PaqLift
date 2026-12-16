#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
UninstallPro — Désinstallateur intelligent pour Ubuntu / Debian
Interface chic, liste tous les logiciels installés, désinstallation + purge des résidus.
"""
import os
import configparser
import base64
import re
import subprocess
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from tkinter.scrolledtext import ScrolledText

APP_NAME = "UninstallPro"
APP_VERSION = "3.0.0"
HELPER = "/usr/share/uninstallpro/uninstall-helper.py"
FALLBACK_HELPER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uninstall-helper.py")

# Couleurs chic — thème sombre premium
BG = "#f5f6fa"
BG2 = "#ffffff"
PANEL = "#ffffff"
PANEL2 = "#f1f3f9"
BORDER = "#e4e7ef"
TEXT = "#20263a"
TEXT2 = "#69738a"
TEXT3 = "#929aac"
ACCENT = "#5369e8"
ACCENT2 = "#818cf8"
ACCENT3 = "#22c55e"
DANGER = "#d94b5d"
WARNING = "#aa6e20"

def get_helper_path():
    if os.path.exists(HELPER):
        return HELPER
    if os.path.exists(FALLBACK_HELPER):
        return FALLBACK_HELPER
    return HELPER

def run_cmd(cmd, timeout=15):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.stdout, r.stderr, r.returncode
    except Exception as e:
        return "", str(e), 1

def format_size(kb_str):
    try:
        kb = int(kb_str)
    except:
        return "—"
    if kb == 0:
        return "—"
    if kb < 1024:
        return f"{kb} Ko"
    mb = kb / 1024
    if mb < 1024:
        return f"{mb:.1f} Mo"
    gb = mb / 1024
    return f"{gb:.2f} Go"

def format_size_bytes(b):
    try:
        b = int(b)
    except:
        return "—"
    if b < 1024:
        return f"{b} o"
    if b < 1024*1024:
        return f"{b/1024:.1f} Ko"
    if b < 1024*1024*1024:
        return f"{b/1024/1024:.1f} Mo"
    return f"{b/1024/1024/1024:.2f} Go"

class Package:
    def __init__(self, name, version, size_kb, desc, section, status):
        self.name = name
        self.version = version
        self.size_kb = size_kb
        self.desc = desc
        self.section = section or "—"
        self.status = status
        self.app_name = ""
        self.icon_name = ""
        self.manual = None
    @property
    def size_str(self):
        return format_size(self.size_kb)
    @property
    def category(self):
        s = (self.section or "").lower()
        if "libs" in s or "lib" in s:
            return "Bibliothèques"
        if "admin" in s or "base" in s or "system" in s or "important" in s or "required" in s:
            return "Système"
        if "devel" in s or "doc" in s:
            return "Développement"
        if "games" in s:
            return "Jeux"
        if "graphics" in s or "multimedia" in s or "video" in s or "audio" in s:
            return "Multimédia"
        if "net" in s or "web" in s:
            return "Réseau"
        if "utils" in s or "misc" in s:
            return "Utilitaires"
        return "Applications"

class UninstallProApp:
    def __init__(self, root):
        self.root = root
        self.root.title(f"{APP_NAME} — Désinstallateur intelligent pour Ubuntu")
        self.root.geometry("1280x800")
        self.root.minsize(1050, 680)
        self.root.configure(bg=BG)
        try:
            self.root.iconname(APP_NAME)
        except:
            pass

        self.packages = []
        self.filtered = []
        self.selected_pkg = None
        self.current_filter = "all"  # all, apps, system, libs, orphans, big, residual
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *a: self.apply_filter())
        self.orphans = set()
        self.residual = set()
        self.sort_col = "name"
        self.sort_reverse = False
        self.icon_paths = {}
        self.icon_cache = {}

        self.build_ui()
        self.load_packages_async()

    # ---------- UI ----------
    def build_ui(self):
        # Layout: sidebar + main
        main = tk.Frame(self.root, bg=BG)
        main.pack(fill="both", expand=True)
        main.grid_columnconfigure(1, weight=1)
        main.grid_rowconfigure(0, weight=1)

        # Sidebar
        side = tk.Frame(main, bg=BG2, width=240, highlightthickness=1, highlightbackground=BORDER)
        side.grid(row=0, column=0, sticky="nsew")
        side.pack_propagate(False)

        # Logo area
        logo = tk.Frame(side, bg=BG2, pady=18)
        logo.pack(fill="x", padx=16)
        tk.Label(logo, text="◈", font=("Ubuntu", 28), bg=BG2, fg=ACCENT).pack(side="left")
        title_box = tk.Frame(logo, bg=BG2)
        title_box.pack(side="left", padx=10)
        tk.Label(title_box, text="UninstallPro", font=("Ubuntu", 15, "bold"), bg=BG2, fg=TEXT).pack(anchor="w")
        tk.Label(title_box, text="VOTRE ESPACE LOGICIELS", font=("Ubuntu", 7, "bold"), bg=BG2, fg=TEXT2).pack(anchor="w")

        tk.Frame(side, bg=BORDER, height=1).pack(fill="x", padx=16, pady=8)

        tk.Label(side, text="NAVIGATION", font=("Ubuntu", 7, "bold"), bg=BG2, fg=TEXT3).pack(anchor="w", padx=20, pady=(6,4))

        self.nav_buttons = {}
        nav_items = [
            ("all", "▦    Vue d’ensemble"),
            ("apps", "◈    Applications"),
            ("manual", "◎    Installation manuelle"),
            ("system", "⚙    Système"),
            ("libs", "▣    Bibliothèques"),
            ("big", "↗    Volumineux"),
            ("orphans", "✦    Orphelins"),
            ("residual", "◌    Résidus APT"),
        ]
        for key, label in nav_items:
            b = tk.Button(side, text=label, font=("Ubuntu", 9), bg=BG2, fg=TEXT2,
                          activebackground=PANEL2, activeforeground=TEXT,
                          relief="flat", anchor="w", padx=14, pady=6, cursor="hand2",
                          command=lambda k=key: self.set_filter(k))
            b.pack(fill="x", padx=10, pady=1)
            self.nav_buttons[key] = b
            b.bind("<Enter>", lambda event, k=key: self.nav_buttons[k].configure(bg="#f3f5fd") if self.current_filter != k else None)
            b.bind("<Leave>", lambda event, k=key: self.nav_buttons[k].configure(bg=BG2) if self.current_filter != k else None)

        tk.Frame(side, bg=BORDER, height=1).pack(fill="x", padx=16, pady=10)

        tk.Label(side, text="OUTILS DE NETTOYAGE", font=("Ubuntu", 7, "bold"), bg=BG2, fg=TEXT3).pack(anchor="w", padx=20, pady=(2,4))

        clean_btns = [
            ("✦    Nettoyer les orphelins", self.clean_orphans),
            ("◌    Purger les résidus", self.clean_residual),
            ("▤    Vider le cache APT", self.clean_cache),
            ("◇    Résidus et cache", self.clean_full),
        ]
        for label, cmd in clean_btns:
            b = tk.Button(side, text=label, font=("Ubuntu", 8), bg=BG2, fg=TEXT2,
                          activebackground=PANEL2, relief="flat", anchor="w", padx=14, pady=7, cursor="hand2", command=cmd)
            b.pack(fill="x", padx=10, pady=2)

        # Bottom sidebar info
        bottom = tk.Frame(side, bg=BG2)
        bottom.pack(side="bottom", fill="x", padx=16, pady=14)
        tk.Label(bottom, text=f"v{APP_VERSION} • Ubuntu / Debian", font=("Ubuntu", 7), bg=BG2, fg=TEXT3).pack(anchor="w")
        tk.Label(bottom, text="Sélectionnez un logiciel puis\ncliquez sur Désinstaller.", font=("Ubuntu", 7), bg=BG2, fg=TEXT3, justify="left").pack(anchor="w", pady=(4,0))

        # Main area
        content = tk.Frame(main, bg=BG)
        content.grid(row=0, column=1, sticky="nsew")
        content.grid_columnconfigure(0, weight=1)
        content.grid_rowconfigure(3, weight=1)

        # En-tête éditorial avec une hiérarchie claire
        header = tk.Frame(content, bg=BG)
        header.grid(row=0, column=0, sticky="ew", padx=28, pady=(24, 2))
        tk.Label(header, text="BIBLIOTHÈQUE  /  LOGICIELS", font=("Ubuntu", 8, "bold"), bg=BG, fg=ACCENT).pack(anchor="w")
        self.header_title = tk.Label(header, text="Vos logiciels, en toute clarté.", font=("Ubuntu", 22, "bold"), bg=BG, fg=TEXT)
        self.header_title.pack(anchor="w", pady=(8, 2))
        self.context_label = tk.Label(header, text="Retrouvez vos paquets, gérez leur installation et libérez de l’espace.", font=("Ubuntu", 10), bg=BG, fg=TEXT2)
        self.context_label.pack(anchor="w")

        # Top bar
        top = tk.Frame(content, bg=BG, pady=14)
        top.grid(row=1, column=0, sticky="ew", padx=28)
        top.grid_columnconfigure(0, weight=1)

        search_box = tk.Frame(top, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        search_box.grid(row=0, column=0, sticky="ew")
        tk.Label(search_box, text="⌕", bg=PANEL, fg=TEXT2, font=("Ubuntu", 16)).pack(side="left", padx=(12,6))
        entry = tk.Entry(search_box, textvariable=self.search_var, bg=PANEL, fg=TEXT, relief="flat",
                         font=("Ubuntu", 10), insertbackground=TEXT)
        entry.pack(side="left", fill="x", expand=True, pady=10)
        entry.insert(0, "")
        tk.Label(search_box, text="RECHERCHER", bg=PANEL, fg=TEXT3, font=("Ubuntu", 7, "bold")).pack(side="right", padx=12)
        # placeholder via binding
        entry.bind("<FocusIn>", lambda e: entry.delete(0, "end") if entry.get()=="Rechercher un logiciel… (ex: firefox, vlc, chrome)" else None)
        # keep simple: set placeholder text initially grey? We'll just leave empty with hint label overlay not needed
        # Buttons top right
        btn_refresh = tk.Button(top, text="↻  Actualiser", font=("Ubuntu", 9, "bold"), bg=PANEL2, fg=TEXT,
                                activebackground=BORDER, relief="flat", padx=14, pady=8, cursor="hand2", command=self.load_packages_async)
        btn_refresh.grid(row=0, column=1, padx=(10,0))
        btn_export = tk.Button(top, text="⬇  Exporter", font=("Ubuntu", 9), bg=PANEL2, fg=TEXT,
                               activebackground=BORDER, relief="flat", padx=12, pady=8, cursor="hand2", command=self.export_list)
        btn_export.grid(row=0, column=2, padx=(8,0))

        # Stats cards
        stats = tk.Frame(content, bg=BG)
        stats.grid(row=2, column=0, sticky="ew", padx=28, pady=(2,16))
        for i in range(4):
            stats.grid_columnconfigure(i, weight=1)
        self.stat_labels = {}
        cards = [
            ("total", "PAQUETS INSTALLÉS", "—", "▦"),
            ("size", "ESPACE ESTIMÉ", "—", "◷"),
            ("orphans", "ORPHELINS DÉTECTÉS", "—", "✦"),
            ("cache", "CACHE APT", "—", "▤"),
        ]
        for i, (key, title, val, icon) in enumerate(cards):
            card = tk.Frame(stats, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
            card.grid(row=0, column=i, sticky="ew", padx=(0 if i==0 else 6, 6 if i<3 else 0))
            tk.Label(card, text=f"{icon}  {title}", font=("Ubuntu", 7, "bold"), bg=PANEL, fg=TEXT3).pack(anchor="w", padx=12, pady=(10,2))
            lbl = tk.Label(card, text=val, font=("Ubuntu", 19, "bold"), bg=PANEL, fg=TEXT)
            lbl.pack(anchor="w", padx=12, pady=(0,10))
            self.stat_labels[key] = lbl

        # Table + details
        mid = tk.Frame(content, bg=BG)
        mid.grid(row=3, column=0, sticky="nsew", padx=28)
        mid.grid_columnconfigure(0, weight=3)
        mid.grid_columnconfigure(1, weight=1)
        mid.grid_rowconfigure(0, weight=1)

        # Treeview
        tree_frame = tk.Frame(mid, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        tree_frame.grid(row=0, column=0, sticky="nsew", padx=(0,10))
        tree_frame.grid_columnconfigure(0, weight=1)
        tree_frame.grid_rowconfigure(0, weight=1)

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=TEXT,
                        rowheight=42, borderwidth=0, font=("Ubuntu", 9))
        style.configure("Treeview.Heading", background=PANEL2, foreground=TEXT2, font=("Ubuntu", 8, "bold"), relief="flat")
        style.map("Treeview", background=[("selected", "#e9edff")], foreground=[("selected", "#26369b")])

        self.tree = ttk.Treeview(tree_frame, columns=("name","version","size","cat","desc"), show="tree headings", selectmode="extended")
        self.tree.heading("#0", text="APPLICATION")
        self.tree.column("#0", width=190, minwidth=125, stretch=True)
        self.tree.heading("name", text="PAQUET  ↕", command=lambda: self.sort_by("name"))
        self.tree.heading("version", text="Version", command=lambda: self.sort_by("version"))
        self.tree.heading("size", text="Taille  ↕", command=lambda: self.sort_by("size"))
        self.tree.heading("cat", text="Catégorie", command=lambda: self.sort_by("cat"))
        self.tree.heading("desc", text="Description", command=lambda: self.sort_by("desc"))
        self.tree.column("name", width=155, minwidth=100)
        self.tree.column("version", width=100, minwidth=65)
        self.tree.column("size", width=90, minwidth=70)
        self.tree.column("cat", width=110, minwidth=90)
        self.tree.column("desc", width=175, minwidth=100)
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.tree.bind("<Double-1>", lambda e: self.show_details())
        # scrollbar
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        vsb.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=vsb.set)
        hsb = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.tree.xview)
        hsb.grid(row=1, column=0, sticky="ew")
        self.tree.configure(xscrollcommand=hsb.set)

        # Details panel
        detail = tk.Frame(mid, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        detail.grid(row=0, column=1, sticky="nsew")
        tk.Label(detail, text="APERÇU DU PAQUET", font=("Ubuntu", 7, "bold"), bg=PANEL, fg=TEXT3).pack(anchor="w", padx=14, pady=(12,4))
        self.detail_name = tk.Label(detail, text="Tout commence ici", font=("Ubuntu", 12, "bold"), bg=PANEL, fg=TEXT, wraplength=240, justify="left")
        self.detail_name.pack(anchor="w", padx=14, pady=(0,6))
        self.detail_desc = tk.Label(detail, text="Sélectionnez un paquet dans la liste pour afficher ses informations et les actions disponibles.", font=("Ubuntu", 8), bg=PANEL, fg=TEXT2, wraplength=240, justify="left")
        self.detail_desc.pack(anchor="w", padx=14, pady=(0,10))
        self.detail_meta = tk.Label(detail, text="", font=("Ubuntu", 8), bg=PANEL, fg=TEXT2, justify="left")
        self.detail_meta.pack(anchor="w", padx=14, pady=(0,10))

        tk.Frame(detail, bg=BORDER, height=1).pack(fill="x", padx=14, pady=6)

        # Action buttons in detail
        btn_uninstall = tk.Button(detail, text="Désinstaller", font=("Ubuntu", 10, "bold"), bg=DANGER, fg="white",
                                  activebackground="#bd3548", relief="flat", pady=10, cursor="hand2", command=self.uninstall_selected)
        btn_uninstall.pack(fill="x", padx=14, pady=(6,4))
        btn_purge = tk.Button(detail, text="Purger la configuration", font=("Ubuntu", 9, "bold"), bg=ACCENT, fg="white",
                              activebackground="#4056d4", relief="flat", pady=9, cursor="hand2", command=lambda: self.uninstall_selected(force_purge=True))
        btn_purge.pack(fill="x", padx=14, pady=4)
        btn_info = tk.Button(detail, text="Voir les informations APT", font=("Ubuntu", 8), bg=PANEL2, fg=TEXT,
                             activebackground=BORDER, relief="flat", pady=7, cursor="hand2", command=self.show_apt_info)
        btn_info.pack(fill="x", padx=14, pady=4)

        tk.Label(detail, text="Astuce : Ctrl+clic pour sélectionner\nplusieurs logiciels à désinstaller.", font=("Ubuntu", 7), bg=PANEL, fg=TEXT3, justify="left").pack(anchor="w", padx=14, pady=(10,12))

        # Bottom action bar
        bottom_bar = tk.Frame(content, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        bottom_bar.grid(row=4, column=0, sticky="ew", padx=28, pady=(12,18))
        self.status_label = tk.Label(bottom_bar, text="Prêt. Chargement des logiciels…", font=("Ubuntu", 8), bg=PANEL, fg=TEXT2)
        self.status_label.pack(side="left", padx=14, pady=10)
        self.count_label = tk.Label(bottom_bar, text="", font=("Ubuntu", 8, "bold"), bg=PANEL, fg=ACCENT)
        self.count_label.pack(side="right", padx=14, pady=10)

        self.set_filter("all")

    # ---------- Data ----------
    def set_filter(self, key):
        self.current_filter = key
        titles = {"all": "Vos logiciels, en toute clarté.", "apps": "Vos applications", "manual": "Installations manuelles", "system": "Composants système", "libs": "Bibliothèques", "big": "Les plus volumineux", "orphans": "Paquets orphelins", "residual": "Configurations résiduelles"}
        self.header_title.configure(text=titles.get(key, "Vos logiciels"))
        if hasattr(self, "context_label"):
            self.context_label.configure(text="Marque APT « manuel » : peut aussi inclure des paquets installés par Ubuntu." if key == "manual" else "Applications détectées via leurs raccourcis système. Les autres paquets restent dans la vue d’ensemble." if key == "apps" else "Retrouvez vos paquets, gérez leur installation et libérez de l’espace.")
        for k, b in self.nav_buttons.items():
            if k == key:
                b.configure(bg="#eef1ff", fg=ACCENT)
            else:
                b.configure(bg=BG2, fg=TEXT2)
        self.apply_filter()

    def load_packages_async(self):
        self.status_label.configure(text="◷ Chargement des logiciels installés…")
        threading.Thread(target=self._load_packages, daemon=True).start()

    def _load_packages(self):
        # dpkg-query
        fmt = "${Package}\t${Version}\t${Installed-Size}\t${binary:Summary}\t${Section}\t${Status}\n"
        out, err, code = run_cmd(["dpkg-query", "-W", "-f", fmt], timeout=30)
        pkgs = []
        if code == 0 and out:
            for line in out.splitlines():
                parts = line.split("\t")
                if len(parts) < 6:
                    continue
                name, ver, size, desc, section, status = parts[:6]
                if "install ok installed" not in status:
                    continue
                pkgs.append(Package(name, ver, size, desc, section, status))
        # Apt's manual flag is a package-manager mark, not proof of who installed it.
        manual_out, _, manual_code = run_cmd(["apt-mark", "showmanual"], timeout=30)
        manual_names = set(manual_out.splitlines()) if manual_code == 0 else set()
        for p in pkgs:
            p.manual = (p.name in manual_names or p.name.split(":")[0] in manual_names) if manual_code == 0 else None
        by_name = {p.name: p for p in pkgs}
        owners, _, _ = run_cmd(["dpkg-query", "-S", "/usr/share/applications/*.desktop"], timeout=30)
        for line in owners.splitlines():
            if ": " not in line:
                continue
            owner_text, path = line.rsplit(": ", 1)
            if not path.endswith(".desktop"):
                continue
            try:
                parser = configparser.ConfigParser(interpolation=None, strict=False)
                parser.read(path, encoding="utf-8")
                entry = parser["Desktop Entry"]
                if entry.get("Type", "Application") != "Application" or entry.getboolean("NoDisplay", fallback=False) or entry.getboolean("Hidden", fallback=False):
                    continue
                app_name = entry.get("Name[fr]", entry.get("Name", ""))
                icon_name = entry.get("Icon", "")
                if not app_name:
                    continue
                for owner in owner_text.split(", "):
                    pkg = by_name.get(owner) or by_name.get(owner.split(":")[0])
                    if pkg and not pkg.app_name:
                        pkg.app_name, pkg.icon_name = app_name, icon_name
            except (OSError, ValueError, KeyError, configparser.Error):
                continue
        # Index the system icon theme once; SVG icons are rendered by rsvg-convert.
        icons = {}
        for directory in ("/usr/share/icons/hicolor", "/usr/share/icons/Yaru", "/usr/share/pixmaps"):
            for root, _, files in os.walk(directory):
                for f in files:
                    stem, ext = os.path.splitext(f)
                    if ext.lower() not in (".png", ".svg"):
                        continue
                    path = os.path.join(root, f)
                    score = (0 if "/48x48/" in path else 1 if "/32x32/" in path else 2 if "/scalable/" in path else 3, len(path))
                    if stem not in icons or score < icons[stem][0]:
                        icons[stem] = (score, path)
        self.icon_paths = {k: v[1] for k, v in icons.items()}
        pkgs.sort(key=lambda p: p.name.lower())

        # Orphelins + résiduels + cache (en arrière-plan, rapide)
        orphans = set()
        try:
            o, e, c = run_cmd(["apt-get", "-s", "autoremove", "--purge"], timeout=20)
            # Chercher lignes Remv
            for line in o.splitlines():
                m = re.match(r"Remv\s+(\S+)", line)
                if m:
                    orphans.add(m.group(1))
        except:
            pass
        residual = set()
        try:
            o, e, c = run_cmd(["dpkg-query", "-W", "-f", "${Package} ${Status}\n"], timeout=20)
            for line in o.splitlines():
                if "deinstall ok config-files" in line or "purge ok config-files" in line:
                    residual.add(line.split()[0])
        except:
            pass
        cache_size = "—"
        try:
            o, e, c = run_cmd(["du", "-sb", "/var/cache/apt/archives"], timeout=10)
            if o.strip():
                cache_size = format_size_bytes(o.strip().split()[0])
        except:
            pass

        self.packages = pkgs
        self.orphans = orphans
        self.residual = residual
        total_kb = sum(int(p.size_kb or 0) for p in pkgs)
        self.root.after(0, lambda: self._on_loaded(total_kb, cache_size))

    def _on_loaded(self, total_kb, cache_size):
        self.stat_labels["total"].configure(text=str(len(self.packages)))
        self.stat_labels["size"].configure(text=format_size(str(total_kb)))
        self.stat_labels["orphans"].configure(text=str(len(self.orphans)))
        self.stat_labels["cache"].configure(text=cache_size)
        self.status_label.configure(text="✓ Prêt. Sélectionnez un logiciel pour le désinstaller.")
        self.apply_filter()

    def apply_filter(self):
        q = self.search_var.get().strip().lower()
        # placeholder handling: if user hasn't typed, q may be placeholder text in some cases — ignore
        if q == "rechercher un logiciel… (ex: firefox, vlc, chrome)":
            q = ""
        filtered = []
        for p in self.packages:
            if self.current_filter == "apps" and not p.app_name:
                continue
            if self.current_filter == "manual" and not p.manual:
                continue
            if self.current_filter == "system" and p.category != "Système":
                continue
            if self.current_filter == "libs" and p.category != "Bibliothèques":
                continue
            if self.current_filter == "big" and int(p.size_kb or 0) < 50*1024:  # >50 Mo
                continue
            if self.current_filter == "orphans" and p.name not in self.orphans:
                continue
            if self.current_filter == "residual" and p.name not in self.residual:
                # residual are not in installed list, handled separately below
                continue
            if q and q not in p.name.lower() and q not in p.desc.lower() and q not in p.app_name.lower():
                continue
            filtered.append(p)

        # Cas spécial résiduels : afficher les paquets rc
        if self.current_filter == "residual":
            # On affiche les résiduels comme pseudo-paquets
            self.filtered = filtered
            self.refresh_tree()
            # Ajouter les résiduels manuellement
            names = [name for name in sorted(self.residual) if not q or q in name.lower()]
            for name in names:
                self.tree.insert("", "end", text="Configuration", values=(name, "(config résiduelle)", "—", "Résidus", "Fichiers de configuration restants — purge recommandée"), tags=("residual",))
            self.count_label.configure(text=f"{len(names)} résidu(s) trouvé(s)")
            return

        # Tri
        def sort_key(p):
            if self.sort_col == "size":
                return int(p.size_kb or 0)
            if self.sort_col == "version":
                return p.version
            if self.sort_col == "cat":
                return p.category
            if self.sort_col == "desc":
                return p.desc.lower()
            return p.name.lower()
        filtered.sort(key=sort_key, reverse=self.sort_reverse)
        if self.current_filter == "big":
            filtered.sort(key=lambda p: int(p.size_kb or 0), reverse=True)

        self.filtered = filtered
        self.refresh_tree()
        self.count_label.configure(text=f"{len(filtered)} paquet(s) affiché(s)")

    def refresh_tree(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for p in self.filtered:
            # tag orphelin
            tags = ()
            if p.name in self.orphans:
                tags = ("orphan",)
            self.tree.insert("", "end", text=p.app_name or "Paquet", image=self.icon_for(p.icon_name), values=(p.name, p.version, p.size_str, p.category, p.desc), tags=tags)
        # style orphelins en orange? ttk tags limited, on garde simple

    def icon_for(self, icon):
        if not icon:
            return ""
        if icon in self.icon_cache:
            return self.icon_cache[icon] or ""
        path = icon if os.path.isabs(icon) else self.icon_paths.get(icon, "")
        img = None
        try:
            if path.lower().endswith(".svg"):
                result = subprocess.run(["rsvg-convert", "-w", "28", "-h", "28", path], capture_output=True, timeout=4)
                if result.returncode == 0:
                    img = tk.PhotoImage(data=base64.b64encode(result.stdout))
            elif path.lower().endswith(".png"):
                img = tk.PhotoImage(file=path)
                factor = max(1, (max(img.width(), img.height()) + 27) // 28)
                if factor > 1:
                    img = img.subsample(factor, factor)
        except (OSError, subprocess.SubprocessError, tk.TclError):
            img = None
        self.icon_cache[icon] = img
        return img or ""

    def sort_by(self, col):
        if self.sort_col == col:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_col = col
            self.sort_reverse = False
        self.apply_filter()

    def on_select(self, event=None):
        sel = self.tree.selection()
        if not sel:
            return
        vals = self.tree.item(sel[0], "values")
        if not vals:
            return
        name = vals[0]
        # Chercher le paquet
        pkg = next((p for p in self.packages if p.name == name), None)
        if pkg:
            self.selected_pkg = pkg
            self.detail_name.configure(text=pkg.app_name or pkg.name)
            self.detail_desc.configure(text=pkg.desc or "—")
            self.detail_meta.configure(text=f"Paquet : {pkg.name}\nVersion : {pkg.version}\nTaille : {pkg.size_str}\nCatégorie : {pkg.category}\nMarque APT : {'manuel' if pkg.manual is True else 'automatique' if pkg.manual is False else 'inconnue'}\nStatut : installé")
        else:
            # résiduel
            self.selected_pkg = None
            self.detail_name.configure(text=name)
            self.detail_desc.configure(text="Paquet résiduel (fichiers de configuration restants).")
            self.detail_meta.configure(text="Action recommandée : Purge complète")

    def show_details(self):
        self.on_select()

    def show_apt_info(self):
        if not self.selected_pkg:
            messagebox.showinfo(APP_NAME, "Sélectionnez d'abord un logiciel.")
            return
        out, err, code = run_cmd(["apt-cache", "show", self.selected_pkg.name], timeout=10)
        txt = out if out else err or "Aucune info."
        win = tk.Toplevel(self.root)
        win.title(f"{self.selected_pkg.name} — apt-cache show")
        win.geometry("640x480")
        win.configure(bg=PANEL)
        st = ScrolledText(win, bg=BG2, fg=TEXT, font=("Monospace", 8), relief="flat")
        st.pack(fill="both", expand=True, padx=10, pady=10)
        st.insert("1.0", txt[:12000])
        st.configure(state="disabled")

    def export_list(self):
        path = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Texte", "*.txt")], initialfile="logiciels-installes.txt")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"{APP_NAME} — Liste des logiciels installés\n{'='*60}\n\n")
            for p in self.filtered:
                f.write(f"{p.name}  {p.version}  [{p.size_str}]  {p.desc}\n")
        messagebox.showinfo(APP_NAME, f"Liste exportée vers :\n{path}")

    # ---------- Désinstallation ----------
    def get_selected_names(self):
        sel = self.tree.selection()
        names = []
        for item in sel:
            vals = self.tree.item(item, "values")
            if vals:
                names.append(vals[0])
        return names

    def uninstall_selected(self, force_purge=False):
        names = self.get_selected_names()
        if not names:
            messagebox.showinfo(APP_NAME, "Sélectionnez au moins un logiciel dans la liste.\n\nAstuce : Ctrl+clic pour en sélectionner plusieurs.")
            return
        # Dialog de confirmation chic
        win = tk.Toplevel(self.root)
        win.title("Confirmer la désinstallation")
        win.geometry("520x420")
        win.configure(bg=PANEL)
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()

        tk.Label(win, text="×  Désinstaller ?", font=("Ubuntu", 19, "bold"), bg=PANEL, fg=TEXT).pack(anchor="w", padx=20, pady=(18,4))
        tk.Label(win, text=f"{len(names)} logiciel(s) sélectionné(s) :", font=("Ubuntu", 9), bg=PANEL, fg=TEXT2).pack(anchor="w", padx=20)
        lst = tk.Listbox(win, bg=BG2, fg=TEXT, font=("Ubuntu", 9), height=6, relief="flat", highlightthickness=1, highlightbackground=BORDER)
        lst.pack(fill="x", padx=20, pady=10)
        for n in names:
            lst.insert("end", n)

        purge_var = tk.BooleanVar(value=force_purge)
        auto_var = tk.BooleanVar(value=False)
        cache_var = tk.BooleanVar(value=False)

        tk.Checkbutton(win, text="●  Purger aussi les fichiers de configuration système du paquet", variable=purge_var,
                       bg=PANEL, fg=TEXT, activebackground=PANEL, font=("Ubuntu", 8), anchor="w").pack(anchor="w", padx=20, pady=2)
        tk.Checkbutton(win, text="✦  Supprimer les dépendances devenues inutiles (autoremove --purge)", variable=auto_var,
                       bg=PANEL, fg=TEXT, activebackground=PANEL, font=("Ubuntu", 8), anchor="w").pack(anchor="w", padx=20, pady=2)
        tk.Checkbutton(win, text="▤  Nettoyer le cache APT après désinstallation", variable=cache_var,
                       bg=PANEL, fg=TEXT, activebackground=PANEL, font=("Ubuntu", 8), anchor="w").pack(anchor="w", padx=20, pady=2)

        tk.Label(win, text="!  Vous devrez saisir votre mot de passe administrateur (pkexec).", font=("Ubuntu", 7), bg=PANEL, fg=WARNING).pack(anchor="w", padx=20, pady=(8,4))

        btns = tk.Frame(win, bg=PANEL)
        btns.pack(fill="x", padx=20, pady=12)
        tk.Button(btns, text="Annuler", font=("Ubuntu", 9), bg=PANEL2, fg=TEXT, relief="flat", padx=16, pady=8, cursor="hand2",
                  command=win.destroy).pack(side="right")
        def confirm():
            win.destroy()
            self.run_uninstall(names, purge=purge_var.get(), autoremove=auto_var.get(), clean=cache_var.get())
        tk.Button(btns, text="Désinstaller maintenant", font=("Ubuntu", 9, "bold"), bg=DANGER, fg="white", relief="flat", padx=16, pady=8, cursor="hand2",
                  command=confirm).pack(side="right", padx=(0,8))

    def run_uninstall(self, names, purge=False, autoremove=False, clean=False):
        action = "purge" if purge else "remove"
        out, err, code = run_cmd(["apt-get", "-s", action] + names, timeout=60)
        if code != 0:
            messagebox.showerror(APP_NAME, "Simulation impossible : aucune modification effectuée.\n\n" + (err or out)[-3000:])
            return
        changes = "\n".join(line for line in out.splitlines() if line.startswith(("Remv ", "Purg ", "Inst ", "Conf ")))
        if not messagebox.askyesno("Vérifier les changements APT", "APT prévoit les changements ci-dessous. Vérifiez notamment les dépendances supprimées.\n\n" + (changes or out)[-5500:] + "\n\nContinuer ?"):
            return
        if autoremove and not messagebox.askyesno("Attention : autoremove", "La liste des dépendances à supprimer peut changer après la désinstallation. Un second nettoyage sera exécuté sans aperçu supplémentaire. Continuer ?"):
            return
        helper = get_helper_path()
        # Construire les commandes à exécuter via helper
        cmds = []
        if purge:
            cmds.append(["purge"] + names)
        else:
            cmds.append(["remove"] + names)
        if autoremove:
            cmds.append(["autoremove"])
        if clean:
            cmds.append(["clean"])

        # Fenêtre de progression avec log en direct
        win = tk.Toplevel(self.root)
        win.title("Désinstallation en cours…")
        win.geometry("680x480")
        win.configure(bg=PANEL)
        win.transient(self.root)

        tk.Label(win, text="◷  Désinstallation en cours…", font=("Ubuntu", 12, "bold"), bg=PANEL, fg=TEXT).pack(anchor="w", padx=16, pady=(14,4))
        tk.Label(win, text="Ne fermez pas cette fenêtre. Saisissez votre mot de passe si demandé.", font=("Ubuntu", 8), bg=PANEL, fg=TEXT2).pack(anchor="w", padx=16, pady=(0,8))

        log = ScrolledText(win, bg=BG2, fg="#253349", font=("Monospace", 8), relief="flat", height=18)
        log.pack(fill="both", expand=True, padx=16, pady=6)
        log.configure(state="disabled")

        prog = ttk.Progressbar(win, mode="indeterminate")
        prog.pack(fill="x", padx=16, pady=8)
        prog.start(12)

        btn_close = tk.Button(win, text="Fermer", font=("Ubuntu", 9), bg=PANEL2, fg=TEXT, relief="flat", padx=16, pady=8, state="disabled", cursor="hand2",
                              command=win.destroy)
        btn_close.pack(side="right", padx=16, pady=10)

        def append_log(text):
            def _add():
                log.configure(state="normal")
                log.insert("end", text)
                log.see("end")
                log.configure(state="disabled")
            self.root.after(0, _add)

        def worker():
            append_log(f"▶ UninstallPro v{APP_VERSION}\n")
            append_log(f"▶ Paquets : {', '.join(names)}\n")
            append_log(f"▶ Mode : {'PURGE complète' if purge else 'Désinstallation simple'}\n")
            append_log("─"*60 + "\n")
            overall_ok = True
            for c in cmds:
                append_log(f"\n$ pkexec {helper} {' '.join(c)}\n")
                # pkexec helper ...
                try:
                    proc = subprocess.Popen(["pkexec", helper] + c, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
                    for line in proc.stdout:
                        append_log(line)
                    proc.wait()
                    if proc.returncode != 0:
                        append_log(f"\n× Code retour : {proc.returncode}\n")
                        overall_ok = False
                        break
                    else:
                        append_log(f"\n✓ Étape terminée avec succès.\n")
                except FileNotFoundError:
                    append_log("× pkexec introuvable. Essayez d'installer policykit-1 / polkitd.\n")
                    overall_ok = False
                    break
                except Exception as e:
                    append_log(f"× Erreur : {e}\n")
                    overall_ok = False
                    break
            append_log("\n" + "="*60 + "\n")
            if overall_ok:
                append_log("✓ Désinstallation terminée avec succès !\n")
            else:
                append_log("! Terminé avec des avertissements. Vérifiez le journal ci-dessus.\n")
            def done():
                prog.stop()
                btn_close.configure(state="normal")
                self.status_label.configure(text="✓ Désinstallation terminée. Actualisation de la liste…")
                self.load_packages_async()
                if overall_ok:
                    messagebox.showinfo(APP_NAME, "Désinstallation réussie !\nLa liste a été actualisée.")
            self.root.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    # ---------- Nettoyage ----------
    def clean_orphans(self):
        self.run_generic(["autoremove"], "Nettoyage des paquets orphelins")

    def clean_residual(self):
        self.run_generic(["purge-residual"], "Purge des fichiers de configuration résiduels")

    def clean_cache(self):
        self.run_generic(["clean"], "Nettoyage du cache APT")

    def clean_full(self):
        self.run_generic([["purge-residual"], ["clean"]], "Purge des configurations et cache APT")

    def run_generic(self, cmds, title):
        # Normaliser cmds en liste de listes
        if cmds and isinstance(cmds[0], str):
            cmds = [cmds]
        previews = []
        for command in cmds:
            action = command[0]
            if action == "autoremove":
                out, err, code = run_cmd(["apt-get", "-s", "autoremove", "--purge"], timeout=60)
                if code:
                    messagebox.showerror(APP_NAME, "Simulation impossible : " + (err or out)[-2000:])
                    return
                previews.append(out[-5000:])
            elif action == "purge-residual":
                previews.append("Configurations résiduelles : " + (", ".join(sorted(self.residual)) or "aucune détectée"))
            else:
                previews.append("Effacer les archives téléchargées d’APT (cache).")
        if not messagebox.askyesno(title, "Vérifiez les opérations avant confirmation :\n\n" + "\n\n".join(previews)[-6500:] + "\n\nContinuer ?"):
            return
        helper = get_helper_path()
        win = tk.Toplevel(self.root)
        win.title(title)
        win.geometry("680x440")
        win.configure(bg=PANEL)
        win.transient(self.root)
        tk.Label(win, text=f"◷  {title}…", font=("Ubuntu", 12, "bold"), bg=PANEL, fg=TEXT).pack(anchor="w", padx=16, pady=(14,4))
        log = ScrolledText(win, bg=BG2, fg="#253349", font=("Monospace", 8), relief="flat", height=16)
        log.pack(fill="both", expand=True, padx=16, pady=6)
        log.configure(state="disabled")
        prog = ttk.Progressbar(win, mode="indeterminate")
        prog.pack(fill="x", padx=16, pady=8)
        prog.start(12)
        btn_close = tk.Button(win, text="Fermer", font=("Ubuntu", 9), bg=PANEL2, fg=TEXT, relief="flat", padx=16, pady=8, state="disabled", cursor="hand2", command=win.destroy)
        btn_close.pack(side="right", padx=16, pady=10)

        def append_log(text):
            def _add():
                log.configure(state="normal")
                log.insert("end", text)
                log.see("end")
                log.configure(state="disabled")
            self.root.after(0, _add)

        def worker():
            append_log(f"▶ {title}\n" + "─"*60 + "\n")
            ok = True
            for c in cmds:
                append_log(f"\n$ pkexec {helper} {' '.join(c)}\n")
                try:
                    proc = subprocess.Popen(["pkexec", helper] + c, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
                    for line in proc.stdout:
                        append_log(line)
                    proc.wait()
                    if proc.returncode != 0:
                        append_log(f"\n× Code retour : {proc.returncode}\n")
                        ok = False
                        break
                except Exception as e:
                    append_log(f"× Erreur : {e}\n")
                    ok = False
                    break
            append_log("\n✓ Terminé.\n" if ok else "\n! Terminé avec avertissements.\n")
            def done():
                prog.stop()
                btn_close.configure(state="normal")
                self.load_packages_async()
            self.root.after(0, done)
        threading.Thread(target=worker, daemon=True).start()


def main():
    root = tk.Tk()
    app = UninstallProApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
