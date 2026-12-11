#!/usr/bin/env python3
"""
@file    embededPanel.py
@author  Antonius Torode
@date    12/11/2026

@note I'm having an AI help me in experimentation with these prototypes, 
since I'm not quite sure how to setup the UI to do what I want it to do.
This is just prototyping/test code.

A standalone prototype for the CHECK UI's side panels. The main window
holds one panel beside each of the board's left and right edges, all in
one row. Each collapse bar toggles its panel in and out of the row, and
the board takes the space a closed panel leaves behind. Opening a panel
also grows the window by the panel's width, to the left for the network
panel and to the right for the options panel, so the board keeps its
place on screen.

Run it directly: python3 embedPanel.py
"""
import re
import tkinter as tk

import uiPalette

# Fixed width of each side panel.
PANEL_WIDTH = 280

# Collapse bar glyphs. Each points toward its panel's side.
BAR_LEFT_COLLAPSED = "\u00ab"  # Left-pointing double angle quote.
BAR_LEFT_OPEN = "\u00bb"       # Right-pointing double angle quote.
BAR_RIGHT_COLLAPSED = "\u00bb" # Right-pointing double angle quote.
BAR_RIGHT_OPEN = "\u00ab"      # Left-pointing double angle quote.


class App(tk.Tk):
    """
    A demo window with one panel beside each of its left and right edges.
    """

    def __init__(self):
        super().__init__()
        self.title("Main")
        self.configure(bg=uiPalette.background)

        # Whether each side's panel is showing.
        self.networkOpen = True
        self.optionsOpen = True
        # Offset from a geometry() position to the window's true
        # position on screen, measured once by shiftWindow().
        self.frameOffset = None

        self.createRow()

    def createRow(self):
        """
        Builds the window's one row. Pack order fixes the layout and the
        space priority: both panels and their bars are packed first, so
        they claim their fixed space, and the board is packed last and
        takes whatever is left. A closed panel is unpacked and the board
        takes its space; reopening packs it back before its bar, so each
        bar stays against the board's edge either way.
        """
        self.optionsPanel = tk.Frame(self, width=PANEL_WIDTH,
                                     bg=uiPalette.lightSquare)
        # The panel keeps its fixed width instead of resizing around its
        # content.
        self.optionsPanel.pack_propagate(False)
        self.optionsPanel.pack(side=tk.RIGHT, fill=tk.Y)

        self.optionsBar = tk.Button(
            self, text=BAR_RIGHT_COLLAPSED, command=self.toggleOptions,
            relief=tk.FLAT, bd=0, highlightthickness=0, takefocus=0,
            cursor="hand2", bg=uiPalette.background,
            activebackground=uiPalette.background, fg=uiPalette.labelFg)
        self.optionsBar.pack(side=tk.RIGHT, fill=tk.Y)

        self.networkPanel = tk.Frame(self, width=PANEL_WIDTH,
                                     bg=uiPalette.lightSquare)
        self.networkPanel.pack_propagate(False)
        self.networkPanel.pack(side=tk.LEFT, fill=tk.Y)

        self.networkBar = tk.Button(
            self, text=BAR_LEFT_COLLAPSED, command=self.toggleNetwork,
            relief=tk.FLAT, bd=0, highlightthickness=0, takefocus=0,
            cursor="hand2", bg=uiPalette.background,
            activebackground=uiPalette.background, fg=uiPalette.labelFg)
        self.networkBar.pack(side=tk.LEFT, fill=tk.Y)

        board = tk.Canvas(self, width=512, height=512,
                          highlightthickness=0, bg=uiPalette.darkSquare)
        board.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    def toggleNetwork(self):
        """
        Shows the network panel when it is closed, and closes it when it
        is showing.
        """
        if self.networkOpen:
            self.networkPanel.pack_forget()
            self.networkBar.config(text=BAR_LEFT_COLLAPSED)
            self.shiftWindow(-PANEL_WIDTH, PANEL_WIDTH)
        else:
            self.shiftWindow(PANEL_WIDTH, -PANEL_WIDTH)
            self.networkPanel.pack(side=tk.LEFT, fill=tk.Y,
                                   before=self.networkBar)
            self.networkBar.config(text=BAR_LEFT_OPEN)
        self.networkOpen = not self.networkOpen

    def toggleOptions(self):
        """
        Shows the options panel when it is closed, and closes it when it
        is showing.
        """
        if self.optionsOpen:
            self.optionsPanel.pack_forget()
            self.optionsBar.config(text=BAR_RIGHT_COLLAPSED)
            self.shiftWindow(-PANEL_WIDTH, 0)
        else:
            self.shiftWindow(PANEL_WIDTH, 0)
            self.optionsPanel.pack(side=tk.RIGHT, fill=tk.Y,
                                   before=self.optionsBar)
            self.optionsBar.config(text=BAR_RIGHT_OPEN)
        self.optionsOpen = not self.optionsOpen

    def shiftWindow(self, dw, dx):
        """
        Applies a size and position change to the window in one geometry
        call, so the window manager moves and resizes it as one
        operation. The board may still jump for a frame while the
        manager applies it.
        @param dw The width change, positive to grow.
        @param dx The x position change, negative to move left.
        """
        # A geometry() position places the manager's frame, not the
        # window's content, so a raw y drops the window a title bar's
        # height and every toggle walks it down the screen. Measure the
        # frame offset once with a probe write, then convert the
        # window's live on-screen position into frame coordinates on
        # every toggle.
        width = self.winfo_width() + dw
        if width <= 0:
            return
        clientX, clientY = self.winfo_rootx(), self.winfo_rooty()
        if self.frameOffset is None:
            match = re.match(r"(\d+)x(\d+)([+-]\d+)([+-]\d+)",
                             self.geometry())
            # Tk drops a geometry request equal to its record, so the
            # probe shifts the recorded position by one pixel.
            probeX = int(match.group(3)) + 1
            probeY = int(match.group(4)) + 1
            self.geometry(f"{self.winfo_width()}x{self.winfo_height()}"
                          f"+{probeX}+{probeY}")
            for _ in range(20):
                self.update()
                placed = (self.winfo_rootx(), self.winfo_rooty())
                if placed != (clientX, clientY):
                    break
            self.frameOffset = (placed[0] - probeX, placed[1] - probeY)
        offsetX, offsetY = self.frameOffset
        x = max(0, clientX - offsetX + dx)
        y = clientY - offsetY
        # A negative x is an invalid geometry and would push the window
        # off the screen, so clamp the left edge at zero.
        self.geometry(f"{width}x{self.winfo_height()}+{x}+{y}")


if __name__ == "__main__":
    App().mainloop()
