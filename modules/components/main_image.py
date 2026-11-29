import tkinter as tk
import webbrowser
from PIL.ImageTk import PhotoImage
from PIL import Image, ImageDraw, ImageFont


class MainImage(tk.Label):
    """A widget to display the main post image."""

    def __init__(self, master):
        """
        Initializes the MainImage widget.
        It is theme-aware and creates its own placeholder.
        """
        super().__init__(master, width=800, height=600)
        self._image: PhotoImage | None = None
        self._current_post_id: int | None = None
        self._loaded: bool = False
        self._status_fg = "#cccccc" if self._is_dark_theme() else "#333333"
        self.placeholder = self._create_placeholder()
        self.set_loading("Loading...")

        self._context_menu = tk.Menu(self, tearoff=0)
        self._context_menu.add_command(label="Open in browser", command=self._open_in_browser)
        self.bind("<Button-2>", self._show_context_menu)
        self.bind("<Button-3>", self._show_context_menu)

    def _is_dark_theme(self) -> bool:
        """Checks if the root window background is dark."""
        try:
            # Get the root widget and its background color
            root = self.winfo_toplevel()
            bg_color = root.cget("bg")
            # Convert color to RGB values
            r, g, b = root.winfo_rgb(bg_color)
            # Calculate luminance (values are 0-65535)
            luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 65535
            return luminance < 0.5
        except (tk.TclError, AttributeError):
            # Fallback for errors during widget inspection
            return False

    def _create_placeholder(self) -> PhotoImage:
        """Creates a placeholder image with a theme-aware border and text."""
        width = 800
        height = 600

        root = self.winfo_toplevel()
        try:
            # On some systems, cget("bg") returns a name, not a hex code.
            # winfo_rgb can resolve this to a tuple of 16-bit values (0-65535),
            # which we scale down to 8-bit (0-255) for Pillow.
            r, g, b = root.winfo_rgb(root.cget("bg"))
            bg_color = (r // 256, g // 256, b // 256)
        except (tk.TclError, AttributeError):
            bg_color = (240, 240, 240)  # Fallback color

        if self._is_dark_theme():
            border_color = "#4a4a4a"  # A subtle light grey
            text_color = "#cccccc"
        else:
            border_color = "#dcdcdc"  # A subtle dark grey
            text_color = "#333333"

        image = Image.new("RGB", (width, height), color=bg_color)
        draw = ImageDraw.Draw(image)

        # Draw 1px border inside the image area
        draw.rectangle([(0, 0), (width - 1, height - 1)], outline=border_color, width=1)

        # Draw text
        try:
            # Using a common sans-serif font is a good default
            font = ImageFont.truetype("tahoma.ttf", 20)
        except IOError:
            try:
                font = ImageFont.truetype("arial.ttf", 20)
            except IOError:
                font = ImageFont.load_default()

        draw.text(
            (width / 2, height / 2), " ", fill=text_color, anchor="mm", font=font
        )

        return PhotoImage(image)

    def _show_context_menu(self, event):
        if self._loaded and self._current_post_id is not None:
            self._context_menu.tk_popup(event.x_root, event.y_root)

    def _open_in_browser(self):
        if self._current_post_id is not None:
            webbrowser.open(f"https://e621.net/posts/{self._current_post_id}")

    def set_loading(self, status: str = ""):
        """Displays the placeholder loading image with optional status text."""
        self.config(image=self.placeholder, text=status, compound="center",
                    foreground=self._status_fg)
        self._image = self.placeholder
        self._loaded = False

    def update_status(self, status: str):
        """Update the status text overlay on the loading placeholder."""
        if not self._loaded:
            self.config(text=status)

    def set_no_results(self):
        """Displays an N/A placeholder when no results are found."""
        if not hasattr(self, '_no_results_placeholder'):
            self._no_results_placeholder = self._create_placeholder_with_text("N/A")
        self.config(image=self._no_results_placeholder, text="")
        self._image = self._no_results_placeholder
        self._loaded = False

    def _create_placeholder_with_text(self, text: str) -> PhotoImage:
        width, height = 800, 600
        root = self.winfo_toplevel()
        try:
            r, g, b = root.winfo_rgb(root.cget("bg"))
            bg_color = (r // 256, g // 256, b // 256)
        except (tk.TclError, AttributeError):
            bg_color = (240, 240, 240)

        if self._is_dark_theme():
            border_color = "#4a4a4a"
            text_color = "#cccccc"
        else:
            border_color = "#dcdcdc"
            text_color = "#333333"

        image = Image.new("RGB", (width, height), color=bg_color)
        draw = ImageDraw.Draw(image)
        draw.rectangle([(0, 0), (width - 1, height - 1)], outline=border_color, width=1)

        try:
            font = ImageFont.truetype("tahoma.ttf", 20)
        except IOError:
            try:
                font = ImageFont.truetype("arial.ttf", 20)
            except IOError:
                font = ImageFont.load_default()

        draw.text((width / 2, height / 2), text, fill=text_color, anchor="mm", font=font)
        return PhotoImage(image)

    def set_image(self, image: PhotoImage, post_id: int | None = None):
        """Displays the given image."""
        self.config(image=image, text="")
        self._image = image
        self._loaded = True
        if post_id is not None:
            self._current_post_id = post_id
