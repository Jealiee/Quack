import sys

def get_work_area(root):
    """Return the usable screen rectangle, excluding the Windows taskbar when possible."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        rect = wintypes.RECT()
        ctypes.windll.user32.SystemParametersInfoW(
            48, 0, ctypes.byref(rect), 0
        )
        return rect.left, rect.top, rect.right, rect.bottom

    # Tk does not provide a portable taskbar/work-area API. On other
    # platforms, use the full screen dimensions as the best fallback.
    root.update_idletasks()
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()
