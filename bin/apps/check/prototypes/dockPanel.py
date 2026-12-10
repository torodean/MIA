#!/usr/bin/env python3
"""
@file    dockPanel.py
@author  Antonius Torode
@date    12/10/2026

@note I'm having an AI help me in experimentation with these prototypes, 
since I'm not quite sure how to setup the UI to do what I want it to do.
This is just prototyping/test code.

A standalone prototype for the CHECK UI's side panels. The main window
holds the board, and each side panel is a Toplevel made transient to the
main window. The window manager then treats each panel as part of the
main window's group: minimizing the main window minimizes the open
panels with it, restoring brings them back, and the panels keep no
taskbar entries of their own. This replaces the Xlib WM_STATE polling
the earlier prototype needed (see slidePanel.py).

A Configure binding on the main window keeps each open panel flush
against its edge while the window moves or is resized. The manager draws
each panel's title bar above the y it is given, so the panel measures
its own title bar on first map and asks for the frame that much higher,
which lines the panel's content up with the main window's top. Opening
or closing a panel only maps or withdraws the panel's own window, so the
main window never moves. The panels keep their title bars: stripping
them with overrideredirect() takes the window back out of the manager's
control, which is what made minimize handling hard in the first place.
This file exists to test the panel behavior before adding it to the
CHECK UI.
"""
import tkinter as tk

WINDOW_W = 300
WINDOW_H = 200
SIDE_W = 150

# Largest title bar height the measured frame offset is allowed to be.
# A bigger measurement means the manager clamped the panel into the
# work area, not that it drew a taller title bar.
TITLE_BAR_MAX = 64


class App(tk.Tk):
    """
    A demo window with one panel beside each of its left and right edges.
    """

    def __init__(self):
        super().__init__()
        self.title("Main")
        self.geometry(f"{WINDOW_W}x{WINDOW_H}")

        left = tk.Button(self, text="Left",
                         command=lambda: self.toggle("left"))
        left.pack(side="left", expand=True, fill="both")
        right = tk.Button(self, text="Right",
                          command=lambda: self.toggle("right"))
        right.pack(side="right", expand=True, fill="both")

        # One panel window per side, built on first use. The dict also
        # records whether each side is currently open, so a toggle is a
        # flag flip plus a withdraw or deiconify. titleBars holds each
        # panel's measured manager title bar height, used to dock the
        # panel's content level with the main window's top.
        self.panels = {"left": None, "right": None}
        self.openSides = {"left": False, "right": False}
        self.titleBars = {"left": 0, "right": 0}

        self.bind("<Configure>", self.onMainConfigure)

    # ----- panel windows -----

    def createPanel(self, side):
        """
        Builds one side's panel window, hidden until it opens.

        @param side "left" or "right", the edge the panel docks to.
        @return The new, withdrawn panel window.
        """
        win = tk.Toplevel(self)
        win.title(side.capitalize())
        # Group the panel with the main window: the manager minimizes
        # and restores it along with the main window, keeps it above the
        # main window, and keeps it off the taskbar.
        win.transient(self)
        win.resizable(False, False)
        # The title bar's close button acts as a toggle, so the open
        # flag stays in sync with however the panel was closed.
        win.protocol("WM_DELETE_WINDOW", lambda: self.toggle(side))
        # The first placement can only guess where the manager's frame
        # ends and the content begins, so re-dock once the panel maps.
        win.bind("<Map>", lambda event: self.onPanelMap(side))
        label = tk.Label(win, text=side)
        label.pack(expand=True, fill="both")
        win.withdraw()
        return win

    def toggle(self, side):
        """
        Opens the side's panel when it is closed, and closes it when it
        is open.

        @param side "left" or "right", the edge the panel docks to.
        """
        if self.panels[side] is None:
            self.panels[side] = self.createPanel(side)
        win = self.panels[side]
        if self.openSides[side]:
            self.openSides[side] = False
            win.withdraw()
        else:
            self.openSides[side] = True
            self.placePanel(side)
            win.deiconify()

    # ----- geometry -----

    def placePanel(self, side):
        """
        Places one open panel flush against the main window's edge,
        clamped to the screen.

        @param side "left" or "right", the edge the panel docks to.
        """
        win = self.panels[side]
        screenW = self.winfo_screenwidth()
        screenH = self.winfo_screenheight()
        height = min(self.winfo_height(), screenH)
        x = self.winfo_rootx()
        if side == "left":
            x -= SIDE_W
        else:
            x += self.winfo_width()
        x = max(0, min(x, screenW - SIDE_W))
        y = max(0, min(self.winfo_rooty(), screenH - height))
        # The manager puts the frame's top at the requested y and draws
        # its title bar above the content, which would leave the panel's
        # content that much lower than the main window. Ask for the
        # frame higher by the measured title bar height so the contents
        # line up.
        y -= self.titleBars[side]
        win.geometry(f"{SIDE_W}x{height}+{x}+{y}")

    def onPanelMap(self, side):
        """
        Measures one panel's manager title bar and re-docks the panel.
        Runs on every map, including a restore from minimize, so a
        manager change corrects itself.

        @param side "left" or "right", the edge the panel docks to.
        """
        win = self.panels[side]
        if not self.openSides[side]:
            return
        # The requested y is the frame's top, and winfo_rooty() is the
        # content's top, so their difference is the title bar height.
        requestedY = int(win.geometry().split("+")[2])
        measured = win.winfo_rooty() - requestedY
        if 0 <= measured <= TITLE_BAR_MAX and measured != self.titleBars[side]:
            self.titleBars[side] = measured
            # A geometry request issued while the manager is still
            # placing the newly mapped window is dropped, so the
            # corrected placement waits for the map to settle.
            self.after_idle(lambda: self.placePanel(side))

    def onMainConfigure(self, event):
        """
        Keeps the open panels beside the main window while it moves or
        is resized.

        @param event The Configure event; ignored unless it came from
               the main window itself.
        """
        if event.widget is not self:
            return
        for side, isOpen in self.openSides.items():
            if isOpen:
                self.placePanel(side)


if __name__ == "__main__":
    App().mainloop()
