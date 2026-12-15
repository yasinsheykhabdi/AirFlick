from collections.abc import Callable
from typing import TYPE_CHECKING

import customtkinter as ctk

from src import __version__
from src.config import PROJECT_ROOT, get_app_data_dir
from src.os_actions import get_monitors, open_folder_in_explorer

if TYPE_CHECKING:
    from src.tracker import AirFlickTracker


class SettingsWindow(ctk.CTk):
    """Modern dark settings window for AirFlick with live config updates."""

    def __init__(
        self,
        tracker: "AirFlickTracker",
        on_close: Callable[[], None] | None = None,
    ) -> None:
        super().__init__()
        self.tracker = tracker
        self._on_close_cb = on_close

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.title(f"AirFlick Settings — v{__version__}")
        self.geometry("460x620")
        self.minsize(420, 520)
        self.protocol("WM_DELETE_WINDOW", self._handle_close)

        icon_path = PROJECT_ROOT / "assets" / "icon.ico"
        if icon_path.exists():
            try:
                self.iconbitmap(str(icon_path))
            except Exception:
                pass

        self._monitor_label_to_mode: dict[str, str] = {}
        self._camera_label_to_idx: dict[str, int] = {}
        self._switch_vars: dict[str, ctk.BooleanVar] = {}

        self._build_ui()
        self._sync_from_config()

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(16, 8))

        ctk.CTkLabel(
            header,
            text="AirFlick",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color="#38BDF8",
        ).pack(side="left")

        ctk.CTkLabel(
            header,
            text=f"v{__version__}",
            font=ctk.CTkFont(size=12),
            text_color="#94A3B8",
        ).pack(side="left", padx=(8, 0), pady=(6, 0))

        self.scroll_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll_frame.pack(fill="both", expand=True, padx=14, pady=6)

        self._build_device_section()
        self._build_tuning_section()
        self._build_features_section()

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=20, pady=(8, 16))

        ctk.CTkButton(
            footer,
            text="Config Folder",
            width=110,
            fg_color="#334155",
            hover_color="#475569",
            command=lambda: open_folder_in_explorer(str(get_app_data_dir())),
        ).pack(side="left")

        ctk.CTkButton(
            footer,
            text="Reset Defaults",
            width=120,
            fg_color="#7C2D12",
            hover_color="#9A3412",
            command=self._on_reset,
        ).pack(side="left", padx=8)

        ctk.CTkButton(
            footer,
            text="Done",
            width=90,
            command=self._handle_close,
        ).pack(side="right")

    def _section_card(self, title: str) -> ctk.CTkFrame:
        card = ctk.CTkFrame(self.scroll_frame, corner_radius=12)
        card.pack(fill="x", padx=6, pady=6)
        ctk.CTkLabel(
            card,
            text=title,
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#F5BA42",
        ).pack(anchor="w", padx=14, pady=(10, 6))
        return card

    def _build_device_section(self) -> None:
        card = self._section_card("Device & Display")

        # Webcam selector
        cam_row = ctk.CTkFrame(card, fg_color="transparent")
        cam_row.pack(fill="x", padx=14, pady=(2, 8))
        ctk.CTkLabel(cam_row, text="Webcam", width=95, anchor="w").pack(side="left")

        self.camera_menu = ctk.CTkOptionMenu(
            cam_row,
            values=["Camera 0"],
            command=self._on_camera_change,
        )
        self.camera_menu.pack(side="left", fill="x", expand=True, padx=(4, 6))

        ctk.CTkButton(
            cam_row,
            text="Scan",
            width=58,
            fg_color="#334155",
            hover_color="#475569",
            command=self._populate_cameras,
        ).pack(side="right")

        # Monitor selector
        mon_row = ctk.CTkFrame(card, fg_color="transparent")
        mon_row.pack(fill="x", padx=14, pady=(0, 12))
        ctk.CTkLabel(mon_row, text="Target Display", width=95, anchor="w").pack(side="left")

        self.monitor_menu = ctk.CTkOptionMenu(
            mon_row,
            values=["Primary Monitor"],
            command=self._on_monitor_change,
        )
        self.monitor_menu.pack(side="left", fill="x", expand=True, padx=(4, 0))

        self._populate_cameras()
        self._populate_monitors()

    def _populate_cameras(self) -> None:
        cameras = self.tracker.probe_available_cameras()
        self._camera_label_to_idx.clear()
        labels: list[str] = []
        active_idx = int(self.tracker.cfg.get("camera_index", self.tracker.camera_index))
        selected_label = ""

        for idx in cameras:
            label = f"Camera {idx}" + (" (Active)" if idx == active_idx else "")
            self._camera_label_to_idx[label] = idx
            labels.append(label)
            if idx == active_idx:
                selected_label = label

        if not labels:
            labels = ["Camera 0"]
            self._camera_label_to_idx["Camera 0"] = 0
            selected_label = "Camera 0"

        self.camera_menu.configure(values=labels)
        self.camera_menu.set(selected_label or labels[0])

    def _populate_monitors(self) -> None:
        monitors = get_monitors()
        self._monitor_label_to_mode.clear()
        labels: list[str] = []

        self._monitor_label_to_mode["Primary Monitor"] = "PRIMARY"
        labels.append("Primary Monitor")

        if len(monitors) > 1:
            all_label = f"All Monitors ({len(monitors)} Displays)"
            self._monitor_label_to_mode[all_label] = "ALL"
            labels.append(all_label)

        for mon in monitors:
            self._monitor_label_to_mode[mon.label] = str(mon.index)
            labels.append(mon.label)

        self.monitor_menu.configure(values=labels)

        current_mode = str(self.tracker.cfg.get("monitor_mode", "PRIMARY")).upper()
        for label, mode in self._monitor_label_to_mode.items():
            if mode == current_mode:
                self.monitor_menu.set(label)
                return
        self.monitor_menu.set("Primary Monitor")

    def _build_tuning_section(self) -> None:
        card = self._section_card("Sensitivity & 1-Euro Filter")

        self.margin_label, self.margin_slider = self._add_slider(
            card, "Active Frame Margin", 0.05, 0.35, 30, self._on_margin_change
        )
        self.scroll_label, self.scroll_slider = self._add_slider(
            card, "Scroll Speed", 0.4, 3.0, 26, self._on_scroll_change
        )
        self.cutoff_label, self.cutoff_slider = self._add_slider(
            card, "1-Euro Min Cutoff (Stability)", 0.4, 3.0, 26, self._on_filter_change
        )
        self.beta_label, self.beta_slider = self._add_slider(
            card, "1-Euro Beta (Fast Response)", 2.0, 30.0, 28, self._on_filter_change
        )

    def _add_slider(
        self,
        parent: ctk.CTkFrame,
        title: str,
        from_: float,
        to: float,
        steps: int,
        command: Callable[[float], None],
    ) -> tuple[ctk.CTkLabel, ctk.CTkSlider]:
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(2, 0))
        ctk.CTkLabel(row, text=title).pack(side="left")
        val_label = ctk.CTkLabel(row, text="", text_color="#38BDF8")
        val_label.pack(side="right")

        slider = ctk.CTkSlider(
            parent,
            from_=from_,
            to=to,
            number_of_steps=steps,
            command=command,
        )
        slider.pack(fill="x", padx=14, pady=(2, 10))
        return val_label, slider

    def _build_features_section(self) -> None:
        card = self._section_card("Hand & Features")

        hand_row = ctk.CTkFrame(card, fg_color="transparent")
        hand_row.pack(fill="x", padx=14, pady=(2, 10))
        ctk.CTkLabel(hand_row, text="Hand Mode").pack(side="left")
        self.hand_seg = ctk.CTkSegmentedButton(
            hand_row,
            values=["AUTO", "Right", "Left"],
            command=self._on_hand_change,
        )
        self.hand_seg.pack(side="right")

        toggles = [
            ("auto_yield_enabled", "Auto-Yield to Physical Mouse"),
            ("lock_enabled", "Snap Gesture to Lock PC (Win+L)"),
            ("thumb_wiper_enabled", "Thumb Wiper (Alt+Tab)"),
            ("invert_scroll", "Invert Scroll Direction"),
            ("show_hud", "Show Camera HUD Overlay"),
            ("sound_feedback", "Subtle Sound Feedback"),
        ]
        for key, label in toggles:
            var = ctk.BooleanVar(value=bool(self.tracker.cfg.get(key, False)))
            self._switch_vars[key] = var
            sw = ctk.CTkSwitch(
                card,
                text=label,
                variable=var,
                command=lambda k=key: self._on_switch_toggle(k),
            )
            sw.pack(anchor="w", padx=14, pady=5)

        ctk.CTkLabel(card, text="", height=4).pack()

    def _sync_from_config(self) -> None:
        cfg = self.tracker.cfg
        margin = float(cfg.get("margin_x", 0.16))
        scroll_spd = float(cfg.get("scroll_speed_mult", 1.0))
        cutoff = float(cfg.get("one_euro_min_cutoff", 1.2))
        beta = float(cfg.get("one_euro_beta", 12.0))

        self.margin_slider.set(margin)
        self.margin_label.configure(text=f"{int(round(margin * 100))}%")

        self.scroll_slider.set(scroll_spd)
        self.scroll_label.configure(text=f"{scroll_spd:.1f}x")

        self.cutoff_slider.set(cutoff)
        self.cutoff_label.configure(text=f"{cutoff:.1f}")

        self.beta_slider.set(beta)
        self.beta_label.configure(text=f"{beta:.1f}")

        hand_mode = str(cfg.get("hand_mode", "AUTO"))
        if hand_mode in ("AUTO", "Right", "Left"):
            self.hand_seg.set(hand_mode)

        for key, var in self._switch_vars.items():
            var.set(bool(cfg.get(key, False)))

        self._populate_monitors()

    def _on_camera_change(self, label: str) -> None:
        idx = self._camera_label_to_idx.get(label)
        if idx is not None:
            self.tracker.set_camera_index(idx)

    def _on_monitor_change(self, label: str) -> None:
        mode = self._monitor_label_to_mode.get(label, "PRIMARY")
        self.tracker.set_monitor_mode(mode)

    def _on_margin_change(self, value: float) -> None:
        v = round(float(value), 2)
        self.margin_label.configure(text=f"{int(round(v * 100))}%")
        self.tracker.update_numeric_settings(margin_x=v, margin_y=v)

    def _on_scroll_change(self, value: float) -> None:
        v = round(float(value), 1)
        self.scroll_label.configure(text=f"{v:.1f}x")
        self.tracker.update_numeric_settings(scroll_speed_mult=v)

    def _on_filter_change(self, _value: float) -> None:
        cutoff = round(float(self.cutoff_slider.get()), 1)
        beta = round(float(self.beta_slider.get()), 1)
        self.cutoff_label.configure(text=f"{cutoff:.1f}")
        self.beta_label.configure(text=f"{beta:.1f}")
        self.tracker.update_numeric_settings(
            one_euro_min_cutoff=cutoff,
            one_euro_beta=beta,
        )

    def _on_hand_change(self, mode: str) -> None:
        self.tracker.set_hand_mode(mode)

    def _on_switch_toggle(self, key: str) -> None:
        desired = bool(self._switch_vars[key].get())
        self.tracker.set_option(key, desired)

    def _on_reset(self) -> None:
        self.tracker.reset_config()
        self._sync_from_config()
        self._populate_cameras()

    def _handle_close(self) -> None:
        if self._on_close_cb is not None:
            self._on_close_cb()
        self.destroy()