import calendar as _cal
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date, timedelta

import db
import scheduler

# ── Constants ─────────────────────────────────────────────────────────────────

DAYS_PT = [
    "Segunda-feira", "Terça-feira", "Quarta-feira",
    "Quinta-feira", "Sexta-feira", "Sábado", "Domingo",
]
DAY_ABBR = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]


# Palette
C_DARK    = "#2c3e50"
C_ACCENT  = "#2980b9"
C_SUCCESS = "#27ae60"
C_DANGER  = "#e74c3c"
C_LIGHT   = "#ecf0f1"
C_WHITE   = "#ffffff"
C_CELL_EMPTY  = "#f8f9fa"
C_CELL_FILLED = "#d5f5e3"
C_CELL_HDR    = "#dce8f3"


def _week_start(d):
    return d - timedelta(days=d.weekday())


# ── Main application window ───────────────────────────────────────────────────

class App:
    def __init__(self, root):
        self.root = root
        self.current_week_start = _week_start(date.today())
        self._avail_teachers = []
        self._build_ui()
        self.refresh()

    # ── Layout ────────────────────────────────────────────────────────────────

    def _build_ui(self):
        nav = tk.Frame(self.root, bg=C_DARK, pady=6)
        nav.pack(fill=tk.X)

        _btn(nav, "◀  Semana Anterior", self._prev_week).pack(side=tk.LEFT, padx=10)

        self._week_lbl = tk.Label(nav, text="", bg=C_DARK, fg=C_WHITE,
                                   font=("Arial", 12, "bold"))
        self._week_lbl.pack(side=tk.LEFT, expand=True)

        _btn(nav, "Próxima Semana  ▶", self._next_week).pack(side=tk.RIGHT, padx=10)
        _btn(nav, "Ir para semana...", self._open_week_picker,
             bg="#7f8c8d").pack(side=tk.RIGHT, padx=4)

        nb = ttk.Notebook(self.root)
        nb.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        self._tab_week    = tk.Frame(nb, bg=C_WHITE)
        self._tab_teach   = tk.Frame(nb, bg=C_WHITE)
        self._tab_room    = tk.Frame(nb, bg=C_WHITE)
        self._tab_subject = tk.Frame(nb, bg=C_WHITE)
        self._tab_slots   = tk.Frame(nb, bg=C_WHITE)
        self._tab_avail   = tk.Frame(nb, bg=C_WHITE)

        nb.add(self._tab_week,    text="  Grade Semanal  ")
        nb.add(self._tab_teach,   text="  Professores  ")
        nb.add(self._tab_room,    text="  Salas  ")
        nb.add(self._tab_subject, text="  Matérias  ")
        nb.add(self._tab_slots,   text="  Horários  ")
        nb.add(self._tab_avail,   text="  Disponibilidade  ")

        self._build_week_tab()
        self._build_teacher_tab()
        self._build_classroom_tab()
        self._build_subject_tab()
        self._build_timeslot_tab()
        self._build_avail_tab()

    # ── Navigation ────────────────────────────────────────────────────────────

    def _prev_week(self):
        self.current_week_start -= timedelta(weeks=1)
        self.refresh()

    def _next_week(self):
        self.current_week_start += timedelta(weeks=1)
        self.refresh()

    def _open_week_picker(self):
        def on_select(week_start):
            self.current_week_start = week_start
            self.refresh()
        WeekPickerDialog(self.root, self.current_week_start, on_select)

    def refresh(self):
        end = self.current_week_start + timedelta(days=6)
        self._week_lbl.config(
            text=f"Semana: {self.current_week_start.strftime('%d/%m/%Y')}  –  {end.strftime('%d/%m/%Y')}"
        )
        self._refresh_week_grid()
        self._refresh_teacher_list()
        self._refresh_classroom_list()
        self._refresh_subject_list()
        self._refresh_timeslot_list()
        self._refresh_avail_panel()

    # ── Week tab ──────────────────────────────────────────────────────────────

    def _build_week_tab(self):
        container = tk.Frame(self._tab_week, bg=C_WHITE)
        container.pack(fill=tk.BOTH, expand=True)

        self._wcanvas = tk.Canvas(container, bg=C_WHITE, highlightthickness=0)
        vsb = tk.Scrollbar(container, orient=tk.VERTICAL,   command=self._wcanvas.yview)
        hsb = tk.Scrollbar(container, orient=tk.HORIZONTAL, command=self._wcanvas.xview)
        self._wcanvas.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        hsb.pack(side=tk.BOTTOM, fill=tk.X)
        vsb.pack(side=tk.RIGHT,  fill=tk.Y)
        self._wcanvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._grid_frame = tk.Frame(self._wcanvas, bg=C_WHITE)
        self._wcanvas.create_window((0, 0), window=self._grid_frame, anchor=tk.NW)
        self._grid_frame.bind(
            "<Configure>",
            lambda e: self._wcanvas.configure(scrollregion=self._wcanvas.bbox("all")),
        )

        # Mouse-wheel scroll
        def _on_mousewheel(event):
            self._wcanvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        self._wcanvas.bind_all("<MouseWheel>", _on_mousewheel)

    def _refresh_week_grid(self):
        for w in self._grid_frame.winfo_children():
            w.destroy()

        week_dates = [self.current_week_start + timedelta(days=i) for i in range(7)]
        ws = str(self.current_week_start)
        we = str(self.current_week_start + timedelta(days=6))
        tests = db.get_tests_for_week(ws, we)

        cells = {}
        for t in tests:
            cells.setdefault((t["date"], t["time_slot"]), []).append(t)

        today = date.today()

        # Header row
        _grid_hdr(self._grid_frame, "Horário", 0, 0, width=14)
        for col, d in enumerate(week_dates):
            _grid_hdr(
                self._grid_frame,
                f"{DAY_ABBR[col]}\n{d.strftime('%d/%m')}",
                0, col + 1,
                today=(d == today),
                width=22,
            )

        # Data rows
        for row, slot in enumerate(db.get_time_slot_labels()):
            _grid_slot(self._grid_frame, slot, row + 1)
            for col, d in enumerate(week_dates):
                date_str = str(d)
                cell_tests = cells.get((date_str, slot), [])
                self._make_cell(date_str, slot, cell_tests, row + 1, col + 1)

        # Weekly load summary (Fiscal + Banca + Apoio) below the grid
        week_counts = db.get_classroom_counts_for_week(ws, we)
        summary = _lf(self._grid_frame, "Atribuições na Semana")
        summary.grid(row=len(db.get_time_slot_labels()) + 1, column=0, columnspan=8,
                     sticky="ew", padx=1, pady=(10, 4))
        teachers = sorted(db.get_teachers(), key=lambda t: t["name"].lower())
        per_row = 6
        for i, t in enumerate(teachers):
            cnt = week_counts.get(t["id"], 0)
            tk.Label(summary, text=f"{t['name']}: {cnt} salas",
                     bg=C_CELL_FILLED if cnt else C_CELL_EMPTY,
                     fg="#000" if cnt else "#999",
                     font=("Arial", 10), anchor=tk.W, padx=6, pady=3,
                     relief=tk.GROOVE, bd=1).grid(
                row=i // per_row, column=i % per_row, sticky="ew", padx=2, pady=2)
        for c in range(per_row):
            summary.columnconfigure(c, weight=1)
        if not teachers:
            tk.Label(summary, text="Nenhum professor cadastrado.",
                     bg=C_WHITE, fg="#999").grid(row=0, column=0, sticky=tk.W)

        self._grid_frame.columnconfigure(0, weight=0)
        for c in range(1, 8):
            self._grid_frame.columnconfigure(c, weight=1)

    def _make_cell(self, date_str, time_slot, tests, row, col):
        bg = C_CELL_FILLED if tests else C_CELL_EMPTY
        frame = tk.Frame(self._grid_frame, bg=bg, relief=tk.GROOVE, bd=1)
        frame.grid(row=row, column=col, sticky="nsew", padx=1, pady=1)

        if tests:
            for t in tests:
                # Subject header — bold, coloured banner
                tk.Label(frame, text=t["subject"],
                         bg=C_DARK, fg=C_WHITE,
                         font=("Arial", 12, "bold"),
                         anchor=tk.W, padx=6, pady=4).pack(fill=tk.X, pady=(2, 0))

                # Detail lines
                sup = t.get("supervisor_name") or "—"
                hlp = t.get("helper_name") or "—"
                detail_lines = [f"Banca: {sup}", f"Apoio: {hlp}"]
                for ct in t.get("classroom_teachers", []):
                    detail_lines.append(
                        f"{ct['classroom_name']}: {ct.get('teacher_name') or '—'}")
                tk.Label(frame, text="\n".join(detail_lines),
                         bg=bg, font=("Arial", 11),
                         justify=tk.LEFT, anchor=tk.W, padx=6, pady=3).pack(fill=tk.X)
        else:
            tk.Label(frame, text="clique\npara agendar", bg=bg, fg="#bbb",
                     font=("Arial", 10), justify=tk.CENTER, pady=10).pack(expand=True)

        cmd = lambda e, ds=date_str, ts=time_slot: self._open_cell(ds, ts)
        frame.bind("<Button-1>", cmd)
        for child in frame.winfo_children():
            child.bind("<Button-1>", cmd)

    def _open_cell(self, date_str, time_slot):
        dlg = CellDialog(self.root, date_str, time_slot)
        self.root.wait_window(dlg.top)
        self.refresh()

    # ── Teacher tab ───────────────────────────────────────────────────────────

    def _build_teacher_tab(self):
        f = self._tab_teach

        form = _lf(f, "Adicionar Professor")
        form.pack(fill=tk.X, padx=14, pady=14)

        tk.Label(form, text="Nome:", bg=C_WHITE).grid(row=0, column=0, sticky=tk.W, padx=4, pady=5)
        self._t_name = tk.StringVar()
        e = tk.Entry(form, textvariable=self._t_name, width=34)
        e.grid(row=0, column=1, padx=8, sticky=tk.W)
        e.bind("<Return>", lambda _: self._add_teacher())

        tk.Label(form, text="Disciplina:", bg=C_WHITE).grid(row=1, column=0, sticky=tk.W, padx=4, pady=5)
        self._t_subj = tk.StringVar()
        self._t_subj_cb = ttk.Combobox(form, textvariable=self._t_subj, state="readonly", width=32)
        self._t_subj_cb.grid(row=1, column=1, padx=8, sticky=tk.W)

        _btn(form, "Adicionar Professor", self._add_teacher, bg=C_SUCCESS).grid(
            row=2, column=1, sticky=tk.W, pady=8
        )

        lst = _lf(f, "Professores Cadastrados")
        lst.pack(fill=tk.BOTH, expand=True, padx=14, pady=(0, 14))

        self._t_tree = _tree(lst, ("Nº", "Nome", "Disciplina"), (40, 220, 220))
        self._t_sort_col = None   # "name" | "subject"
        self._t_sort_rev = False
        self._t_tree.heading("c1", text="Nome",       command=lambda: self._sort_teachers("name"))
        self._t_tree.heading("c2", text="Disciplina", command=lambda: self._sort_teachers("subject"))
        self._t_tree.bind("<Double-1>", lambda e: self._edit_teacher())
        btn_row = tk.Frame(lst, bg=C_WHITE)
        btn_row.pack(pady=6)
        _btn(btn_row, "Editar Selecionado",  self._edit_teacher,   bg=C_ACCENT).pack(side=tk.LEFT, padx=4)
        _btn(btn_row, "Remover Selecionado", self._remove_teacher, bg=C_DANGER).pack(side=tk.LEFT, padx=4)

    def _add_teacher(self):
        name = self._t_name.get().strip()
        subj = self._t_subj.get().strip()
        if not name or not subj:
            messagebox.showwarning("Atenção", "Preencha o nome e a disciplina.")
            return
        if any(t["name"].lower() == name.lower() for t in db.get_teachers()):
            messagebox.showwarning("Atenção", f"Já existe um professor com o nome «{name}».")
            return
        db.add_teacher(name, subj)
        self._t_name.set("")
        self._t_subj.set("")
        self._refresh_teacher_list()
        self._refresh_week_grid()
        self._refresh_avail_panel()

    def _edit_teacher(self):
        sel = self._t_tree.selection()
        if not sel:
            messagebox.showwarning("Atenção", "Selecione um professor para editar.")
            return
        tid     = int(sel[0])
        values  = self._t_tree.item(sel[0])["values"]
        cur_name, cur_subj = values[1], values[2]
        subjects = [s["name"] for s in db.get_subjects()]

        def save(win, name_var, subj_var):
            name = name_var.get().strip()
            subj = subj_var.get().strip()
            if not name or not subj:
                messagebox.showwarning("Atenção", "Preencha o nome e a disciplina.", parent=win)
                return
            if any(t["name"].lower() == name.lower() and t["id"] != tid
                   for t in db.get_teachers()):
                messagebox.showwarning("Atenção",
                    f"Já existe um professor com o nome «{name}».", parent=win)
                return
            db.update_teacher(tid, name, subj)
            win.destroy()
            self._refresh_teacher_list()
            self._refresh_week_grid()
            self._refresh_avail_panel()

        _edit_dialog(self.root, "Editar Professor",
                     [("Nome", cur_name, "entry"), ("Disciplina", cur_subj, subjects)],
                     save)

    def _remove_teacher(self):
        sel = self._t_tree.selection()
        if not sel:
            messagebox.showwarning("Atenção", "Selecione um professor.")
            return
        tid  = int(sel[0])
        name = self._t_tree.item(sel[0])["values"][1]
        if messagebox.askyesno("Confirmar", f"Remover o professor «{name}»?"):
            slots = db.get_teacher_assignment_slots(tid)
            db.remove_teacher(tid)
            for date_str, time_slot in slots:
                scheduler.reassign_empty_slots(date_str, time_slot)
            self._refresh_teacher_list()
            self._refresh_week_grid()
            self._refresh_avail_panel()

    def _sort_teachers(self, col):
        if self._t_sort_col == col:
            self._t_sort_rev = not self._t_sort_rev
        else:
            self._t_sort_col = col
            self._t_sort_rev = False
        self._refresh_teacher_list()

    def _refresh_teacher_list(self):
        # Keep subject combobox in sync with the subjects table
        subjects = [s["name"] for s in db.get_subjects()]
        self._t_subj_cb["values"] = subjects
        if subjects and not self._t_subj.get():
            self._t_subj_cb.current(0)

        teachers = db.get_teachers()
        if self._t_sort_col:
            teachers.sort(key=lambda t: t[self._t_sort_col].lower(),
                          reverse=self._t_sort_rev)

        # Update heading arrows to show active sort column
        for cid, col in (("c1", "name"), ("c2", "subject")):
            label = "Nome" if col == "name" else "Disciplina"
            if self._t_sort_col == col:
                arrow = " ▲" if not self._t_sort_rev else " ▼"
            else:
                arrow = ""
            self._t_tree.heading(cid, text=label + arrow)

        self._t_tree.delete(*self._t_tree.get_children())
        for i, t in enumerate(teachers, start=1):
            self._t_tree.insert("", tk.END, iid=str(t["id"]),
                                values=(i, t["name"], t["subject"]),
                                tags=("odd" if i % 2 else "even",))

    # ── Classroom tab ─────────────────────────────────────────────────────────

    def _build_classroom_tab(self):
        f = self._tab_room

        form = _lf(f, "Adicionar Sala")
        form.pack(fill=tk.X, padx=14, pady=14)

        tk.Label(form, text="Nome/Número:", bg=C_WHITE).grid(row=0, column=0, sticky=tk.W, padx=4, pady=5)
        self._c_name = tk.StringVar()
        e = tk.Entry(form, textvariable=self._c_name, width=34)
        e.grid(row=0, column=1, padx=8, sticky=tk.W)
        e.bind("<Return>", lambda _: self._add_classroom())

        _btn(form, "Adicionar Sala", self._add_classroom, bg=C_SUCCESS).grid(
            row=1, column=1, sticky=tk.W, pady=8
        )

        lst = _lf(f, "Salas Cadastradas")
        lst.pack(fill=tk.BOTH, expand=True, padx=14, pady=(0, 14))

        self._c_tree = _tree(lst, ("Nº", "Nome/Número"), (40, 340))
        self._c_tree.bind("<Double-1>", lambda e: self._edit_classroom())
        btn_row = tk.Frame(lst, bg=C_WHITE)
        btn_row.pack(pady=6)
        _btn(btn_row, "Editar Selecionado",  self._edit_classroom,   bg=C_ACCENT).pack(side=tk.LEFT, padx=4)
        _btn(btn_row, "Remover Selecionado", self._remove_classroom, bg=C_DANGER).pack(side=tk.LEFT, padx=4)

    def _add_classroom(self):
        name = self._c_name.get().strip()
        if not name:
            messagebox.showwarning("Atenção", "Preencha o nome da sala.")
            return
        if any(c["name"].lower() == name.lower() for c in db.get_classrooms()):
            messagebox.showwarning("Atenção", f"Já existe uma sala com o nome «{name}».")
            return
        db.add_classroom(name)
        self._c_name.set("")
        self._refresh_classroom_list()
        self._refresh_avail_rooms()

    def _edit_classroom(self):
        sel = self._c_tree.selection()
        if not sel:
            messagebox.showwarning("Atenção", "Selecione uma sala para editar.")
            return
        cid      = int(sel[0])
        cur_name = self._c_tree.item(sel[0])["values"][1]

        def save(win, name_var):
            name = name_var.get().strip()
            if not name:
                messagebox.showwarning("Atenção", "Preencha o nome da sala.", parent=win)
                return
            if any(c["name"].lower() == name.lower() and c["id"] != cid
                   for c in db.get_classrooms()):
                messagebox.showwarning("Atenção",
                    f"Já existe uma sala com o nome «{name}».", parent=win)
                return
            db.update_classroom(cid, name)
            win.destroy()
            self._refresh_classroom_list()
            self._refresh_avail_rooms()

        _edit_dialog(self.root, "Editar Sala", [("Nome/Número", cur_name, "entry")], save)

    def _remove_classroom(self):
        sel = self._c_tree.selection()
        if not sel:
            messagebox.showwarning("Atenção", "Selecione uma sala.")
            return
        cid  = int(sel[0])
        name = self._c_tree.item(sel[0])["values"][1]
        if messagebox.askyesno("Confirmar", f"Remover a sala «{name}»?"):
            db.remove_classroom(cid)
            self._refresh_classroom_list()
            self._refresh_week_grid()
            self._refresh_avail_rooms()

    def _refresh_classroom_list(self):
        self._c_tree.delete(*self._c_tree.get_children())
        for i, c in enumerate(db.get_classrooms(), start=1):
            self._c_tree.insert("", tk.END, iid=str(c["id"]),
                                values=(i, c["name"]),
                                tags=("odd" if i % 2 else "even",))

    # ── Subject tab ───────────────────────────────────────────────────────────

    def _build_subject_tab(self):
        f = self._tab_subject

        form = _lf(f, "Adicionar Matéria")
        form.pack(fill=tk.X, padx=14, pady=14)

        tk.Label(form, text="Nome:", bg=C_WHITE).grid(row=0, column=0, sticky=tk.W, padx=4, pady=5)
        self._s_name = tk.StringVar()
        e = tk.Entry(form, textvariable=self._s_name, width=34)
        e.grid(row=0, column=1, padx=8, sticky=tk.W)
        e.bind("<Return>", lambda _: self._add_subject())

        _btn(form, "Adicionar Matéria", self._add_subject, bg=C_SUCCESS).grid(
            row=1, column=1, sticky=tk.W, pady=8
        )

        lst = _lf(f, "Matérias Cadastradas")
        lst.pack(fill=tk.BOTH, expand=True, padx=14, pady=(0, 14))

        self._s_tree = _tree(lst, ("Nº", "Nome"), (40, 340))
        self._s_tree.bind("<Double-1>", lambda e: self._edit_subject())
        btn_row = tk.Frame(lst, bg=C_WHITE)
        btn_row.pack(pady=6)
        _btn(btn_row, "Editar Selecionada",  self._edit_subject,   bg=C_ACCENT).pack(side=tk.LEFT, padx=4)
        _btn(btn_row, "Remover Selecionada", self._remove_subject, bg=C_DANGER).pack(side=tk.LEFT, padx=4)

    def _add_subject(self):
        name = self._s_name.get().strip()
        if not name:
            messagebox.showwarning("Atenção", "Preencha o nome da matéria.")
            return
        if any(s["name"].lower() == name.lower() for s in db.get_subjects()):
            messagebox.showwarning("Atenção", f"Já existe a matéria «{name}».")
            return
        db.add_subject(name)
        self._s_name.set("")
        self._refresh_subject_list()

    def _edit_subject(self):
        sel = self._s_tree.selection()
        if not sel:
            messagebox.showwarning("Atenção", "Selecione uma matéria para editar.")
            return
        sid      = int(sel[0])
        cur_name = self._s_tree.item(sel[0])["values"][1]

        def save(win, name_var):
            name = name_var.get().strip()
            if not name:
                messagebox.showwarning("Atenção", "Preencha o nome da matéria.", parent=win)
                return
            if any(s["name"].lower() == name.lower() and s["id"] != sid
                   for s in db.get_subjects()):
                messagebox.showwarning("Atenção",
                    f"Já existe a matéria «{name}».", parent=win)
                return
            db.update_subject(sid, name)
            win.destroy()
            self._refresh_subject_list()
            self._refresh_teacher_list()

        _edit_dialog(self.root, "Editar Matéria", [("Nome", cur_name, "entry")], save)

    def _remove_subject(self):
        sel = self._s_tree.selection()
        if not sel:
            messagebox.showwarning("Atenção", "Selecione uma matéria.")
            return
        sid  = int(sel[0])
        name = self._s_tree.item(sel[0])["values"][1]
        if messagebox.askyesno("Confirmar", f"Remover a matéria «{name}»?"):
            db.remove_subject(sid)
            self._refresh_subject_list()
            self._refresh_teacher_list()  # refresh teacher subject dropdown too

    def _refresh_subject_list(self):
        self._s_tree.delete(*self._s_tree.get_children())
        for i, s in enumerate(db.get_subjects(), start=1):
            self._s_tree.insert("", tk.END, iid=str(s["id"]),
                                values=(i, s["name"]),
                                tags=("odd" if i % 2 else "even",))

    # ── Time-slots tab ────────────────────────────────────────────────────────

    def _build_timeslot_tab(self):
        f = self._tab_slots

        form = _lf(f, "Adicionar Horário")
        form.pack(fill=tk.X, padx=14, pady=14)

        tk.Label(form, text="Horário:", bg=C_WHITE).grid(row=0, column=0, sticky=tk.W, padx=4, pady=5)
        self._sl_name = tk.StringVar()
        e = tk.Entry(form, textvariable=self._sl_name, width=34)
        e.grid(row=0, column=1, padx=8, sticky=tk.W)
        e.bind("<Return>", lambda _: self._add_timeslot())
        tk.Label(form, text='ex: "13:00 – 14:40"', bg=C_WHITE, fg="#888",
                 font=("Arial", 8)).grid(row=1, column=1, sticky=tk.W, padx=8)

        _btn(form, "Adicionar Horário", self._add_timeslot, bg=C_SUCCESS).grid(
            row=2, column=1, sticky=tk.W, pady=8
        )

        lst = _lf(f, "Horários Cadastrados")
        lst.pack(fill=tk.BOTH, expand=True, padx=14, pady=(0, 14))

        self._sl_tree = _tree(lst, ("Nº", "Horário"), (40, 340))
        self._sl_tree.bind("<Double-1>", lambda e: self._edit_timeslot())

        btn_row = tk.Frame(lst, bg=C_WHITE)
        btn_row.pack(pady=6)
        _btn(btn_row, "▲ Mover para Cima",   lambda: self._move_timeslot(-1), bg="#7f8c8d").pack(side=tk.LEFT, padx=4)
        _btn(btn_row, "▼ Mover para Baixo",  lambda: self._move_timeslot(1),  bg="#7f8c8d").pack(side=tk.LEFT, padx=4)
        _btn(btn_row, "Editar Selecionado",  self._edit_timeslot,   bg=C_ACCENT).pack(side=tk.LEFT, padx=4)
        _btn(btn_row, "Remover Selecionado", self._remove_timeslot, bg=C_DANGER).pack(side=tk.LEFT, padx=4)

    def _add_timeslot(self):
        label = self._sl_name.get().strip()
        if not label:
            messagebox.showwarning("Atenção", "Preencha o horário.")
            return
        if any(s["label"].lower() == label.lower() for s in db.get_time_slots()):
            messagebox.showwarning("Atenção", f"Já existe o horário «{label}».")
            return
        db.add_time_slot(label)
        self._sl_name.set("")
        self._refresh_timeslot_list()
        self._refresh_week_grid()
        self._refresh_avail_grid()

    def _edit_timeslot(self):
        sel = self._sl_tree.selection()
        if not sel:
            messagebox.showwarning("Atenção", "Selecione um horário para editar.")
            return
        sid       = int(sel[0])
        cur_label = self._sl_tree.item(sel[0])["values"][1]

        def save(win, label_var):
            label = label_var.get().strip()
            if not label:
                messagebox.showwarning("Atenção", "Preencha o horário.", parent=win)
                return
            if any(s["label"].lower() == label.lower() and s["id"] != sid
                   for s in db.get_time_slots()):
                messagebox.showwarning("Atenção", f"Já existe o horário «{label}».", parent=win)
                return
            db.update_time_slot(sid, label)
            win.destroy()
            self._refresh_timeslot_list()
            self._refresh_week_grid()
            self._refresh_avail_grid()

        _edit_dialog(self.root, "Editar Horário", [("Horário", cur_label, "entry")], save)

    def _remove_timeslot(self):
        sel = self._sl_tree.selection()
        if not sel:
            messagebox.showwarning("Atenção", "Selecione um horário.")
            return
        sid   = int(sel[0])
        label = self._sl_tree.item(sel[0])["values"][1]
        if messagebox.askyesno("Confirmar", f"Remover o horário «{label}»?"):
            db.remove_time_slot(sid)
            self._refresh_timeslot_list()
            self._refresh_week_grid()
            self._refresh_avail_grid()

    def _move_timeslot(self, direction):
        sel = self._sl_tree.selection()
        if not sel:
            return
        sid = int(sel[0])
        db.reorder_time_slot(sid, direction)
        self._refresh_timeslot_list()
        self._sl_tree.selection_set(str(sid))
        self._refresh_week_grid()
        self._refresh_avail_grid()

    def _refresh_timeslot_list(self):
        self._sl_tree.delete(*self._sl_tree.get_children())
        for i, s in enumerate(db.get_time_slots(), start=1):
            self._sl_tree.insert("", tk.END, iid=str(s["id"]),
                                 values=(i, s["label"]),
                                 tags=("odd" if i % 2 else "even",))

    # ── Availability tab ──────────────────────────────────────────────────────

    def _build_avail_tab(self):
        f = self._tab_avail

        top = tk.Frame(f, bg=C_WHITE, pady=10)
        top.pack(fill=tk.X, padx=14)

        tk.Label(top, text="Professor:", bg=C_WHITE, font=("Arial", 10)).pack(side=tk.LEFT)
        self._avail_var = tk.StringVar()
        self._avail_combo = ttk.Combobox(top, textvariable=self._avail_var,
                                          state="readonly", width=38)
        self._avail_combo.pack(side=tk.LEFT, padx=10)
        self._avail_combo.bind("<<ComboboxSelected>>", lambda e: self._refresh_avail_selection())

        tk.Label(
            f,
            text="Clique em uma célula para alternar entre Disponível / Indisponível na semana exibida.",
            bg=C_WHITE, fg="#555", font=("Arial", 9),
        ).pack(padx=14, anchor=tk.W, pady=(0, 6))

        self._avail_grid = tk.Frame(f, bg=C_WHITE)
        self._avail_grid.pack(fill=tk.BOTH, expand=True, padx=14, pady=6)

        rooms_lf = _lf(f, "Salas disponíveis para fiscalização")
        rooms_lf.pack(fill=tk.X, padx=14, pady=(0, 14))

        tk.Label(
            rooms_lf,
            text="Clique em uma sala para alternar entre Disponível / Indisponível "
                 "(por padrão, o professor está disponível para todas as salas).",
            bg=C_WHITE, fg="#555", font=("Arial", 9), justify=tk.LEFT,
        ).pack(anchor=tk.W, pady=(0, 6))

        self._avail_rooms = tk.Frame(rooms_lf, bg=C_WHITE)
        self._avail_rooms.pack(fill=tk.X)

    def _refresh_avail_panel(self):
        # Keep the selected teacher by id, so renames don't reset the selection
        prev_idx = self._avail_combo.current()
        prev_id = (self._avail_teachers[prev_idx]["id"]
                   if prev_idx >= 0 else None)

        teachers = db.get_teachers()
        self._avail_teachers = teachers
        names = [f"{t['name']}  ({t['subject']})" for t in teachers]
        self._avail_combo["values"] = names
        ids = [t["id"] for t in teachers]
        if prev_id in ids:
            self._avail_combo.current(ids.index(prev_id))
        elif names:
            self._avail_combo.current(0)
        else:
            self._avail_var.set("")
        self._refresh_avail_selection()

    def _refresh_avail_selection(self):
        self._refresh_avail_grid()
        self._refresh_avail_rooms()

    def _refresh_avail_grid(self):
        for w in self._avail_grid.winfo_children():
            w.destroy()

        if not self._avail_teachers:
            tk.Label(self._avail_grid, text="Nenhum professor cadastrado.",
                     bg=C_WHITE, fg="#999").pack(pady=24)
            return

        idx = self._avail_combo.current()
        if idx < 0:
            return
        teacher = self._avail_teachers[idx]

        ws = str(self.current_week_start)
        we = str(self.current_week_start + timedelta(days=6))
        unavail = set(db.get_teacher_unavailability_for_week(teacher["id"], ws, we))

        week_dates = [self.current_week_start + timedelta(days=i) for i in range(7)]

        _grid_hdr(self._avail_grid, "Horário", 0, 0, width=14)
        for col, d in enumerate(week_dates):
            _grid_hdr(self._avail_grid, f"{DAY_ABBR[col]}\n{d.strftime('%d/%m')}",
                      0, col + 1, width=12)

        for row, slot in enumerate(db.get_time_slot_labels()):
            _grid_slot(self._avail_grid, slot, row + 1)
            for col, d in enumerate(week_dates):
                date_str = str(d)
                is_unavail = (date_str, slot) in unavail
                bg   = C_DANGER  if is_unavail else C_SUCCESS
                text = "Indisponível" if is_unavail else "Disponível"
                tk.Button(
                    self._avail_grid, text=text, bg=bg, fg=C_WHITE,
                    font=("Arial", 8), relief=tk.FLAT, cursor="hand2",
                    command=lambda tid=teacher["id"], ds=date_str, ts=slot:
                        self._toggle_avail(tid, ds, ts),
                ).grid(row=row + 1, column=col + 1, sticky="nsew", padx=1, pady=1)

        for c in range(8):
            self._avail_grid.columnconfigure(c, weight=1)

    def _toggle_avail(self, teacher_id, date_str, time_slot):
        made_unavailable = db.toggle_unavailability(teacher_id, date_str, time_slot)
        if made_unavailable:
            scheduler.reassign_after_unavailability(teacher_id, date_str, time_slot)
            self._refresh_week_grid()
        self._refresh_avail_grid()

    def _refresh_avail_rooms(self):
        for w in self._avail_rooms.winfo_children():
            w.destroy()

        if not self._avail_teachers:
            return

        idx = self._avail_combo.current()
        if idx < 0:
            return
        teacher = self._avail_teachers[idx]

        classrooms = db.get_classrooms()
        if not classrooms:
            tk.Label(self._avail_rooms, text="Nenhuma sala cadastrada.",
                     bg=C_WHITE, fg="#999").pack()
            return

        unavail_rooms = db.get_teacher_unavailable_classroom_ids(teacher["id"])

        cols = 5
        for i, c in enumerate(classrooms):
            is_unavail = c["id"] in unavail_rooms
            bg   = C_DANGER if is_unavail else C_SUCCESS
            text = f"{c['name']}: {'Indisponível' if is_unavail else 'Disponível'}"
            tk.Button(
                self._avail_rooms, text=text, bg=bg, fg=C_WHITE,
                font=("Arial", 8), relief=tk.FLAT, cursor="hand2",
                command=lambda tid=teacher["id"], cid=c["id"]: self._toggle_room_avail(tid, cid),
            ).grid(row=i // cols, column=i % cols, sticky="nsew", padx=2, pady=2)

        for col in range(cols):
            self._avail_rooms.columnconfigure(col, weight=1)

    def _toggle_room_avail(self, teacher_id, classroom_id):
        db.toggle_classroom_availability(teacher_id, classroom_id)
        self._refresh_avail_rooms()


# ── Cell dialog ───────────────────────────────────────────────────────────────

class CellDialog:
    def __init__(self, parent, date_str, time_slot):
        self.date_str  = date_str
        self.time_slot = time_slot

        d         = date.fromisoformat(date_str)
        day_name  = DAYS_PT[d.weekday()]
        date_disp = d.strftime("%d/%m/%Y")

        self.top = tk.Toplevel(parent)
        self.top.title(f"Provas  —  {day_name}, {date_disp}  —  {time_slot}")
        self.top.geometry("660x560")
        self.top.resizable(True, True)
        self.top.configure(bg=C_WHITE)

        self._build()

        # grab_set after build so widgets are rendered before the grab
        self.top.update_idletasks()
        self.top.grab_set()
        self.top.focus_set()

    def _build(self):
        # Scrollable tests area
        list_lf = _lf(self.top, "Provas Agendadas")
        list_lf.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)

        self._canvas = tk.Canvas(list_lf, bg=C_WHITE, highlightthickness=0)
        sb = tk.Scrollbar(list_lf, orient=tk.VERTICAL, command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self._canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._sframe = tk.Frame(self._canvas, bg=C_WHITE)
        self._win_id = self._canvas.create_window((0, 0), window=self._sframe, anchor=tk.NW)

        # keep inner frame width in sync with canvas width
        self._canvas.bind("<Configure>",
            lambda e: self._canvas.itemconfig(self._win_id, width=e.width))
        # update scroll region whenever inner frame changes size
        self._sframe.bind("<Configure>",
            lambda e: self._canvas.configure(
                scrollregion=self._canvas.bbox("all") or (0, 0, 0, 0)))

        self._refresh_tests()

        # Add-test form
        add_lf = _lf(self.top, "Adicionar Prova")
        add_lf.pack(fill=tk.X, padx=12, pady=(0, 8))

        tk.Label(add_lf, text="Disciplina:", bg=C_WHITE).grid(row=0, column=0, sticky=tk.W, padx=4)
        self._subj_var = tk.StringVar()
        subjects = [s["name"] for s in db.get_subjects()]
        self._subj_cb = ttk.Combobox(add_lf, textvariable=self._subj_var,
                                      values=subjects, state="readonly", width=30)
        self._subj_cb.grid(row=0, column=1, padx=6)
        if subjects:
            self._subj_cb.current(0)
        _btn(add_lf, "Adicionar", self._add_test, bg=C_SUCCESS).grid(row=0, column=2, padx=10)

        _btn(self.top, "Fechar", self.top.destroy, bg="#95a5a6").pack(pady=(0, 10))

    def _refresh_tests(self):
        for w in self._sframe.winfo_children():
            w.destroy()

        tests = db.get_tests_for_cell(self.date_str, self.time_slot)
        all_teachers = db.get_teachers()
        t_opts = ["(Nenhum)"] + [t["name"] for t in all_teachers]
        t_ids  = [None]       + [t["id"]   for t in all_teachers]

        if not tests:
            tk.Label(
                self._sframe,
                text="Nenhuma prova agendada. Use o formulário abaixo para adicionar.",
                bg=C_WHITE, fg="#999", pady=18,
            ).pack()
            return

        for test in tests:
            # inject test_id into each classroom_teacher entry for the callback
            for ct in test.get("classroom_teachers", []):
                ct["_test_id"] = test["id"]
            self._build_test_row(test, t_opts, t_ids)

    def _build_test_row(self, test, t_opts, t_ids):
        frame = tk.Frame(self._sframe, bg="#f0f4f8", relief=tk.RIDGE, bd=1)
        frame.pack(fill=tk.X, padx=4, pady=4)

        # Header
        hdr = tk.Frame(frame, bg=C_CELL_HDR, pady=4)
        hdr.pack(fill=tk.X)
        tk.Label(hdr, text=f"  {test['subject']}",
                 bg=C_CELL_HDR, font=("Arial", 10, "bold")).pack(side=tk.LEFT)
        _btn(hdr, "✕ Excluir",
             lambda tid=test["id"]: self._remove_test(tid),
             bg=C_DANGER, font=("Arial", 8)).pack(side=tk.RIGHT, padx=6, pady=2)

        # Supervisor and helper
        self._dropdown_row(frame, "Banca:", test, t_opts, t_ids, "supervisor")
        self._dropdown_row(frame, "Apoio:", test, t_opts, t_ids, "helper")

        # One row per classroom
        if test["classroom_teachers"]:
            sep = tk.Frame(frame, bg="#c0cfe0", height=1)
            sep.pack(fill=tk.X, padx=8, pady=(6, 0))
            tk.Label(frame, text="Fiscais de sala:", bg="#f0f4f8",
                     font=("Arial", 8, "italic"), fg="#555").pack(anchor=tk.W, padx=10)

        for ct in test["classroom_teachers"]:
            self._classroom_row(frame, ct, t_opts, t_ids)

    def _dropdown_row(self, parent, label, test, t_opts, t_ids, role):
        row = tk.Frame(parent, bg="#f0f4f8", pady=3)
        row.pack(fill=tk.X, padx=10)
        tk.Label(row, text=label, bg="#f0f4f8", width=24, anchor=tk.W).pack(side=tk.LEFT)

        key = "supervisor_name" if role == "supervisor" else "helper_name"
        var = tk.StringVar(value=test.get(key) or "(Nenhum)")
        cb = ttk.Combobox(row, textvariable=var, values=t_opts, state="readonly", width=28)
        cb.pack(side=tk.LEFT, padx=6)

        def on_change(event, tid=test["id"], v=var, opts=t_opts, ids=t_ids, r=role):
            sel = v.get()
            if sel in opts:
                new_id = ids[opts.index(sel)]
                if r == "supervisor":
                    db.update_supervisor(tid, new_id)
                else:
                    db.update_helper(tid, new_id)

        cb.bind("<<ComboboxSelected>>", on_change)

    def _classroom_row(self, parent, ct, t_opts, t_ids):
        """One teacher-assignment row for a single classroom."""
        row = tk.Frame(parent, bg="#f0f4f8", pady=3)
        row.pack(fill=tk.X, padx=10)
        tk.Label(row, text=ct["classroom_name"] + ":", bg="#f0f4f8",
                 width=24, anchor=tk.W).pack(side=tk.LEFT)

        var = tk.StringVar(value=ct.get("teacher_name") or "(Nenhum)")
        cb = ttk.Combobox(row, textvariable=var, values=t_opts, state="readonly", width=28)
        cb.pack(side=tk.LEFT, padx=6)

        def on_change(event, cid=ct["classroom_id"],
                      tid=ct.get("_test_id"), v=var, opts=t_opts, ids=t_ids):
            sel = v.get()
            if sel in opts:
                new_id = ids[opts.index(sel)]
                db.set_classroom_teacher(tid, cid, new_id)

        cb.bind("<<ComboboxSelected>>", on_change)
        return row

    def _add_test(self):
        subject = self._subj_var.get().strip()
        if not subject:
            messagebox.showwarning("Atenção", "Selecione a disciplina da prova.")
            return
        if not db.get_classrooms():
            messagebox.showwarning("Atenção", "Cadastre pelo menos uma sala antes de agendar.")
            return
        test_id = db.add_test(self.date_str, self.time_slot, subject)
        scheduler.auto_assign(test_id, self.date_str, self.time_slot, subject)
        self._refresh_tests()

    def _remove_test(self, test_id):
        if messagebox.askyesno("Confirmar", "Remover esta prova e sua alocação de supervisores?"):
            db.remove_test(test_id)
            self._refresh_tests()


# ── Week picker dialog ────────────────────────────────────────────────────────

_MONTH_NAMES = [
    "", "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
]


class WeekPickerDialog:
    def __init__(self, parent, current_week_start, on_select):
        self._on_select = on_select
        self._current_week_start = current_week_start
        self._year  = current_week_start.year
        self._month = current_week_start.month

        self.top = tk.Toplevel(parent)
        self.top.title("Escolher Semana")
        self.top.resizable(False, False)
        self.top.configure(bg=C_WHITE)
        self._build()
        self.top.update_idletasks()
        self.top.grab_set()
        self.top.focus_set()

    def _build(self):
        # ── Month navigation header ──
        hdr = tk.Frame(self.top, bg=C_DARK, pady=6)
        hdr.pack(fill=tk.X)

        _btn(hdr, "◀", self._prev_month, bg=C_ACCENT).pack(side=tk.LEFT, padx=8)
        self._month_lbl = tk.Label(hdr, text="", bg=C_DARK, fg=C_WHITE,
                                    font=("Arial", 11, "bold"), width=20)
        self._month_lbl.pack(side=tk.LEFT, expand=True)
        _btn(hdr, "▶", self._next_month, bg=C_ACCENT).pack(side=tk.RIGHT, padx=8)

        # ── Calendar grid ──
        grid = tk.Frame(self.top, bg=C_WHITE, padx=12, pady=10)
        grid.pack()

        for col, abbr in enumerate(DAY_ABBR):
            tk.Label(grid, text=abbr, bg=C_DARK, fg=C_WHITE,
                     font=("Arial", 8, "bold"), width=6, pady=4).grid(
                row=0, column=col, padx=1, pady=1)

        self._btns = []
        for r in range(6):
            row_btns = []
            for c in range(7):
                b = tk.Button(grid, text="", width=6, relief=tk.FLAT,
                              font=("Arial", 9), bd=0)
                b.grid(row=r + 1, column=c, padx=1, pady=1)
                row_btns.append(b)
            self._btns.append(row_btns)

        # ── Cancel ──
        _btn(self.top, "Cancelar", self.top.destroy, bg="#95a5a6").pack(pady=(4, 10))

        self._draw()

    def _prev_month(self):
        if self._month == 1:
            self._month, self._year = 12, self._year - 1
        else:
            self._month -= 1
        self._draw()

    def _next_month(self):
        if self._month == 12:
            self._month, self._year = 1, self._year + 1
        else:
            self._month += 1
        self._draw()

    def _draw(self):
        self._month_lbl.config(text=f"{_MONTH_NAMES[self._month]}  {self._year}")
        today = date.today()

        # monthcalendar returns weeks Mon–Sun; 0 means no day in that slot
        weeks = _cal.monthcalendar(self._year, self._month)
        while len(weeks) < 6:
            weeks.append([0] * 7)

        for r, week in enumerate(weeks):
            for c, day in enumerate(week):
                btn = self._btns[r][c]
                if day == 0:
                    btn.config(text="", state=tk.DISABLED,
                               bg=C_WHITE, fg=C_WHITE, cursor="")
                else:
                    d          = date(self._year, self._month, day)
                    week_start = _week_start(d)
                    is_today   = (d == today)
                    is_active  = (week_start == self._current_week_start)

                    if is_today:
                        bg, fg = C_DANGER, C_WHITE
                    elif is_active:
                        bg, fg = C_ACCENT, C_WHITE
                    else:
                        bg, fg = C_LIGHT, "#333"

                    btn.config(
                        text=str(day), state=tk.NORMAL,
                        bg=bg, fg=fg, cursor="hand2",
                        command=lambda ws=week_start: self._select(ws),
                    )

    def _select(self, week_start):
        self._on_select(week_start)
        self.top.destroy()


# ── Small helpers ─────────────────────────────────────────────────────────────

def _edit_dialog(parent, title, fields, on_save):
    """
    Generic edit dialog.
    fields: list of (label, current_value, widget_spec)
      widget_spec = "entry"        → plain text entry
      widget_spec = [list of str]  → readonly combobox
    on_save(win, *vars) is called with the Toplevel and one StringVar per field.
    """
    win = tk.Toplevel(parent)
    win.title(title)
    win.resizable(False, False)
    win.configure(bg=C_WHITE)

    frm = tk.Frame(win, bg=C_WHITE, padx=20, pady=16)
    frm.pack(fill=tk.BOTH, expand=True)

    vars_ = []
    for row_idx, (lbl, cur_val, spec) in enumerate(fields):
        tk.Label(frm, text=lbl + ":", bg=C_WHITE, anchor=tk.W).grid(
            row=row_idx, column=0, sticky=tk.W, padx=(0, 10), pady=6)
        var = tk.StringVar(value=cur_val)
        if spec == "entry":
            tk.Entry(frm, textvariable=var, width=30).grid(
                row=row_idx, column=1, sticky=tk.W)
        else:
            cb = ttk.Combobox(frm, textvariable=var, values=spec,
                              state="readonly", width=28)
            cb.grid(row=row_idx, column=1, sticky=tk.W)
            if cur_val in spec:
                cb.current(spec.index(cur_val))
        vars_.append(var)

    btn_row = tk.Frame(win, bg=C_WHITE, pady=10)
    btn_row.pack()
    _btn(btn_row, "Salvar",    lambda: on_save(win, *vars_), bg=C_SUCCESS).pack(side=tk.LEFT, padx=6)
    _btn(btn_row, "Cancelar",  win.destroy, bg="#95a5a6").pack(side=tk.LEFT, padx=6)

    win.update_idletasks()
    win.grab_set()
    win.focus_set()


def _btn(parent, text, command, bg=C_ACCENT, font=("Arial", 9)):
    return tk.Button(parent, text=text, command=command,
                     bg=bg, fg=C_WHITE, relief=tk.FLAT,
                     font=font, padx=10, pady=4, cursor="hand2")


def _lf(parent, text):
    return tk.LabelFrame(parent, text=text, font=("Arial", 10, "bold"),
                         padx=12, pady=8, bg=C_WHITE)


def _tree(parent, col_labels, col_widths):
    col_ids = [f"c{i}" for i in range(len(col_labels))]
    tree = ttk.Treeview(parent, columns=col_ids, show="headings", height=18)
    for cid, lbl, w in zip(col_ids, col_labels, col_widths):
        tree.heading(cid, text=lbl)
        tree.column(cid, width=w, stretch=(w > 60))
    tree.tag_configure("odd",  background="#f5f7fa")
    tree.tag_configure("even", background="#dce8f3")
    sb = ttk.Scrollbar(parent, orient=tk.VERTICAL, command=tree.yview)
    tree.configure(yscrollcommand=sb.set)
    sb.pack(side=tk.RIGHT, fill=tk.Y)
    tree.pack(fill=tk.BOTH, expand=True)
    return tree


def _grid_hdr(parent, text, row, col, today=False, width=14):
    bg = C_DANGER if today else C_DARK
    tk.Label(parent, text=text, bg=bg, fg=C_WHITE,
             font=("Arial", 9, "bold"), width=width, pady=6,
             relief=tk.RAISED).grid(row=row, column=col, sticky="nsew", padx=1, pady=1)


def _grid_slot(parent, text, row):
    tk.Label(parent, text=text, bg=C_LIGHT, font=("Arial", 8),
             width=14, pady=6, wraplength=95).grid(
        row=row, column=0, sticky="nsew", padx=1, pady=1
    )
