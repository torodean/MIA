#!/usr/bin/env python3
"""
@file    slidePanel.py
@author  Antonius Torode
@date    12/08/2026

@note I'm having an AI help me in experimentation with these prototypes, 
since I'm not quite sure how to setup the UI to do what I want it to do.
This is just prototyping/test code.

A standalone prototype for the CHECK UI's side panels. A main window holds
one panel beside each of its left and right edges. Each panel opens in its
own borderless window and slides open and closed. This file exists to test
the panel behavior before adding it to the CHECK UI.
"""
import ctypes
import tkinter as tk

WINDOW_W = 300
WINDOW_H = 200
SIDE_W = 150
SIDE_H = 200
ANIM_MS = 10      # Frame delay for the open/close animation.
STEP = 15         # Pixels per animation frame.
WATCH_MS = 100    # Poll interval for the minimized check.

# ICCCM window states, as stored in the WM_STATE property.
NORMAL_STATE = 1
ICONIC_STATE = 3


class App(tk.Tk):
    """
    A demo window with one panel beside each of its left and right edges.
    """

    def __init__(self):
        super().__init__()
        self.title("Main")
        self.geometry(f"{WINDOW_W}x{WINDOW_H}")

        left = tk.Button(self, text="Left", command=self.toggleLeft)
        left.pack(side="left", expand=True, fill="both")
        right = tk.Button(self, text="Right", command=self.toggleRight)
        right.pack(side="right", expand=True, fill="both")

        # One panel per side. Each side tracks its window, whether it is
        # showing, its current width, and its pending animation job.
        self.leftWin = None
        self.rightWin = None
        self.leftOpen = False
        self.rightOpen = False
        self.leftWidth = 0
        self.rightWidth = 0
        self.leftJob = None
        self.rightJob = None
        # True while the panels are hidden because the main window was
        # minimized, so a restore only brings back what was hidden.
        self.minimized = False

        # Xlib connection for reading WM_STATE. Tk's own signals for
        # minimize are unreliable (some window managers minimize without
        # unmapping the window) so Tk never sees an Unmap event and its
        # cached state stays "normal".
        self.x11 = None
        self.xDisplay = None
        self.wmStateAtom = 0
        self.initXlib()

        self.bind("<Configure>", self.onMainConfigure)
        self.watchJob = self.after(WATCH_MS, self.watchMinimize)

    # ----- Xlib access -----

    def initXlib(self):
        """
        Sets up the Xlib connection used to read WM_STATE, or leaves it unset.
        """
        try:
            self.x11 = ctypes.CDLL("libX11.so.6")
            self.x11.XOpenDisplay.restype = ctypes.c_void_p
            self.x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
            self.x11.XInternAtom.restype = ctypes.c_ulong
            self.x11.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_bool]
            self.x11.XGetWindowProperty.restype = ctypes.c_int
            self.x11.XGetWindowProperty.argtypes = [
                ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_long,
                ctypes.c_long, ctypes.c_bool, ctypes.c_ulong,
                ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_ulong),
                ctypes.POINTER(ctypes.c_void_p)]
            self.x11.XQueryTree.restype = ctypes.c_int
            self.x11.XQueryTree.argtypes = [
                ctypes.c_void_p, ctypes.c_ulong,
                ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_ulong),
                ctypes.POINTER(ctypes.POINTER(ctypes.c_ulong)),
                ctypes.POINTER(ctypes.c_ulong)]
            self.x11.XFree.argtypes = [ctypes.c_void_p]
            self.x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
            self.xDisplay = self.x11.XOpenDisplay(None)
            if self.xDisplay:
                self.wmStateAtom = self.x11.XInternAtom(
                    self.xDisplay, b"WM_STATE", True)
        except OSError:
            self.x11 = None
            self.xDisplay = None

    def childrenOf(self, windowId):
        """
        Returns the child window ids of the given X window.
        """
        root = ctypes.c_ulong(0)
        parent = ctypes.c_ulong(0)
        kidsPtr = ctypes.POINTER(ctypes.c_ulong)()
        count = ctypes.c_ulong(0)
        if self.x11.XQueryTree(self.xDisplay, windowId, ctypes.byref(root),
                               ctypes.byref(parent), ctypes.byref(kidsPtr),
                               ctypes.byref(count)) != 0:
            kids = [kidsPtr[i] for i in range(count.value)]
            self.x11.XFree(kidsPtr)
            return kids
        return []

    def readWmState(self, windowId):
        """
        Returns the ICCCM WM_STATE of the window, or None when unknown.
        """
        retType = ctypes.c_ulong(0)
        retFormat = ctypes.c_int(0)
        nitems = ctypes.c_ulong(0)
        after = ctypes.c_ulong(0)
        data = ctypes.c_void_p(0)
        status = self.x11.XGetWindowProperty(
            self.xDisplay, windowId, self.wmStateAtom, 0, 2, False, 0,
            ctypes.byref(retType), ctypes.byref(retFormat),
            ctypes.byref(nitems), ctypes.byref(after), ctypes.byref(data))
        if status != 0 or nitems.value < 1 or not data.value:
            return None
        state = ctypes.cast(
            data, ctypes.POINTER(ctypes.c_ulong)).contents.value
        self.x11.XFree(data)
        return state

    def readMinimized(self):
        """
        Returns whether the main window is minimized, or None when unknown.
        """
        if self.x11 is None or self.xDisplay is None or not self.wmStateAtom:
            return None
        try:
            frame = int(self.tk.call("wm", "frame", self), 16)
        except tk.TclError:
            return None
        # The window manager keeps WM_STATE on a child of the frame it
        # draws around our window.
        for kid in self.childrenOf(frame):
            state = self.readWmState(kid)
            if state is not None:
                return state == ICONIC_STATE
        return None

    # ----- geometry -----

    def clampY(self, y):
        """
        Clamps a y position so the panel stays on screen.
        """
        return max(0, min(y, self.winfo_screenheight() - SIDE_H))

    def targetWidth(self, side):
        """
        The open width on this side, clamped to the room left on screen.
        """
        if side == "left":
            room = self.winfo_rootx()
        else:
            room = self.winfo_screenwidth() - self.winfo_rootx() - self.winfo_width()
        return max(0, min(SIDE_W, room))

    def placePanel(self, side, win, width):
        """
        Places a panel flush against the main window's edge.
        """
        winX = self.winfo_rootx()
        winY = self.clampY(self.winfo_rooty())
        if side == "left":
            x = winX - width
        else:
            x = winX + self.winfo_width()
        win.geometry(f"{width}x{SIDE_H}+{x}+{winY}")

    # ----- open / close -----

    def toggleLeft(self):
        self.toggleSide("left")

    def toggleRight(self):
        self.toggleSide("right")

    def toggleSide(self, side):
        """
        Creates the side's panel if needed, then opens or closes it.
        """
        if getattr(self, side + "Win") is None:
            self.createPanel(side)
        if getattr(self, side + "Open"):
            self.closeSide(side)
        else:
            self.openSide(side)

    def createPanel(self, side):
        """
        Creates one side's panel window, hidden until it opens.
        """
        win = tk.Toplevel(self)
        win.overrideredirect(True)  # no window manager decorations
        win.configure(bd=2, relief="groove")
        label = tk.Label(win, text=side)
        if side == "left":
            label.pack(side="right", expand=True, fill="both")
        else:
            label.pack(side="left", expand=True, fill="both")
        self.placePanel(side, win, 1)
        win.withdraw()
        setattr(self, side + "Win", win)
        setattr(self, side + "Width", 0)

    def openSide(self, side):
        """
        Opens one side's panel.
        """
        setattr(self, side + "Open", True)
        win = getattr(self, side + "Win")
        self.placePanel(side, win, 1)
        win.deiconify()
        self.startSlide(side)

    def closeSide(self, side):
        """
        Closes one side's panel.
        """
        setattr(self, side + "Open", False)
        self.startSlide(side)

    # ----- open / close animation -----

    def startSlide(self, side):
        """
        Restarts the open/close animation, stopping any run still going.
        """
        job = getattr(self, side + "Job")
        if job is not None:
            self.after_cancel(job)
        self.runSlide(side)

    def runSlide(self, side):
        """
        One frame of the open/close animation, re-reading the window
        position each frame.
        """
        setattr(self, side + "Job", None)
        win = getattr(self, side + "Win")
        if win is None:
            return
        target = self.targetWidth(side) if getattr(self, side + "Open") else 0
        cur = getattr(self, side + "Width")
        if getattr(self, side + "Open"):
            new = min(target, cur + STEP)
        else:
            new = max(target, cur - STEP)
        setattr(self, side + "Width", new)
        self.placePanel(side, win, new)
        if new != target:
            job = self.after(ANIM_MS, lambda: self.runSlide(side))
            setattr(self, side + "Job", job)
            return
        if not getattr(self, side + "Open"):
            win.withdraw()

    # ----- following and minimizing -----

    def onMainConfigure(self, event):
        """
        Keeps the open panels beside the main window while it moves or is
        resized.
        """
        if event.widget is not self:
            return
        for side in ("left", "right"):
            if getattr(self, side + "Open"):
                win = getattr(self, side + "Win")
                self.placePanel(side, win, getattr(self, side + "Width"))

    def hidePanels(self, openSides):
        """
        Hides the given sides' panels.
        """
        for side in openSides:
            job = getattr(self, side + "Job")
            if job is not None:
                self.after_cancel(job)
                setattr(self, side + "Job", None)
            getattr(self, side + "Win").withdraw()

    def showPanels(self, openSides):
        """
        Shows the given sides' panels.
        """
        for side in openSides:
            win = getattr(self, side + "Win")
            self.placePanel(side, win, getattr(self, side + "Width"))
            win.deiconify()

    def watchMinimize(self):
        """
        Hides the open panels while the main window is minimized, then
        restores them.
        """
        self.watchJob = None
        openSides = [side for side in ("left", "right") if getattr(self, side + "Open")]
        if openSides:
            minimized = self.readMinimized()
            if minimized is not None:
                hidden = minimized
            else:
                # Xlib access failed, so fall back to Tk's own signals, which
                # work on window managers that unmap when they minimize.
                hidden = (self.state() not in ("normal", "zoomed")
                          or not self.winfo_ismapped())
            if hidden and not self.minimized:
                self.minimized = True
                self.hidePanels(openSides)
            elif not hidden and self.minimized:
                self.minimized = False
                self.showPanels(openSides)
        self.watchJob = self.after(WATCH_MS, self.watchMinimize)


if __name__ == "__main__":
    App().mainloop()
