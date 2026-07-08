import tkinter as tk
import ctypes
import ctypes.wintypes
import json
import os


# =========================================================
# CONFIG
# =========================================================

DOT_SIZE = 28

MARGIN_RIGHT = 20
MARGIN_TOP = 20

GREEN = "#00ff66"
RED = "#ff3344"

TRANSPARENT_COLOR = "#010101"

UPDATE_INTERVAL_MS = 100


# =========================================================
# PATHS
# =========================================================

BASE_DIR = os.path.dirname(
    os.path.abspath(__file__)
)

CONFIG_FILE = os.path.join(
    BASE_DIR,
    "config.json"
)


# =========================================================
# WINDOWS API
# =========================================================

user32 = ctypes.windll.user32


# =========================================================
# CAPS LOCK STATE
# =========================================================

def is_caps_lock_on():
    """
    Returns:
        True  -> Caps Lock ON
        False -> Caps Lock OFF
    """

    VK_CAPITAL = 0x14

    return bool(
        user32.GetKeyState(VK_CAPITAL) & 1
    )


# =========================================================
# GET ALL MONITORS
# =========================================================

def get_monitors():
    monitors = []

    MONITOR_ENUM_PROC = ctypes.WINFUNCTYPE(
        ctypes.c_int,
        ctypes.c_ulong,
        ctypes.c_ulong,
        ctypes.POINTER(
            ctypes.wintypes.RECT
        ),
        ctypes.c_double
    )

    def callback(
        hMonitor,
        hdcMonitor,
        lprcMonitor,
        dwData
    ):
        rect = lprcMonitor.contents

        monitor = {
            "left": rect.left,
            "top": rect.top,
            "right": rect.right,
            "bottom": rect.bottom,
            "width": rect.right - rect.left,
            "height": rect.bottom - rect.top
        }

        monitors.append(monitor)

        return 1

    callback_func = MONITOR_ENUM_PROC(
        callback
    )

    user32.EnumDisplayMonitors(
        0,
        0,
        callback_func,
        0
    )

    return monitors


# =========================================================
# CONFIG MANAGER
# =========================================================

class ConfigManager:

    def __init__(self):
        self.data = {
            "positions": {}
        }

        self.load()

    # -----------------------------------------------------

    def load(self):
        if not os.path.exists(CONFIG_FILE):
            return

        try:
            with open(
                CONFIG_FILE,
                "r",
                encoding="utf-8"
            ) as file:

                loaded_data = json.load(file)

                if isinstance(loaded_data, dict):
                    self.data = loaded_data

                if "positions" not in self.data:
                    self.data["positions"] = {}

        except Exception as error:
            print(
                "Could not load config:",
                error
            )

    # -----------------------------------------------------

    def save(self):
        try:
            with open(
                CONFIG_FILE,
                "w",
                encoding="utf-8"
            ) as file:

                json.dump(
                    self.data,
                    file,
                    indent=4
                )

        except Exception as error:
            print(
                "Could not save config:",
                error
            )

    # -----------------------------------------------------

    def get_position(
        self,
        monitor_key
    ):
        return self.data[
            "positions"
        ].get(monitor_key)

    # -----------------------------------------------------

    def set_position(
        self,
        monitor_key,
        x,
        y
    ):
        self.data[
            "positions"
        ][monitor_key] = {
            "x": x,
            "y": y
        }

        self.save()


# =========================================================
# MONITOR KEY
# =========================================================

def get_monitor_key(monitor):
    """
    Creates a stable-ish key based on monitor geometry.

    Example:
    0_0_1920_1080
    """

    return (
        f"{monitor['left']}_"
        f"{monitor['top']}_"
        f"{monitor['width']}_"
        f"{monitor['height']}"
    )


# =========================================================
# CHECK POSITION VALIDITY
# =========================================================

def is_position_on_any_monitor(
    x,
    y,
    monitors
):
    """
    Prevent restoring indicator completely
    outside visible screens.
    """

    for monitor in monitors:

        if (
            x >= monitor["left"]
            and
            x < monitor["right"]
            and
            y >= monitor["top"]
            and
            y < monitor["bottom"]
        ):
            return True

    return False


# =========================================================
# INDICATOR WINDOW
# =========================================================

class IndicatorWindow:

    def __init__(
        self,
        master,
        monitor,
        monitor_index,
        all_monitors,
        config_manager
    ):
        self.master = master

        self.monitor = monitor

        self.monitor_index = monitor_index

        self.all_monitors = all_monitors

        self.config_manager = config_manager

        self.monitor_key = get_monitor_key(
            monitor
        )

        # ---------------------------------------------
        # Create window
        # ---------------------------------------------

        self.window = tk.Toplevel(
            master
        )

        # Remove title bar
        self.window.overrideredirect(
            True
        )

        # Always on top
        self.window.attributes(
            "-topmost",
            True
        )

        # Transparent background
        self.window.configure(
            bg=TRANSPARENT_COLOR
        )

        self.window.wm_attributes(
            "-transparentcolor",
            TRANSPARENT_COLOR
        )

        # ---------------------------------------------
        # Get initial position
        # ---------------------------------------------

        x, y = self.get_initial_position()

        self.window.geometry(
            f"{DOT_SIZE}x{DOT_SIZE}+{x}+{y}"
        )

        # ---------------------------------------------
        # Canvas
        # ---------------------------------------------

        self.canvas = tk.Canvas(
            self.window,
            width=DOT_SIZE,
            height=DOT_SIZE,
            bg=TRANSPARENT_COLOR,
            highlightthickness=0,
            bd=0,
            cursor="hand2"
        )

        self.canvas.pack()

        # ---------------------------------------------
        # Draw dot
        # ---------------------------------------------

        self.dot = self.canvas.create_oval(
            2,
            2,
            DOT_SIZE - 2,
            DOT_SIZE - 2,
            fill=RED,
            outline=""
        )

        # ---------------------------------------------
        # Drag state
        # ---------------------------------------------

        self.drag_start_x = 0
        self.drag_start_y = 0

        # ---------------------------------------------
        # Bind mouse events
        # ---------------------------------------------

        self.canvas.bind(
            "<ButtonPress-1>",
            self.start_drag
        )

        self.canvas.bind(
            "<B1-Motion>",
            self.do_drag
        )

        self.canvas.bind(
            "<ButtonRelease-1>",
            self.stop_drag
        )

        # Right click closes app
        self.canvas.bind(
            "<ButtonPress-3>",
            self.close_app
        )

        # ---------------------------------------------
        # Apply Windows styles
        # ---------------------------------------------

        self.window.after(
            100,
            self.apply_window_style
        )

    # =====================================================
    # INITIAL POSITION
    # =====================================================

    def get_initial_position(self):

        saved_position = (
            self.config_manager
            .get_position(
                self.monitor_key
            )
        )

        # ---------------------------------------------
        # Restore saved position
        # ---------------------------------------------

        if saved_position:

            x = saved_position.get("x")
            y = saved_position.get("y")

            if (
                isinstance(x, int)
                and
                isinstance(y, int)
                and
                is_position_on_any_monitor(
                    x,
                    y,
                    self.all_monitors
                )
            ):

                print(
                    f"Monitor "
                    f"{self.monitor_index + 1}: "
                    f"restoring position "
                    f"({x}, {y})"
                )

                return x, y

        # ---------------------------------------------
        # Default top-right position
        # ---------------------------------------------

        x = (
            self.monitor["right"]
            - DOT_SIZE
            - MARGIN_RIGHT
        )

        y = (
            self.monitor["top"]
            + MARGIN_TOP
        )

        print(
            f"Monitor "
            f"{self.monitor_index + 1}: "
            f"using default position "
            f"({x}, {y})"
        )

        return x, y

    # =====================================================
    # WINDOWS STYLE
    # =====================================================

    def apply_window_style(self):
        """
        Hides indicator from Alt+Tab/taskbar
        where possible.

        We intentionally DO NOT use:
        WS_EX_TRANSPARENT

        because that would disable dragging.
        """

        hwnd = user32.GetParent(
            self.window.winfo_id()
        )

        GWL_EXSTYLE = -20

        WS_EX_LAYERED = 0x00080000
        WS_EX_TOOLWINDOW = 0x00000080

        current_style = (
            user32.GetWindowLongW(
                hwnd,
                GWL_EXSTYLE
            )
        )

        new_style = (
            current_style
            | WS_EX_LAYERED
            | WS_EX_TOOLWINDOW
        )

        user32.SetWindowLongW(
            hwnd,
            GWL_EXSTYLE,
            new_style
        )

    # =====================================================
    # START DRAG
    # =====================================================

    def start_drag(self, event):

        self.drag_start_x = event.x
        self.drag_start_y = event.y

    # =====================================================
    # DRAG WINDOW
    # =====================================================

    def do_drag(self, event):

        new_x = (
            self.window.winfo_x()
            + event.x
            - self.drag_start_x
        )

        new_y = (
            self.window.winfo_y()
            + event.y
            - self.drag_start_y
        )

        self.window.geometry(
            f"+{new_x}+{new_y}"
        )

    # =====================================================
    # STOP DRAG + SAVE POSITION
    # =====================================================

    def stop_drag(self, event=None):

        x = self.window.winfo_x()
        y = self.window.winfo_y()

        self.config_manager.set_position(
            self.monitor_key,
            x,
            y
        )

        print(
            f"Monitor "
            f"{self.monitor_index + 1}: "
            f"saved position "
            f"({x}, {y})"
        )

    # =====================================================
    # SET COLOR
    # =====================================================

    def set_color(self, color):

        self.canvas.itemconfig(
            self.dot,
            fill=color
        )

    # =====================================================
    # CLOSE APP
    # =====================================================

    def close_app(self, event=None):

        self.master.destroy()


# =========================================================
# MAIN APPLICATION
# =========================================================

class CapsLockIndicatorApp:

    def __init__(self):

        # ---------------------------------------------
        # Hidden root window
        # ---------------------------------------------

        self.root = tk.Tk()

        self.root.withdraw()

        # ---------------------------------------------
        # Config manager
        # ---------------------------------------------

        self.config_manager = (
            ConfigManager()
        )

        # ---------------------------------------------
        # Detect monitors
        # ---------------------------------------------

        self.monitors = get_monitors()

        print(
            f"\nDetected "
            f"{len(self.monitors)} "
            f"monitor(s):"
        )

        for index, monitor in enumerate(
            self.monitors
        ):
            print(
                f"Monitor {index + 1}: "
                f"{monitor['width']}x"
                f"{monitor['height']} "
                f"at "
                f"({monitor['left']}, "
                f"{monitor['top']})"
            )

        # ---------------------------------------------
        # Indicator list
        # ---------------------------------------------

        self.indicators = []

        # ---------------------------------------------
        # Create indicator for every monitor
        # ---------------------------------------------

        for index, monitor in enumerate(
            self.monitors
        ):

            indicator = IndicatorWindow(
                master=self.root,
                monitor=monitor,
                monitor_index=index,
                all_monitors=self.monitors,
                config_manager=(
                    self.config_manager
                )
            )

            self.indicators.append(
                indicator
            )

        # ---------------------------------------------
        # Start monitoring Caps Lock
        # ---------------------------------------------

        self.update_all_indicators()

    # =====================================================
    # UPDATE ALL INDICATORS
    # =====================================================

    def update_all_indicators(self):

        caps_on = is_caps_lock_on()

        color = (
            GREEN
            if caps_on
            else RED
        )

        for indicator in self.indicators:

            indicator.set_color(
                color
            )

        self.root.after(
            UPDATE_INTERVAL_MS,
            self.update_all_indicators
        )

    # =====================================================
    # RUN
    # =====================================================

    def run(self):

        self.root.mainloop()


# =========================================================
# START APPLICATION
# =========================================================

if __name__ == "__main__":

    app = CapsLockIndicatorApp()

    app.run()