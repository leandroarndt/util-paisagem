import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk
from babel.numbers import format_decimal
from utilpaisagem.gui.common import PADDING, HEADING_FONT, LOCALE
from utilpaisagem.scenery.tile import Tile

class TileInfo(object):
    NA = _('Not available')
    tile:Tile

    # GUI
    window:tk.Toplevel
    header_label:ttk.Label
    coordinates_label:ttk.Label
    status_label:ttk.Label
    status_info:ttk.Label
    path_label:ttk.Label
    path_info:ttk.Label
    resolution_label:ttk.Label
    resolution_info:ttk.Label
    format_label:ttk.Label
    format_info:ttk.Label
    size_label:ttk.Label
    size_info:ttk.Label
    failures_label:ttk.Label
    failures_info:ttk.Label
    protected_label:ttk.Label
    protected_info:ttk.Label
    no_files_label:ttk.Label
    image_label:ttk.Label
    miniature:ImageTk.PhotoImage
    miniature_container:tk.Label
    close_button:ttk.Button

    def __init__(self, master, index, *args, **kwargs):
        self.tile = Tile(index)
        self.window = tk.Toplevel(master, padx=PADDING, pady=PADDING, *args, **kwargs)
        self.window.title(_('Information for tile {tile}').format(tile=index))
        self.header_label = ttk.Label(
            self.window,
            text=_('Information for tile {tile}').format(tile=index),
            font=HEADING_FONT,
            anchor=tk.CENTER,
        )
        self.window.withdraw()
        self.coordinates_label = ttk.Label(
            self.window,
            text=_('(Latitude {lat}, longitude {lon})').format(
                lat=format_decimal(self.tile.coordinates.lat_median, locale=LOCALE),
                lon=format_decimal(self.tile.coordinates.lon_median, locale=LOCALE),
            ),
            anchor=tk.CENTER,
        )
        self.path_label = ttk.Label(
            self.window,
            text=_('Tile path:'),
        )
        self.path_info = ttk.Label(
            self.window,
            text=self.tile.get_path(),
        )
        self.header_label.grid(column=0, row=0, columnspan=2, sticky=tk.W+tk.E)
        self.coordinates_label.grid(column=0, row=1, columnspan=2, sticky=tk.W+tk.E)
        self.path_label.grid(column=0, row=2, sticky=tk.E)
        self.path_info.grid(column=1, row=2, sticky=tk.W)
        if self.tile.files_exist():
            self.format_label = ttk.Label(
                self.window,
                text=_('File format:'),
            )
            self.format_info = ttk.Label(
                self.window,
                text=self.tile.get_format().upper(),
            )
            self.size_label = ttk.Label(
                self.window,
                text=_('Image file size:'),
            )
            display_size = self.tile.get_size() / 1024
            if display_size >= 1024:
                display_size = '{size} Mb.'.format(
                    size=format_decimal(display_size / 1024),
                )
            else:
                display_size = '{size} Kb.'.format(
                    size=format_decimal(display_size),
                )
            self.size_info = ttk.Label(
                self.window,
                text=display_size,
            )
            self.status_label = ttk.Label(
                self.window,
                text=_('Download status:'),
            )
            self.status_info = ttk.Label(
                self.window,
                text=_('downloaded with failures.') if self.tile.is_failed() else _('success.'),
            )
            self.format_label.grid(column=0, row=3, sticky=tk.E)
            self.format_info.grid(column=1, row=3, sticky=tk.W)
            self.size_label.grid(column=0, row=4, sticky=tk.E)
            self.size_info.grid(column=1, row=4, sticky=tk.W)
            self.status_label.grid(column=0, row=5, sticky=tk.E)
            self.status_info.grid(column=1, row=5, sticky=tk.W)
            if self.tile.is_failed():
                self.divisions_label = ttk.Label(
                    self.window,
                    text=_('Download image division:')
                )
                self.division_info = ttk.Label(
                    self.window,
                   text= _('{lines} lines, {columns} columns.').format(
                        lines=self.tile.get_lines(),
                        columns=self.tile.get_columns(),
                    )
                )
                failures = self.tile.get_failures()
                failures_text = str(failures[0])
                for f in failures[1:]:
                    failures_text = ', '.join((failures_text, str(f)))
                self.failures_label = ttk.Label(
                    self.window,
                    text=_('Download failures:'),
                )
                self.failures_info = ttk.Label(
                    self.window,
                    text=failures_text
                )
                self.divisions_label.grid(column=0, row=6, sticky=tk.E)
                self.division_info.grid(column=1, row=6, sticky=tk.W)
                self.failures_label.grid(column=0, row=7, sticky=tk.E)
                self.failures_info.grid(column=1, row=7, sticky=tk.W)
            self.protected_label = ttk.Label(
                self.window,
                text=_('Protected tile:'),
            )
            self.protected_info = ttk.Label(
                self.window,
                text=_('yes.') if self.tile.is_protected() else _('no.'),
            )
            self.protected_label.grid(column=0, row=8, sticky=tk.E)
            self.protected_info.grid(column=1, row=8, sticky=tk.W)
            try:
                size_limit = Image.MAX_IMAGE_PIXELS
                # Image.MAX_IMAGE_PIXELS = 2**14 * 2**14 * 2
                expected_size = self.tile.get_image_size()
                Image.MAX_IMAGE_PIXELS = expected_size[0] * expected_size[1]
                self.image = Image.open(self.tile.get_image_path())
                self.image.thumbnail((512,512))
                self.image_label = ttk.Label(
                    self.window,
                    text=_('Stored image:'),
                )
                self.miniature = ImageTk.PhotoImage(self.image)
                self.miniature_container = tk.Label(self.window, image=self.miniature)
                self.image_label.grid(column=0, row=9, sticky=tk.E)
                self.miniature_container .grid(column=0, row=10, columnspan=2, sticky=tk.W+tk.E)
                Image.MAX_IMAGE_PIXELS = size_limit
            except FileNotFoundError:
                self.image_label = ttk.Label(
                    self.window,
                    text=_('Could not open image file!'),
                )
                self.image_label.grid(column=0, row=11, columnspan=2, sticky=tk.W)
            except Image.DecompressionBombError:
                self.image_label = ttk.Label(
                    self.window,
                    text=_('Cannot display image: size exceeds limit ({limit} pixels).').format(
                        limit=Image.MAX_IMAGE_PIXELS,
                    ),
                )
                self.image_label.grid(column=0, row=11, columnspan=2, sticky=tk.W+tk.E)
        else:
            self.no_files_label = ttk.Label(
                self.window,
                text=_('No files found for tile {tile}.').format(
                    tile=index
                ),
            )
            self.no_files_label.grid(column=0, row=98, columnspan=2, sticky=tk.W+tk.E)
        self.close_button = ttk.Button(
            self.window,
            text=_('Close'),
            command=self.window.destroy,
        )
        self.close_button.grid(column=0, row=99, columnspan=2, sticky=tk.W+tk.E)

        self.window.deiconify()
