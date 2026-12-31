"""Find SmartPSS window coordinates.
Usage: position SmartPSS where you want it, then run this.
It will capture the full screen and you can visually verify the crop region.
"""
import mss
import numpy as np
from PIL import ImageGrab
import tkinter as tk
from tkinter import ttk

# Try to find SmartPSS window via Windows API
try:
    import ctypes
    from ctypes import wintypes
    
    user32 = ctypes.windll.user32
    
    # Enumerate windows
    EnumWindows = user32.EnumWindows
    EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    GetWindowText = user32.GetWindowTextW
    GetWindowTextLength = user32.GetWindowTextLengthW
    IsWindowVisible = user32.IsWindowVisible
    GetWindowRect = user32.GetWindowRect
    
    found_windows = []
    
    def callback(hwnd, lParam):
        if IsWindowVisible(hwnd):
            length = GetWindowTextLength(hwnd)
            if length > 0:
                buff = ctypes.create_unicode_buffer(length + 1)
                GetWindowText(hwnd, buff, length + 1)
                title = buff.value
                if "smartpss" in title.lower() or "SmartPSS" in title:
                    rect = wintypes.RECT()
                    GetWindowRect(hwnd, ctypes.byref(rect))
                    found_windows.append({
                        "title": title,
                        "hwnd": hwnd,
                        "left": rect.left,
                        "top": rect.top,
                        "right": rect.right,
                        "bottom": rect.bottom,
                        "width": rect.right - rect.left,
                        "height": rect.bottom - rect.top
                    })
        return True
    
    EnumWindows(EnumWindowsProc(callback), 0)
    
    if found_windows:
        print("Found SmartPSS window(s):")
        for w in found_windows:
            print(f"  Title: {w['title']}")
            print(f"  Position: ({w['left']}, {w['top']})")
            print(f"  Size: {w['width']}x{w['height']}")
            print(f"  Bounds: left={w['left']}, top={w['top']}, right={w['right']}, bottom={w['bottom']}")
    else:
        print("No SmartPSS window found. Make sure it's open and visible.")
        
except Exception as e:
    print(f"Error finding window: {e}")
    print("\nFallback: use ShareX or Snipping Tool to note the window position.")